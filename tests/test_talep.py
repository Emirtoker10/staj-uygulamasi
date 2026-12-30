from datetime import date

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from basvuru.models import Talep
from basvuru.talep import en_cok_gun, rapor_gunleri
from denetim.ayar import ayari_yukle

from .test_basvuru import DONEM_ICI
from .test_belge import pdf
from .test_defter import sayfali
from .test_komisyon import KomisyonTemeli
from .test_sonuc import SonucTemeli


class TalepAraclari:
    def talep(self, tur, kisi=None, icerik="rapor", **veri):
        self.client.force_login(kisi or self.ogrenci)
        if tur == "rapor" and icerik:
            veri["dosya"] = SimpleUploadedFile("r.pdf", pdf(icerik))
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("talep_gonder", args=[self.b.pk, tur]), veri, follow=True)

    def talep_karari(self, karar, aciklama="", kisi=None):
        self.client.force_login(kisi or self.uye)
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            cevap = self.client.post(reverse("talep_karari", args=[Talep.objects.first().pk]), {"karar": karar, "aciklama": aciklama}, follow=True)
        self.b.refresh_from_db()
        return cevap


class DegisiklikTestleri(TalepAraclari, KomisyonTemeli):
    def setUp(self):
        super().setUp()
        self.gonderilmis()
        self.karar("onay")

    def test_degisiklik_kabul_edilince_basvuru_duzeltmeye_doner(self):
        self.assertContains(self.talep("degisiklik", aciklama="kısa"), "Neden istediğinizi")
        self.talep("degisiklik", aciklama="İşyeri taşındı, tarih değişecek.")
        self.assertEqual((mail.outbox[-1].to, "Kararınız gerekiyor" in mail.outbox[-1].subject), (["komisyon@example.com"], True))
        self.assertContains(self.talep("iptal", aciklama="Vazgeçtim, başka yer buldum."), "şu an gönderilemez")  # biri beklerken
        self.client.force_login(self.uye)
        self.assertContains(self.client.get(reverse("basvurular")), "Öğrenci talepleri")
        self.assertContains(self.client.get(self.inceleme), "İşyeri taşındı")
        self.talep_karari("kabul", "Olur.")
        self.assertEqual((self.b.asama, Talep.objects.get().durum), ("duzeltme", "kabul"))
        self.assertEqual(mail.outbox[0].to, [self.ogrenci.email])
        self.assertIn("Olur.", mail.outbox[0].body)
        self.assertContains(self.talep_karari("ret", "x"), "bu arada karar verilmiş")
        self.client.force_login(self.ogrenci)
        self.gonder(baslama="2027-07-12", bitis="2027-08-09")
        self.yukle(pdf("yeni"))
        self.islem("basvuru_gonder")
        self.assertEqual(self.b.asama, "incelemede")

    def test_ret_gerekce_ister(self):
        self.talep("iptal", aciklama="Başka yer buldum, vazgeçtim.")
        self.assertContains(self.talep_karari("ret"), "Gerekçe yazın")
        self.talep_karari("ret", "Sebep yeterli değil.")
        self.assertEqual((self.b.asama, Talep.objects.get().durum), ("onay", "ret"))
        self.client.force_login(self.ogrenci)
        self.assertContains(self.ozet(), "Sebep yeterli değil.")

    def test_iptal_edilen_staja_yeniden_basvurulur(self):
        self.talep("iptal", aciklama="Başka yer buldum, vazgeçtim.")
        self.talep_karari("kabul")
        self.assertEqual(self.b.asama, "iptal")
        self.assertIn("iptal edildi", mail.outbox[0].subject)
        self.client.force_login(self.ogrenci)
        self.assertContains(self.ozet(), "reddedilen başvuruya ait")
        self.assertContains(self.islem("basvuru_gonder"), "belgeleri yükleyin")
        self.yukle(pdf("yeni"))
        self.islem("basvuru_gonder")
        self.assertEqual(self.b.asama, "incelemede")

    def test_onay_kalkinca_bekleyen_talep_duser(self):
        self.talep("degisiklik", aciklama="Tarihimi değiştirmek istiyorum.")
        self.karar("duzeltme", "Kaşe silik.")
        self.assertEqual(Talep.objects.get().durum, "dustu")

    def test_yetki(self):
        baskasi = self.ogrenci_ekle("202313709902")
        self.assertEqual(self.talep("iptal", kisi=baskasi, aciklama="Başkasının stajı.").status_code, 404)
        self.assertEqual(self.talep("iptal", kisi=self.uye, aciklama="Komisyon isteyemez.").status_code, 403)
        self.assertEqual(self.talep("baska").status_code, 404)
        self.talep("iptal", aciklama="Başka yer buldum, vazgeçtim.")
        for kisi in (self.ogrenci, self.danisman):
            self.assertEqual(self.talep_karari("kabul", kisi=kisi).status_code, 403)
        self.assertEqual(self.b.asama, "onay")
        self.assertFalse(Talep.objects.filter(durum="kabul").exists())


class RaporTestleri(TalepAraclari, SonucTemeli):
    """05.07 – 02.08.2027 arası staj; 07–09.07 (çarşamba–cuma) raporlu."""

    def rapor(self, ilk="2027-07-07", son="2027-07-10", **ek):
        return self.talep("rapor", ilk=ilk, son=son, **ek)

    def test_gecersiz_raporlar(self):
        self.tarih(2027, 7, 8)
        for veri, mesaj in (({"ilk": ""}, "ilk ve son gününü"), ({"son": "2027-07-06"}, "önce olamaz"), ({"ilk": "2027-07-09"}, "henüz gelmedi"),
                            ({"ilk": "2027-06-01", "son": "2027-06-03"}, "denk gelmiyor"), ({"icerik": None}, "dosyasını seçin")):
            with self.subTest(mesaj):
                self.assertContains(self.rapor(**veri), mesaj)
        self.rapor()
        self.assertContains(self.rapor(ilk="2027-07-08"), "zaten rapor")
        self.assertEqual(Talep.objects.count(), 1)

    def test_staj_baslamadan_rapor_bildirilmez(self):
        self.tarih(2027, 7, 2)
        self.assertNotContains(self.ozet(), "Sağlık raporu bildir")
        self.assertContains(self.rapor(), "şu an gönderilemez")

    def test_raporu_ogrenci_ve_komisyon_gorur(self):
        self.rapor(aciklama="Gizli teşhis")
        adres = reverse("talep_dosyasi", args=[Talep.objects.get().pk])
        yonetici = self.kisi("yonetici", "yonetici", None)
        self.ogrenci.danisman = self.danisman
        self.ogrenci.save()
        for kisi, kod in ((self.ogrenci, 200), (self.uye, 200), (self.danisman, 404), (yonetici, 404), (self.ogrenci_ekle("202313709902"), 404)):
            self.client.force_login(kisi)
            cevap = self.client.get(adres)
            self.assertEqual(cevap.status_code, kod)
            cevap.close()
        self.client.force_login(self.danisman)
        self.assertNotContains(self.client.get(self.inceleme), "Gizli teşhis")
        self.assertNotIn("Gizli teşhis", mail.outbox[-1].body)

    def test_kabul_edilen_rapor_gunleri_dusurur(self):
        self.rapor()
        self.hazirla()
        self.assertContains(self.sonuc(17, "x"), "bekleyen talebi var")
        self.talep_karari("kabul")
        ayar = ayari_yukle(self.ogrenci.bolum)
        self.assertEqual(rapor_gunleri(self.b, ayar), {date(2027, 7, 7), date(2027, 7, 8), date(2027, 7, 9)})
        self.assertEqual(en_cok_gun(self.b, ayar), 17)
        self.assertContains(self.sonuc(20), "en çok 17 gün")
        self.assertContains(self.client.get(self.adres("sonuc")), "3 iş günü sağlık raporu")
        self.sonuc(17, "Raporlu günler eksik.")
        self.assertEqual((self.b.kabul_gun, self.b.ret_gun), (17, 3))

    def test_raporlu_gunler_icin_defter_sayfasi_istenmez(self):
        self.assertContains(self.yolla("defter_yukle", icerik=sayfali(18)), "en az 21 sayfa")
        self.rapor()
        self.talep_karari("kabul")
        self.assertNotContains(self.yolla("defter_yukle", icerik=sayfali(18)), "sayfa olmalı")
        self.assertEqual(self.d.sayfalar.count(), 18)


class DersVeGerekceTestleri(TalepAraclari, KomisyonTemeli):
    def test_devam_zorunlu_ders_staj_gunune_gelemez(self):
        self.gun(2027, 1, 11)
        self.client.force_login(self.ogrenci)
        h = lambda **ek: self.denetle(**{**DONEM_ICI, **ek})["hatalar"]
        self.assertEqual(h(), {})
        self.assertIn("devam zorunlu", h(**{"dersler-0-gun": ["0", "1"]})["dersler"][0])
        self.assertEqual(h(**{"dersler-0-gun": ["0", "1"], "dersler-0-devam": ""}), {})
        self.assertIn("günlerini işaretleyin", h(**{"dersler-0-gun": []})["dersler"][0])
        self.assertIn("adını yazın", h(**{"dersler-0-ad": ""})["dersler"][0])
        self.assertEqual(list(h(**{"dersler-0-ad": "", "dersler-0-gun": []})), ["dersler"])
        self.assertEqual(h(**{"ogrenim": "staj", "dersler-0-ad": "", "ders_cakismasi": ""}), {})
        self.assertEqual(list(h(ogrenim="")), ["ogrenim"])

    def test_donem_ici_stajda_ders_programi_istenir(self):
        self.gun(2027, 1, 11)
        self.client.force_login(self.ogrenci)
        self.gonder(**DONEM_ICI)
        self.assertEqual(self.b.dersler, [{"ad": "Yazılım", "gunler": [0], "devam": True}])
        self.yukle(pdf("form"))
        self.assertContains(self.islem("basvuru_gonder"), "belgeleri yükleyin")
        self.yukle(pdf("program"), tur="ders")
        self.gonder(**{**DONEM_ICI, "ogrenim": "staj"})
        self.assertContains(self.ozet(), "transkript")
        self.assertContains(self.islem("basvuru_gonder"), "belgeleri yükleyin")
        self.assertEqual(self.b.dersler, [])
        self.yukle(pdf("transkript"), tur="ders")
        self.islem("basvuru_gonder")
        self.assertEqual(self.b.asama, "incelemede")
        self.client.force_login(self.uye)
        self.assertContains(self.client.get(self.inceleme), "yalnızca stajım kaldı")

    def test_yaz_stajinda_ders_programi_yuklenmez(self):
        self.yukle(pdf("program"), tur="ders")
        self.assertFalse(self.b.belgeler.exists())

    def test_gerekceyle_pazartesi_disinda_baslanir(self):
        sali = {"baslama": "2027-07-06", "bitis": "2027-08-03"}
        d = self.denetle(**sali)
        self.assertTrue(d["gerekce_gerekli"])
        self.assertIn("gerekçenizi yazın", d["hatalar"]["baslama"][0])
        neden = {"baslama_gerekcesi": "İşyeri pazartesi günü taşınıyor."}
        self.assertEqual(self.denetle(**sali, **neden)["hatalar"], {})
        self.assertIn("baslama", self.denetle(baslama="2027-07-10", bitis="2027-08-06", **neden)["hatalar"])  # cumartesi
        self.gonderilmis(**sali, **neden)
        self.karar("onay")
        self.assertEqual(self.b.asama, "incelemede")  # onay için gerekçe istenir
        self.client.force_login(self.uye)
        self.assertContains(self.client.get(self.inceleme), "taşınıyor")
        self.karar("onay", "Uygun.")
        self.assertEqual(self.b.asama, "onay")

    def test_gereksiz_gerekce_saklanmaz(self):
        self.gonder(baslama_gerekcesi="Eski gerekçe metni")
        self.assertEqual(self.b.baslama_gerekcesi, "")
