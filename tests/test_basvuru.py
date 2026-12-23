from collections import Counter
from datetime import date
from unittest.mock import patch

import pymupdf
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from basvuru import ek1
from basvuru.kontrol import iban_gecerli, vergi_no_gecerli
from basvuru.models import Basvuru
from denetim.ayar import ayari_yukle
from denetim.models import StajDonemi
from denetim.motor import Alanlar, Durum, denetle, iletisim_ayir
from hesaplar.models import Bolum, Kullanici

BUGUN = date(2027, 5, 10)
NO = "202313709901"
VERI = {
    "tc": "100 000 011 36", "uyruk": "T.C.", "dogum_tarihi": "2004-05-06", "telefon": "0555 000 00 01", "onceki_staj": "",
    "firma": "Örnek Yazılım", "faaliyet": "Yazılım", "firma_adres": "Karesi, Balıkesir", "firma_telefon": "0266 200 00 01",
    "firma_faks": "", "firma_eposta": "b@ornek.example", "calisan_sayisi": "12", "muhendis_sayisi": "3",
    "muhendis_alanlari": "Bilgisayar", "yurt_disi": "False", "cumartesi": "False", "yaz_ogretimi": "False",
    "baslama": "2027-07-05", "bitis": "2027-08-02", "yetkili_ad": "Kerem Deneme", "yetkili_unvan": "Müdür",
    "yetkili_eposta": "k@ornek.example", "yetkili_telefon": "Dahili 101", "ucret": "False",
}
KATKI = {"ucret": "True", "devlet_katkisi": "True", "ucret_tutari": "15000", "vergi_no": "1234567890",
         "vergi_dairesi": "Karesi", "firma_sgk_no": "123", "banka": "Örnek Bank", "iban": "TR33 0006 1005 1978 6457 8413 26"}


class BasvuruTemeli(TestCase):
    def setUp(self):
        yama = patch.object(timezone, "localdate", return_value=BUGUN)
        self.localdate = yama.start()
        self.addCleanup(yama.stop)
        self.ogrenci = self.ogrenci_ekle(NO)
        self.client.force_login(self.ogrenci)
        self.client.post(reverse("basvuru_baslat", args=[1]))
        self.b = Basvuru.objects.get()

    def ogrenci_ekle(self, no):
        return Kullanici.objects.create(username=no, ogrenci_no=no, bolum=Bolum.objects.get(), first_name="Deniz",
                                        last_name="Örnek", email=f"{no}@ogr.balikesir.edu.tr")

    def gonder(self, dugme="tamamla", b=None, **degisen):
        cevap = self.client.post(reverse("basvuru_duzenle", args=[(b or self.b).pk]), {**VERI, **degisen, dugme: "1"})
        (b or self.b).refresh_from_db()
        return cevap

    def denetle(self, **degisen):
        return self.client.post(reverse("basvuru_denetle", args=[self.b.pk]), {**VERI, **degisen}).json()


class BasvuruTestleri(BasvuruTemeli):
    def test_gecerli_basvuru_tamamlanir(self):
        cevap = self.gonder()
        self.assertRedirects(cevap, reverse("basvuru_ozet", args=[self.b.pk]))
        self.assertEqual((self.b.durum, self.b.tc), ("hazir", "10000001136"))
        ozet = self.client.get(cevap.url)
        self.assertContains(ozet, "01.06.2027 – 15.06.2027")
        self.assertNotContains(ozet, "EK-2")
        self.assertContains(self.client.get(reverse("panel")), "Form hazır")

    def test_hatali_basvuru_tamamlanmaz_ama_yazilanlar_kaybolmaz(self):
        cevap = self.gonder(tc="10000001137", firma="Yeni Firma")
        self.assertContains(cevap, "TC kimlik numarası geçerli değil")
        self.assertEqual((self.b.durum, self.b.firma), ("taslak", "Yeni Firma"))
        self.assertRedirects(self.client.get(reverse("basvuru_ozet", args=[self.b.pk])),
                             reverse("basvuru_duzenle", args=[self.b.pk]))

    def test_bos_form_taslak_olur_ama_tamamlanmaz(self):
        adres = reverse("basvuru_duzenle", args=[self.b.pk])
        self.assertRedirects(self.client.post(adres, {"taslak": "1"}), reverse("panel"))
        cevap = self.client.post(adres, {**dict.fromkeys(VERI, ""), "tamamla": "1"})
        self.assertEqual(len(cevap.context["form"].errors), 22)
        self.b.refresh_from_db()
        self.assertFalse(self.b.hazir)

    def test_hazir_form_degisince_taslaga_doner(self):
        self.gonder()
        self.gonder("taslak", firma="Başka Firma")
        self.assertEqual(self.b.durum, "taslak")

    def test_alan_hatalari(self):
        for alan, deger in {
            "telefon": "0266 200 00 01", "firma_telefon": "612 1400", "firma_eposta": "a@b", "yetkili_ad": "Kerem",
            "yetkili_telefon": "abc", "calisan_sayisi": "0", "muhendis_sayisi": "0", "muhendis_alanlari": "3",
            "dogum_tarihi": "2027-01-01", "bitis": "2027-07-30", "faaliyet": "-", "yurt_disi": "", "uyruk": "",
        }.items():
            with self.subTest(alan):
                self.assertEqual(list(self.denetle(**{"yetkili_telefon": "0555 000 01 01", alan: deger})["hatalar"]), [alan])
        self.assertIn("muhendis_sayisi", self.denetle(muhendis_sayisi="13")["hatalar"])
        self.assertEqual(self.denetle(calisan_sayisi="çok")["hatalar"].keys(), {"calisan_sayisi"})
        self.assertIn("baslama", self.denetle(baslama="0001-01-01")["hatalar"])

    def test_yabanci_ogrenci_uyrugunu_yazar(self):
        self.assertIn("uyruk", self.denetle(tc="99000001032")["hatalar"])
        self.assertEqual(self.denetle(tc="99000001032", uyruk="Kırgız")["hatalar"], {})

    def test_denetle_kaydetmez(self):
        self.denetle(firma="Kaydedilmesin")
        self.b.refresh_from_db()
        self.assertEqual(self.b.firma, "")

    def test_bitis_onerisi(self):
        d = self.denetle(bitis="")
        self.assertEqual((d["onerilen_bitis"], d["hatalar"]["bitis"]), ("02.08.2027", ["Bu alan zorunlu."]))
        self.assertEqual(self.denetle(cumartesi="True")["onerilen_bitis"], "28.07.2027")

    def test_uyari_kaydi_engellemez(self):
        d = self.denetle(baslama="2027-07-06", bitis="2027-08-03")
        self.assertEqual(d["hatalar"], {})
        self.assertIn("Staj pazartesi başlamıyor.", d["uyarilar"]["bitis"])
        self.gonder(bitis="2027-08-03")  # 21 iş günü
        self.assertTrue(self.b.hazir)
        self.assertContains(self.client.get(reverse("basvuru_ozet", args=[self.b.pk])), "bir gün fazla")

    def test_yaz_ogretimi_cakismasi(self):
        self.assertIn("bitis", self.denetle(yaz_ogretimi="True")["hatalar"])

    def test_teslim_suresi(self):
        self.localdate.return_value = date(2027, 6, 15)
        self.assertEqual(self.denetle()["hatalar"], {})
        self.localdate.return_value = date(2027, 6, 16)
        self.assertIn("06.07.2027", self.denetle()["hatalar"]["baslama"][0])
        self.localdate.return_value = date(2027, 7, 16)
        self.assertIn("kapandı", self.denetle(baslama="2027-08-09", bitis="2027-09-06")["hatalar"]["baslama"][0])

    def test_basvuru_acilmadan_yuklenemeyecek_staj(self):
        StajDonemi.objects.filter(yil=2027).update(basvuru_ilk=date(2027, 6, 20))
        self.assertIn("10.07.2027", self.denetle()["hatalar"]["baslama"][0])

    def test_suresi_gecen_hazir_form_ozette_belli_olur(self):
        self.gonder()
        self.localdate.return_value = date(2027, 6, 20)
        self.assertContains(self.client.get(reverse("basvuru_ozet", args=[self.b.pk])), "artık geçerli değil")

    def test_devlet_katkisi(self):
        self.assertIn("devlet_katkisi", self.denetle(ucret="True")["hatalar"])
        self.assertEqual(set(self.denetle(ucret="True", devlet_katkisi="True")["hatalar"]), set(Basvuru.KATKI_ALANLARI))
        cevap = self.gonder(**KATKI)
        self.assertContains(self.client.get(cevap.url), "EK-2")
        self.assertEqual(self.b.iban, "TR330006100519786457841326")
        for alan, deger in {"iban": "TR340006100519786457841326", "vergi_no": "1234567891", "ucret_tutari": "0"}.items():
            self.assertEqual(list(self.denetle(**{**KATKI, alan: deger})["hatalar"]), [alan])
        # Vazgeçilince banka ve vergi bilgisi saklanmaz.
        self.gonder(**{**KATKI, "ucret": "False"})
        self.assertEqual((self.b.iban, self.b.vergi_no, self.b.ucret_tutari, self.b.devlet_katkisi), ("", "", None, None))

    def test_yurt_disi(self):
        cevap = self.gonder(yurt_disi="True", ucret="True")
        self.assertContains(self.client.get(cevap.url), "Yurt dışı sigortası")

    def test_iki_staj(self):
        self.gonder()
        self.client.post(reverse("basvuru_baslat", args=[2]))
        self.client.post(reverse("basvuru_baslat", args=[2]))
        ikinci = Basvuru.objects.get(staj_no=2)
        self.assertEqual((ikinci.tc, ikinci.firma), (self.b.tc, ""))
        self.gonder(b=ikinci)
        self.assertFalse(ikinci.hazir)  # tarihler ilk stajla çakışıyor
        self.gonder(b=ikinci, baslama="2027-08-03", bitis="2027-08-31")
        self.assertTrue(ikinci.hazir)
        self.assertEqual(self.client.post(reverse("basvuru_baslat", args=[3])).status_code, 404)

    def test_baskasinin_basvurusu_acilmaz(self):
        self.client.force_login(self.ogrenci_ekle("202313709902"))
        for ad in ("basvuru_ozet", "basvuru_duzenle"):
            self.assertEqual(self.client.get(reverse(ad, args=[self.b.pk])).status_code, 404)
        for ad in ("basvuru_duzenle", "basvuru_denetle", "basvuru_sil"):
            self.assertEqual(self.client.post(reverse(ad, args=[self.b.pk]), VERI).status_code, 404)
        self.client.force_login(Kullanici.objects.create(username="k", rol="komisyon", bolum=Bolum.objects.get()))
        self.assertEqual(self.client.get(reverse("basvuru_ozet", args=[self.b.pk])).status_code, 403)

    def test_silme(self):
        self.gonder()
        sil = reverse("basvuru_sil", args=[self.b.pk])
        self.client.post(sil)
        self.assertTrue(Basvuru.objects.exists())
        self.gonder("taslak")
        self.assertEqual(self.client.get(sil).status_code, 405)
        self.client.post(sil)
        self.assertFalse(Basvuru.objects.exists())

    def test_numara_dogrulama(self):
        self.assertTrue(vergi_no_gecerli("10000001136"))
        self.assertFalse(vergi_no_gecerli("123456789"))
        self.assertFalse(iban_gecerli("TR33"))


class Ek1Testleri(BasvuruTemeli):
    """Üretilen PDF'in hücrelerini geri okur."""

    def indir(self):
        return self.client.get(reverse("basvuru_ek1", args=[self.b.pk]))

    def hucreler(self, pdf):
        with pymupdf.open(stream=pdf) as belge:
            self.assertEqual(len(belge), 1)
            sozcukler = [(pymupdf.Rect(s[:4]), s[4]) for s in belge[0].get_text("words", sort=True)]
        orta = lambda r: (r.tl + r.br) / 2
        return {a: " ".join(s for r, s in sozcukler if orta(r) in pymupdf.Rect(h)) for a, h in ek1.HUCRELER.items()}

    def test_formdaki_bilgiler_dogru_hucrelere_yazilir(self):
        self.gonder(yetkili_ad="Doç. Dr. Şükrü ĞIİ Çöğür")
        cevap = self.indir()
        self.assertEqual(cevap["Content-Type"], "application/pdf")
        self.assertIn(f"EK-1_{NO}_Staj-1.pdf", cevap["Content-Disposition"])
        self.assertIn("no-store", cevap["Cache-Control"])
        h = self.hucreler(cevap.content)
        self.assertEqual(h, ek1.degerler(self.b, 20))
        self.assertEqual((h["tur"], h["baslama"], h["yurt_disi"]), ("Staj I / 20 iş günü", "05.07.2027", "H"))
        # Çıktı, kâğıdı denetleyecek kural motorundan da geçer.
        eposta, telefon = iletisim_ayir(h["iletisim"])
        a = Alanlar(
            **{k: h[k] for k in ("ogrenci_no", "ad", "tc", "firma", "faaliyet", "firma_telefon", "firma_eposta", "yurt_disi",
                                 "baslama", "bitis", "tur", "cumartesi", "ucret", "yetkili_ad", "yetkili_unvan",
                                 "yetkili_eposta", "yetkili_telefon")},
            eposta=eposta, telefon=telefon, onay_tarihi="10.05.2027")
        for madde, s in denetle(a, ayari_yukle(self.ogrenci.bolum), BUGUN).items():
            self.assertEqual(s.durum, Durum.DOGRU, (madde, s.gerekce))

    def test_sablon_metni_degismez(self):
        self.gonder()
        with pymupdf.open(ek1.SABLON) as s, pymupdf.open(stream=self.indir().content) as c:
            eklenen = Counter(c[0].get_text().split())
            eklenen.subtract(Counter(s[0].get_text().split()))
            self.assertFalse([k for k, n in eklenen.items() if n < 0])

    def test_uzun_degerler_kisaltilmadan_yazilir(self):
        uzun = "Kuzey Ege Bilişim Yazılım Danışmanlık Mühendislik Sanayi ve Ticaret Limited Şirketi"
        self.gonder(firma=uzun, muhendis_alanlari="2 Bilgisayar, 1 Elektronik, 4 Makine")
        h = self.hucreler(self.indir().content)
        self.assertEqual((h["firma"], h["muhendis_alanlari"]), (uzun, "3 (2 Bilgisayar, 1 Elektronik, 4 Makine)"))

    def test_kutuya_yazilamayan_deger_formda_soylenir(self):
        self.assertIn("sığmıyor", self.denetle(firma="Uzun Firma Adı " * 12)["hatalar"]["firma"][0])
        self.assertIn("karakter", self.denetle(firma="Örnek 株式会社")["hatalar"]["firma"][0])
        self.assertIn("sığmıyor", self.denetle(firma_eposta="a" * 60 + "@ornek.example")["hatalar"]["firma_eposta"][0])

    def test_hazir_ya_da_gecerli_olmayan_forma_ek1_verilmez(self):
        ozet = reverse("basvuru_ozet", args=[self.b.pk])
        self.assertRedirects(self.indir(), ozet, target_status_code=302)
        self.gonder()
        self.localdate.return_value = date(2027, 6, 20)
        self.assertRedirects(self.indir(), ozet)

    def test_baskasi_indiremez(self):
        self.gonder()
        self.client.force_login(self.ogrenci_ekle("202313709902"))
        self.assertEqual(self.indir().status_code, 404)
