"""Başvurunun alan alan denetimi. EK-1 kuralları denetim/motor.py'den gelir, burada tekrarlanmaz."""
import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from denetim.motor import (Alanlar, Durum, baslama_gunu_sorunu, bitis_oner, denetle, en_erken_baslama, is_gunleri,
                           kucult, son_yukleme, telefonlar)

from . import ek2
from .ek1 import DONEM_ICI_HUCRELER, HUCRELER, tur_metni, yazma_sorunu
from .formlar import GUNLER
from .models import Basvuru, Belge, Ogrenim
from .telefon import telefon_sorunu, yurt_disi_telefonu_mu

ZORUNLU = [
    "donem", "tc", "uyruk", "dogum_tarihi", "telefon", "firma", "faaliyet", "firma_adres", "firma_telefon", "firma_eposta",
    "calisan_sayisi", "muhendis_sayisi", "muhendis_alanlari", "yurt_disi", "baslama", "bitis", "cumartesi",
    "yetkili_ad", "yetkili_unvan", "yetkili_eposta", "yetkili_telefon", "ucret",
]
# Kural motorunun maddesi -> formdaki alan. Madde 21 (teslim süresi) yükleme öncesinde ayrı hesaplanır.
MADDE_ALANI = {
    3: "tc", 4: "telefon", 5: "firma", 6: "faaliyet", 7: "firma_telefon", 8: "firma_eposta",
    12: "bitis", 15: "yetkili_ad", 16: "yetkili_unvan", 17: "yetkili_eposta", 18: "yetkili_telefon", 26: "bitis",
}


@dataclass
class Denetim:
    hatalar: dict = field(default_factory=lambda: defaultdict(list))   # alan -> mesajlar; "" = genel
    uyarilar: dict = field(default_factory=lambda: defaultdict(list))  # kaydı engellemez
    staj_gunu: int = 0
    onerilen_bitis: date | None = None
    yukleme_ilk: date | None = None
    yukleme_son: date | None = None
    gerekce_gerekli: bool = False  # staj haftanın ilk iş gününde başlamıyor
    gec_yukleme: bool = False  # son gün geçti ama düzeltilmiş belge yine de yüklenebilir


def vergi_no_gecerli(no):
    """10 haneli vergi numarası ya da şahıs firmasında 11 haneli TC kimlik numarası."""
    if re.fullmatch(r"[0-9]{11}", no):
        return denetle(Alanlar(tc=f"{no} / T.C."), None, None, [3])[3].durum == Durum.DOGRU
    if not re.fullmatch(r"[0-9]{10}", no):
        return False
    toplam = 0
    for i, hane in enumerate(map(int, no[:9])):
        t = (hane + 9 - i) % 10
        toplam += 9 if t == 9 else t * 2 ** (9 - i) % 9
    return (10 - toplam % 10) % 10 == int(no[9])


def iban_gecerli(iban):
    if not re.fullmatch(r"TR[0-9]{24}", iban):
        return False
    return int("".join(str(int(c, 36)) for c in iban[4:] + iban[:4])) % 97 == 1


def _eposta_gecerli(metin):
    try:
        validate_email(metin)
    except ValidationError:
        return False
    return True


def _alanlar(b, ayar):
    eh = {True: "E", False: "H", None: ""}
    tarih = lambda t: f"{t:%d.%m.%Y}" if t else ""
    return Alanlar(
        ogrenci_no=b.ogrenci.ogrenci_no or "", ad=b.ogrenci.get_full_name(), tc=f"{b.tc} / {b.uyruk}",
        # İletişim e-postası ayrı denetlenir; burada kalsa hatası telefon alanında görünürdü.
        eposta=b.ogrenci.email, telefon=b.telefon, firma=b.firma, faaliyet=b.faaliyet,
        firma_telefon=b.firma_telefon, firma_eposta=b.firma_eposta, yurt_disi=eh[b.yurt_disi],
        baslama=tarih(b.baslama), bitis=tarih(b.bitis), cumartesi=eh[b.cumartesi], ucret=eh[b.ucret],
        tur=tur_metni(b, ayar.staj_gunu),
        yetkili_ad=b.yetkili_ad, yetkili_unvan=b.yetkili_unvan, yetkili_eposta=b.yetkili_eposta,
        yetkili_telefon=b.yetkili_telefon, yaz_ogretimi_aliyor=b.yaz_ogretimi,
        donem_ici=b.donem_ici, calisma_gunleri=b.gunler, baslama_gerekceli=bool(b.baslama_gerekcesi.strip()),
    )


def denetle_basvuru(b, ayar, bugun):
    tam_staj = ayar.staj_gunu
    ayar = replace(ayar, staj_gunu=b.kalan_gun(tam_staj))  # bundan sonrası yapılacak güne göre denetlenir
    d = Denetim(staj_gunu=ayar.staj_gunu)
    hata = lambda alan, mesaj: d.hatalar[alan].append(mesaj)

    zorunlu = [*ZORUNLU, *(["calisma_gunleri", "ogrenim"] if b.donem_ici else ["yaz_ogretimi"])]
    if b.donem_ici and b.ogrenim == Ogrenim.DERS:
        zorunlu += ["dersler", "ders_cakismasi"]
    if b.sgk_no_gerekli:
        zorunlu.append("firma_sgk_no")
    if b.katki_istenebilir:
        zorunlu.append("devlet_katkisi")
        if b.devlet_katkisi:
            zorunlu += b.KATKI_ALANLARI
    bos = {a for a in zorunlu if getattr(b, a) in (None, "", [])}
    for alan in zorunlu:
        if alan in bos:
            hata(alan, "Bu alan zorunlu.")

    sonuclar = denetle(_alanlar(b, ayar), ayar, bugun)
    for madde in (1, 2):
        if sonuclar[madde].durum != Durum.DOGRU:
            hata("", sonuclar[madde].gerekce + " Bilgilerim sayfasından düzeltin.")
    gun_sorunu = baslama_gunu_sorunu(b.baslama, ayar, b.gunler) if b.baslama and b.gunler else ""
    if gun_sorunu and is_gunleri(b.baslama, b.baslama, bool(b.cumartesi), ayar, b.gunler):
        # Çalışılan başka bir günde, gerekçesi yazılırsa başlanabilir.
        d.gerekce_gerekli = True
        if len(b.baslama_gerekcesi.strip()) >= 10:
            gun_sorunu = ""
        else:
            gun_sorunu += " Geçerli bir nedeniniz varsa aşağıya gerekçenizi yazın; kararı komisyon verir."
    if gun_sorunu:
        hata("baslama", gun_sorunu)
    for madde, alan in MADDE_ALANI.items():
        if madde == 26 and (gun_sorunu or not b.gunler):
            continue  # başlangıç ya da günler değişince iş günü hesabı da değişecek
        if madde in (7, 18) and b.yurt_disi and yurt_disi_telefonu_mu(getattr(b, alan)):
            continue
        tarih_eksik = madde in (12, 26) and {"baslama", "bitis"} & bos
        if alan in bos or tarih_eksik or (madde == 26 and "bitis" in d.hatalar):
            continue
        s = sonuclar[madde]
        if s.durum == Durum.YANLIS:
            hata(alan, s.gerekce)
        elif s.durum == Durum.EMIN_DEGIL:
            d.uyarilar[alan].append(s.gerekce)
        d.uyarilar[alan] += s.uyarilar

    if b.eposta and not _eposta_gecerli(b.eposta):
        hata("eposta", "İletişim e-postanız geçerli değil (ör. ad.soyad@gmail.com).")
    for alan, ad in (("telefon", "Cep telefonu"), ("firma_telefon", "Firma telefonu"), ("yetkili_telefon", "Yetkilinin telefonu")):
        metin = getattr(b, alan)
        if alan in bos or alan in d.hatalar or (alan != "telefon" and b.yurt_disi and yurt_disi_telefonu_mu(metin)):
            continue
        if sorun := telefon_sorunu(metin, cep=alan == "telefon"):
            hata(alan, f"{ad}: {sorun}")
        elif alan != "telefon" and "telefon" not in d.hatalar and set(telefonlar(metin)) & set(telefonlar(b.telefon)):
            hata(alan, "Burada kendi cep telefonunuz yazıyor; firmanın numarasını yazın.")
    if b.donem_ici and b.ogrenim == Ogrenim.DERS:
        if b.ders_cakismasi:
            hata("ders_cakismasi", "Devam zorunluluğu olan dersinizin veya sınavınızın olduğu gün staj yapamazsınız (Staj Yönergesi md. 6). Başka günler seçin.")
        for ders in b.dersler:
            ortak = [ad.lower() for no, ad in GUNLER if no in ders["gunler"] and no in b.gunler]
            if not ders["ad"]:
                hata("dersler", "Günü işaretlenen dersin adını yazın.")
            elif not ders["gunler"]:
                hata("dersler", f"{ders['ad']} dersinin günlerini işaretleyin.")
            elif ders["devam"] and ortak:
                hata("dersler", f"{ders['ad']} dersinde devam zorunlu; {', '.join(ortak)} günü staj yapamazsınız.")

    if b.tc.startswith("99") and re.sub(r"[^a-zçğıöşü]", "", kucult(b.uyruk)) in ("tc", "türk", "türkiye"):
        hata("uyruk", "99 ile başlayan yabancı kimlik numarası için kendi uyruğunuzu yazın.")
    if b.dogum_tarihi and b.dogum_tarihi.year > bugun.year - 15:
        hata("dogum_tarihi", "Doğum tarihini kontrol edin.")

    for no in (1, 2):
        gun = getattr(b, f"onceki_gun_{no}")
        # Bu stajın önceki sonucu sistemdeyse gün sayısı ondan bellidir.
        onceki = b.ogrenci.basvurular.filter(staj_no=no, kabul_gun__isnull=False).exclude(pk=b.pk).last() if no == b.staj_no and not b.sonuclandi else None
        if onceki and (gun or 0) != onceki.toplam_kabul:
            hata(f"onceki_gun_{no}", f"Sistemde bu stajın kabul edilen günü {onceki.toplam_kabul}; bunu yazın.")
            continue
        if gun and gun > tam_staj:
            hata(f"onceki_gun_{no}", f"Bir staj {tam_staj} iş günüdür; kabul edilen gün bundan fazla olamaz.")
        elif gun and gun < tam_staj and no == b.staj_no:
            d.uyarilar[f"onceki_gun_{no}"].append(
                f"{b.get_staj_no_display()} stajının {gun} günü kabul edilmiş; başvuru kalan {ayar.staj_gunu} iş günü için.")
        elif gun == tam_staj and no == b.staj_no:
            d.uyarilar[f"onceki_gun_{no}"].append(f"{b.get_staj_no_display()} stajının tamamı zaten kabul edilmiş görünüyor.")

    # Madde 9 ve 10: kâğıtta modelin okuduğu, formda ise kesin olan alanlar.
    if b.calisan_sayisi == 0:
        hata("calisan_sayisi", "Çalışan sayısı sıfırdan büyük olmalı.")
    if b.muhendis_sayisi == 0:
        hata("muhendis_sayisi", "Staj yerinde en az bir mühendis bulunmalı.")
    elif b.muhendis_sayisi and b.calisan_sayisi and b.muhendis_sayisi > b.calisan_sayisi:
        hata("muhendis_sayisi", "Mühendis sayısı, çalışan sayısından fazla olamaz.")
    if b.muhendis_alanlari and len(re.findall(r"[^\W\d_]", b.muhendis_alanlari)) < 3:
        hata("muhendis_alanlari", "Mühendislerin alanını yazın (ör. Bilgisayar, Elektronik).")

    # Belgedeki kutusuna yazılamayacak değer, çıktı alınırken değil burada söylenir.
    yazilacak = {a: getattr(b, a) for a in (
        "firma", "faaliyet", "firma_telefon", "firma_faks", "firma_eposta",
        "yetkili_ad", "yetkili_unvan", "yetkili_eposta", "yetkili_telefon")}
    yazilacak["tc"] = f"{b.tc} / {b.uyruk}"
    yazilacak["iletisim"] = f"{b.iletisim_eposta} / {b.telefon}"
    yazilacak["ad"] = b.ogrenci.get_full_name()
    yazilacak["muhendis_alanlari"] = f"{b.muhendis_sayisi} ({b.muhendis_alanlari})"
    if b.donem_ici:
        yazilacak["firma_sgk_no"] = b.firma_sgk_no
    hucreler = DONEM_ICI_HUCRELER if b.donem_ici else HUCRELER
    kutular = [(alan, metin, hucreler[alan]) for alan, metin in yazilacak.items()]
    # Adres EK-3'e her zaman yazılır; EK-2'deki kutuya sığan adres orada da sorun çıkarmaz.
    ek2_alanlari = ["firma_adres"]
    if b.katki_istenebilir and b.devlet_katkisi:
        ek2_alanlari += ["telefon", "firma", "firma_sgk_no", "vergi_dairesi", "banka"]
        kutular += [("iletisim", b.iletisim_eposta, ek2.HUCRELER["eposta"]),
                    ("firma_faks", f"{b.firma_telefon} / {b.firma_faks}", ek2.HUCRELER["firma_telefon"])]
        if b.ucret_tutari is not None:
            kutular.append(("ucret_tutari", ek2.tutar_metni(b.ucret_tutari), ek2.HUCRELER["ucret_tutari"]))
    kutular += [(a, getattr(b, a), ek2.HUCRELER[a]) for a in ek2_alanlari]
    for alan, metin, kutu in kutular:
        if metin and (sorun := yazma_sorunu(metin, kutu)):
            alan = {"tc": "uyruk", "iletisim": "eposta" if b.eposta else "telefon", "ad": ""}.get(alan, alan)
            if alan not in d.hatalar:
                hata(alan, sorun)

    if b.baslama:
        _teslim_suresi(b, ayar, bugun, d)
        if b.cumartesi is not None and b.gunler:
            d.onerilen_bitis = bitis_oner(b.baslama, b.cumartesi, ayar, b.gunler)
        diger = b.ogrenci.basvurular.exclude(pk=b.pk).exclude(asama__in=(Basvuru.Asama.RET, Basvuru.Asama.IPTAL)).filter(baslama__isnull=False, bitis__isnull=False)
        for o in diger if b.bitis else ():
            if b.baslama <= o.bitis and o.baslama <= b.bitis:
                hata("baslama", f"Tarihler {o.get_staj_no_display()} başvurunuzla ({o.baslama:%d.%m.%Y}–{o.bitis:%d.%m.%Y}) çakışıyor.")

    if b.katki_istenebilir and b.devlet_katkisi:
        if b.ucret_tutari is not None and b.ucret_tutari <= 0:
            hata("ucret_tutari", "Ücret sıfırdan büyük olmalı.")
        if b.vergi_no and not vergi_no_gecerli(b.vergi_no):
            hata("vergi_no", "Vergi numarası geçerli değil; bir hanesi yanlış yazılmış olabilir.")
        if b.iban and not iban_gecerli(b.iban):
            hata("iban", "IBAN geçerli değil. TR ile başlar ve 26 karakterdir.")
    return d


def _teslim_suresi(b, ayar, bugun, d):
    """Belgenin hangi günler arasında yüklenebileceğini bulur; hiç yüklenemeyecekse hata verir."""
    n = ayar.en_az_gun_once
    gunler = b.gunler or (0, 1, 2, 3, 4)
    # Başvuru dönemi (1 Haziran – 15 Temmuz) yalnızca yaz stajı içindir.
    donem = None if b.donem_ici else ayar.donemler.get(b.baslama.year)
    d.yukleme_son = son_yukleme(b.baslama, ayar)
    if donem:
        d.yukleme_ilk = donem.basvuru_ilk
        d.yukleme_son = min(d.yukleme_son, donem.basvuru_son or d.yukleme_son)
    if d.yukleme_ilk and d.yukleme_son < d.yukleme_ilk:
        d.hatalar["baslama"].append(
            f"Başvurular {d.yukleme_ilk:%d.%m.%Y} günü açılıyor ve belge resmî tatiller hariç başlangıçtan en az {n} gün önce yükleniyor. "
            f"Staj en erken {en_erken_baslama(d.yukleme_ilk, ayar, gunler):%d.%m.%Y} günü başlayabilir.")
    elif d.yukleme_son < bugun and _duzeltme_mi(b):
        d.gec_yukleme = True
    elif d.yukleme_son < bugun:
        d.hatalar["baslama"].append(
            f"Bu staj için belge en geç {d.yukleme_son:%d.%m.%Y} günü yüklenmeliydi. " + (
                "Bu dönemin başvuruları kapandı." if donem and donem.basvuru_son and donem.basvuru_son < bugun
                else f"Bugün başvurursanız staj en erken {en_erken_baslama(bugun, ayar, gunler):%d.%m.%Y} günü başlayabilir."))


def _duzeltme_mi(b):
    """Süresinde belge yüklenmişse düzeltilmişi sonradan da yüklenir; komisyon karar verir (karar 5).

    Staj daha erkene alınırsa bu geçerli olmaz: yeni tarih için hiç zamanında belge verilmemiştir.
    Reddedilen başvurunun belgeleri de sayılmaz.
    """
    belgeler = b.belgeler.filter(tur=Belge.Tur.KABUL, baslama__lte=b.baslama)
    return (belgeler.filter(yukleme__gt=b.son_ret) if b.son_ret else belgeler).exists()


def gerekli_evrak(b):
    """[(ad, açıklama, indirme adresinin adı)]: başvurudaki seçimlere göre istenen belgeler."""
    liste = [
        (b.belge_adi, "İki nüsha. Firma yetkilisi kaşeleyip imzalar, siz de imzalarsınız.", "basvuru_ek1"),
        ("EK-3 listesi (Excel)", "Bilgilerinizle dolduruldu. İşletmenin vergi ve banka bilgileri yalnızca ücretli staj desteği istenecekse yazılır.", "basvuru_ek3"),
    ]
    if b.devlet_katkisi:
        liste.append(("EK-2 Staj Ücretlerine İşsizlik Fonu Katkısı Bilgi Formu",
                      "Bilgilerinizle dolduruldu; siz ve firma imzalar, başvuruda istenir. Staj bitince ücret dekontları mfstaj@balikesir.edu.tr adresine gönderilir.", "basvuru_ek2"))
    if b.donem_ici:
        liste.append((b.ders_belgesi_adi, "OBS'den alıp PDF olarak yükleyin; komisyon ders günlerinize bakar.", None))
    if b.yurt_disi:
        liste.append(("Yurt dışı sigortası", "Fakülte yurt dışı stajında sigorta yapmaz; kendiniz yaptırırsınız.", None))
    liste.append(("Staj defteri", "Staj bitince taranıp bu sisteme yüklenir.", None))
    liste.append(("Staj sicil fişi", "Firma doldurur; staj bitince kapalı zarfta teslim edilir.", None))
    return liste
