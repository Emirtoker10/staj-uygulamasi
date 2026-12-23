import re
from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from hesaplar.models import Bolum, GirisKodu, Kullanici, numaradan_bolum

Rol = Kullanici.Rol
NO = "202313709901"
EPOSTA = f"{NO}@ogr.balikesir.edu.tr"


def kullanici(ad, rol, **k):
    return Kullanici.objects.create(username=ad, rol=rol, email=k.pop("email", f"{ad}@example.com"), first_name=ad, **k)


class GirisTestleri(TestCase):
    def kod_iste(self, eposta=EPOSTA, **ek):
        return self.client.post(reverse("giris"), {"eposta": eposta}, **ek)

    def gelen_kod(self):
        return re.search(r"\b\d{6}\b", mail.outbox[-1].body).group()

    def gir(self, kod):
        return self.client.post(reverse("giris_kod"), {"kod": kod})

    def yanlis(self):
        return "000000" if self.gelen_kod() != "000000" else "111111"

    def test_ogrenci_ilk_giriste_acilir(self):
        self.assertRedirects(self.kod_iste(EPOSTA.upper()), reverse("giris_kod"))
        self.assertEqual(mail.outbox[0].to, [EPOSTA])
        self.assertFalse(Kullanici.objects.exists())
        self.gir(self.gelen_kod())
        k = Kullanici.objects.get()
        self.assertEqual((k.ogrenci_no, k.rol, k.bolum.ad), (NO, Rol.OGRENCI, "Bilgisayar Mühendisliği"))
        self.assertFalse(k.has_usable_password() or k.is_staff)
        self.assertRedirects(self.client.get(reverse("panel")), reverse("profil"))
        self.client.post(reverse("profil"), {"first_name": "Deniz", "last_name": "Örnek", "rol": "yonetici"})
        k.refresh_from_db()
        self.assertEqual((k.get_full_name(), k.rol), ("Deniz Örnek", Rol.OGRENCI))
        self.assertContains(self.client.get(reverse("panel")), "Merhaba Deniz")

    def test_ikinci_giris_ayni_hesabi_kullanir(self):
        for _ in range(2):
            self.kod_iste()
            self.gir(self.gelen_kod())
            self.client.post(reverse("cikis"))
        self.assertEqual(Kullanici.objects.count(), 1)

    def test_kod_veritabaninda_acik_durmaz(self):
        self.kod_iste()
        self.assertNotIn(self.gelen_kod(), GirisKodu.objects.get().ozet)

    def test_kod_tek_kullanimlik(self):
        self.kod_iste()
        kayit, kod = GirisKodu.objects.get(), self.gelen_kod()
        self.assertTrue(kayit.dene(kod))
        self.assertFalse(kayit.dene(kod))

    def test_bes_yanlis_denemeden_sonra_dogru_kod_da_gecmez(self):
        self.kod_iste()
        for _ in range(5):
            self.gir(self.yanlis())
        self.gir(self.gelen_kod())
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_suresi_dolan_kod_gecmez(self):
        self.kod_iste()
        GirisKodu.objects.update(olusturma=timezone.now() - timedelta(minutes=11))
        self.gir(self.gelen_kod())
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_kod_baska_tarayicida_gecmez(self):
        self.kod_iste()
        kod = self.gelen_kod()
        self.client.cookies.clear()
        self.assertRedirects(self.gir(kod), reverse("giris"))

    def test_saatte_en_cok_bes_kod(self):
        for _ in range(6):
            cevap = self.kod_iste()
        self.assertContains(cevap, "çok fazla kod")
        self.assertEqual(len(mail.outbox), 5)

    def test_gecersiz_numaralar(self):
        yil = timezone.localdate().year
        for no in ["20231370990", "201413709001", f"{yil + 1}13709001", "202313701001", "ad.soyad"]:
            with self.subTest(no):
                self.assertEqual(self.kod_iste(f"{no}@ogr.balikesir.edu.tr").status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_taninmayan_adrese_kod_gitmez_ve_belli_edilmez(self):
        cevap = self.kod_iste("kimse@gmail.com")
        self.assertRedirects(cevap, reverse("giris_kod"))
        self.assertEqual(len(mail.outbox), 0)

    def test_benzer_alan_adi_ogrenci_sayilmaz(self):
        for alan in ("ogr.balikesir.edu.tr.example.com", "x.ogr.balikesir.edu.tr"):
            self.kod_iste(f"{NO}@{alan}")
        self.assertEqual(len(mail.outbox), 0)

    def test_kapatilan_hesap_giremez(self):
        kullanici(NO, Rol.OGRENCI, ogrenci_no=NO, email=EPOSTA, is_active=False)
        self.kod_iste()
        self.assertEqual(len(mail.outbox), 0)

    def test_komisyon_uyesi_kodla_girer(self):
        kullanici("komisyon", Rol.KOMISYON, bolum=Bolum.objects.get())
        self.kod_iste("Komisyon@example.com")
        self.assertRedirects(self.gir(self.gelen_kod()), reverse("panel"), target_status_code=302)

    def test_giristen_sonra_dis_adrese_yonlenmez(self):
        self.client.post(reverse("giris") + "?next=https://kotu.example/", {"eposta": EPOSTA})
        self.assertRedirects(self.gir(self.gelen_kod()), reverse("panel"), target_status_code=302)

    def test_ad_yalnizca_harf(self):
        k = kullanici(NO, Rol.OGRENCI, ogrenci_no=NO, bolum=Bolum.objects.get())
        self.client.force_login(k)
        for ad in ("Deniz2", "D", "Den.iz"):
            self.assertEqual(self.client.post(reverse("profil"), {"first_name": ad, "last_name": "Örnek"}).status_code, 200)


class YetkiTestleri(TestCase):
    @classmethod
    def setUpTestData(cls):
        b1 = Bolum.objects.get()
        b2 = Bolum.objects.create(ad="Başka Bölüm", ogrenci_no_kodu="13701", ilk_ogrenci_yili=2000)
        cls.danisman = kullanici("danisman", Rol.DANISMAN, bolum=b1)
        cls.komisyon = kullanici("komisyon", Rol.KOMISYON, bolum=b1)
        cls.yonetici = kullanici("yonetici", Rol.YONETICI)
        cls.o1 = kullanici(NO, Rol.OGRENCI, ogrenci_no=NO, bolum=b1, danisman=cls.danisman)
        cls.o2 = kullanici("202313709902", Rol.OGRENCI, ogrenci_no="202313709902", bolum=b1)
        cls.o3 = kullanici("202313701001", Rol.OGRENCI, ogrenci_no="202313701001", bolum=b2)

    def test_kim_hangi_ogrenciyi_acabilir(self):
        beklenen = {
            self.o1: {self.o1}, self.o2: {self.o2}, self.danisman: {self.o1},
            self.komisyon: {self.o1, self.o2}, self.yonetici: {self.o1, self.o2, self.o3},
        }
        for kisi, gorebildigi in beklenen.items():
            self.client.force_login(kisi)
            for o in (self.o1, self.o2, self.o3):
                with self.subTest(kisi=kisi.username, ogrenci=o.username):
                    durum = self.client.get(reverse("ogrenci", args=[o.pk])).status_code
                    self.assertEqual(durum, 200 if o in gorebildigi else 404)

    def test_liste_yalnizca_yetkili_ogrencileri_gosterir(self):
        self.client.force_login(self.komisyon)
        cevap = self.client.get(reverse("ogrenciler"))
        self.assertContains(cevap, self.o2.ogrenci_no)
        self.assertNotContains(cevap, self.o3.ogrenci_no)

    def test_ogrenci_listeyi_acamaz(self):
        self.client.force_login(self.o1)
        self.assertEqual(self.client.get(reverse("ogrenciler")).status_code, 403)

    def test_girissiz_kullanici_girise_gider(self):
        for ad, arg in (("panel", []), ("profil", []), ("ogrenciler", []), ("ogrenci", [self.o1.pk])):
            adres = reverse(ad, args=arg)
            self.assertRedirects(self.client.get(adres), f"{reverse('giris')}?next={adres}")

    def test_yonetim_paneli_yalnizca_yoneticiye(self):
        for kisi, durum in ((self.o1, 302), (self.danisman, 302), (self.komisyon, 302), (self.yonetici, 200)):
            self.client.force_login(kisi)
            self.assertEqual(self.client.get("/yonetim/").status_code, durum, kisi.username)

    def test_yetki_rolden_gelir(self):
        self.komisyon.is_superuser = self.komisyon.is_staff = True
        self.komisyon.save()
        self.komisyon.refresh_from_db()
        self.assertFalse(self.komisyon.is_staff or self.komisyon.is_superuser)

    def test_bolumsuz_komisyon_kimseyi_gormez(self):
        bos = kullanici("bos", Rol.KOMISYON)
        self.assertFalse(Kullanici.objects.gorebilecegi_ogrenciler(bos).exists())
        with self.assertRaises(ValidationError):
            bos.full_clean()

    def test_yonetici_panelden_danisman_ekler(self):
        self.client.force_login(self.yonetici)
        veri = {"username": "yeni", "usable_password": "false", "first_name": "Yeni", "last_name": "Kişi",
                "email": "yeni@example.com", "rol": "danisman", "bolum": self.komisyon.bolum_id, "ogrenci_no": ""}
        cevap = self.client.post("/yonetim/hesaplar/kullanici/add/", veri)
        self.assertEqual(cevap.status_code, 302, getattr(cevap, "context", None) and cevap.context["errors"])
        self.assertEqual(Kullanici.objects.get(username="yeni").rol, Rol.DANISMAN)

    def test_numara_yili_sinirlari(self):
        with patch("hesaplar.models.timezone.localdate", return_value=timezone.datetime(2026, 12, 23).date()):
            for no in ("201513709001", "202613709001"):
                self.assertEqual(numaradan_bolum(no).ogrenci_no_kodu, "13709")
            for no in ("201413709001", "202713709001", "２０２３13709001"):
                with self.assertRaises(ValidationError):
                    numaradan_bolum(no)
