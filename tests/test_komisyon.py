from datetime import date, datetime, timezone as tz
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone

from basvuru.models import Basvuru, Belge, Islem
from hesaplar.models import Bolum, Kullanici

from .test_basvuru import DONEM_ICI, KATKI
from .test_belge import BelgeTemeli, pdf


class KomisyonTemeli(BelgeTemeli):
    def setUp(self):
        super().setUp()
        bolum = Bolum.objects.get()
        self.uye = self.kisi("komisyon", "komisyon", bolum)
        self.danisman = self.kisi("danisman", "danisman", bolum)
        self.inceleme = reverse("inceleme", args=[self.b.pk])

    def kisi(self, ad, rol, bolum):
        return Kullanici.objects.create(username=ad, first_name=ad.title(), last_name="Deneme", rol=rol, bolum=bolum,
                                        email=f"{ad}@example.com")

    def islem(self, ad):
        self.client.force_login(self.ogrenci)
        cevap = self.client.post(reverse(ad, args=[self.b.pk]), follow=True)
        self.b.refresh_from_db()
        return cevap

    def gonderilmis(self, icerik="bir", **degisen):
        self.client.force_login(self.ogrenci)
        if degisen:
            self.gonder(**degisen)
        self.yukle(pdf(icerik))
        if self.b.donem_ici:
            self.yukle(pdf(icerik), tur="ders")
        self.islem("basvuru_gonder")
        self.assertEqual(self.b.asama, "incelemede")

    def karar(self, tur, aciklama="", kisi=None, son=None):
        self.client.force_login(kisi or self.uye)
        son = son or Islem.objects.filter(basvuru=self.b).first().pk
        cevap = self.client.post(reverse("karar_ver", args=[self.b.pk]),
                                 {"karar": tur, "aciklama": aciklama, "son_islem": son})
        self.b.refresh_from_db()
        return cevap

    def liste(self, **filtre):
        self.client.force_login(self.uye)
        return self.client.get(reverse("basvurular"), filtre).context["satirlar"]


class KomisyonTestleri(KomisyonTemeli):
    def test_gonderim_duzeltme_onay_dongusu(self):
        self.gonderilmis()
        self.karar("duzeltme", "Kaşe eksik.")
        self.client.force_login(self.ogrenci)
        self.assertContains(self.ozet(), "Kaşe eksik.")
        self.assertContains(self.client.get(reverse("panel")), "Düzeltme istendi")
        self.assertNotContains(self.ozet(), "Komisyona gönder<")
        self.assertContains(self.islem("basvuru_gonder"), "istediği düzeltmeyi yapın")
        self.yukle(pdf("iki"))
        self.islem("basvuru_gonder")
        self.assertRedirects(self.karar("onay"), reverse("basvurular"))
        self.assertEqual(self.b.asama, "onay")
        self.assertEqual([(i.tur, i.kisi, i.aciklama) for i in self.b.islemler.all()], [
            ("onay", self.uye, ""), ("gonderim", self.ogrenci, ""),
            ("duzeltme", self.uye, "Kaşe eksik."), ("gonderim", self.ogrenci, "")])
        self.client.force_login(self.ogrenci)
        self.assertContains(self.ozet(), "Onaylandı")

    def test_belgesi_eksik_basvuru_gonderilmez(self):
        self.islem("basvuru_gonder")
        self.assertEqual(self.b.asama, "hazirlik")
        self.gonder(**KATKI)
        self.yukle(pdf())
        self.assertContains(self.islem("basvuru_gonder"), "imzalı belgeleri yükleyin")  # EK-2 yok
        self.yukle(pdf(), tur="ek2")
        self.gonder(**{**KATKI, "firma": "Yeni Firma"})
        self.assertNotContains(self.ozet(), "Komisyona gönder<")  # belgeler eski
        self.islem("basvuru_gonder")
        self.assertEqual(self.b.asama, "hazirlik")
        self.assertEqual(self.liste(asama=""), [])

    def test_komisyondaki_ve_onayli_basvuru_degismez(self):
        self.gonderilmis()
        for asama in ("incelemede", "onay"):
            with self.subTest(asama):
                self.assertEqual(self.b.asama, asama)
                self.client.force_login(self.ogrenci)
                self.assertRedirects(self.gonder(firma="Başka"), reverse("basvuru_ozet", args=[self.b.pk]))
                self.yukle(pdf("yeni"))
                self.assertEqual((self.b.firma, self.b.hazir, Belge.objects.count()), ("Örnek Yazılım", True, 1))
                self.assertNotContains(self.ozet(), "Bilgileri düzenle")
            self.karar("onay")
        self.islem("basvuru_geri_cek")
        self.assertEqual(self.b.asama, "onay")

    def test_yalniz_form_duzeltilerek_yeniden_gonderilir(self):
        self.gonderilmis()
        self.karar("duzeltme", "Adresi açık yazın.")
        self.client.force_login(self.ogrenci)
        self.gonder(firma_adres="Altıeylül, Balıkesir")  # kabul formunda yazmaz, yeni belge gerekmez
        self.islem("basvuru_gonder")
        self.assertEqual(self.b.asama, "incelemede")

    def test_geri_cekme(self):
        self.gonderilmis()
        self.islem("basvuru_geri_cek")
        self.assertEqual((self.b.asama, self.b.son_islem.tur), ("hazirlik", "geri_cekme"))
        self.karar("onay")
        self.assertEqual(self.b.asama, "hazirlik")
        self.assertContains(self.client.get(self.inceleme), "şu an öğrencide")

    def test_eski_sayfadan_karar_verilmez(self):
        self.gonderilmis()
        eski = self.b.son_islem.pk
        self.islem("basvuru_geri_cek")
        self.yukle(pdf("iki"))
        self.islem("basvuru_gonder")
        self.assertContains(self.karar("onay", son=eski), "bu arada değişti")
        self.assertEqual(self.b.asama, "incelemede")

    def test_gerekce(self):
        self.gonderilmis()
        for tur in ("duzeltme", "ret"):
            self.assertContains(self.karar(tur, "  "), "Gerekçe yazın")
        self.karar("olmayan", "x")
        self.assertEqual(self.b.asama, "incelemede")

    def test_onaydan_donulebilir(self):
        self.gonderilmis()
        self.karar("onay")
        self.assertNotContains(self.client.get(self.inceleme), 'value="onay"')
        self.karar("duzeltme", "Firma vazgeçti.")
        self.assertEqual(self.b.asama, "duzeltme")

    def test_retten_sonra_yeni_belge_gerekir(self):
        self.gonderilmis()
        self.karar("ret", "Firma uygun değil.")
        self.client.force_login(self.ogrenci)
        self.assertContains(self.ozet(), "reddedilen başvuruya ait")
        self.islem("basvuru_gonder")
        self.assertEqual(self.b.asama, "ret")
        # Reddedilen belge, süresi geçen yeni başvuruya geç yükleme hakkı vermez.
        self.gun(2027, 6, 25)
        self.assertIn("baslama", self.denetle()["hatalar"])
        self.gun(2027, 6, 14)
        self.gonderilmis("iki", firma="Yeni Firma")

    def test_reddedilen_stajin_tarihleri_bosalir(self):
        self.gonderilmis()
        self.client.post(reverse("basvuru_baslat", args=[2]))
        ikinci = Basvuru.objects.get(staj_no=2)
        self.gonder(b=ikinci)
        self.assertFalse(ikinci.hazir)
        self.karar("ret", "Uygun değil.")
        self.client.force_login(self.ogrenci)
        self.gonder(b=ikinci)
        self.assertTrue(ikinci.hazir)

    def test_sorunsuz_basvuru(self):
        self.gonderilmis()
        b, = self.liste()
        self.assertEqual((b.inceleme.sonuc, b.inceleme.kararlar, b.inceleme.notlar), ("sorunsuz", [], []))
        self.assertEqual([s["no"] for s in b.inceleme.bakilacak], [0, 19, 20, 21, 22, 25])
        self.assertEqual(len(b.inceleme.uygun), 19)
        sayfa = self.client.get(self.inceleme)
        self.assertContains(sayfa, reverse("belge_ac", args=[Belge.objects.get().pk]))
        self.assertContains(sayfa, "05.07.2027 – 02.08.2027")

    def test_bir_gun_fazla_staja_gerekceyle_onay(self):
        self.gonderilmis(bitis="2027-08-03")
        b, = self.liste(sonuc="karar")
        self.assertIn("21 iş günü", b.inceleme.kararlar[0])
        self.assertContains(self.karar("onay"), "neden onayladığınızı yazın")
        self.karar("onay", "Son gün telafi.")
        self.assertEqual(self.b.asama, "onay")

    def test_gec_duzeltme_ve_gec_gonderim_isaretlenir(self):
        self.yukle(pdf("bir"))
        self.gun(2027, 6, 25)
        with patch.object(timezone, "now", return_value=datetime(2027, 6, 25, 9, tzinfo=tz.utc)):
            self.islem("basvuru_gonder")
        b, = self.liste(sonuc="karar")
        self.assertIn("10 gün kala gönderildi", b.inceleme.kararlar[0])
        self.karar("duzeltme", "İmza yok.")
        self.gonderilmis("iki")
        b, = self.liste(sonuc="karar")
        self.assertEqual(len(b.inceleme.kararlar), 1)
        self.assertIn("10 gün kala yüklendi", b.inceleme.kararlar[0])

    def test_uyari_komisyona_gorunur(self):
        self.gonderilmis(cumartesi="True", bitis="2027-07-28")
        b, = self.liste(sonuc="bak")
        self.assertIn("Cumartesi", b.inceleme.notlar[0])
        self.assertEqual(self.liste(sonuc="sorunsuz"), [])

    def test_gonderimden_sonra_degisen_ad(self):
        self.gonderilmis()
        self.client.post(reverse("profil"), {"first_name": "Başka", "last_name": "Örnek"})
        b, = self.liste(sonuc="bak")
        self.assertIn("güncel olmayabilir", b.inceleme.notlar[0])

    def test_filtreler(self):
        self.gonderilmis()
        for filtre, sayi in [({"ara": "deniz örnek"}, 1), ({"ara": "2023137"}, 1), ({"ara": "ornek"}, 1), ({"ara": "YAZILIM"}, 1), ({"ara": "yok"}, 0), ({"staj": "2"}, 0),
                             ({"donem": "yaz"}, 1), ({"donem": "donem_ici"}, 0), ({"asama": "onay"}, 0), ({"asama": ""}, 1),
                             ({"staj": "x", "sonuc": "x", "asama": "x"}, 1)]:
            with self.subTest(filtre):
                self.assertEqual(len(self.liste(**filtre)), sayi)

    def test_donem_ici_basvuru_incelenir(self):
        self.gun(2027, 1, 11)
        self.gonderilmis(**DONEM_ICI)
        b, = self.liste()
        self.assertIn("KDYS.FR.0400", str(b.inceleme.bakilacak))

    def test_yetki(self):
        self.gonderilmis()
        karar = reverse("karar_ver", args=[self.b.pk])
        baska = Bolum.objects.create(ad="Başka", ogrenci_no_kodu="13701", ilk_ogrenci_yili=2000)
        Kullanici.objects.filter(pk=self.ogrenci.pk).update(danisman=self.danisman)
        for kim, gorur, karar_verir in [
            (self.ogrenci, 403, 403), (self.danisman, 200, 403), (self.kisi("yonetici", "yonetici", None), 200, 403),
            (self.kisi("k2", "komisyon", baska), 404, 404), (self.kisi("d2", "danisman", self.uye.bolum), 404, 403),
        ]:
            with self.subTest(kim.username):
                self.client.force_login(kim)
                cevap = self.client.get(self.inceleme)
                self.assertEqual(cevap.status_code, gorur)
                if gorur == 200:
                    self.assertNotContains(cevap, "<textarea")
                self.assertEqual(self.client.post(karar, {"karar": "onay", "son_islem": self.b.son_islem.pk}).status_code, karar_verir)
                liste = self.client.get(reverse("basvurular"))
                self.assertEqual(liste.status_code, 403 if kim == self.ogrenci else 200)
                if gorur == 404:
                    self.assertEqual(liste.context["satirlar"], [])
        self.b.refresh_from_db()
        self.assertEqual(self.b.asama, "incelemede")
        # Başkası adına gönderilemez ve geri çekilemez.
        self.client.force_login(Kullanici.objects.create(username="o2", email="o2@example.com", bolum=self.uye.bolum))
        for ad in ("basvuru_gonder", "basvuru_geri_cek"):
            self.assertEqual(self.client.post(reverse(ad, args=[self.b.pk])).status_code, 404)
