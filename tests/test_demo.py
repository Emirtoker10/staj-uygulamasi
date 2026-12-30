import tempfile
from datetime import datetime
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from basvuru.inceleme import incele
from basvuru.models import Basvuru
from denetim.ayar import ayari_yukle
from denetim.motor import Durum, denetle
from basvuru.kontrol import _alanlar

BELLEK = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
BEKLENEN = {
    "Deniz": ("hazirlik", None), "Ege": ("incelemede", "sorunsuz"), "Lina": ("incelemede", "karar"),
    "Naz": ("incelemede", "bak"), "Mert": ("incelemede", "karar"), "Selin": ("duzeltme", None),
    "Kaan": ("onay", "sorunsuz"), "Arda": ("ret", None), "Zeynep": ("onay", "sorunsuz"),
    "Ceren": ("onay", "bak"), "Bora": ("onay", "bak"), "Ekin": ("onay", "bak"),
}


class DemoTestleri(TestCase):
    def kur(self, *gun):
        klasor = tempfile.TemporaryDirectory()
        self.addCleanup(klasor.cleanup)
        an = timezone.make_aware(datetime(*gun, 8, 30))
        with patch.object(timezone, "now", return_value=an), override_settings(DEBUG=True, DEMO=True, VERI=Path(klasor.name), STORAGES=BELLEK):
            call_command("demo_veri", stdout=StringIO())
            basvurular = {b.ogrenci.first_name: b for b in Basvuru.objects.all()}
            ayar = ayari_yukle(basvurular["Ege"].ogrenci.bolum)
            sonuc = {}
            for ad, b in basvurular.items():
                i = incele(b, ayar)
                sonuc[ad] = (b.asama, i and i.sonuc)
        self.assertEqual(sonuc, BEKLENEN)
        self.assertEqual(len(list(Path(klasor.name).glob("belgeler/*.pdf"))), 6)
        self.assertEqual((basvurular["Bora"].sonuc_adi, basvurular["Ceren"].sonuclandi), ("Staj kabul edildi", False))
        d = basvurular["Ceren"].defter
        self.assertEqual((d.asama, d.sayfalar.count()), ("incelemede", 21))
        tc = denetle(_alanlar(basvurular["Deniz"], ayar), ayar, an.date(), [3])[3]
        self.assertEqual(tc.durum, Durum.YANLIS)  # sunumda düzeltilecek hata

    def test_teslim_gunlerinde_kurulur(self):
        self.kur(2026, 12, 24)

    def test_sunum_gunu_kurulur(self):
        self.kur(2027, 1, 3)

    def test_yariyil_icinde_kurulur(self):
        self.kur(2027, 3, 1)

    def test_demo_ortami_disinda_calismaz(self):
        with self.assertRaisesMessage(CommandError, "yalnızca demo"):
            call_command("demo_veri")
        self.assertFalse(Basvuru.objects.exists())
