"""Sunum için her aşamadan bir başvuru hazırlar (senaryo: DEMO.md). `python baslat.py demo` çalıştırır.

Kayıtlar uygulamanın kendi kurallarından ve süreç işlevlerinden geçer; sonra yalnızca zamanları geriye alınır.
Tarihler bugüne göre hesaplandığı için demo herhangi bir gün kurulabilir.
"""
from datetime import datetime, time, timedelta
from io import StringIO
from pathlib import Path

import pymupdf
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from bilgi.baslangic import ekle as bilgi_ekle
from basvuru import buro, defter, sonuc, surec, talep
from basvuru.belge import yukle
from basvuru.demo_belge import ders_belgesi, defter_sayfasi, imzala, saglik_raporu, sicil_fisi
from basvuru.ek1 import ek1_uret
from basvuru.ek2 import ek2_uret
from basvuru.kontrol import denetle_basvuru
from basvuru.models import (Basvuru, Belge, Bildirim, BuroGonderimi, Defter, DefterDosyasi, DefterSayfasi, Donem,
                            Islem, Ogrenim, SicilFisi)
from denetim.ayar import ayari_yukle
from denetim.models import DenetimAyari, StajDonemi
from denetim.motor import baslama_gunu_sorunu, bitis_oner, is_gunleri, son_yukleme
from hesaplar.models import Bolum, Kullanici

Tur = Islem.Tur
OGRENCILER = [("202313709901", "Deniz", "Örnek"), ("202313709902", "Ege", "Çağlı"), ("202413709903", "Lina", "Örnek"),
              ("202313709904", "Mert", "Deneme"), ("202313709905", "Selin", "Deneme"), ("202313709906", "Kaan", "Örnek"),
              ("202313709907", "Zeynep", "Deneme"), ("202313709908", "Arda", "Örnek"), ("202313709909", "Naz", "Deneme"),
              ("202313709910", "Ceren", "Örnek"), ("202313709911", "Bora", "Deneme"),
              ("202313709912", "Ekin", "Örnek")]
KATKI = {"ucret": True, "devlet_katkisi": True, "ucret_tutari": 15000, "vergi_no": "1234567890", "vergi_dairesi": "Karesi",
         "banka": "Örnek Bank", "iban": "TR330006100519786457841326", "firma_sgk_no": "2 6201 01 01 1234567 010 01-23"}


def tc_uret(sira):
    """Kontrol haneleri tutan, uydurma TC kimlik numarası."""
    h = [int(c) for c in f"{100000000 + sira}"]
    h.append((sum(h[::2]) * 7 - sum(h[1::2])) % 10)
    return "".join(map(str, h + [sum(h) % 10]))


class Command(BaseCommand):
    help = "Demo veritabanını doldurur (yalnızca `python baslat.py demo` ortamında)."

    def handle(self, *args, **secenekler):
        if not settings.DEMO:
            raise CommandError("Bu komut yalnızca demo ortamında çalışır: python baslat.py demo")
        if Basvuru.objects.exists():
            raise CommandError("Demo verisi zaten var. Baştan kurmak için: python baslat.py demo sifirla")
        settings.EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"  # geçmişin e-postaları terminale dökülmesin
        self.bugun = timezone.localdate()
        with transaction.atomic():
            self.kisiler()
            self.takvim()
            self.basvurular()
            bilgi_ekle(self.bolum, self.uye)
        self.stdout.write("Demo verisi hazır. Senaryo: DEMO.md")

    def kisiler(self):
        call_command("ornek_veri", stdout=StringIO())
        self.bolum = Bolum.objects.get(ogrenci_no_kodu="13709")
        self.uye = Kullanici.objects.get(username="komisyon")
        danisman = Kullanici.objects.get(username="danisman")
        self.ogrenci = {}
        for no, ad, soyad in OGRENCILER:
            k, _ = Kullanici.objects.get_or_create(username=no, defaults={
                "first_name": ad, "last_name": soyad, "ogrenci_no": no, "bolum": self.bolum, "danisman": danisman,
                "email": f"{no}@{settings.OGRENCI_EPOSTA_ALANI}"})
            self.ogrenci[ad] = k
        DenetimAyari.objects.update_or_create(bolum=self.bolum, defaults={"buro_eposta": "buro@example.com"})

    def takvim(self):
        """Yaz başvurusu gerçekte 1 Haziran'da açılır; demoda şimdiden açıktır."""
        ayar = ayari_yukle(self.bolum)
        for yil, donem in sorted(ayar.donemler.items()):
            self.yaz = next(g for g in (donem.baslangic + timedelta(i) for i in range(30)) if not baslama_gunu_sorunu(g, ayar))
            if son_yukleme(self.yaz, ayar) > self.bugun + timedelta(7):
                StajDonemi.objects.filter(yil=yil).update(basvuru_ilk=self.bugun - timedelta(60))
                self.ayar = ayari_yukle(self.bolum)
                return
        raise CommandError("Takvimde başvurulabilecek bir yaz dönemi kalmamış; yeni dönemi ekleyin.")

    # --- Kurgu araçları

    def zaman(self, gun_once, saat):
        return timezone.make_aware(datetime.combine(self.bugun - timedelta(gun_once), time(saat, 12)))

    def basvuru(self, ad, firma, taslak=False, fazla_gun=0, **alanlar):
        sira = list(self.ogrenci).index(ad) + 1
        b = Basvuru(ogrenci=self.ogrenci[ad], staj_no=1, **{
            "donem": Donem.YAZ, "tc": tc_uret(sira), "dogum_tarihi": datetime(2004, 5, sira).date(),
            "telefon": f"0555 000 00 {sira:02d}", "firma": firma, "faaliyet": "Yazılım geliştirme",
            "firma_adres": "Örnek Mah. Deneme Cad. No: 1, Karesi, Balıkesir", "firma_telefon": f"0266 200 00 {sira:02d}",
            "firma_eposta": "bilgi@firma.example", "calisan_sayisi": 10 + sira, "muhendis_sayisi": 3,
            "muhendis_alanlari": "Bilgisayar", "yurt_disi": False, "baslama": self.yaz, "cumartesi": False,
            "yaz_ogretimi": False, "yetkili_ad": "Kerem Yetkili", "yetkili_unvan": "Yazılım Müdürü",
            "yetkili_eposta": "kerem@firma.example", "yetkili_telefon": f"0266 200 00 {sira:02d} dahili 101", "ucret": False,
            **alanlar})
        b.bitis = bitis_oner(b.baslama, b.cumartesi, self.ayar, b.gunler) + timedelta(fazla_gun)
        b.durum = Basvuru.Durum.TASLAK if taslak else Basvuru.Durum.HAZIR
        b.save()
        return b

    def denetim(self, b, gun_once):
        d = denetle_basvuru(b, self.ayar, self.bugun - timedelta(gun_once))
        if d.hatalar:
            raise CommandError(f"{b}: demo verisi kurallara uymuyor: {dict(d.hatalar)}")
        return d

    def belge(self, b, gun_once, tur=Belge.Tur.KABUL, kase=True):
        gun = self.bugun - timedelta(gun_once)
        d = self.denetim(b, gun_once)
        pdf = (imzala(ek1_uret(b, d.staj_gunu), b, gun, kase) if tur == Belge.Tur.KABUL
               else ders_belgesi(b) if tur == Belge.Tur.DERS else ek2_uret(b, d.staj_gunu))
        kayit = yukle(b, tur, ContentFile(pdf, "belge.pdf"), self.ayar, d, gun)
        Belge.objects.filter(pk=kayit.pk).update(yukleme=self.zaman(gun_once, 10))
        if tur == Belge.Tur.KABUL and b.donem_ici and not b.belgeler.filter(tur=Belge.Tur.DERS).exists():
            self.belge(b, gun_once, Belge.Tur.DERS)

    def _geriye_al(self, islem, gun_once, saat):
        an = self.zaman(gun_once, saat)
        Islem.objects.filter(pk=islem.pk).update(zaman=an)
        Bildirim.objects.filter(islem=islem).update(olusturma=an, gonderim=an)
        Basvuru.objects.filter(pk=islem.basvuru_id).update(guncelleme=self.zaman(gun_once, 9))

    def gonder(self, b, gun_once):
        self._geriye_al(surec.gonder(b, self.denetim(b, gun_once)), gun_once, 11)

    def karar(self, b, tur, gun_once, aciklama=""):
        self._geriye_al(surec.karar_ver(b, tur, self.uye, aciklama, str(b.son_islem.pk)), gun_once, 14)

    def dosya(self, ad, icerik):
        klasor = Path(settings.VERI) / "belgeler"
        klasor.mkdir(parents=True, exist_ok=True)
        (klasor / ad).write_bytes(icerik)

    # --- Başvurular

    def basvurular(self):
        # Deniz: sunumda canlı tamamlanır. TC'nin son hanesi yanlış; imzalı belge doğru numarayla hazır.
        deniz = self.basvuru("Deniz", "Örnek Yazılım Ltd. Şti.", taslak=True)
        self.dosya("deniz_imzali.pdf", imzala(ek1_uret(deniz, self.ayar.staj_gunu), deniz, self.bugun))
        self.dosya("deniz_komisyon_onayli.pdf", imzala(ek1_uret(deniz, self.ayar.staj_gunu), deniz, self.bugun, komisyon=True))
        deniz.tc = deniz.tc[:-1] + str((int(deniz.tc[-1]) + 1) % 10)
        deniz.save()

        ege = self.basvuru("Ege", "Çağdaş Bilişim A.Ş.")  # sorunsuz
        self.belge(ege, 4)
        self.gonder(ege, 4)

        lina = self.basvuru("Lina", "Mavi Yazılım Ltd. Şti.", fazla_gun=1)  # karar 2: 21 iş günü
        self.belge(lina, 3)
        self.gonder(lina, 3)

        naz = self.basvuru("Naz", "Kuzey Teknoloji Ltd. Şti.", cumartesi=True)  # komisyon baksın
        self.belge(naz, 2)
        self.gonder(naz, 2)

        # Mert: karar 5. İlk belge süresinde, düzeltilmişi stajına az kala yüklendi.
        gunler = (1, 2, 3)
        baslama = next(g for g in (self.bugun + timedelta(i) for i in range(8, 60)) if self._uygun(g, gunler))
        ilk = (self.bugun - son_yukleme(baslama, self.ayar)).days + 5
        mert = self.basvuru("Mert", "Deneme Robotik A.Ş.", donem=Donem.DONEM_ICI, calisma_gunleri=list(gunler), ders_cakismasi=False,
                            ogrenim=Ogrenim.DERS, dersler=[{"ad": "Yazılım Mühendisliği", "gunler": [0], "devam": True},
                                                           {"ad": "Veri Tabanı Sistemleri", "gunler": [2, 4], "devam": False}],
                            yaz_ogretimi=None, firma_sgk_no="2 6201 01 01 1234567 010 01-23", baslama=baslama)
        self.belge(mert, ilk, kase=False)
        self.gonder(mert, ilk)
        self.karar(mert, Tur.DUZELTME, ilk - 1, "İşyeri kaşesi eksik.")
        self.belge(mert, 1)
        self.gonder(mert, 1)

        # Selin: düzeltilmiş belgesi sunumda yüklenebilir.
        selin = self.basvuru("Selin", "Ege Oyun Stüdyosu")
        self.belge(selin, 6, kase=False)
        self.gonder(selin, 6)
        self.karar(selin, Tur.DUZELTME, 5, "İşyeri kaşesi eksik. Kaşeletip yeniden yükleyin.")

        self.dosya("selin_duzeltilmis.pdf", imzala(ek1_uret(selin, self.ayar.staj_gunu), selin, self.bugun))

        kaan = self.basvuru("Kaan", "Güney Veri Merkezi A.Ş.", **KATKI)  # onaylı, büroyu bekliyor
        self.belge(kaan, 9)
        self.belge(kaan, 9, Belge.Tur.EK2)
        self.gonder(kaan, 9)
        self.karar(kaan, Tur.ONAY, 8)

        arda = self.basvuru("Arda", "Örnek Kırtasiye", faaliyet="Kırtasiye satışı")
        self.belge(arda, 12)
        self.gonder(arda, 12)
        self.karar(arda, Tur.RET, 11, "İşyerinde yazılım ya da donanım faaliyeti yok (Staj El Kitabı).")

        zeynep = self.basvuru("Zeynep", "Batı Yazılım Ltd. Şti.")  # bütün yol tamam
        self.belge(zeynep, 15)
        self.gonder(zeynep, 15)
        self.karar(zeynep, Tur.ONAY, 14)
        giden = buro.gonder(self.bolum, self.uye, [str(zeynep.pk)])
        BuroGonderimi.objects.filter(pk=giden.pk).update(zaman=self.zaman(13, 10), gonderim=self.zaman(13, 10))
        onayli = imzala(ek1_uret(zeynep, self.ayar.staj_gunu), zeynep, self.bugun - timedelta(13), komisyon=True)
        self._geriye_al(surec.ilet(zeynep, ContentFile(onayli, "onayli.pdf"), self.uye), 13, 11)
        zeynep.belgeler.filter(tur=Belge.Tur.ONAYLI).update(yukleme=self.zaman(13, 11))

        # Zeynep'in değişiklik talebi komisyonun kararını bekler.
        talep.gonder(zeynep, "degisiklik", {"aciklama": "İşyeri taşındığı için stajıma bir hafta sonra başlamak istiyorum."}, None, self.bugun)
        self._geriye_al(zeynep.islemler.first(), 1, 13)
        zeynep.talepler.update(zaman=self.zaman(1, 13))

        # Ekin: stajı sürüyor; sağlık raporunu canlı bildirir.
        self.suren_staj("Ekin", "Körfez Yazılım Ltd. Şti.")

        # Ceren: defterini göndermiş; 8. sayfada kaşe yok, düzeltilmişi ve sicil fişi hazır.
        self.bitmis_staj("Ceren", "Doğu Yazılım A.Ş.", kasesiz=8)
        # Bora: staj sonuçlanmış, danışmana bildirilmiş.
        bora = self.bitmis_staj("Bora", "Yıldız Yazılım Ltd. Şti.")
        self._geriye_al(defter.karar_ver(bora.defter, "kabul", self.uye, "", str(bora.son_islem.pk)), 1, 10)
        notlar = {alan: "A" for alan, _ in SicilFisi.OLCUTLER}
        fis = sonuc.sicil_yukle(bora, ContentFile(self.sicil(bora, notlar), "sicil.pdf"), notlar, self.uye, self.bugun)
        SicilFisi.objects.filter(pk=fis.pk).update(yukleme=self.zaman(1, 11))
        Islem.objects.filter(basvuru=bora, tur=Tur.SICIL).update(zaman=self.zaman(1, 11))
        bora = Basvuru.objects.get(pk=bora.pk)
        self._geriye_al(sonuc.sonuclandir(bora, 20, self.uye, "", str(bora.son_islem.pk), self.ayar, self.bugun), 1, 12)

    @staticmethod
    def sicil(b, notlar):
        return sicil_fisi(b, [(ad, notlar[alan]) for alan, ad in SicilFisi.OLCUTLER])

    def suren_staj(self, ad, firma):
        gunler = (0, 1, 2)
        donem_ici = lambda g: not (d := self.ayar.donemler.get(g.year)) or not d.baslangic <= g <= d.bitis
        baslama = next(g for g in (self.bugun - timedelta(i) for i in range(10, 40))
                       if not baslama_gunu_sorunu(g, self.ayar, gunler) and donem_ici(g))
        b = self.basvuru(ad, firma, donem=Donem.DONEM_ICI, calisma_gunleri=list(gunler), ogrenim=Ogrenim.STAJ,
                         yaz_ogretimi=None, firma_sgk_no="2 6201 01 01 1234567 010 01-23", baslama=baslama)
        ilk = (self.bugun - son_yukleme(baslama, self.ayar)).days + 5
        self.belge(b, ilk)
        self.gonder(b, ilk)
        self.karar(b, Tur.ONAY, ilk - 1)
        giden = buro.gonder(self.bolum, self.uye, [str(b.pk)])
        BuroGonderimi.objects.filter(pk=giden.pk).update(zaman=self.zaman(ilk - 2, 10), gonderim=self.zaman(ilk - 2, 10))
        rapor = saglik_raporu(b, self.bugun - timedelta(3), self.bugun + timedelta(1))
        self.dosya(f"{ad.lower()}_saglik_raporu.pdf", rapor)

    def bitmis_staj(self, ad, firma, kasesiz=None):
        """Stajı bitmiş, defterini göndermiş öğrenci. `kasesiz` sayfa varsa düzeltilmişi ve sicil fişi dosya olarak hazırlanır."""
        gunler = (0, 1, 2)
        for i in range(40, 120):
            baslama = self.bugun - timedelta(i)
            bitis = self._uygun(baslama, gunler) and bitis_oner(baslama, False, self.ayar, gunler)
            if bitis and bitis <= self.bugun - timedelta(4):
                break
        b = self.basvuru(ad, firma, donem=Donem.DONEM_ICI, calisma_gunleri=list(gunler), ogrenim=Ogrenim.STAJ,
                         yaz_ogretimi=None, firma_sgk_no="2 6201 01 01 1234567 010 01-23", baslama=baslama)
        ilk = (self.bugun - son_yukleme(baslama, self.ayar)).days + 5
        self.belge(b, ilk)
        self.gonder(b, ilk)
        self.karar(b, Tur.ONAY, ilk - 1)
        giden = buro.gonder(self.bolum, self.uye, [str(b.pk)])
        BuroGonderimi.objects.filter(pk=giden.pk).update(zaman=self.zaman(ilk - 2, 10), gonderim=self.zaman(ilk - 2, 10))
        onayli = imzala(ek1_uret(b, self.ayar.staj_gunu), b, self.bugun - timedelta(ilk - 2), komisyon=True)
        self._geriye_al(surec.ilet(b, ContentFile(onayli, "onayli.pdf"), self.uye), ilk - 2, 11)
        b.belgeler.filter(tur=Belge.Tur.ONAYLI).update(yukleme=self.zaman(ilk - 2, 11))

        gun_listesi = [g for g in (baslama + timedelta(i) for i in range((b.bitis - baslama).days + 1))
                       if is_gunleri(g, g, False, self.ayar, gunler)]
        vlog = f"https://video.example/{ad.lower()}-staj"
        with pymupdf.open() as pdf:
            defter_sayfasi(pdf, b, 1)
            for no, gun in enumerate(gun_listesi, 2):
                defter_sayfasi(pdf, b, no, gun, kase=no != kasesiz, vlog=vlog if gun == b.bitis else "")
            icerik = pdf.tobytes(garbage=4, deflate=True)
        if kasesiz:
            with pymupdf.open() as pdf:
                defter_sayfasi(pdf, b, kasesiz, gun_listesi[kasesiz - 2])
                self.dosya(f"{ad.lower()}_defter_sayfa_{kasesiz}.pdf", pdf.tobytes(garbage=4, deflate=True))
            notlar = dict(zip([alan for alan, _ in SicilFisi.OLCUTLER], "ABABA"))
            self.dosya(f"{ad.lower()}_sicil_fisi.pdf", self.sicil(b, notlar))
        defter.yukle(b, ContentFile(icerik, "defter.pdf"), self.ayar, self.bugun - timedelta(2))
        self._geriye_al(defter.gonder(b, vlog, self.bugun - timedelta(2)), 2, 15)
        DefterDosyasi.objects.update(yukleme=self.zaman(2, 14))
        DefterSayfasi.objects.update(yukleme=self.zaman(2, 14))
        Defter.objects.update(degisim=self.zaman(2, 14))
        return Basvuru.objects.get(pk=b.pk)

    def _uygun(self, gun, gunler):
        donem = self.ayar.donemler.get(gun.year)
        return not baslama_gunu_sorunu(gun, self.ayar, gunler) and not (donem and donem.baslangic <= gun <= donem.bitis)
