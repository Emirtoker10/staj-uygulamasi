import io
import json
import urllib.error
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from basvuru import onkontrol
from basvuru.models import Belge, OnKontrol

from .test_basvuru import DONEM_ICI
from .test_belge import pdf
from .test_komisyon import KomisyonTemeli

EK1 = {"form_basligi": "ZORUNLU STAJ KABUL FORMU (Yaz stajı)", "ek_kodu": "EK-1", "dokuman_no": "KDYS.FR.0296",
       "ilk_yayin": "19.03.2025", "revizyon_tarihi": "08.07.2026", "revizyon_no": "01", "sayfa_no": "1/1"}
FR0400 = {"form_basligi": "ARA DÖNEM / YAZ DÖNEMİ ZORUNLU STAJ KABUL FORMU", "ek_kodu": "", "dokuman_no": "KDYS.FR.0400",
          "ilk_yayin": "10.11.2025", "revizyon_tarihi": "", "revizyon_no": "00", "sayfa_no": "1/1"}


def cevap(okunan, durum="completed"):
    return io.BytesIO(json.dumps({"status": durum, "steps": [
        {"type": "thought", "signature": "x"},
        {"type": "model_output", "content": [{"type": "text", "text": json.dumps(okunan)}]}]}).encode())


def hata(kod, govde=b"{}"):
    return urllib.error.HTTPError("adres", kod, "x", {}, io.BytesIO(govde))


@override_settings(GEMINI_ANAHTARI="uydurma-anahtar", GEMINI_MODELLERI=["bir", "iki"])
class OnKontrolTestleri(KomisyonTemeli):
    def setUp(self):
        super().setUp()
        yama = patch("urllib.request.urlopen")
        self.ag = yama.start()
        self.addCleanup(yama.stop)
        yama = patch("time.sleep")
        yama.start()
        self.addCleanup(yama.stop)

    def okunan(self, belge, form=EK1, **degisen):
        return {**dict.fromkeys(onkontrol.ALANLAR, ""), **{a: v for a, v in belge.bilgiler.items() if a in onkontrol.ALANLAR},
                **form, "onay_tarihi": "9.6.2027", "kase": "var", "yetkili_imza": "var", "ogrenci_imza": "var",
                "okunamayan": [], **degisen}

    def calistir(self, kisi=None, form=EK1, **degisen):
        belge = Belge.objects.filter(tur="kabul").first()
        self.ag.side_effect = lambda *a, **k: cevap(self.okunan(belge, form, **degisen))
        self.client.force_login(kisi or self.uye)
        return self.client.post(reverse("on_kontrol", args=[belge.pk]), follow=True)

    def farkli(self, **degisen):
        OnKontrol.objects.all().delete()
        self.calistir(**degisen)
        return {no: metin for no, _, metin in onkontrol.sonuc(Belge.objects.filter(tur="kabul").first())["farkli"]}

    def test_ayni_belge_sorunsuz_gorunur_ve_bir_kez_okunur(self):
        self.gonderilmis()
        self.assertContains(self.calistir(), "sistemdeki bilgilerle aynı")
        self.calistir()
        self.assertEqual(self.ag.call_count, 1)
        istek = self.ag.call_args.args[0]
        govde = json.loads(istek.data)
        self.assertIs(govde["store"], False)
        # Beklenen değerler modele gitmez.
        self.assertNotIn("Kerem Deneme", json.dumps(govde, ensure_ascii=False))
        self.assertNotIn("uydurma-anahtar", istek.full_url)
        self.b.refresh_from_db()
        self.assertEqual(self.b.asama, "incelemede")

    def test_farklar_ve_eksikler(self):
        self.gonderilmis()
        bulunan = self.farkli(firma="Başka Firma", kase="yok", yetkili_imza="yapistirilmis", ogrenci_imza="emin_degilim",
                              onay_tarihi="", baslama="06.07.2027", revizyon_no="07", okunamayan=["firma"])
        self.assertEqual(set(bulunan), {5, 12, 19, 20, 21, 22, 25})
        self.assertIn("güvenle okunamadı", bulunan[5])
        self.assertEqual(set(self.farkli(form_basligi="KABUL FORMU (Dönem İçi)")), {0})

    def test_yazim_farki_sorun_sayilmaz(self):
        self.gonderilmis()
        self.assertEqual(self.farkli(ad="DENİZ ÖRNEK", baslama="5 Temmuz 2027", ucret="Hayır", tc="100 000 011 36 / T.C."), {})

    def test_kase_istisnasi(self):
        self.gonderilmis()
        self.assertEqual(self.farkli(firma_telefon="", firma_kasesi="Örnek Yazılım Tel: 0266 200 00 01"), {})
        self.assertEqual(set(self.farkli(firma_telefon="", firma_kasesi="Örnek Yazılım")), {7})

    def test_donem_ici_formu(self):
        self.gun(2027, 2, 1)
        self.gonderilmis(**DONEM_ICI)
        self.assertEqual(self.farkli(form=FR0400), {})
        self.assertEqual(set(self.farkli(form=EK1)), {0, 25})

    def test_kota_dolunca_sonraki_model(self):
        self.gonderilmis()
        belge = Belge.objects.get()
        self.ag.side_effect = [hata(429), cevap(self.okunan(belge))]
        self.client.force_login(self.uye)
        self.client.post(reverse("on_kontrol", args=[belge.pk]))
        self.assertEqual(OnKontrol.objects.get().model, "iki")

    def test_yogunlukta_yeniden_denenir(self):
        self.gonderilmis()
        belge = Belge.objects.get()
        self.ag.side_effect = [hata(503), hata(429), hata(503), cevap(self.okunan(belge))]  # "iki"nin kotası dolu
        self.client.force_login(self.uye)
        self.client.post(reverse("on_kontrol", args=[belge.pk]))
        self.assertEqual(OnKontrol.objects.get().model, "bir")

    def test_hatalar_sayfayi_bozmaz(self):
        self.gonderilmis()
        belge = Belge.objects.get()
        self.client.force_login(self.uye)
        gecersiz = b'{"reason": "API_KEY_INVALID"}'
        # Her istek yeni bir cevap alır: iki model, yoğunlukta dört tur.
        for uret, mesaj in ((lambda: hata(429), "sınırı doldu"), (lambda: hata(401), "anahtarını denetleyin"),
                            (lambda: hata(400, gecersiz), "anahtarını denetleyin"), (lambda: hata(500), "hata 500"),
                            (lambda: hata(503), "çok yoğun"), (TimeoutError, "ulaşılamadı"),
                            (lambda: cevap({}), "anlaşılır bir sonuç"), (lambda: cevap([]), "anlaşılır bir sonuç"),
                            (lambda: cevap({}, "incomplete"), "anlaşılır bir sonuç")):
            yanit = [uret() for _ in range(8)]
            with self.subTest(mesaj):
                self.ag.side_effect = yanit
                self.assertContains(self.client.post(reverse("on_kontrol", args=[belge.pk]), follow=True), mesaj)
        self.assertFalse(OnKontrol.objects.exists())

    def test_belgedeki_html_calismaz(self):
        self.gonderilmis()
        self.assertNotContains(self.calistir(firma="<script>alert(1)</script>"), "<script>alert(1)")

    def test_ogrenci_kendi_belgesini_okutur(self):
        self.yukle(pdf())
        self.assertContains(self.ozet(), "Google Gemini")
        self.assertContains(self.calistir(self.ogrenci, kase="yok"), "Görünmüyor.")

    def test_yetki(self):
        self.gonderilmis()
        self.assertEqual(self.calistir(self.danisman).status_code, 404)
        self.assertEqual(self.calistir(self.ogrenci_ekle("202313709902")).status_code, 404)
        self.ag.assert_not_called()

    @override_settings(GEMINI_ANAHTARI="")
    def test_anahtar_yoksa_kapali(self):
        self.gonderilmis()
        self.client.force_login(self.uye)
        self.assertNotContains(self.client.get(self.inceleme), "Gemini")
        self.assertEqual(self.calistir().status_code, 404)


class KarsilastirmaTestleri(SimpleTestCase):
    def test_tarih(self):
        for metin in ("03.08.2026", "3/8/2026", "3 Ağustos 2026", "3 AĞUSTOS 2026"):
            self.assertEqual(onkontrol.tarih(metin), (3, 8, 2026))
        for metin in ("", "3 Foo 2026", "Temmuz"):
            self.assertIsNone(onkontrol.tarih(metin))
        self.assertFalse(onkontrol.ayni("baslama", "", ""))

    def test_staj_turu(self):
        self.assertTrue(onkontrol.ayni("tur", "Staj I / 20 iş günü", "Staj-1 / 20 iş günü"))
        self.assertTrue(onkontrol.ayni("tur", "Staj II / 20 iş günü", "Staj 2 / 20 iş günü"))
        self.assertFalse(onkontrol.ayni("tur", "Staj I / 20 iş günü", "Staj II / 20 iş günü"))

    def test_yapistirilan_resim(self):
        for ad, beklenen in (("B01", False), ("B06", True), ("B12", False)):
            with open(f"test_belgeleri/pdf/{ad}.pdf", "rb") as dosya:
                self.assertIs(onkontrol.yapistirilan_resim(dosya.read()), beklenen)
