from datetime import date, datetime, timezone as tz
from unittest.mock import patch

import pymupdf
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from basvuru.models import Defter, DefterSayfasi
from denetim.models import Yariyil
from hesaplar.models import Bolum

from .test_belge import pdf
from .test_komisyon import KomisyonTemeli

VLOG = "https://video.example/staj"


def sayfali(sayi=21, ek=""):
    with pymupdf.open() as belge:
        for no in range(1, sayi + 1):
            belge.new_page().insert_text((50, 50), f"sayfa-{no}{ek}")
        return belge.tobytes()


class DefterTemeli(KomisyonTemeli):
    def setUp(self):
        super().setUp()
        yama = patch.object(timezone, "now", side_effect=lambda: self.an)
        self.an = datetime(2027, 6, 10, 9, tzinfo=tz.utc)
        yama.start()
        self.addCleanup(yama.stop)
        self.gonderilmis()
        self.karar("onay")
        self.b.refresh_from_db()
        Yariyil.objects.create(ad="2027-2028 Güz", baslangic=date(2027, 9, 13))
        self.tarih(2027, 9, 20)
        mail.outbox.clear()

    def tarih(self, *ymd):
        self.gun(*ymd)
        self.an = datetime(*ymd, 9, tzinfo=tz.utc)
        self.client.force_login(self.ogrenci)

    def ilerle(self):
        self.an = self.an.replace(minute=self.an.minute + 1)

    def adres(self, ad, *args):
        return reverse(ad, args=[self.b.pk, *args])

    def yolla(self, ad, *args, icerik=None, **veri):
        self.client.force_login(self.ogrenci)
        self.ilerle()
        if icerik:
            veri["dosya"] = SimpleUploadedFile("x.pdf", icerik)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self.adres(ad, *args), veri, follow=True)

    def teslim(self):
        self.yolla("defter_yukle", icerik=sayfali())
        self.yolla("defter_gonder", vlog=VLOG)
        self.assertEqual(self.d.asama, "incelemede")

    @property
    def d(self):
        return Defter.objects.get()

    def guncel(self, no):
        return DefterSayfasi.objects.get(no=no, guncel=True)

    def isaretle(self, no, sorun="Kaşe yok", **veri):
        self.client.force_login(self.uye)
        return self.client.post(reverse("defter_isaretle", args=[self.guncel(no).pk]), {"sorun": sorun, **veri}, follow=True)

    def defter_karari(self, karar, aciklama="", son=None):
        self.client.force_login(self.uye)
        self.ilerle()
        with self.captureOnCommitCallbacks(execute=True):
            cevap = self.client.post(self.adres("defter_karar"), {
                "karar": karar, "aciklama": aciklama, "son_islem": son or self.b.islemler.first().pk}, follow=True)
        self.ilerle()
        return cevap


class DefterTestleri(DefterTemeli):
    def test_yukleme_sayfa_duzeltme_kabul(self):
        self.teslim()
        self.assertEqual((mail.outbox[-1].to, "Staj defteri" in mail.outbox[-1].subject), ([self.uye.email], True))
        self.isaretle(5)
        self.client.force_login(self.ogrenci)
        self.assertNotContains(self.client.get(self.adres("defter")), "Kaşe yok")  # istenene kadar görünmez
        self.assertContains(self.defter_karari("kabul"), "Sorunlu işaretlenmiş sayfa var")
        self.defter_karari("duzeltme")
        self.assertIn("5. sayfa: Kaşe yok", mail.outbox[-1].body)
        self.assertEqual(mail.outbox[-1].to, [self.ogrenci.email])

        self.assertContains(self.yolla("defter_gonder", vlog=VLOG), "bütün sayfaları yükleyin")
        self.assertContains(self.yolla("defter_yukle", icerik=sayfali(ek="b")), "Yalnızca komisyonun istediği")
        self.assertContains(self.yolla("defter_sayfa_yukle", 6, icerik=pdf("yeni")), "Komisyon bu sayfayı istemedi")
        self.assertContains(self.yolla("defter_sayfa_yukle", 5, icerik=sayfali(2)), "tek sayfa")
        self.yolla("defter_sayfa_yukle", 5, icerik=pdf("yanlis"))
        self.yolla("defter_sayfa_yukle", 5, icerik=pdf("yeni-5"))  # göndermeden yeniden değiştirebilir
        self.yolla("defter_gonder", vlog=VLOG)
        self.assertEqual((self.d.asama, self.guncel(5).surum, self.d.sayfalar.count()), ("incelemede", 2, 22))

        self.client.force_login(self.uye)
        sayfa = self.client.get(self.adres("defter_inceleme"))
        self.assertEqual((sayfa.context["secilen"].no, [s.no for s in sayfa.context["sayfalar"] if s.yeni]), (5, [5]))
        with pymupdf.open(stream=self.client.get(self.adres("defter_pdf")).content) as belge:
            self.assertEqual((belge.page_count, belge[3].get_text().strip(), belge[4].get_text().strip()), (21, "sayfa-4", "yeni-5"))
        self.defter_karari("kabul")
        self.assertEqual(self.d.asama, "kabul")
        self.b.refresh_from_db()
        self.assertEqual((self.b.asama, self.b.asama_islemi.tur), ("onay", "onay"))
        self.client.force_login(self.ogrenci)
        self.assertContains(self.client.get(reverse("panel")), "Defter: kabul edildi")
        self.assertContains(self.yolla("defter_yukle", icerik=sayfali(ek="c")), "değiştirilemez")

    def test_sayfa_gosterilmezse_tamami_ya_da_vlog_yenilenir(self):
        self.teslim()
        self.assertContains(self.defter_karari("duzeltme"), "Sorunlu sayfayı işaretleyin")
        self.defter_karari("duzeltme", "Video açılmıyor.")
        self.assertContains(self.yolla("defter_gonder", vlog=VLOG), "Önce komisyonun istediği düzeltmeyi yapın")
        self.yolla("defter_gonder", vlog=VLOG + "2")
        self.assertEqual((self.d.asama, self.d.vlog), ("incelemede", VLOG + "2"))
        self.defter_karari("duzeltme", "Sayfalar sırasız.")
        self.yolla("defter_yukle", icerik=sayfali(22, "b"))
        self.yolla("defter_gonder", vlog=VLOG + "2")
        self.assertEqual((self.d.asama, self.d.sayfalar.filter(guncel=True).count(), self.guncel(1).surum), ("incelemede", 22, 2))

    def test_sayfa_sayisi_ve_vlog_denetlenir(self):
        self.assertContains(self.yolla("defter_yukle", icerik=sayfali(20)), "en az 21 sayfa")
        self.assertFalse(Defter.objects.exists())
        self.assertContains(self.yolla("defter_yukle", icerik=b"resim"), "PDF değil")
        self.yolla("defter_yukle", icerik=sayfali())
        for vlog in ("", "javascript:alert(1)", "video.example/x", "ftp://video.example/x"):
            with self.subTest(vlog):
                self.assertContains(self.yolla("defter_gonder", vlog=vlog), "Vlog bağlantısını tam adresiyle")
        self.assertEqual(self.d.asama, "hazirlik")

    def test_teslim_suresi(self):
        self.tarih(2027, 7, 30)
        self.assertContains(self.yolla("defter_yukle", icerik=sayfali()), "02.08.2027 gününden itibaren")
        self.tarih(2027, 10, 13)
        self.assertContains(self.yolla("defter_yukle", icerik=sayfali()), "12.10.2027 günü doldu")
        self.tarih(2027, 10, 12)
        self.teslim()
        self.defter_karari("duzeltme", "Okunmuyor.")
        self.tarih(2027, 11, 1)  # süresinde teslim edilen defterin düzeltmesi sonradan da alınır
        self.yolla("defter_yukle", icerik=sayfali(ek="b"))
        self.yolla("defter_gonder", vlog=VLOG)
        self.assertEqual(self.d.asama, "incelemede")

    def test_yariyil_takvimde_yoksa_sure_uygulanmaz(self):
        Yariyil.objects.filter(baslangic__year=2027, baslangic__month=9).delete()
        self.tarih(2027, 12, 1)
        self.assertContains(self.client.get(self.adres("defter")), "akademik takvim yayımlanınca")
        self.teslim()

    def test_eski_sayfadan_karar_ve_isaret_gecmez(self):
        self.teslim()
        eski = self.b.islemler.first().pk
        self.isaretle(3)
        eski_sayfa = self.guncel(3).pk
        self.defter_karari("duzeltme")
        self.yolla("defter_sayfa_yukle", 3, icerik=pdf("yeni"))
        self.yolla("defter_gonder", vlog=VLOG)
        self.assertContains(self.defter_karari("kabul", son=eski), "bu arada değişti")
        self.assertContains(self.client.post(reverse("defter_isaretle", args=[eski_sayfa]), {"sorun": "x"}, follow=True), "bu arada değişti")
        self.assertEqual(self.d.asama, "incelemede")

    def test_isaret_kaldirilir_ve_kabul_geri_alinabilir(self):
        self.teslim()
        self.isaretle(2)
        self.isaretle(2, kaldir="1")
        self.defter_karari("kabul")
        self.isaretle(4)
        self.defter_karari("duzeltme")
        self.assertEqual(self.d.asama, "duzeltme")

    def test_liste(self):
        def satir(**f):
            self.client.force_login(self.uye)
            return [(x.pk, x.defter_asamasi, bool(x.gecikti)) for x in self.client.get(reverse("defterler"), f).context["satirlar"]]
        self.assertEqual((satir(), satir(asama="bekleniyor")), ([], [(self.b.pk, "bekleniyor", False)]))
        self.tarih(2027, 10, 20)
        self.assertEqual(satir(asama="bekleniyor"), [(self.b.pk, "bekleniyor", True)])
        self.tarih(2027, 9, 21)
        self.teslim()
        self.assertEqual((satir(), satir(ara="yokboyle")), ([(self.b.pk, "incelemede", False)], []))

    def test_yetki(self):
        self.yolla("defter_yukle", icerik=sayfali())
        goruntu = reverse("defter_goruntu", args=[self.guncel(1).pk])
        adresler = [goruntu, self.adres("defter_pdf")]
        self.client.force_login(self.uye)
        for a in [*adresler, self.adres("defter_inceleme")]:  # gönderilmemiş defteri komisyon görmez
            self.assertEqual(self.client.get(a).status_code, 404)
        self.yolla("defter_gonder", vlog=VLOG)
        baska_ogrenci = self.ogrenci_ekle("202313709902")
        baska_bolum = Bolum.objects.create(ad="Başka", ogrenci_no_kodu="99999", ilk_ogrenci_yili=2020)
        for kisi, kod in ((self.uye, 200), (self.ogrenci, 200), (baska_ogrenci, 404),
                          (self.kisi("yabanci", "komisyon", baska_bolum), 404)):
            self.client.force_login(kisi)
            for a in adresler:
                with self.subTest(kisi.username, adres=a):
                    self.assertEqual(self.client.get(a).status_code, kod)
        self.client.force_login(self.danisman)
        self.assertEqual(self.client.get(self.adres("defter_inceleme")).status_code, 404)  # kendi öğrencisi değil
        self.ogrenci.danisman = self.danisman
        self.ogrenci.save()
        sayfa = self.client.get(self.adres("defter_inceleme"))
        self.assertContains(sayfa, "Bakılacaklar")
        self.assertNotContains(sayfa, "Düzeltme iste<")
        for a in (self.adres("defter_karar"), reverse("defter_isaretle", args=[self.guncel(1).pk])):
            self.assertEqual(self.client.post(a, {"karar": "kabul"}).status_code, 403)
        self.client.force_login(self.ogrenci)
        self.assertEqual(self.client.get(self.adres("defter_inceleme")).status_code, 403)

    def test_goruntu_ve_sablon(self):
        self.teslim()
        cevap = self.client.get(reverse("defter_goruntu", args=[self.guncel(1).pk]) + "?kucuk")
        self.assertEqual((cevap["Content-Type"], cevap.content[:2]), ("image/jpeg", b"\xff\xd8"))
        for tur, kod in (("kapak", 200), ("sayfa", 200), ("baska", 404)):
            cevap = self.client.get(reverse("defter_sablonu", args=[tur]))
            self.assertEqual(cevap.status_code, kod)
            cevap.close()

    def test_onayi_kalkan_stajin_defteri_kapanir(self):
        self.teslim()
        self.karar("duzeltme", "Tarih yanlış.")
        self.client.force_login(self.ogrenci)
        self.assertEqual(self.client.get(self.adres("defter")).status_code, 404)
        self.assertContains(self.defter_karari("kabul"), "bu arada değişti")
        self.assertEqual(self.d.asama, "incelemede")
