import io
import json
import urllib.error
from datetime import date
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from bilgi import bot
from bilgi.models import CevapsizSoru, Icerik
from hesaplar.models import Bolum, Kullanici


@override_settings(GEMINI_ANAHTARI="uydurma-anahtar", GEMINI_MODELLERI=["bir"])
class BotTestleri(TestCase):
    def setUp(self):
        for hedef in ("urllib.request.urlopen", "time.sleep"):
            yama = patch(hedef)
            sahte = yama.start()
            self.addCleanup(yama.stop)
            self.ag = sahte if "url" in hedef else self.ag
        yama = patch.object(timezone, "localdate", return_value=date(2027, 5, 10))
        yama.start()
        self.addCleanup(yama.stop)
        self.bolum = Bolum.objects.get()
        self.baska = Bolum.objects.create(ad="Başka", ogrenci_no_kodu="99999", ilk_ogrenci_yili=2020)
        self.ogrenci, self.uye = self.kisi("202313709901", "ogrenci"), self.kisi("uye", "komisyon")
        self.kayit = Icerik.objects.create(bolum=self.bolum, tur="sss", baslik="Kaç gün?", metin="Kırk iş günü.")
        Icerik.objects.create(bolum=self.bolum, tur="sss", baslik="Taslak", metin="GİZLİ TASLAK", yayinda=False)
        Icerik.objects.create(bolum=self.baska, tur="sss", baslik="Başka", metin="BAŞKA BÖLÜM")
        self.client.force_login(self.ogrenci)

    def kisi(self, ad, rol, bolum=None):
        return Kullanici.objects.create(username=ad, first_name="Ad", last_name="Soyad", rol=rol, bolum=bolum or self.bolum,
                                        email=f"{ad}@example.com")

    def sor(self, soru="Kaç gün staj var?", **gelen):
        gelen = {"durum": "cevaplandi", "cevap": "Toplam 40 iş günü.", "kaynaklar": [1], "baslama": "", "cumartesi": False, **gelen}
        self.ag.side_effect = lambda *a, **k: io.BytesIO(json.dumps({"status": "completed", "steps": [
            {"type": "model_output", "content": [{"type": "text", "text": json.dumps(gelen)}]}]}).encode())
        return self.client.post(reverse("bilgi_sor"), {"soru": soru}, follow=True)

    def giden(self):
        return json.loads(self.ag.call_args.args[0].data)["input"][0]["text"]

    def test_kaynakli_cevap(self):
        cevap = self.sor()
        self.assertContains(cevap, "Toplam 40 iş günü.")
        self.assertContains(cevap, f'href="/bilgi/#bilgi-{self.kayit.pk}"')
        self.assertContains(self.client.get(reverse("bilgi")), f'id="bilgi-{self.kayit.pk}"')
        self.assertIn("Kırk iş günü.", self.giden())
        for gizli in ("GİZLİ TASLAK", "BAŞKA BÖLÜM", "202313709901"):
            self.assertNotIn(gizli, self.giden())
        self.assertFalse(CevapsizSoru.objects.exists())

    def test_kaynaksiz_cevap_gosterilmez(self):
        for kaynaklar in ([], [99], [0], ["1"]):
            self.assertNotContains(self.sor(cevap="UYDURMA", kaynaklar=kaynaklar), "UYDURMA")
        self.assertContains(self.sor(), "komisyonuna yazın")

    def test_cevapsiz_soru_komisyona_duser(self):
        for _ in range(2):
            self.sor("Yemek parası var mı? 0555 000 00 01, a@b.com", durum="bilgi_yok", cevap="", kaynaklar=[])
        kayit = CevapsizSoru.objects.get()
        self.assertEqual(kayit.soru, "Yemek parası var mı? [numara], [e-posta]")
        self.assertNotIn("a@b.com", self.giden())
        self.assertEqual(self.client.post(reverse("bilgi_soru_sil", args=[kayit.pk])).status_code, 403)
        self.client.force_login(self.kisi("uye2", "komisyon", self.baska))
        self.assertEqual(self.client.post(reverse("bilgi_soru_sil", args=[kayit.pk])).status_code, 404)
        self.client.force_login(self.uye)
        self.assertContains(self.client.get(reverse("bilgi_duzenle")), "Yemek parası")
        adres = reverse("bilgi_ekle", args=["sss"]) + f"?soru={kayit.pk}"
        self.assertContains(self.client.get(adres), "Yemek parası")
        self.client.post(adres, {"baslik": "Yemek parası var mı?", "metin": "Firma karar verir.", "kaynak": "", "sira": "5", "yayinda": "on"})
        self.assertFalse(CevapsizSoru.objects.exists())
        self.client.force_login(self.ogrenci)
        self.sor()
        self.assertIn("Firma karar verir.", self.giden())

    def test_komisyon_soruyu_kaldirir(self):
        kayit = CevapsizSoru.objects.create(bolum=self.bolum, soru="x")
        self.client.force_login(self.uye)
        self.client.post(reverse("bilgi_soru_sil", args=[kayit.pk]))
        self.assertFalse(CevapsizSoru.objects.exists())

    def test_kapsam_disi(self):
        self.assertContains(self.sor(durum="kapsam_disi", cevap="Paris", kaynaklar=[1]), "Yalnızca stajla")
        self.assertFalse(CevapsizSoru.objects.exists())

    def test_tarihi_kural_motoru_hesaplar(self):
        # 05.07.2027 pazartesi; 15 Temmuz tatil olduğu için 20. iş günü 2 Ağustos.
        cevap = self.sor("5 Temmuz'da başlarsam?", baslama="05.07.2027", kaynaklar=[])
        self.assertContains(cevap, "02.08.2027 günü biter")
        self.assertContains(cevap, "en geç 15.06.2027")
        self.assertContains(self.sor(baslama="06.07.2027"), "pazartesi")
        self.assertContains(self.sor(baslama="17.05.2027"), "başlanamaz")  # Kurban Bayramı
        self.assertNotContains(self.sor(baslama="05.07.2020"), "05.07.2020")
        self.assertContains(self.sor(baslama="24.05.2027"), "Bu gün geçti")

    def test_modelin_uydurdugu_tarih_gosterilmez(self):
        cevap = self.sor("5 Temmuz'da başlarsam?", cevap="Stajınız 30.07.2027 günü biter.", baslama="05.07.2027")
        self.assertNotContains(cevap, "30.07.2027")
        self.assertContains(cevap, "02.08.2027 günü biter")
        self.assertNotContains(self.sor(cevap="Son gün 12 Eylül."), "12 Eylül")
        self.kayit.metin = "Son gün 12.09.2027."
        self.kayit.save()
        self.assertContains(self.sor(cevap="Son gün 12 Eylül."), "12 Eylül")

    def test_takip_sorusunda_onceki_konusma_gider(self):
        self.sor("İlk sorum")
        self.assertNotIn("Toplam 40 iş günü.", self.giden())
        self.sor("Peki ikincisi?")
        self.assertIn("Toplam 40 iş günü.", self.giden())
        self.client.post(reverse("bilgi_sor"), {"temizle": "1", "soru": ""})
        self.assertNotContains(self.client.get(reverse("bilgi_sor")), "İlk sorum")

    def test_html_calismaz(self):
        self.assertNotContains(self.sor("<b>x</b>", cevap="<script>alert(1)</script>"), "<script>alert(1)")

    def test_sinirlar_ve_hata(self):
        self.assertContains(self.sor(" "), "Sorunuzu yazın")
        self.assertContains(self.sor("a" * 501), "en çok 500")
        self.ag.assert_not_called()
        self.ag.side_effect = urllib.error.HTTPError("adres", 429, "x", {}, io.BytesIO(b"{}"))
        cevap = self.client.post(reverse("bilgi_sor"), {"soru": "Kaybolmasın"})
        self.assertContains(cevap, "sınırı doldu")
        self.assertContains(cevap, "Kaybolmasın")
        with patch("bilgi.views.GUNLUK_SORU", 1):
            self.assertContains(self.sor(), "soru sınırınız doldu")

    def test_erisim(self):
        self.assertContains(self.client.get(reverse("panel")), "Soru sor")
        with override_settings(GEMINI_ANAHTARI=""):
            self.assertEqual(self.client.get(reverse("bilgi_sor")).status_code, 404)
            self.assertNotContains(self.client.get(reverse("panel")), "Soru sor")
        self.client.logout()
        self.assertRedirects(self.client.get(reverse("bilgi_sor")), "/giris/?next=/bilgi/sor/")

    def test_maskele(self):
        self.assertEqual(bot.maskele("TC 100 000 011 36, no 202313709901, +90 555 000 00 01"), "TC [numara], no [numara], [numara]")
        for metin in ("05.07.2027 – 02.08.2027", "2026-2027 yazında 20 gün", "10-15 kişi"):
            self.assertEqual(bot.maskele(metin), metin)
