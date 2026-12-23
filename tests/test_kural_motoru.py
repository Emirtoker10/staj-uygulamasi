import json
from dataclasses import replace
from datetime import date

from django.conf import settings
from django.test import TestCase

from denetim.ayar import ayari_yukle
from denetim.models import DenetimAyari, StajDonemi
from denetim.motor import (Alanlar, Durum, baslama_gunu_sorunu, denetle, en_erken_baslama, iletisim_ayir, is_gunleri,
                           son_yukleme, tarih_oku, telefon_sadelestir)
from hesaplar.models import Bolum

DOGRU, YANLIS, EMIN_DEGIL = Durum.DOGRU, Durum.YANLIS, Durum.EMIN_DEGIL
YUKLEME = date(2026, 7, 13)
GECERLI = Alanlar(
    ogrenci_no="202313709045", ad="Deniz Örnek", tc="10000001136 / T.C.", eposta="d@example.com",
    telefon="0555 000 00 01", firma="Örnek", faaliyet="Yazılım", firma_telefon="0266 200 00 01",
    firma_eposta="b@ornek.example", yurt_disi="H", baslama="03.08.2026", bitis="28.08.2026",
    tur="Staj-I / 20 iş günü", cumartesi="H", ucret="H", yetkili_ad="Kerem Deneme", yetkili_unvan="Müdür",
    yetkili_eposta="k@ornek.example", yetkili_telefon="0555 000 01 01", onay_tarihi="10.07.2026",
)


class MotorTesti(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.bolum = Bolum.objects.get()
        cls.ayar = ayari_yukle(cls.bolum)

    def sonuc(self, madde, yukleme=YUKLEME, ayar=None, **alanlar):
        return denetle(replace(GECERLI, **alanlar), ayar or self.ayar, yukleme, [madde])[madde]

    def sina(self, madde, durum, alan, degerler, **sabit):
        for d in degerler:
            with self.subTest(madde=madde, deger=d):
                s = self.sonuc(madde, **{**sabit, alan: d})
                self.assertEqual(s.durum, durum, s.gerekce)
                self.assertEqual(bool(s.gerekce), durum != DOGRU)


class BelgeTestleri(MotorTesti):
    def test_sentetik_belgelerin_beklenen_sonuclari(self):
        belgeler = json.loads((settings.BASE_DIR / "test_belgeleri/beklenen.json").read_text(encoding="utf-8"))
        sayi = 0
        for b in belgeler:
            f = b["alanlar"]
            eposta, telefon = iletisim_ayir(f["iletisim"])
            a = Alanlar(
                ogrenci_no=f["ogrno"], ad=f["ad"], tc=f["tc"], eposta=eposta, telefon=telefon, firma=f["firma"],
                faaliyet=f["faaliyet"], firma_telefon=f["ftel"], firma_eposta=f["feposta"], yurt_disi=f["yurtdisi"],
                baslama=f["bas"], bitis=f["bit"], tur=f["tur"], cumartesi=f["cumartesi"], ucret=f["ucret"],
                yetkili_ad=f["yad"], yetkili_unvan=f["yunvan"], yetkili_eposta=f["yeposta"], yetkili_telefon=f["ytel"],
                onay_tarihi=f["onay_tarihi"], firma_kasesi=b["firma_kasesi"], yetkili_kasesi=b["yetkili_kasesi"])
            for madde, s in denetle(a, self.ayar, tarih_oku(b["yukleme_tarihi"])).items():
                with self.subTest(belge=b["belge"], madde=madde):
                    self.assertEqual(s.durum.value, b["maddeler"][str(madde)]["sonuc"], s.gerekce)
                sayi += 1
        self.assertEqual(sayi, 12 * 18)


class MaddeTestleri(MotorTesti):
    def test_gecerli_form_hatasiz(self):
        self.assertEqual({s.durum for s in denetle(GECERLI, self.ayar, YUKLEME).values()}, {DOGRU})

    def test_bos_form_cokmez(self):
        sonuclar = denetle(Alanlar(), self.ayar, YUKLEME)
        self.assertEqual({s.durum for s in sonuclar.values()}, {YANLIS})

    def test_1_ogrenci_no(self):
        self.sina(1, DOGRU, "ogrenci_no", ["202313709045", "201513709001", "202613709001"])
        self.sina(1, YANLIS, "ogrenci_no", ["201213709045", "20231370904", "202713709001", "202313701001", "2023l3709045", ""])

    def test_2_ad(self):
        self.sina(2, DOGRU, "ad", ["Deniz Örnek", "Çağrı Şükrü İĞDE", "  Ege   Çağlı "])
        self.sina(2, YANLIS, "ad", ["Deniz", "Deniz Y.", "Deniz Y", "Den1z Örnek", "Ayşe-Nur Örnek", "-", ""])

    def test_3_tc(self):
        self.sina(3, DOGRU, "tc", ["10000001136", "10000001136 / Türk", "99000001032 / Kırgız"])
        self.sina(3, YANLIS, "tc", ["10000001137", "10000001126", "1000000113", "00000000000", "99000001032", "99000001032 /", ""])

    def test_4_iletisim(self):
        self.sina(4, DOGRU, "telefon", ["0555 000 00 01", "+90 (555) 000-00-01", "905550000001", "5550000001"])
        self.sina(4, YANLIS, "telefon", ["", "0266 612 14 00", "444 1 234", "0850 222 07 24", "555 000 00 0"])
        self.sina(4, YANLIS, "eposta", ["", "a@b", "a@@b.com", "@b.com", "a b@c.com", "a@b..com", "a@.com", "ab.com"])

    def test_5_6_16_dolu_alanlar(self):
        for madde, alan in ((5, "firma"), (6, "faaliyet"), (16, "yetkili_unvan")):
            self.sina(madde, YANLIS, alan, ["", " ", "-", "—", "yok", "YOK"])
            self.sina(madde, DOGRU, alan, ["Yokuş Yazılım", "A"])

    def test_7_firma_telefonu(self):
        self.sina(7, DOGRU, "firma_telefon", [
            "0850 222 07 24", "+90 216 234 3410", "444 1 234", "0266 612 14 00", "0266 612 14 00 / 1234",
            "612 1400 - 0266 612 14 00", "0266 612 14 00 dahili 1234", "(0266) 612-14-00"])
        self.sina(7, YANLIS, "firma_telefon", ["612 1400", "10116", "0166 612 14 00", "0266 612 14 0", "", "telefon"])

    def test_kase_istisnasi(self):
        kase = "ÖRNEK LTD. ŞTİ.\nTel: 0266 200 00 07\nbilgi@ornek.example"
        self.sina(7, DOGRU, "firma_telefon", [""], firma_kasesi=kase)
        self.sina(8, DOGRU, "firma_eposta", [""], firma_kasesi=kase)
        self.sina(17, DOGRU, "yetkili_eposta", [""], yetkili_kasesi=kase)
        self.sina(18, DOGRU, "yetkili_telefon", [""], yetkili_kasesi=kase)
        # Dolu alan yanlışsa kaşe kurtarmaz; numarasız kaşe de yetmez.
        self.sina(7, YANLIS, "firma_telefon", ["612 1400"], firma_kasesi=kase)
        self.sina(7, YANLIS, "firma_telefon", [""], firma_kasesi="ÖRNEK LTD. No:12 Vergi No: 1234567890")
        self.sina(17, YANLIS, "yetkili_eposta", [""], yetkili_kasesi="ÖRNEK LTD.")

    def test_11_13_14_evet_hayir(self):
        for madde, alan in ((11, "yurt_disi"), (13, "cumartesi"), (14, "ucret")):
            self.sina(madde, DOGRU, alan, ["E", "H", "Evet", "Hayır", "HAYIR", "e"])
            self.sina(madde, YANLIS, alan, ["", "—", "X", "belki"])

    def test_12_tarihler(self):
        self.sina(12, DOGRU, "baslama", ["03/08/2026", "3-8-2026", "3 Ağustos 2026", "3 AĞUSTOS 2026"])
        self.sina(12, YANLIS, "baslama", ["", "2026-08-03", "08.32.2026", "31.06.2026", "3 Augustos 2026", "03.08.26", "28.08.2026", "01.09.2026"])

    def test_15_yetkili(self):
        self.sina(15, DOGRU, "yetkili_ad", ["Doç. Dr. Hüseyin GÜNEŞ", "H. Alper Yılmaz", "Dr.Kerem Deneme", "Öğr. Üyesi Kerem Deneme"])
        self.sina(15, YANLIS, "yetkili_ad", ["", "Kerem", "Dr. Kerem", "Kerem D.", "Kerem 2 Deneme", "H. A."])

    def test_18_yetkili_telefonu(self):
        self.sina(18, DOGRU, "yetkili_telefon", ["10116", "Dahili 10116", "0555 000 01 01"])
        self.sina(18, YANLIS, "yetkili_telefon", ["10116"], firma_telefon="")
        self.sina(18, DOGRU, "yetkili_telefon", ["10116"], firma_telefon="", firma_kasesi="Tel 0266 200 00 07")

    def test_21_teslim(self):
        self.assertEqual(self.sonuc(21, date(2026, 7, 13)).durum, DOGRU)   # 15 Temmuz sayılmaz: tam 20 gün
        self.assertEqual(self.sonuc(21, date(2026, 7, 14)).durum, YANLIS)  # 19 gün
        self.assertEqual(self.sonuc(21, date(2026, 8, 3)).durum, YANLIS)
        self.assertEqual(self.sonuc(21, date(2026, 8, 5)).durum, YANLIS)
        self.assertEqual(son_yukleme(date(2026, 8, 3), self.ayar), date(2026, 7, 13))
        self.assertEqual(son_yukleme(date(2027, 7, 5), self.ayar), date(2027, 6, 15))
        self.assertEqual(en_erken_baslama(date(2026, 7, 13), self.ayar), date(2026, 8, 3))
        self.assertEqual(en_erken_baslama(date(2026, 7, 14), self.ayar), date(2026, 8, 10))
        self.assertEqual(self.sonuc(21, date(2026, 7, 9)).durum, YANLIS)   # onay yüklemeden sonra
        self.assertEqual(self.sonuc(21, date(2026, 7, 10)).durum, DOGRU)
        self.assertEqual(self.sonuc(21, baslama="?").durum, EMIN_DEGIL)
        self.sina(21, YANLIS, "onay_tarihi", ["", "31.06.2026"])


class KontrolAjaniBulgulari(MotorTesti):
    """Bağımsız kontrolde bulunan, serbest metin okumayla ilgili durumlar."""

    def test_gun_sayisi(self):
        self.sina(26, DOGRU, "tur", [
            "Staj 1 Gün Sayısı: 20", "Staj-1 gün sayısı 20", "2026 Yaz Stajı / 20", "BM 301 Staj I / 20",
            "Yaz Stajı/Yirmi", "20 (yirmi) gün", "Staj 1 / 20 - 2026"])
        self.sina(26, YANLIS, "tur", ["yirmi beş gün", "yirmibeş gün", "25 (yirmi beş) gün", "2026 Yaz Stajı", "BM 301"])

    def test_kasede_telefon(self):
        self.sina(7, DOGRU, "firma_kasesi", [
            "Tel: 0266 200 00 07\n0266 200 00 08", "Altıeylül 10145\n0266 200 00 07", "No:25\n0266 200 00 07",
            "Kat:25 0266 200 00 07", "Tel: 0266 200 00 07 - 08", "Tel: 0266 200 00 07 0555 000 00 01",
            "Balıkesir V.D. 3450123456 Tel: 266 200 00 07", "Karesi V.D.\n0266 200 00 07",
            "Vergi No: 3450123456\n266 200 00 07", "Tel/Faks: 0266 200 00 07"], firma_telefon="")
        self.sina(7, YANLIS, "firma_kasesi", [
            "Vergi No: 3450123456", "Vergi No:\n3450123456", "Balıkesir V.D. 345 012 3456", "Sicil No: 4441234",
            "Faks: 0266 200 00 08", "Mersis: 0345012345600018"], firma_telefon="")

    def test_firma_telefonu(self):
        self.sina(7, DOGRU, "firma_telefon", [
            "0266 612 14 00-0266 612 14 01", "02666121400-02666121401", "0266 612 14 00 0266 612 14 01",
            "0266 612 14 00 veya 0555 000 00 01", "0266 612 14 00 + 0266 612 14 01", "0266 612 14 00 (1234)",
            "0266 612 14 00-1234", "0266 612 14 00 iç hat 12", "Tel: 0266 612 14 00", "0266 612 14 00 (pbx)",
            "+90 0266 612 14 00", "+90 (0) 266 612 14 00", "0090 266 612 14 00"])
        self.sina(7, YANLIS, "firma_telefon", ["0266 612 14 001", "612 1400 / 612 1401", "0266 612 14 0 / 12"])

    def test_iletisim_hucresi(self):
        for hucre in ("E-posta: d@example.com Tel: 0555 000 00 01", "d@example.com / Cep 0555 000 00 01",
                      "d@example.com | 0555 000 00 01", "d@example.com-05550000001", "0555 000 00 01 d@example.com",
                      "d-1@ornek-2.example/05550000001"):
            with self.subTest(hucre):
                eposta, telefon = iletisim_ayir(hucre)
                self.assertEqual(self.sonuc(4, eposta=eposta, telefon=telefon).durum, DOGRU, (eposta, telefon))
        self.assertEqual(iletisim_ayir("E-posta: d@example.com Tel: -"), ("d@example.com", "-"))
        self.assertEqual(iletisim_ayir("d@example.com / Tel:"), ("d@example.com", ""))

    def test_dahili(self):
        self.sina(18, DOGRU, "yetkili_telefon", [
            "DAHILI 10116", "10116 (dahili)", "1234 dahili", "Dahili No: 101", "İç hat 101", "#101"])
        self.sina(18, YANLIS, "yetkili_telefon", ["612 1400", "oda 12", "dahili"])

    def test_yetkili_unvani(self):
        self.sina(15, DOGRU, "yetkili_ad", [
            "Bilg. Müh. Kerem Deneme", "İnş. Müh. Kerem Deneme", "Yük. Müh. Kerem Deneme", "Dt. Kerem Deneme",
            "Mert Gör", "Sn. Kerem Deneme", "Doc. Dr. Kerem Deneme", "Kerem Deneme (Müdür)"])
        self.sina(15, YANLIS, "yetkili_ad", [
            "Uzman Kerem", "Müdür Kerem", "Mühendis Kerem", "Doçent Kerem", "Bilgisayar Mühendisi Kerem",
            "Kerem Den.", "Kerem (Müdür)", "Dr."])

    def test_uyruk(self):
        self.sina(3, YANLIS, "tc", ["99000001032 / yok", "99000001032 Kimlik No", "10000001136 123", "100000011361"])

    def test_tarih_yazimlari(self):
        self.sina(12, DOGRU, "baslama", [
            "3. Ağustos 2026", "3.Ağustos.2026", "3/Ağustos/2026", "03.08.2026 Pazartesi", "03–08–2026",
            "3 Agustos 2026", "03.08.2026."])
        self.sina(12, YANLIS, "baslama", ["03 08 2026", "3 Ağus 2026", "03.08.2026 saat 9"])

    def test_evet_hayir_yazimlari(self):
        self.sina(13, DOGRU, "cumartesi", ["H.", "Hayir"])

    def test_takvimin_son_gunu_cokmez(self):
        self.assertNotEqual(self.sonuc(26, baslama="01.12.9999", bitis="31.12.9999").durum, DOGRU)


class StajTarihiTestleri(MotorTesti):
    def tarihler(self, bas, bit, durum, **k):
        s = self.sonuc(26, baslama=bas, bitis=bit, **k)
        self.assertEqual(s.durum, durum, s.gerekce)
        return s

    def test_kural_dosyasindaki_ornekler(self):
        self.tarihler("03.08.2026", "28.08.2026", DOGRU)
        self.assertIn("25 iş günü", self.tarihler("20.07.2026", "21.08.2026", YANLIS).gerekce)
        self.assertIn("güz yarıyılı", self.tarihler("21.09.2026", "13.10.2026", YANLIS).gerekce)

    def test_tatil_ve_cumartesi(self):
        self.tarihler("05.07.2027", "30.07.2027", YANLIS)  # 15 Temmuz perşembe: 19 gün
        self.tarihler("05.07.2027", "02.08.2027", DOGRU)
        self.tarihler("03.08.2026", "25.08.2026", DOGRU, cumartesi="E")
        self.tarihler("03.08.2026", "28.08.2026", YANLIS, cumartesi="Evet")

    def test_donem_sinirlari(self):
        self.tarihler("14.07.2026", "11.08.2026", YANLIS)
        self.tarihler("17.08.2026", "11.09.2026", DOGRU)
        self.tarihler("24.08.2026", "18.09.2026", YANLIS)

    def test_bir_gun_fazlaya_hoca_bakar(self):
        self.tarihler("03.08.2026", "31.08.2026", EMIN_DEGIL)
        self.tarihler("03.08.2026", "01.09.2026", YANLIS)
        self.tarihler("03.08.2026", "27.08.2026", YANLIS)

    def test_yarim_gun_is_gunudur(self):
        # 28 Ekim yarım gün, 29 Ekim tatil.
        self.assertEqual(is_gunleri(date(2026, 10, 26), date(2026, 10, 30), False, self.ayar), 4)
        # 05.06.2025 arife (perşembe), bayram 6–9 Haziran.
        self.assertEqual(is_gunleri(date(2025, 6, 2), date(2025, 6, 10), False, self.ayar), 5)

    def test_takvimi_belli_olmayan_donem(self):
        self.tarihler("09.08.2027", "06.09.2027", EMIN_DEGIL)  # 30 Ağustos pazartesi, 20 iş günü

    def test_takvimi_girilmemis_yil(self):
        self.assertIn("takvimi", self.tarihler("03.07.2028", "31.07.2028", EMIN_DEGIL).gerekce)

    def test_yaz_ogretimi(self):
        self.tarihler("03.08.2026", "28.08.2026", YANLIS, yaz_ogretimi_aliyor=True)
        self.assertEqual(self.sonuc(26, yaz_ogretimi_aliyor=False).uyarilar, [])
        self.assertIn("yaz öğretimi", self.sonuc(26).uyarilar[0])

    def test_uyarilar_sonucu_degistirmez(self):
        s = self.tarihler("03.08.2026", "25.08.2026", DOGRU, cumartesi="E", yaz_ogretimi_aliyor=False)
        self.assertEqual(s.uyarilar, ["Cumartesi stajı komisyon onayına bağlıdır."])

    def test_pazartesi_baslar(self):
        self.assertIn("pazartesi", self.tarihler("04.08.2026", "31.08.2026", YANLIS).gerekce)
        self.tarihler("08.08.2026", "31.08.2026", YANLIS, cumartesi="E")
        ayar = replace(self.ayar, tatiller=self.ayar.tatiller | {(2026, 8, 3)})  # pazartesi tatil
        self.assertEqual(baslama_gunu_sorunu(date(2026, 8, 4), ayar), "")
        self.assertTrue(baslama_gunu_sorunu(date(2026, 8, 3), ayar))
        self.assertTrue(baslama_gunu_sorunu(date(2026, 8, 5), ayar))

    def test_yazan_gun_sayisi(self):
        self.sina(26, DOGRU, "tur", ["Staj-I / 20 iş günü", "20", "Staj 2 - 20 gün", "Staj II 20 GÜN", "yirmi gün"])
        self.sina(26, YANLIS, "tur", ["", "Staj-I", "Staj 1 / 25 iş günü", "30", "120 gün"])

    def test_cumartesi_belirsizse(self):
        self.tarihler("03.08.2026", "28.08.2026", EMIN_DEGIL, cumartesi="")
        self.tarihler("03.08.2026", "07.08.2026", YANLIS, cumartesi="")


class AyarTestleri(MotorTesti):
    def test_yonetim_panelindeki_degerler_kullanilir(self):
        DenetimAyari.objects.create(bolum=self.bolum, staj_gunu=25, en_az_gun_once=10)
        ayar = ayari_yukle(self.bolum)
        a = dict(baslama="20.07.2026", bitis="21.08.2026", tur="25 iş günü")
        self.assertEqual(self.sonuc(26, ayar=ayar, **a).durum, DOGRU)
        self.assertEqual(self.sonuc(21, date(2026, 7, 9), ayar, onay_tarihi="09.07.2026", **a).durum, DOGRU)

    def test_takvim_degisince_sonuc_degisir(self):
        StajDonemi.objects.filter(yil=2026).update(bitis=date(2026, 8, 20))
        self.assertEqual(self.sonuc(26, ayar=ayari_yukle(self.bolum)).durum, YANLIS)

    def test_telefon_sadelestirme(self):
        self.assertEqual(telefon_sadelestir("+90 216 234 3410"), "2162343410")
        self.assertIsNone(telefon_sadelestir("00 00"))
