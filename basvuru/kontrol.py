"""Başvurunun alan alan denetimi. EK-1 kuralları denetim/motor.py'den gelir, burada tekrarlanmaz."""
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

from denetim.motor import Alanlar, Durum, bitis_oner, denetle, kucult

from .ek1 import yazma_sorunu

ZORUNLU = [
    "tc", "uyruk", "dogum_tarihi", "telefon", "firma", "faaliyet", "firma_adres", "firma_telefon", "firma_eposta",
    "calisan_sayisi", "muhendis_sayisi", "muhendis_alanlari", "yurt_disi", "baslama", "bitis", "cumartesi",
    "yaz_ogretimi", "yetkili_ad", "yetkili_unvan", "yetkili_eposta", "yetkili_telefon", "ucret",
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


def _alanlar(b, ayar):
    eh = {True: "E", False: "H", None: ""}
    tarih = lambda t: f"{t:%d.%m.%Y}" if t else ""
    return Alanlar(
        ogrenci_no=b.ogrenci.ogrenci_no or "", ad=b.ogrenci.get_full_name(), tc=f"{b.tc} / {b.uyruk}",
        eposta=b.ogrenci.email, telefon=b.telefon, firma=b.firma, faaliyet=b.faaliyet,
        firma_telefon=b.firma_telefon, firma_eposta=b.firma_eposta, yurt_disi=eh[b.yurt_disi],
        baslama=tarih(b.baslama), bitis=tarih(b.bitis), cumartesi=eh[b.cumartesi], ucret=eh[b.ucret],
        tur=f"{b.get_staj_no_display()} / {ayar.staj_gunu} iş günü",
        yetkili_ad=b.yetkili_ad, yetkili_unvan=b.yetkili_unvan, yetkili_eposta=b.yetkili_eposta,
        yetkili_telefon=b.yetkili_telefon, yaz_ogretimi_aliyor=b.yaz_ogretimi,
    )


def denetle_basvuru(b, ayar, bugun):
    d = Denetim(staj_gunu=ayar.staj_gunu)
    hata = lambda alan, mesaj: d.hatalar[alan].append(mesaj)

    zorunlu = list(ZORUNLU)
    if b.katki_istenebilir:
        zorunlu.append("devlet_katkisi")
        if b.devlet_katkisi:
            zorunlu += b.KATKI_ALANLARI
    bos = {a for a in zorunlu if getattr(b, a) in (None, "")}
    for alan in zorunlu:
        if alan in bos:
            hata(alan, "Bu alan zorunlu.")

    sonuclar = denetle(_alanlar(b, ayar), ayar, bugun)
    for madde in (1, 2):
        if sonuclar[madde].durum != Durum.DOGRU:
            hata("", sonuclar[madde].gerekce + " Bilgilerim sayfasından düzeltin.")
    for madde, alan in MADDE_ALANI.items():
        tarih_eksik = madde in (12, 26) and {"baslama", "bitis"} & bos
        if alan in bos or tarih_eksik or (madde == 26 and "bitis" in d.hatalar):
            continue
        s = sonuclar[madde]
        if s.durum == Durum.YANLIS:
            hata(alan, s.gerekce)
        elif s.durum == Durum.EMIN_DEGIL:
            d.uyarilar[alan].append(s.gerekce)
        d.uyarilar[alan] += s.uyarilar

    if b.tc.startswith("99") and re.sub(r"[^a-zçğıöşü]", "", kucult(b.uyruk)) in ("tc", "türk", "türkiye"):
        hata("uyruk", "99 ile başlayan yabancı kimlik numarası için kendi uyruğunuzu yazın.")
    if b.dogum_tarihi and b.dogum_tarihi.year > bugun.year - 15:
        hata("dogum_tarihi", "Doğum tarihini kontrol edin.")

    # Madde 9 ve 10: kâğıtta modelin okuduğu, formda ise kesin olan alanlar.
    if b.calisan_sayisi == 0:
        hata("calisan_sayisi", "Çalışan sayısı sıfırdan büyük olmalı.")
    if b.muhendis_sayisi == 0:
        hata("muhendis_sayisi", "Staj yerinde en az bir mühendis bulunmalı.")
    elif b.muhendis_sayisi and b.calisan_sayisi and b.muhendis_sayisi > b.calisan_sayisi:
        hata("muhendis_sayisi", "Mühendis sayısı, çalışan sayısından fazla olamaz.")
    if b.muhendis_alanlari and len(re.findall(r"[^\W\d_]", b.muhendis_alanlari)) < 3:
        hata("muhendis_alanlari", "Mühendislerin alanını yazın (ör. Bilgisayar, Elektronik).")

    # EK-1 kutusuna yazılamayacak değer, çıktı alınırken değil burada söylenir.
    yazilacak = {a: getattr(b, a) for a in (
        "onceki_staj", "firma", "faaliyet", "firma_telefon", "firma_faks", "firma_eposta",
        "yetkili_ad", "yetkili_unvan", "yetkili_eposta", "yetkili_telefon")}
    yazilacak["tc"] = f"{b.tc} / {b.uyruk}"
    yazilacak["iletisim"] = f"{b.ogrenci.email} / {b.telefon}"
    yazilacak["ad"] = b.ogrenci.get_full_name()
    yazilacak["muhendis_alanlari"] = f"{b.muhendis_sayisi} ({b.muhendis_alanlari})"
    for alan, metin in yazilacak.items():
        if metin and (sorun := yazma_sorunu(alan, metin)):
            alan = {"tc": "uyruk", "iletisim": "telefon", "ad": ""}.get(alan, alan)
            if alan not in d.hatalar:
                hata(alan, sorun)

    if b.baslama:
        _teslim_suresi(b, ayar, bugun, d)
        if b.cumartesi is not None:
            d.onerilen_bitis = bitis_oner(b.baslama, b.cumartesi, ayar)
        diger = b.ogrenci.basvurular.exclude(pk=b.pk).filter(baslama__isnull=False, bitis__isnull=False)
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
    donem = ayar.donemler.get(b.baslama.year)
    d.yukleme_son = b.baslama - timedelta(n)
    if donem:
        d.yukleme_ilk = donem.basvuru_ilk
        d.yukleme_son = min(d.yukleme_son, donem.basvuru_son or d.yukleme_son)
    if d.yukleme_ilk and d.yukleme_son < d.yukleme_ilk:
        d.hatalar["baslama"].append(
            f"Başvurular {d.yukleme_ilk:%d.%m.%Y} günü açılıyor ve belge başlangıçtan en az {n} gün önce yükleniyor. "
            f"Staj en erken {d.yukleme_ilk + timedelta(n):%d.%m.%Y} günü başlayabilir.")
    elif d.yukleme_son < bugun:
        d.hatalar["baslama"].append(
            f"Bu staj için belge en geç {d.yukleme_son:%d.%m.%Y} günü yüklenmeliydi. " + (
                "Bu dönemin başvuruları kapandı." if donem and donem.basvuru_son and donem.basvuru_son < bugun
                else f"Bugün başvurursanız staj en erken {bugun + timedelta(n):%d.%m.%Y} günü başlayabilir."))


def gerekli_evrak(b):
    """[(ad, açıklama)]: başvurudaki seçimlere göre istenen belgeler."""
    liste = [
        ("EK-1 Zorunlu Staj Kabul Formu", "İki nüsha. Firma yetkilisi kaşeleyip imzalar, siz de imzalarsınız."),
        ("EK-3 bilgileri", "Bu formda alındı; ayrıca doldurmanız gerekmez."),
    ]
    if b.devlet_katkisi:
        liste.append(("EK-2 Staj Ücretlerine İşsizlik Fonu Katkısı Bilgi Formu",
                      "Siz ve firma imzalar. Staj bitince ücret dekontlarıyla mfstaj@balikesir.edu.tr adresine gönderilir."))
    if b.yurt_disi:
        liste.append(("Yurt dışı sigortası", "Fakülte yurt dışı stajında sigorta yapmaz; kendiniz yaptırırsınız."))
    liste.append(("Staj defteri ve kapalı zarfta staj sicil fişi", "Staj bitince teslim edilir."))
    return liste
