import io
import json
import re
import urllib.error
from datetime import timedelta
from unittest.mock import patch

import pymupdf
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from basvuru import defter_analizi as da
from basvuru.demo_belge import _karekod
from basvuru.models import DefterOzeti, SayfaOkumasi
from denetim.ayar import ayari_yukle
from denetim.motor import is_gunleri

from .test_belge import pdf
from .test_defter import VLOG, DefterTemeli


@override_settings(GEMINI_ANAHTARI="uydurma-anahtar", GEMINI_MODELLERI=["bir"])
class DefterAnaliziTestleri(DefterTemeli):
    def setUp(self):
        super().setUp()
        for hedef in ("urllib.request.urlopen", "time.sleep"):
            yama = patch(hedef)
            sahte = yama.start()
            self.addCleanup(yama.stop)
            self.ag = sahte if "url" in hedef else self.ag
        self.ag.side_effect = self.cevapla
        self.degisen, self.istekler = {}, []
        self.teslim()
        self.ayar = ayari_yukle(self.b.ogrenci.bolum)
        self.gunler = [g for g in (self.b.baslama + timedelta(i) for i in range((self.b.bitis - self.b.baslama).days + 1))
                       if is_gunleri(g, g, self.b.cumartesi, self.ayar, self.b.gunler)]
        self.client.force_login(self.uye)

    def okunan(self, no):
        o = {"sayfa": no, "tur": "gunluk", "tarihler": [], "yazi": "", "vlog": "", "ad": "", "ogrenci_no": "", "kase": "var", "imza": "var"}
        if no == 1:
            o |= {"tur": "kapak", "ad": self.ogrenci.get_full_name(), "ogrenci_no": self.ogrenci.ogrenci_no, "kase": "yok", "imza": "yok"}
        else:
            o |= {"tarihler": [f"{self.gunler[no - 2]:%d.%m.%Y}"], "yazi": " ".join(f"is{no}x{i}" for i in range(8))}
        if no == 21:
            o["vlog"] = VLOG
        return {**o, **self.degisen.get(no, {})}

    def cevapla(self, istek, **_):
        girdi = json.loads(istek.data)["input"]
        self.istekler.append(girdi)
        if any(g["type"] == "image" for g in girdi):
            cikti = {"sayfalar": [self.okunan(int(no)) for g in girdi if g["type"] == "text"
                                  for no in re.findall(r"^Sayfa (\d+):$", g["text"])]}
        else:
            cikti = {"ozet": "Yazılım işleri <b>yapıldı</b>."}
        return io.BytesIO(json.dumps({"status": "completed", "steps": [
            {"type": "model_output", "content": [{"type": "text", "text": json.dumps(cikti)}]}]}).encode())

    def adim(self, **veri):
        return self.client.post(self.adres("defter_analizi"), veri, follow=True)

    def bitir(self):
        for _ in range(30):
            if (gelen := self.adim(adim="1").json())["bitti"] or gelen["hata"]:
                return gelen
        self.fail("bitmedi")

    def sonuc(self, karekod=VLOG, **degisen):
        """`degisen`: s4={"kase": "yok"} gibi, sayfanın değişen okumaları"""
        self.degisen = {int(ad[1:]): v for ad, v in degisen.items()}
        SayfaOkumasi.objects.all().delete()
        with patch.object(da, "karekod", return_value=karekod), patch.object(da, "goruntu", return_value=b"x"):
            self.bitir()
        s = da.sonuc(self.d, self.ayar)
        return {no: " ".join(x) for no, x in s["sayfalar"]}, s["genel"]

    def test_adim_adim_okur_ve_gosterir(self):
        ilk = self.adim(adim="1").json()
        self.assertEqual(ilk, {"hata": "", "okunan": 5, "toplam": 21, "bitti": False})
        self.assertContains(self.client.get(self.adres("defter_inceleme")), "İncelemeyi sürdür")
        self.assertTrue(self.bitir()["bitti"])
        self.assertEqual(len(self.istekler), 6)  # 21 sayfa beş istekte, özet bir istekte
        cevap = self.client.get(self.adres("defter_inceleme"))
        self.assertContains(cevap, "Yazılım işleri &lt;b&gt;yapıldı")
        self.assertContains(cevap, "21/21 sayfa okundu")
        self.assertNotContains(cevap, "İncelemeyi sürdür")
        self.adim(adim="1")
        self.assertEqual(len(self.istekler), 6)

    def test_javascript_yoksa_sayfaya_doner(self):
        self.assertContains(self.adim(), "5/21 sayfa okundu")

    def test_beklenen_degerler_modele_gitmez(self):
        self.bitir()
        giden = json.dumps([[g for g in girdi if g["type"] == "text"] for girdi in self.istekler[:5]], ensure_ascii=False)
        for gizli in (self.ogrenci.ogrenci_no, self.ogrenci.get_full_name(), VLOG, f"{self.b.baslama:%d.%m.%Y}"):
            self.assertNotIn(gizli, giden)

    def test_sorunsuz_defter(self):
        self.assertEqual(self.sonuc(), ({}, []))

    def test_sayfa_sorunlari(self):
        g = self.gunler
        sayfalar, genel = self.sonuc(
            karekod="https://video.example/baska",
            s1={"ogrenci_no": "202313709999"}, s4={"kase": "yok"}, s5={"imza": "emin_degilim"},
            s7={"yazi": self.okunan(6)["yazi"]}, s8={"yazi": ""}, s9={"yazi": "Kod yazıldı"},
            s10={"tarihler": []}, s11={"tarihler": ["32.13.2027"]}, s12={"tarihler": ["01.01.2020"]},
            s14={"tarihler": [f"{g[13]:%d.%m.%Y}"]}, s15={"tarihler": [f"{g[12]:%d.%m}"]}, s21={"vlog": ""})
        for no, metin in ((1, "202313709999"), (4, "İşyeri kaşesi görünmüyor"), (5, "imzası olup olmadığı anlaşılamadı"),
                          (7, "6. sayfadakiyle"), (8, "yazılmamış"), (9, "çok kısa"), (10, "Tarih görünmüyor"),
                          (11, "Tarih anlaşılamadı"), (12, "01.01.2020 staj tarihlerinin dışında"), (15, "Tarih sırası bozuk"),
                          (21, "Vlog bağlantısı görünmüyor. Kare kod sistemdeki")):
            self.assertIn(metin, sayfalar.pop(no))
        self.assertEqual(sayfalar, {})
        self.assertEqual(genel, [f"3 staj günü için tarihli sayfa bulunamadı: {g[8]:%d.%m.%Y}, {g[9]:%d.%m.%Y}, {g[10]:%d.%m.%Y}."])

    def test_tatil_gunu_ve_tarihsiz_defter(self):
        pazar = next(self.b.baslama + timedelta(i) for i in range(7) if (self.b.baslama + timedelta(i)).weekday() == 6)
        self.assertIn("staj günü değil", self.sonuc(s7={"tarihler": [f"{pazar:%d.%m.%Y}"]})[0][7])
        sayfalar, genel = self.sonuc(**{f"s{no}": {"tarihler": []} for no in range(2, 22)})
        self.assertEqual(sayfalar, {})
        self.assertIn("eksik gün denetlenemedi", genel[0])

    def test_yalniz_yenilenen_sayfa_yeniden_okunur(self):
        self.degisen = {4: {"kase": "yok"}}
        self.bitir()
        self.isaretle(4)
        self.client.post(self.adres("defter_karar"), {"karar": "duzeltme", "son_islem": self.b.son_islem.pk})
        self.assertEqual(self.d.asama, "duzeltme")
        self.assertIn("durumu bu arada değişti", self.adim(adim="1").json()["hata"])
        self.yolla("defter_sayfa_yukle", 4, icerik=pdf("yeni"))
        self.yolla("defter_gonder", vlog=VLOG)
        self.client.force_login(self.uye)
        self.istekler, self.degisen = [], {}
        self.assertTrue(self.bitir()["bitti"])
        self.assertEqual([g["text"] for g in self.istekler[0] if g["type"] == "text"][0], "Sayfa 4:")
        self.assertEqual(len(self.istekler), 2)  # bir sayfa ve yeni özet
        self.assertNotIn(4, dict(da.sonuc(self.d, self.ayar)["sayfalar"]))

    def test_hata_ve_karisik_cevap(self):
        self.adim(adim="1")
        self.ag.side_effect = urllib.error.HTTPError("adres", 429, "x", {}, io.BytesIO(b"{}"))
        gelen = self.adim(adim="1").json()
        self.assertIn("sınırı doldu", gelen["hata"])
        self.assertEqual(gelen["okunan"], 5)
        self.assertContains(self.adim(), "sınırı doldu")
        self.ag.side_effect = self.cevapla
        for sayfa in (7, 99):  # aynı sayfa iki kez, hiç gönderilmemiş sayfa
            self.degisen = {6: {"sayfa": sayfa}}
            self.assertIn("anlaşılır bir sonuç gelmedi", self.adim(adim="1").json()["hata"])
        self.assertEqual(SayfaOkumasi.objects.count(), 5)

    def test_erisim(self):
        self.bitir()
        self.ogrenci.danisman = self.danisman
        self.ogrenci.save()
        for kisi in (self.ogrenci, self.danisman):
            self.client.force_login(kisi)
            self.assertEqual(self.adim().status_code, 403)
        self.assertNotContains(self.client.get(self.adres("defter_inceleme")), "Yapay zekâ")
        self.client.force_login(self.uye)
        DefterOzeti.objects.all().delete()
        self.assertContains(self.client.get(self.adres("defter_inceleme")), "İncelemeyi sürdür")
        with override_settings(GEMINI_ANAHTARI=""):
            self.assertEqual(self.adim().status_code, 404)
            self.assertNotContains(self.client.get(self.adres("defter_inceleme")), "İncelemeyi sürdür")


class KarekodTestleri(SimpleTestCase):
    def test_kare_kod_okunur(self):
        with pymupdf.open() as belge:
            s = belge.new_page()
            bos = s.get_pixmap(dpi=110).tobytes("jpeg")
            _karekod(s, (60, 500, 170, 610), VLOG)
            self.assertEqual(da.karekod(s.get_pixmap(dpi=110).tobytes("jpeg")), VLOG)
            self.assertEqual(da.karekod(bos), "")
