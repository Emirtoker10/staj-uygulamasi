from datetime import date

import pymupdf
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse

from basvuru.models import Basvuru, Belge
from denetim.models import DenetimAyari
from hesaplar.models import Bolum, Kullanici

from .test_basvuru import DONEM_ICI, KATKI, BasvuruTemeli


def pdf(metin="imzali", sayfa=1, **kayit):
    with pymupdf.open() as belge:
        for _ in range(sayfa):
            belge.new_page().insert_text((50, 50), metin)
        return belge.tobytes(**kayit)


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class BelgeTemeli(BasvuruTemeli):
    def setUp(self):
        super().setUp()
        self.gonder()
        self.gun(2027, 6, 10)

    def gun(self, *ymd):
        self.localdate.return_value = date(*ymd)

    def yukle(self, icerik=None, tur="kabul", ad="tarama.pdf"):
        dosya = {} if icerik is None else {"dosya": SimpleUploadedFile(ad, icerik)}
        return self.client.post(reverse("belge_yukle", args=[self.b.pk, tur]), dosya)

    def ozet(self):
        return self.client.get(reverse("basvuru_ozet", args=[self.b.pk]))


class BelgeTestleri(BelgeTemeli):
    def test_yeniden_yuklenince_eski_surum_kaybolmaz(self):
        ilk, ikinci = pdf("bir"), pdf("iki")
        self.assertRedirects(self.yukle(ilk), reverse("basvuru_ozet", args=[self.b.pk]))
        self.yukle(ikinci)
        belgeler = list(self.b.belgeler.all())
        self.assertEqual([b.surum for b in belgeler], [2, 1])
        for belge, icerik in zip(belgeler, (ikinci, ilk)):
            cevap = self.client.get(reverse("belge_ac", args=[belge.pk]))
            self.assertEqual(b"".join(cevap.streaming_content), icerik)
            self.assertEqual(cevap["Content-Type"], "application/pdf")
            self.assertIn("no-store", cevap["Cache-Control"])
        self.assertContains(self.ozet(), "1. sürüm")
        self.assertContains(self.client.get(reverse("panel")), "Belge yüklendi")

    def test_ogrencinin_dosya_adi_kullanilmaz(self):
        self.yukle(pdf(), ad="../../Deniz Örnek.pdf")
        self.assertRegex(Belge.objects.get().dosya.name, r"^belgeler/[0-9a-f]{32}\.pdf$")

    def test_gecersiz_dosyalar(self):
        sifreli = pdf(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="a", owner_pw="b")
        for icerik, mesaj in {
            None: "dosyasını seçin", b"\x89PNG resim": "PDF değil", b"%PDF-1.7 bozuk": "PDF",
            sifreli: "parolalı", pdf(sayfa=11): "en çok 10 sayfa", b"%PDF-" + b"0" * (10 * 1024 * 1024): "10 MB",
        }.items():
            with self.subTest(mesaj):
                self.assertContains(self.yukle(icerik), mesaj)
        self.assertEqual(self.yukle(pdf(), tur="baska").status_code, 404)
        self.assertFalse(Belge.objects.exists())

    def test_ayni_dosya_iki_kez_yuklenmez(self):
        icerik = pdf()
        self.yukle(icerik)
        self.assertContains(self.yukle(icerik), "son yüklediğinizle aynı")
        self.assertEqual(Belge.objects.count(), 1)

    def test_yukleme_donemi(self):
        self.gun(2027, 5, 31)
        self.assertContains(self.ozet(), "Yükleme 01.06.2027 günü açılır")
        self.assertContains(self.yukle(pdf()), "01.06.2027")
        self.gun(2027, 6, 16)
        self.yukle(pdf())  # ilk yükleme gecikemez
        self.assertFalse(Belge.objects.exists())
        self.gun(2027, 6, 15)
        self.yukle(pdf())
        belge = Belge.objects.get()
        self.assertEqual((belge.kalan_gun, belge.gec, belge.baslama), (20, False, date(2027, 7, 5)))

    def test_duzeltilmis_belge_gec_de_yuklenir_ve_kaydedilir(self):
        self.yukle(pdf("bir"))
        self.gun(2027, 6, 25)
        self.assertNotContains(self.ozet(), "artık geçerli değil")
        self.gonder(yetkili_unvan="Genel Müdür")
        self.assertTrue(self.b.hazir)
        self.assertEqual(self.client.get(reverse("basvuru_ek1", args=[self.b.pk])).status_code, 200)
        self.yukle(pdf("iki"))
        belge = self.b.belgeler.first()
        self.assertEqual((belge.surum, belge.kalan_gun, belge.gec), (2, 10, True))
        self.assertContains(self.ozet(), "10 gün kala")

    def test_gec_kalinca_staj_one_alinamaz_ama_ertelenebilir(self):
        self.gonder(baslama="2027-07-12", bitis="2027-08-09")
        self.yukle(pdf())
        self.gun(2027, 6, 24)
        self.assertIn("baslama", self.denetle()["hatalar"])
        self.assertEqual(self.denetle(baslama="2027-07-19", bitis="2027-08-16")["hatalar"], {})

    def test_kayitli_sure_ayar_degisince_degismez(self):
        self.yukle(pdf())
        DenetimAyari.objects.create(bolum=Bolum.objects.get(), en_az_gun_once=30)
        self.assertFalse(Belge.objects.get().gec)

    def test_belgedeki_bilgi_degisince_yeni_belge_istenir(self):
        self.yukle(pdf("bir"))
        self.gonder(firma_adres="Altıeylül, Balıkesir")  # kabul formunda adres yazmaz
        self.assertNotContains(self.ozet(), "uyuşmuyor")
        self.gonder(firma="Yeni Firma")
        self.assertContains(self.ozet(), "uyuşmuyor")
        self.assertContains(self.client.get(reverse("panel")), "Yeni belge bekleniyor")
        self.yukle(pdf("iki"))
        self.assertNotContains(self.ozet(), "uyuşmuyor")
        self.assertEqual([b.bilgiler["firma"] for b in self.b.belgeler.all()], ["Yeni Firma", "Örnek Yazılım"])

    def test_ek2_yalniz_devlet_katkisinda_yuklenir(self):
        self.yukle(pdf(), tur="ek2")
        self.assertFalse(Belge.objects.exists())
        self.gonder(**KATKI)
        self.yukle(pdf(), tur="ek2")
        self.assertEqual(Belge.objects.get().tur, "ek2")
        self.assertContains(self.client.get(reverse("panel")), "belge bekleniyor")  # kabul formu eksik
        self.yukle(pdf())
        self.assertContains(self.client.get(reverse("panel")), "Belge yüklendi")
        self.gonder()  # firma vazgeçti
        self.assertContains(self.ozet(), "artık gerekmiyor")

    def test_donem_ici_stajda_basvuru_donemi_aranmaz(self):
        self.gun(2027, 1, 11)
        self.gonder(**DONEM_ICI)
        self.yukle(pdf())
        self.assertIn("firma_sgk_no", Belge.objects.get().bilgiler)

    def test_taslaga_belge_yuklenmez(self):
        self.gonder("taslak")
        self.yukle(pdf())
        self.assertFalse(Belge.objects.exists())

    def test_belgesi_olan_basvuru_silinmez(self):
        self.yukle(pdf())
        self.gonder("taslak")
        cevap = self.client.post(reverse("basvuru_sil", args=[self.b.pk]), follow=True)
        self.assertContains(cevap, "silinemez")
        self.assertTrue(Basvuru.objects.exists() and Belge.objects.exists())

    def test_belgeyi_yalniz_yetkili_acar(self):
        self.yukle(pdf())
        adres = reverse("belge_ac", args=[Belge.objects.get().pk])
        bolum = Bolum.objects.get()
        diger = self.ogrenci_ekle("202313709902")
        baska = Bolum.objects.create(ad="Başka", ogrenci_no_kodu="13701", ilk_ogrenci_yili=2000)
        kisi = lambda ad, rol, b: Kullanici.objects.create(username=ad, rol=rol, bolum=b, email=f"{ad}@example.com")
        danisman = kisi("d1", "danisman", bolum)
        Kullanici.objects.filter(pk=self.ogrenci.pk).update(danisman=danisman)
        for kim, durum in [
            (self.ogrenci, 200), (kisi("k1", "komisyon", bolum), 200), (danisman, 200), (kisi("y", "yonetici", None), 200),
            (diger, 404), (kisi("k2", "komisyon", baska), 404), (kisi("d2", "danisman", bolum), 404),
        ]:
            with self.subTest(kim.username):
                self.client.force_login(kim)
                self.assertEqual(self.client.get(adres).status_code, durum)
                sayfa = self.client.get(reverse("ogrenci", args=[self.ogrenci.pk]))
                self.assertEqual(sayfa.status_code, durum)
                if durum == 200:
                    self.assertContains(sayfa, adres)
        self.assertEqual(self.yukle(pdf("x")).status_code, 403)  # son giren danışman
        self.client.force_login(diger)
        self.assertEqual(self.yukle(pdf("x")).status_code, 404)
        self.client.logout()
        self.assertRedirects(self.client.get(adres), f"{reverse('giris')}?next={adres}")
