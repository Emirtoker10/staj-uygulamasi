from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse


class IskeletTestleri(TestCase):
    def test_anasayfa_aciliyor(self):
        cevap = self.client.get(reverse("anasayfa"))
        self.assertContains(cevap, "Staj Uygulaması")
        self.assertContains(cevap, 'lang="tr"')

    def test_yonetim_giris_istiyor(self):
        cevap = self.client.get("/yonetim/")
        self.assertRedirects(cevap, "/yonetim/login/?next=/yonetim/", target_status_code=302)
        self.assertRedirects(self.client.get(cevap.url), "/giris/?next=/yonetim/")
        self.assertEqual(self.client.post("/yonetim/login/", {"username": "a", "password": "b"}).status_code, 302)

    def test_kendi_kullanici_modelimiz_kullaniliyor(self):
        kullanici = get_user_model().objects.create_user("deneme", password="uydurma-parola-1")
        self.assertEqual(kullanici._meta.label, "hesaplar.Kullanici")
        self.assertTrue(self.client.login(username="deneme", password="uydurma-parola-1"))

    def test_eksik_migration_yok(self):
        call_command("makemigrations", check=True, dry_run=True, verbosity=0)
