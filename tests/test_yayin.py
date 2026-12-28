import os
import subprocess
import sys
import tempfile
from pathlib import Path

from django.conf import settings
from django.test import TestCase, override_settings

from hesaplar.models import Bolum, Kullanici


class DemoGirisiTestleri(TestCase):
    def setUp(self):
        self.uye = Kullanici.objects.create(username="komisyon", email="komisyon@example.com", first_name="K", last_name="Ü",
                                            rol=Kullanici.Rol.KOMISYON, bolum=Bolum.objects.first())

    def test_demo_disinda_kapali(self):
        self.assertEqual(self.client.get("/demo/").status_code, 404)
        self.assertEqual(self.client.post("/demo/", {"rol": "komisyon"}).status_code, 404)
        self.assertEqual(self.client.get("/demo/belge/deniz_imzali.pdf").status_code, 404)
        self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(DEMO=True, DEMO_KODU="gizli123")
    def test_kodsuz_girilmez(self):
        self.client.post("/demo/", {"rol": "komisyon"})
        self.assertContains(self.client.post("/demo/", {"kod": "yanlış", "rol": "komisyon"}), "Kod yanlış")
        self.client.cookies["demo_erisim"] = "gizli123"  # imzasız çerez
        self.client.post("/demo/", {"rol": "komisyon"})
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(self.client.get("/demo/belge/deniz_imzali.pdf").status_code, 404)

    @override_settings(DEMO=True, DEMO_KODU="gizli123", DEBUG=True)
    def test_baglantiyla_girilir_ve_rol_degisir(self):
        self.assertRedirects(self.client.get("/demo/?kod=gizli123"), "/demo/")
        self.assertContains(self.client.get("/demo/"), "Komisyon üyesi")
        self.client.post("/demo/", {"rol": "komisyon"})
        self.assertEqual(self.client.session["_auth_user_id"], str(self.uye.pk))
        self.client.post("/cikis/")
        self.assertContains(self.client.get("/demo/"), "Komisyon üyesi")  # çıkınca kod yeniden sorulmaz

    @override_settings(DEMO=True)
    def test_yalniz_hazir_roller(self):
        Kullanici.objects.create(username="baskasi", email="b@example.com")
        self.assertEqual(self.client.post("/demo/", {"rol": "baskasi"}).status_code, 404)
        self.assertEqual(self.client.get("/demo/belge/db.sqlite3").status_code, 404)

    @override_settings(DEMO=True, DEMO_KODU="gizli123")
    def test_yayinda_eposta_girisi_yok(self):
        self.assertRedirects(self.client.get("/giris/"), "/demo/")

    def test_kodsuz_demo_yayinlanamaz(self):
        with tempfile.TemporaryDirectory() as klasor:
            for ek, acilir in (({}, False), ({"STAJ_DEMO_KODU": "x"}, False), ({"STAJ_DEMO_KODU": "x", "STAJ_VERI": klasor}, True)):
                ortam = {k: v for k, v in os.environ.items() if not k.startswith("STAJ_")}
                ortam.update(STAJ_CANLI="1", STAJ_DEMO="1", STAJ_GIZLI_ANAHTAR="a" * 50, **ek)
                sonuc = subprocess.run([sys.executable, "-c", "import config.settings"], cwd=Path(settings.BASE_DIR), env=ortam, capture_output=True)
                self.assertEqual(sonuc.returncode == 0, acilir)
