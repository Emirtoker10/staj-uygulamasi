from datetime import date, timedelta
from io import BytesIO
from unittest.mock import patch

import pymupdf
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from basvuru import ek1, ek2, ek3
from basvuru.models import Basvuru, Belge, Bildirim, BuroGonderimi, Sablon
from denetim.models import DenetimAyari
from hesaplar.models import Bolum

from .test_basvuru import KATKI, NO
from .test_belge import pdf
from .test_bildirim import BOZUK
from .test_komisyon import KomisyonTemeli

BURO = "buro@example.com"


class BuroTemeli(KomisyonTemeli):
    def setUp(self):
        super().setUp()
        DenetimAyari.objects.create(bolum=self.uye.bolum, buro_eposta=BURO)

    def karar(self, *args, **kwargs):
        with self.captureOnCommitCallbacks(execute=True):
            return super().karar(*args, **kwargs)

    def onayli(self, icerik="bir", **degisen):
        self.gonderilmis(icerik, **degisen)
        self.karar("onay")
        self.assertEqual(self.b.asama, "onay")
        mail.outbox.clear()

    def ikinci_ogrenci(self, **degisen):
        """Aynı aşamadan geçen başka bir öğrenci; self.b değişmez."""
        asil = self.ogrenci, self.b
        self.ogrenci = self.ogrenci_ekle("202313709902")
        self.client.force_login(self.ogrenci)
        self.client.post(reverse("basvuru_baslat", args=[1]))
        self.b = ikinci = Basvuru.objects.get(ogrenci=self.ogrenci)
        self.gonder(**degisen)
        self.onayli("x")
        self.ogrenci, self.b = asil
        return ikinci

    def bekleyen(self):
        self.client.force_login(self.uye)
        return [b.pk for b in self.client.get(reverse("buro")).context["bekleyenler"]]

    def yolla(self, *secim, ad="buro_gonder", follow=True):
        self.client.force_login(self.uye)
        return self.client.post(reverse(ad), {"basvuru": secim or [self.b.pk]}, follow=follow)


class BuroTestleri(BuroTemeli):
    def test_toplu_liste_gonderilir(self):
        self.onayli()
        ikinci = self.ikinci_ogrenci(firma="=2+2 Bilişim", baslama="2027-07-12", bitis="2027-08-09")
        self.assertEqual(self.bekleyen(), [self.b.pk, ikinci.pk])
        self.assertContains(self.yolla(self.b.pk, ikinci.pk), f"2 öğrencinin listesi {BURO} adresine gönderildi")
        ileti, = mail.outbox
        self.assertEqual((ileti.to, ileti.reply_to), ([BURO], [self.uye.email]))
        self.assertNotIn(self.b.tc, ileti.body)
        ad, icerik, _ = ileti.attachments[0]
        s = load_workbook(BytesIO(icerik)).active
        self.assertEqual([[s[f"{k}{n}"].value for k in "ACEKN"] for n in (3, 4)], [
            [1, "10000001136", NO, 20, "Örnek Yazılım"], [2, "10000001136", "202313709902", 20, "=2+2 Bilişim"]])
        self.assertEqual((s["N4"].data_type, s["I4"].value.date()), ("s", date(2027, 7, 12)))
        self.assertEqual(s["A5"].value, None)
        self.assertEqual({s.cell(n, k).font.u for n in (3, 4) for k in range(1, 22)}, {None})
        self.assertEqual(self.bekleyen(), [])
        kayit = BuroGonderimi.objects.get()
        dosya = self.client.get(reverse("buro_dosyasi", args=[kayit.pk]))
        self.assertEqual(b"".join(dosya.streaming_content), icerik)
        self.client.force_login(self.ogrenci)
        self.assertContains(self.ozet(), "staj bürosuna gönderildi")

    def test_yirmi_bir_gunluk_staj_yirmi_gun_bildirilir(self):
        self.gonderilmis("bir", bitis="2027-08-03")  # 21 iş günü
        self.karar("onay", "Bir gün fazlası uygundur.")
        self.yolla()
        s = load_workbook(BytesIO(mail.outbox[-1].attachments[0][1])).active
        self.assertEqual((s["K3"].value, s["J3"].value.date()), (20, date(2027, 8, 3)))

    def test_ikinci_basis_yeniden_gondermez(self):
        self.onayli()
        self.yolla()
        self.assertContains(self.yolla(), "artık bu listede değil")
        self.assertEqual((len(mail.outbox), BuroGonderimi.objects.count()), (1, 1))

    def test_indirmek_gonderildi_saymaz(self):
        self.onayli()
        cevap = self.yolla(ad="buro_excel")
        self.assertIn(".xlsx", cevap["Content-Disposition"])
        self.assertEqual(self.bekleyen(), [self.b.pk])

    def test_eposta_gitmezse_ogrenci_listede_kalir(self):
        self.onayli()
        with BOZUK, patch("django.core.mail.backends.locmem.EmailBackend.send_messages", side_effect=ConnectionRefusedError("kapalı")):
            self.assertContains(self.yolla(), "liste büroya ulaşmadı")
        self.assertFalse(BuroGonderimi.objects.exists())
        self.assertEqual(self.bekleyen(), [self.b.pk])

    def test_yarim_kalan_gonderim_sonra_yeniden_listelenir(self):
        self.onayli()
        self.yolla()
        BuroGonderimi.objects.update(gonderim=None)
        self.assertEqual(self.bekleyen(), [])  # hâlâ gönderiliyor olabilir
        BuroGonderimi.objects.update(zaman=timezone.now() - timedelta(minutes=11))
        self.assertEqual(self.bekleyen(), [self.b.pk])

    def test_adres_yoksa_gonderilmez(self):
        DenetimAyari.objects.update(buro_eposta="")
        self.onayli()
        self.assertContains(self.yolla(), "tanımlı değil")
        self.assertEqual(mail.outbox, [])

    def test_onayi_kalkan_staj_buroya_bildirilir(self):
        self.onayli()
        self.yolla()
        mail.outbox.clear()
        self.karar("duzeltme", "Firma değişti.")
        self.assertEqual({m.to[0] for m in mail.outbox}, {self.ogrenci.email, BURO})
        buro = next(m for m in mail.outbox if m.to == [BURO])
        self.assertNotIn("Firma değişti.", buro.body)
        self.assertEqual(self.bekleyen(), [])
        self.gonderilmis("iki", firma="Yeni Firma")
        mail.outbox.clear()
        self.karar("duzeltme", "Kaşe eksik.")  # büro ilk düzeltmede öğrenmişti
        self.assertEqual([m.to for m in mail.outbox], [[self.ogrenci.email]])
        self.client.force_login(self.ogrenci)
        self.onayli("uc")
        self.client.force_login(self.uye)
        self.assertContains(self.client.get(reverse("buro")), "Bilgisi değişti")
        self.yolla()
        self.assertIn("bilgileri değişti", mail.outbox[0].body)

    def test_buroya_gitmemis_stajin_duzeltmesi_buroya_yazilmaz(self):
        self.onayli()
        self.karar("ret", "Uygun değil.")
        self.assertEqual([m.to for m in mail.outbox], [[self.ogrenci.email]])

    def test_yurt_disi_staj_buroya_gitmez(self):
        self.onayli(yurt_disi="True")
        self.assertEqual(self.bekleyen(), [])
        self.assertContains(self.yolla(), "artık bu listede değil")

    def test_yetki(self):
        self.onayli()
        self.yolla()
        kayit = BuroGonderimi.objects.get()
        baska = self.kisi("k2", "komisyon", Bolum.objects.create(ad="Başka", ogrenci_no_kodu="13701", ilk_ogrenci_yili=2000))
        dosya, onayli = reverse("buro_dosyasi", args=[kayit.pk]), reverse("onayli_belge", args=[self.b.pk])
        for kim, sayfa, dosya_durumu, belge in [
            (self.ogrenci, 403, 403, 403), (self.danisman, 403, 403, 403), (self.kisi("y", "yonetici", None), 403, 403, 403),
            (self.kisi("bolumsuz", "komisyon", None), 403, 403, 404), (baska, 200, 404, 404),
        ]:
            with self.subTest(kim.username):
                self.client.force_login(kim)
                self.assertEqual(self.client.get(reverse("buro")).status_code, sayfa)
                self.assertEqual(self.client.get(dosya).status_code, dosya_durumu)
                self.assertEqual(self.client.post(onayli).status_code, belge)
        # Başka bölümün öğrencisi seçilemez.
        self.client.force_login(baska)
        for ad in ("buro_gonder", "buro_excel"):
            self.assertRedirects(self.client.post(reverse(ad), {"basvuru": [self.b.pk]}), reverse("buro"))


class OnayliBelgeTestleri(BuroTemeli):
    def ilet(self, icerik):
        self.client.force_login(self.uye)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("onayli_belge", args=[self.b.pk]),
                                    {"dosya": SimpleUploadedFile("a.pdf", icerik)}, follow=True)

    def test_ogrenciye_iletilir(self):
        self.onayli()
        self.karar("onay")  # onaylıyken ikinci onay etkisiz
        self.assertContains(self.ilet(pdf("onayli")), "öğrenciye bildirildi")
        self.assertEqual([m.to for m in mail.outbox], [[self.ogrenci.email]])
        belge = Belge.objects.get(tur="onayli")
        self.client.force_login(self.ogrenci)
        self.assertContains(self.ozet(), reverse("belge_ac", args=[belge.pk]))
        self.assertEqual(self.client.get(reverse("belge_ac", args=[belge.pk])).status_code, 200)
        self.assertContains(self.ozet(), "e-Devlet")
        self.assertContains(self.ilet(b"resim"), "PDF değil")
        # Onay kalkınca eski onaylı belge geçmez.
        self.karar("duzeltme", "Tarih yanlış.")
        self.client.force_login(self.ogrenci)
        self.assertNotContains(self.ozet(), "Komisyon onaylı formu aç")
        self.onayli("iki")
        self.client.force_login(self.ogrenci)
        self.assertNotContains(self.ozet(), "Komisyon onaylı formu aç")

    def test_onaysiz_basvuruya_ve_ogrenci_tarafindan_eklenmez(self):
        self.yukle(pdf(), tur="onayli")
        self.gonderilmis()
        self.assertContains(self.ilet(pdf("x")), "yalnızca onaylanmış")
        self.assertFalse(Belge.objects.filter(tur="onayli").exists())

    def test_incelemede_once_kabul_formu_acilir(self):
        self.gonder(**KATKI)
        self.yukle(pdf("ek2"), tur="ek2")
        self.gonderilmis()
        self.client.force_login(self.uye)
        self.assertEqual(self.client.get(self.inceleme).context["secilen"].tur, "kabul")


class HatirlatmaTestleri(BuroTemeli):
    def hatirlat(self, *gun):
        mail.outbox.clear()
        self.gun(*gun)
        call_command("hatirlat", verbosity=0)
        return [m.to[0] for m in mail.outbox]

    def test_uc_gun_kala_bir_kez(self):
        self.onayli()
        self.assertEqual(self.hatirlat(2027, 7, 1), [])
        self.assertEqual(self.hatirlat(2027, 7, 2), [self.ogrenci.email])
        self.assertIn("4A İşe Giriş", mail.outbox[0].body)
        self.assertEqual(self.hatirlat(2027, 7, 3), [])

    def test_kacirilan_gun_telafi_edilir_ama_gecmis_staja_yazilmaz(self):
        self.onayli()
        self.assertEqual(self.hatirlat(2027, 7, 6), [])
        self.assertEqual(self.hatirlat(2027, 7, 5), [self.ogrenci.email])

    def test_onaysiz_ve_yurt_disi_staja_gitmez(self):
        self.gonderilmis(yurt_disi="True")
        self.assertEqual(self.hatirlat(2027, 7, 2), [])
        self.gun(2027, 6, 10)
        self.karar("onay")
        self.assertEqual(self.hatirlat(2027, 7, 2), [])
        self.assertFalse(Bildirim.objects.filter(konu__contains="sigorta").exists())


class SablonTestleri(BuroTemeli):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.kisi("yonetici", "yonetici", None))

    def sablon_yukle(self, tur, icerik):
        return self.client.post(reverse("admin:basvuru_sablon_add"), {"tur": tur, "dosya": SimpleUploadedFile("a", icerik)})

    def yeni_pdf(self, yol, *yazilar):
        with pymupdf.open(yol) as p:
            for konum, metin in yazilar:
                p[0].insert_text(konum, metin, fontsize=8)
            return p.tobytes()

    def test_gelen_sablonlar_denetimden_gecer(self):
        for tur, yol in (("ek1", ek1.SABLON), ("donem_ici", ek1.DONEM_ICI_SABLON), ("ek2", ek2.SABLON), ("ek3", ek3.SABLON)):
            with self.subTest(tur):
                self.assertEqual(self.sablon_yukle(tur, yol.read_bytes()).status_code, 302)

    def test_yeni_revizyon_kullanilir(self):
        self.sablon_yukle("ek1", self.yeni_pdf(ek1.SABLON, ((60, 800), "REVIZYON-02")))
        self.assertIn("REVIZYON-02", pymupdf.open(stream=ek1.ek1_uret(self.b, 20))[0].get_text())
        Sablon.objects.all().delete()
        self.assertNotIn("REVIZYON-02", pymupdf.open(stream=ek1.ek1_uret(self.b, 20))[0].get_text())

    def test_uymayan_sablon_alinmaz(self):
        kitap = load_workbook(ek3.SABLON)
        kitap.active["C2"] = "Başka sütun"
        excel = BytesIO()
        kitap.save(excel)
        x0, y0, _, y1 = ek1.HUCRELER["firma"]
        for tur, icerik, mesaj in [
            ("ek1", ek1.DONEM_ICI_SABLON.read_bytes(), "Formun yerleşimi"), ("ek1", b"bozuk", "Dosya açılamadı"),
            ("ek1", self.yeni_pdf(ek1.SABLON, ((x0 + 4, y1 - 5), "Dolu")), "şu alanlar dolu: firma"),
            ("ek1", pdf(sayfa=2), "tek sayfa"), ("ek3", excel.getvalue(), "Sütun başlıkları"), ("ek3", pdf(), "Dosya açılamadı"),
            ("ek3", ek3.ek3_uret(self.b, 20), "Boş liste"),
        ]:
            with self.subTest(mesaj):
                self.assertContains(self.sablon_yukle(tur, icerik), mesaj)
        self.assertFalse(Sablon.objects.exists())
