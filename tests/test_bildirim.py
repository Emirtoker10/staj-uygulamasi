from smtplib import SMTPServerDisconnected
from unittest.mock import patch

from django.core import mail
from django.core.mail.backends.locmem import EmailBackend
from django.test import override_settings
from django.urls import reverse

from basvuru.models import Bildirim, Islem
from hesaplar.models import Bolum, GirisKodu, Kullanici

from .test_belge import pdf
from .test_komisyon import KomisyonTemeli


class BozukSunucu(EmailBackend):
    def open(self):
        raise ConnectionRefusedError("sunucu kapalı")


class YarimSunucu(EmailBackend):
    """Yalnızca komisyon@ adresine gönderebilir."""

    def send_messages(self, iletiler):
        if iletiler[0].to != ["komisyon@example.com"]:
            raise SMTPServerDisconnected("koptu")
        return super().send_messages(iletiler)


BOZUK = override_settings(EMAIL_BACKEND="tests.test_bildirim.BozukSunucu")


@override_settings(SITE_ADRESI="https://staj.example")
class BildirimTestleri(KomisyonTemeli):
    def islem(self, ad):
        with self.captureOnCommitCallbacks(execute=True):
            return super().islem(ad)

    def karar(self, *args, **kwargs):
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            return super().karar(*args, **kwargs)

    def giden(self):
        return sorted((adres, m.subject) for m in mail.outbox for adres in m.to)

    def test_her_degisiklik_dogru_kisiye_gider(self):
        ikinci = self.kisi("uye2", "komisyon", self.uye.bolum)
        self.kisi("yonetici", "yonetici", None)
        self.kisi("baska", "komisyon", Bolum.objects.create(ad="Başka", ogrenci_no_kodu="13701", ilk_ogrenci_yili=2000))
        Kullanici.objects.create(username="ayrilan", rol="komisyon", bolum=self.uye.bolum, email="a@example.com", is_active=False)
        komisyon = [self.uye.email, ikinci.email]
        self.gonderilmis()
        self.assertEqual(self.giden(), [(a, "Yeni başvuru: Deniz Örnek, Staj I") for a in komisyon])
        self.assertIn(f"https://staj.example{self.inceleme}", mail.outbox[0].body)

        mail.outbox.clear()
        self.islem("basvuru_geri_cek")
        self.assertEqual(self.giden(), [(a, "Geri çekildi: Deniz Örnek, Staj I") for a in komisyon])

        self.islem("basvuru_gonder")
        self.karar("duzeltme", "Kaşe \"eksik\" & imza <yok>.")
        self.assertEqual(self.giden(), [(self.ogrenci.email, "Staj I başvurunuzda düzeltme istendi")])
        self.assertIn("Kaşe \"eksik\" & imza <yok>.", mail.outbox[0].body)
        self.assertIn(f"https://staj.example/basvuru/{self.b.pk}/", mail.outbox[0].body)

        self.client.force_login(self.ogrenci)
        self.gonderilmis("iki")
        self.karar("onay")
        self.assertEqual(self.giden(), [(self.ogrenci.email, "Staj I başvurunuz onaylandı")])
        self.karar("ret", "Firma kapandı.")
        self.assertEqual(self.giden(), [(self.ogrenci.email, "Staj I başvurunuz reddedildi")])
        self.assertFalse(Bildirim.objects.filter(gonderim=None).exists())

    def test_kural_disi_basvuru_konuda_belli_olur(self):
        self.gonderilmis(bitis="2027-08-03")  # karar 2
        self.assertIn("Kararınız gerekiyor", mail.outbox[0].subject)
        self.assertIn("21 iş günü", mail.outbox[0].body)
        self.karar("duzeltme", "Tarihleri düzeltin.")
        self.gun(2027, 6, 25)
        self.client.force_login(self.ogrenci)
        mail.outbox.clear()
        self.gonderilmis("iki", bitis="2027-08-02")  # karar 5
        self.assertIn("Kararınız gerekiyor", mail.outbox[0].subject)
        self.assertIn("10 gün kala yüklendi", mail.outbox[0].body)

    def test_kimlik_ve_iletisim_bilgisi_epostada_yok(self):
        self.gonderilmis(eposta="baska@posta.example")
        self.karar("onay")
        self.assertEqual(self.giden()[0][0], self.ogrenci.email)
        for b in Bildirim.objects.all():
            for gizli in (self.b.tc, self.b.telefon, "baska@posta.example"):
                self.assertNotIn(gizli, b.govde + b.konu)

    def test_reddedilen_istek_eposta_gondermez(self):
        self.gonderilmis()
        self.karar("ret", "")
        self.assertEqual(mail.outbox, [])

    def test_sunucu_kapaliyken_islem_kaybolmaz_ve_yeniden_gonderilir(self):
        with BOZUK, self.assertLogs("basvuru.bildirim", "ERROR"):
            self.gonderilmis()
        kayit = Bildirim.objects.get()
        self.assertEqual((self.b.asama, kayit.gonderim), ("incelemede", None))
        self.assertIn("sunucu kapalı", kayit.hata)

        self.client.force_login(self.kisi("yonetici", "yonetici", None))
        liste = reverse("admin:basvuru_bildirim_changelist")
        self.assertContains(self.client.get(liste), "sunucu kapalı")
        for _ in range(2):  # ikinci deneme aynı e-postayı bir daha göndermez
            self.client.post(liste, {"action": "yeniden_gonder", "_selected_action": [kayit.pk]})
        kayit.refresh_from_db()
        self.assertTrue(kayit.gonderim and not kayit.hata)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.client.get(reverse("admin:basvuru_bildirim_change", args=[kayit.pk])).status_code, 200)

    def test_bir_alicinin_hatasi_digerini_engellemez(self):
        self.kisi("aaa", "komisyon", self.uye.bolum)
        with override_settings(EMAIL_BACKEND="tests.test_bildirim.YarimSunucu"), self.assertLogs("basvuru.bildirim", "ERROR"):
            self.gonderilmis()
        self.assertEqual({b.alici: bool(b.gonderim) for b in Bildirim.objects.all()},
                         {"aaa@example.com": False, "komisyon@example.com": True})

    def test_bildirim_yazilamazsa_asama_da_degismez(self):
        self.yukle(pdf())
        with patch("basvuru.surec.bildir", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.islem("basvuru_gonder")
        self.b.refresh_from_db()
        self.assertEqual((self.b.asama, Islem.objects.count()), ("hazirlik", 0))

    def test_ogrenci_asamasini_gorur(self):
        def simdiki():
            self.client.force_login(self.ogrenci)
            return next((ad for ad, hal in self.ozet().context["adimlar"] if hal == "simdi"), None)
        self.assertEqual(simdiki(), "İmzalı belge")
        self.yukle(pdf())
        self.assertEqual(simdiki(), "Komisyona gönderim")
        self.islem("basvuru_gonder")
        self.assertEqual(simdiki(), "İnceleme")
        self.karar("onay")
        self.assertIsNone(simdiki())

    @BOZUK
    def test_giris_kodu_gonderilemezse_soylenir(self):
        self.client.logout()
        with self.assertLogs("hesaplar.views", "ERROR"), patch(
                "django.core.mail.backends.locmem.EmailBackend.send_messages", side_effect=ConnectionRefusedError):
            cevap = self.client.post(reverse("giris"), {"eposta": self.ogrenci.email})
        self.assertContains(cevap, "Kod gönderilemedi")
        self.assertFalse(GirisKodu.objects.exists())
