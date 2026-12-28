import sqlite3
import tempfile
import zipfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import URLPattern, reverse

import basvuru.urls
import hesaplar.urls
from hesaplar.models import Bolum, GirisKodu, Kullanici

HERKESE_ACIK = {"giris", "giris_kod", "cikis", "demo_giris", "demo_belge"}  # demo adresleri tests/test_yayin.py'de denetlenir
ORNEK = {"int": 1, "str": "kabul"}


def adresler():
    """Uygulamanın bütün adresleri; yeni eklenen de kendiliğinden denetlenir."""
    for desen in [*basvuru.urls.urlpatterns, *hesaplar.urls.urlpatterns]:
        assert isinstance(desen, URLPattern)
        cevirici = {ad: ORNEK["int" if "Int" in type(c).__name__ else "str"] for ad, c in desen.pattern.converters.items()}
        yield desen.name, reverse(desen.name, kwargs=cevirici)


class ErisimTestleri(TestCase):
    def test_girissiz_kimse_hicbir_sayfayi_acamaz(self):
        self.assertGreater(len(list(adresler())), 25)
        for ad, adres in adresler():
            if ad in HERKESE_ACIK:
                continue
            for yontem in ("get", "post"):
                with self.subTest(ad, yontem=yontem):
                    self.assertRedirects(getattr(self.client, yontem)(adres), f"/giris/?next={adres}")

    def test_baska_siteden_gelen_istek_kabul_edilmez(self):
        kati = Client(enforce_csrf_checks=True)
        kati.force_login(Kullanici.objects.create(username="k", rol="komisyon", bolum=Bolum.objects.get(), email="k@example.com"))
        for ad, adres in adresler():
            with self.subTest(ad):
                self.assertEqual(kati.post(adres).status_code, 403)

    def test_yuklenen_dosyalarin_dogrudan_adresi_yok(self):
        for adres in ("/medya/", "/medya/belgeler/a.pdf", "/db.sqlite3"):
            self.assertEqual(self.client.get(adres).status_code, 404)


class AgSiniriTestleri(TestCase):
    def iste(self, sira, ip="10.0.0.1"):
        return self.client.post(reverse("giris"), {"eposta": f"2023137{sira:05d}@example.com"}, REMOTE_ADDR=ip)

    def test_ayni_agdan_istekler_sinirli(self):
        for i in range(GirisKodu.AG_SINIRI):
            self.assertEqual(self.iste(i).status_code, 302)
        self.assertContains(self.iste(99), "çok fazla kod")
        self.assertEqual(self.iste(99, ip="10.0.0.2").status_code, 302)

    def test_ip_adresi_acik_saklanmaz(self):
        self.iste(1)
        self.assertRegex(GirisKodu.objects.get().ag, r"^[0-9a-f]{64}$")

    def test_epostasiz_yonetici_acilmaz(self):
        with self.assertRaises(ValueError):
            Kullanici.objects.create_superuser("y", "", "uydurma-parola-1")


class YedekTestleri(TestCase):
    def test_yedekte_veritabani_ve_belgeler_var(self):
        with tempfile.TemporaryDirectory() as k:
            medya = Path(k) / "medya" / "belgeler"
            medya.mkdir(parents=True)
            (medya / "a.pdf").write_bytes(b"belge")
            with override_settings(MEDIA_ROOT=medya.parent):
                call_command("yedekle", klasor=Path(k) / "yedek", stdout=StringIO())
            zip_yolu, = (Path(k) / "yedek").glob("*.zip")
            with zipfile.ZipFile(zip_yolu) as z:
                self.assertEqual(sorted(z.namelist()), ["db.sqlite3", "medya/belgeler/a.pdf"])
                self.assertEqual(z.read("medya/belgeler/a.pdf"), b"belge")
                z.extract("db.sqlite3", k)
            db = sqlite3.connect(Path(k) / "db.sqlite3")
            self.assertEqual(db.execute("pragma integrity_check").fetchone(), ("ok",))
            self.assertEqual(db.execute("select count(*) from hesaplar_bolum").fetchone(), (1,))
            db.close()
