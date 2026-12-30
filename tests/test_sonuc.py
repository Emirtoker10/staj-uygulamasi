from io import BytesIO

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.urls import reverse
from openpyxl import load_workbook

from basvuru.models import Basvuru, Bildirim, SicilFisi
from hesaplar.models import Bolum

from .test_basvuru import VERI
from .test_belge import pdf
from .test_defter import VLOG, DefterTemeli

NOTLAR = {"devam": "A", "sorumluluk": "B", "zaman": "A", "grup": "C", "gelisim": "A"}


class SonucTemeli(DefterTemeli):
    def setUp(self):
        super().setUp()
        self.ogrenci.danisman = self.danisman
        self.ogrenci.save()

    def sicil(self, icerik="sicil", **notlar):
        self.client.force_login(self.uye)
        self.ilerle()
        veri = {**NOTLAR, **notlar}
        if icerik:
            veri["dosya"] = SimpleUploadedFile("s.pdf", pdf(icerik))
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self.adres("sicil_yukle"), veri, follow=True)

    def sonuc(self, gun, aciklama="", son=None, kisi=None):
        self.client.force_login(kisi or self.uye)
        self.ilerle()
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            cevap = self.client.post(self.adres("sonuc_ver"), {
                "gun": gun, "aciklama": aciklama, "son_islem": son or self.b.islemler.first().pk}, follow=True)
        self.b.refresh_from_db()
        return cevap

    def hazirla(self):
        self.teslim()
        self.defter_karari("kabul")
        self.sicil()
        self.b.refresh_from_db()


class SonucTestleri(SonucTemeli):
    def test_basvurudan_danismana(self):
        self.assertContains(self.sonuc(20), "defteri henüz kabul edilmedi")
        self.teslim()
        self.assertContains(self.sonuc(20), "defteri henüz kabul edilmedi")
        self.defter_karari("kabul")
        self.assertContains(self.sonuc(20), "Sicil fişi henüz yüklenmedi")
        mail.outbox.clear()
        self.sicil()
        self.assertEqual(mail.outbox, [])  # gizli fiş kimseye bildirilmez
        self.sonuc(20)
        self.assertEqual((self.b.kabul_gun, self.b.ret_gun, self.b.asama), (20, 0, "onay"))
        ogrenci, danisman = mail.outbox
        self.assertEqual((ogrenci.to, danisman.to), ([self.ogrenci.email], [self.danisman.email]))
        self.assertIn("20 iş günü kabul edildi", ogrenci.body)
        self.assertIn("Not girişini yapabilirsiniz", danisman.body)
        self.assertIn("Staj I: kabul edilen 20 iş günü", danisman.body)
        self.client.force_login(self.ogrenci)
        self.assertContains(self.ozet(), "Staj kabul edildi")
        panel = self.client.get(reverse("panel"))
        self.assertContains(panel, "Staj kabul edildi")
        self.assertEqual([s.value for s in panel.context["baslatilabilir"]], [2])
        self.assertContains(self.client.post(reverse("basvuru_baslat", args=[1]), follow=True), "stajınız tamamlandı")
        self.client.post(reverse("basvuru_baslat", args=[2]))
        self.assertEqual(Basvuru.objects.get(staj_no=2).onceki_gun_1, 20)

    def test_sicil_fisi_gizlidir(self):
        self.hazirla()
        self.sonuc(20)
        dosya = reverse("sicil_ac", args=[SicilFisi.objects.get().pk])
        yonetici = self.kisi("yonetici", "yonetici", None)
        baska = self.kisi("yabanci", "komisyon", Bolum.objects.create(ad="Başka", ogrenci_no_kodu="99999", ilk_ogrenci_yili=2020))
        for kisi, kod in ((self.uye, 200), (self.ogrenci, 403), (self.danisman, 403), (yonetici, 403), (baska, 404)):
            self.client.force_login(kisi)
            with self.subTest(kisi.username):
                for adres in (dosya, self.adres("sonuc")):
                    cevap = self.client.get(adres)
                    self.assertEqual(cevap.status_code, kod)
                    cevap.close()
                if kisi != self.uye:
                    self.assertNotIn(self.client.post(self.adres("sicil_yukle"), NOTLAR).status_code, (200, 302))
                    self.assertNotIn(self.client.post(self.adres("sonuc_ver"), {"gun": 0}).status_code, (200, 302))
        for ad in ("basvuru_ozet", "defter"):
            self.client.force_login(self.ogrenci)
            self.assertNotContains(self.client.get(self.adres(ad)), "Sicil fişi yüklendi")
        self.assertFalse(Bildirim.objects.filter(govde__icontains="sorumluluk").exists())
        self.client.force_login(self.danisman)
        for adres in (reverse("sonuclar") + "?durum=", self.adres("inceleme")):
            self.assertNotContains(self.client.get(adres), "/sicil/")

    def test_kismen_ret_ve_kalan_gunler_icin_yeniden_basvuru(self):
        self.hazirla()
        self.assertContains(self.sonuc(15), "Gerekçe yazın")
        self.sonuc(15, "Son hafta devamsız.")
        self.assertEqual((self.b.kabul_gun, self.b.ret_gun), (15, 5))
        self.assertEqual([m.to for m in mail.outbox], [[self.ogrenci.email]])  # staj tamamlanmadı, danışmana gitmez
        self.assertIn("Eksik 5 iş günü", mail.outbox[0].body)
        self.client.force_login(self.ogrenci)
        self.client.post(reverse("basvuru_baslat", args=[1]))
        self.client.post(reverse("basvuru_baslat", args=[1]))
        yeni = Basvuru.objects.get(staj_no=1, kabul_gun=None)
        self.assertEqual((yeni.onceki_gun_1, yeni.kalan_gun(20), yeni.tc), (15, 5, self.b.tc))
        cevap = self.client.post(reverse("basvuru_denetle", args=[yeni.pk]), {**VERI, "onceki_gun_1": "10"}).json()
        self.assertIn("kabul edilen günü 15", str(cevap["hatalar"]["onceki_gun_1"]))
        self.assertNotIn("onceki_gun_1", self.client.post(
            reverse("basvuru_denetle", args=[yeni.pk]), {**VERI, "onceki_gun_1": "15"}).json()["hatalar"])
        self.assertContains(self.sonuc(20, "İtiraz."), "artık değiştirilemez")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Basvuru.objects.create(ogrenci=self.ogrenci, staj_no=1)

    def test_teslim_edilmeyen_defterle_staj_reddedilir(self):
        self.sonuc(0, "Defter teslim edilmedi.")
        self.assertEqual((self.b.sonuc_adi, self.b.ret_gun), ("Staj reddedildi", 20))
        self.assertContains(self.yolla("defter_yukle", icerik=pdf("x")), "Staj sonuçlandı")

    def test_itirazla_sonuc_degisir(self):
        self.hazirla()
        eski = self.b.islemler.first().pk
        self.sonuc(20)
        self.assertContains(self.sonuc(10, "x", son=eski), "bu arada değişti")
        self.assertContains(self.sonuc(20, "x"), "zaten böyle")
        self.assertContains(self.sonuc(10), "Gerekçe yazın")
        self.sonuc(10, "Defter yeniden incelendi.")
        self.assertIn("sonucu değişti", mail.outbox[1].body)
        self.sonuc(20, "İtiraz kabul edildi.")
        self.assertEqual((self.b.kabul_gun, len(mail.outbox)), (20, 2))

    def test_sonuclanan_stajda_kararlar_kapanir(self):
        self.hazirla()
        self.sonuc(20)
        self.karar("duzeltme", "x")
        self.defter_karari("duzeltme", "x")
        self.isaretle(3)
        self.b.refresh_from_db()
        self.assertEqual((self.b.asama, self.d.asama, self.guncel(3).sorun), ("onay", "kabul", ""))

    def test_gun_ve_danisman_denetlenir(self):
        self.hazirla()
        for gun in ("21", "-1", "", "on", "²"):
            with self.subTest(gun):
                self.assertContains(self.sonuc(gun, "x"), "0 ile 20 arasında")
        self.ogrenci.danisman = None
        self.ogrenci.save()
        self.assertContains(self.sonuc(20), "danışmanı atanmamış")
        self.assertIsNone(self.b.kabul_gun)

    def test_sicil_notlari(self):
        self.assertContains(self.sicil(devam=""), "beş notun hepsini")
        self.assertContains(self.sicil(None), "PDF dosyasını seçin")
        self.sicil()
        self.assertContains(self.sicil(None), "Değişen bir şey yok")
        self.assertContains(self.sicil(None, grup="D"), "D (başarısız) vermiş")
        self.assertEqual([(f.surum, f.notlar["grup"]) for f in SicilFisi.objects.all()], [(2, "D"), (1, "C")])

    def test_bitmemis_staj_degerlendirilmez(self):
        self.tarih(2027, 7, 20)
        self.client.force_login(self.uye)
        self.assertEqual(self.client.get(self.adres("sonuc")).status_code, 404)

    def test_liste_arama_ve_excel(self):
        def satirlar(**f):
            self.client.force_login(self.uye)
            return len(self.client.get(reverse("sonuclar"), f).context["satirlar"])
        self.hazirla()
        self.assertEqual((satirlar(), satirlar(durum="kabul")), (1, 0))
        Basvuru.objects.filter(pk=self.b.pk).update(firma="=1+1 Çağdaş A.Ş.")
        self.sonuc(20)
        self.assertEqual([satirlar(), satirlar(durum="kabul"), satirlar(durum="", ara="cagdas danisman"), satirlar(durum="", ara="yok"),
                          satirlar(durum="", yil="2027"), satirlar(durum="", yil="2025")], [0, 1, 1, 0, 1, 0])
        for kisi in (self.uye, self.danisman):
            self.client.force_login(kisi)
            sayfa = load_workbook(BytesIO(self.client.get(reverse("sonuc_excel") + "?durum=kabul").content)).active
            self.assertEqual(sayfa.max_row, 2)
            satir = [h.value for h in sayfa[2]]
            self.assertEqual((satir[1], satir[5], satir[8:11]), (self.ogrenci.ogrenci_no, "=1+1 Çağdaş A.Ş.", [20, 0, "Staj kabul edildi"]))
            self.assertEqual(sayfa["F2"].data_type, "s")
            self.assertNotIn(self.b.tc, map(str, satir))
        self.client.force_login(self.ogrenci)
        self.assertEqual(self.client.get(reverse("sonuclar")).status_code, 403)
