from datetime import date, datetime, timezone as tz
from io import BytesIO
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import Workbook

from bilgi import baslangic
from bilgi.models import Icerik
from bilgi.takvim import defter_teslimleri, tatiller
from bilgi.templatetags.bilgi_metni import bicimle
from denetim.models import Tatil, Yariyil
from hesaplar.models import Bolum, Kullanici

from .test_belge import pdf

BELLEK = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


@override_settings(STORAGES=BELLEK)
class BilgiTestleri(TestCase):
    def setUp(self):
        self.bolum = Bolum.objects.get()
        self.baska = Bolum.objects.create(ad="Başka", ogrenci_no_kodu="99999", ilk_ogrenci_yili=2020)
        self.uye = self.kisi("uye", "komisyon")
        self.ogrenci = self.kisi("202313709901", "ogrenci")

    def kisi(self, ad, rol, bolum=None):
        return Kullanici.objects.create(username=ad, first_name="Ad", last_name="Soyad", rol=rol, bolum=bolum or self.bolum, email=f"{ad}@example.com")

    def sayfa(self, kisi=None, **sorgu):
        self.client.force_login(kisi or self.ogrenci)
        return self.client.get(reverse("bilgi"), sorgu)

    def kaydet(self, adres, dosya=None, **veri):
        self.client.force_login(self.uye)
        veri = {"baslik": "Başlık", "metin": "Metin", "kaynak": "", "sira": "5", "yayinda": "on", **veri}
        if dosya:
            veri["dosya"] = SimpleUploadedFile(*dosya)
        return self.client.post(adres, {a: d for a, d in veri.items() if d is not None}, follow=True)

    def test_komisyon_ekler_degistirir_siler(self):
        self.assertContains(self.sayfa(), "henüz içerik eklemedi")
        self.kaydet(reverse("bilgi_ekle", args=["sss"]), baslik="Kaç gün?", metin="Kırk gün.")
        kayit = Icerik.objects.get()
        self.assertEqual((kayit.bolum, kayit.guncelleyen), (self.bolum, self.uye))
        self.assertContains(self.sayfa(), "Kırk gün.")
        adres = reverse("bilgi_degistir", args=[kayit.pk])
        self.kaydet(adres, baslik="Kaç gün?", metin="Yirmi gün.")
        self.assertContains(self.sayfa(), "Yirmi gün.")
        self.kaydet(adres, baslik="Kaç gün?", yayinda=None)
        self.assertNotContains(self.sayfa(), "Kaç gün?")
        self.assertContains(self.kaydet(adres, metin=""), "zorunlu")
        self.client.post(reverse("bilgi_sil", args=[kayit.pk]))
        self.assertFalse(Icerik.objects.exists())

    def test_belge(self):
        ekle = reverse("bilgi_ekle", args=["belge"])
        self.assertContains(self.kaydet(ekle), "Dosya yükleyin ya da bağlantı yazın")
        xlsx = BytesIO()
        Workbook().save(xlsx)
        for ad, icerik in (("a.html", b"<script>"), ("a.pdf", b"<script>"), ("a.docx", b"PK"), ("a.docx", xlsx.getvalue()), ("a.docm", xlsx.getvalue())):
            with self.subTest(ad):
                self.assertContains(self.kaydet(ekle, (ad, icerik)), "PDF, Word (.docx) ya da Excel (.xlsx) dosyası seçin")
        for adres in ("javascript:alert(1)", "ftp://example.com/a"):
            self.kaydet(ekle, baglanti=adres)
        self.assertFalse(Icerik.objects.exists())
        self.kaydet(ekle, ("a.pdf", pdf("bir")), baslik="Staj Yönergesi")
        self.kaydet(ekle, ("a.xlsx", xlsx.getvalue()), baslik="Liste")
        self.kaydet(ekle, baslik="Bölüm sayfası", baglanti="https://example.com/staj")
        self.assertContains(self.sayfa(), 'href="https://example.com/staj"')
        yonerge, liste, _ = Icerik.objects.order_by("pk")
        for kayit, baslangici in ((yonerge, "inline"), (liste, "attachment")):
            cevap = self.client.get(reverse("bilgi_dosya", args=[kayit.pk]))
            self.assertTrue(cevap["Content-Disposition"].startswith(baslangici))
            cevap.close()
        eski = yonerge.dosya.name
        self.kaydet(reverse("bilgi_degistir", args=[yonerge.pk]), baslik="Yeni ad")  # dosya seçilmezse eskisi kalır
        yonerge.refresh_from_db()
        self.assertEqual((yonerge.baslik, yonerge.dosya.name), ("Yeni ad", eski))
        self.kaydet(reverse("bilgi_degistir", args=[yonerge.pk]), ("b.pdf", pdf("iki")))
        yonerge.refresh_from_db()
        self.assertNotEqual(yonerge.dosya.name, eski)

    def test_yetki(self):
        kayit = Icerik.objects.create(bolum=self.bolum, tur="belge", baslik="Taslak belge", yayinda=False,
                                      dosya=SimpleUploadedFile("a.pdf", pdf("x")))
        yonetim = [reverse("bilgi_duzenle"), reverse("bilgi_ekle", args=["sss"]), reverse("bilgi_degistir", args=[kayit.pk])]
        dosya = reverse("bilgi_dosya", args=[kayit.pk])
        self.assertNotContains(self.client.get(reverse("bilgi")), "Taslak belge")  # giriş yapmadan da okunur
        self.assertEqual(self.client.get(dosya).status_code, 404)
        for adres in yonetim:
            self.assertEqual(self.client.get(adres).status_code, 302)
        for kisi in (self.ogrenci, self.kisi("danisman", "danisman")):
            self.client.force_login(kisi)
            for adres in yonetim:
                self.assertEqual(self.client.get(adres).status_code, 403)
            for adres in (reverse("bilgi_sil", args=[kayit.pk]), reverse("bilgi_baslangic")):
                self.assertEqual(self.client.post(adres).status_code, 403)
            self.assertEqual(self.client.get(dosya).status_code, 404)
        yabanci = self.kisi("yabanci", "komisyon", self.baska)
        self.client.force_login(yabanci)
        for adres in (yonetim[2], dosya):
            self.assertEqual(self.client.get(adres).status_code, 404)
        self.assertEqual(self.client.post(reverse("bilgi_sil", args=[kayit.pk])).status_code, 404)
        self.assertTrue(Icerik.objects.exists())
        self.assertEqual(self.sayfa(bolum=self.baska.pk).context["bolum"], self.bolum)
        yonetici = Kullanici.objects.create(username="y", rol="yonetici", email="y@example.com")
        self.assertEqual(self.sayfa(yonetici, bolum=self.baska.pk).context["bolum"], self.baska)

    def test_baslangic_icerigi_bir_kez_eklenir(self):
        self.client.force_login(self.uye)
        for _ in range(2):
            self.client.post(reverse("bilgi_baslangic"))
        sayi = sum(map(len, (baslangic.REHBER, baslangic.SORULAR, baslangic.BELGELER, baslangic.SAYFALAR)))
        self.assertEqual(Icerik.objects.count(), sayi)
        for kayit in Icerik.objects.all():
            kayit.full_clean()  # eklenen her şey formdan da kaydedilebilir
        cevap = self.sayfa()
        for metin in ("Staj yeri bulun", "Toplam kaç gün", "Staj Yönergesi"):
            self.assertContains(cevap, metin)

    def test_metinde_html_calismaz(self):
        html = bicimle('<script>x</script>\n- bir\n- https://example.com/a?b=1&c=2\nson "tırnak"')
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("<ul><li>bir</li><li><a ", html)
        self.assertIn('href="https://example.com/a?b=1&amp;c=2"', html)

    def test_takvim_kural_kayitlarindan_gelir(self):
        an = datetime(2026, 12, 28, 9, tzinfo=tz.utc)
        with patch.object(timezone, "now", return_value=an):
            self.assertContains(self.sayfa(), "09.03.2027")
            y = Yariyil.objects.get(baslangic=date(2027, 2, 8))
            y.baslangic = date(2027, 2, 15)
            y.save()
            self.assertContains(self.sayfa(), "16.03.2027")
        self.assertEqual([s[2] for s in defter_teslimleri(date(2027, 3, 16))], [date(2027, 3, 16)])
        self.assertEqual(defter_teslimleri(date(2027, 3, 17)), [])
        gunler = [g for g, _ in tatiller(date(2026, 12, 28))]
        self.assertEqual(gunler, sorted(gunler))
        self.assertIn(date(2027, 1, 1), gunler)
        Tatil.objects.create(ad="Artık gün", gun=29, ay=2)
        self.assertNotIn("Artık gün", [t.ad for _, t in tatiller(date(2026, 12, 28))])
