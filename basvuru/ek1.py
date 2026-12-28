"""Başvurudaki bilgileri boş resmî kabul formunun üzerine yazar.

Yaz stajında EK-1 (KDYS.FR.0296, revizyon 01), dönem içi stajda KDYS.FR.0400 (revizyon 00) kullanılır.

Şablon yenilenirse sablonlar/ içindeki PDF ile aşağıdaki hücre konumları birlikte güncellenir.
"""
from functools import cache
from pathlib import Path

import pymupdf

from .models import Sablon
from .pdf import sirayla
from .sablon import oku

SABLON = Path(__file__).parent / "sablonlar" / "EK-1_KDYS.FR.0296.pdf"
EN_BUYUK, EN_KUCUK = 10, 6  # punto

# Hücrelerin iç sınırları (x0, y0, x1, y1), PDF noktası.
HUCRELER = {
    "tc": (157.5, 233.2, 278.1, 247.9), "ad": (157.5, 247.9, 278.1, 262.6),
    "dogum_tarihi": (157.5, 262.6, 278.1, 286.1), "ogrenci_no": (157.5, 286.1, 278.1, 300.9),
    "onceki_staj": (398.6, 233.2, 559.7, 286.1), "iletisim": (398.6, 286.1, 559.7, 300.9),
    "firma": (141.6, 312.9, 260.7, 331.7), "faaliyet": (141.6, 331.7, 260.7, 346.5),
    "firma_telefon": (141.6, 346.5, 260.7, 361.1), "firma_faks": (141.6, 361.1, 260.7, 375.9),
    "firma_eposta": (141.6, 375.9, 260.7, 390.5), "calisan_sayisi": (141.6, 390.5, 260.7, 405.3),
    "muhendis_alanlari": (141.6, 405.3, 260.7, 428.8), "yurt_disi": (432.3, 312.9, 559.9, 331.7),
    "baslama": (432.3, 331.7, 559.9, 346.5), "bitis": (432.3, 346.5, 559.9, 361.1),
    "tur": (432.3, 361.1, 559.9, 390.5), "cumartesi": (432.3, 390.5, 559.9, 405.3),
    "ucret": (432.3, 405.3, 559.9, 428.8), "yetkili_ad": (120.4, 440.7, 559.9, 455.5),
    "yetkili_unvan": (120.4, 455.5, 382.6, 470.1), "yetkili_eposta": (120.4, 470.1, 382.6, 484.9),
    "yetkili_telefon": (120.4, 484.9, 382.6, 499.6),
}
BOLUM_BOSLUGU = (50, 162, 161, 173)  # "……… Mühendisliği Bölümünde"

DONEM_ICI_SABLON = SABLON.with_name("KDYS.FR.0400.pdf")
DONEM_ICI_HUCRELER = {
    "tc": (153.3, 182.4, 283.0, 210.5), "ogrenci_no": (412.8, 182.4, 563.9, 210.5),
    "ad": (153.3, 210.5, 283.0, 234.0), "onceki_staj": (412.8, 210.5, 563.9, 234.0),
    "dogum_tarihi": (153.3, 234.0, 283.0, 257.6), "iletisim": (412.8, 234.0, 563.9, 257.6),
    "firma": (130.5, 269.5, 258.7, 304.6), "yurt_disi": (432.5, 269.5, 563.9, 304.6),
    "firma_sgk_no": (130.5, 304.6, 258.7, 319.2), "baslama": (432.5, 304.6, 563.9, 319.2),
    "faaliyet": (130.5, 319.2, 258.7, 334.0), "bitis": (432.5, 319.2, 563.9, 334.0),
    "firma_telefon": (130.5, 334.0, 258.7, 348.6), "cumartesi": (432.5, 334.0, 563.9, 348.6),
    "firma_faks": (130.5, 348.6, 258.7, 363.4), "tur": (432.5, 348.6, 563.9, 378.0),
    "firma_eposta": (130.5, 363.4, 258.7, 378.0), "calisan_sayisi": (130.5, 378.0, 258.7, 392.8),
    "ucret": (432.5, 378.0, 563.9, 392.8), "muhendis_alanlari": (130.5, 392.8, 563.9, 416.4),
    "yetkili_ad": (111.5, 430.5, 563.9, 445.3), "yetkili_unvan": (111.5, 445.3, 387.7, 460.0),
    "yetkili_eposta": (111.5, 460.0, 387.7, 474.7), "yetkili_telefon": (111.5, 474.7, 387.7, 489.5),
}
DONEM_ICI_BOLUM_BOSLUGU = (42, 124, 154, 135)
GUN_KISALTMALARI = ["Pzt", "Sal", "Çar", "Per", "Cum"]


@cache
def _font():
    return pymupdf.Font("tiro")  # PyMuPDF ile gelen, Türkçe harfli Times


def tur_metni(b, staj_gunu):
    metin = f"{b.get_staj_no_display()} / {staj_gunu} iş günü"
    if b.donem_ici:
        gunler = [GUN_KISALTMALARI[g] for g in b.gunler] + ["Cmt"] * bool(b.cumartesi)
        metin += f" ({', '.join(gunler)})"
    return metin


def degerler(b, staj_gunu):
    """Formun hücrelerine yazılacak metinler. Onay tarihi ve imzalar elle atılır."""
    tarih = lambda t: f"{t:%d.%m.%Y}"
    eh = lambda v: "E" if v else "H"
    sonuc = {
        "tc": f"{b.tc} / {b.uyruk}", "ad": b.ogrenci.get_full_name(), "dogum_tarihi": tarih(b.dogum_tarihi),
        "ogrenci_no": b.ogrenci.ogrenci_no, "onceki_staj": b.onceki_staj or "-",
        "iletisim": f"{b.iletisim_eposta} / {b.telefon}", "firma": b.firma, "faaliyet": b.faaliyet,
        "firma_telefon": b.firma_telefon, "firma_faks": b.firma_faks or "-", "firma_eposta": b.firma_eposta,
        "calisan_sayisi": str(b.calisan_sayisi), "muhendis_alanlari": f"{b.muhendis_sayisi} ({b.muhendis_alanlari})",
        "yurt_disi": eh(b.yurt_disi), "baslama": tarih(b.baslama), "bitis": tarih(b.bitis),
        "tur": tur_metni(b, staj_gunu), "cumartesi": eh(b.cumartesi), "ucret": eh(b.ucret),
        "yetkili_ad": b.yetkili_ad, "yetkili_unvan": b.yetkili_unvan, "yetkili_eposta": b.yetkili_eposta,
        "yetkili_telefon": b.yetkili_telefon,
    }
    if b.donem_ici:
        sonuc["firma_sgk_no"] = b.firma_sgk_no or "-"
    return sonuc


def _yerlestir(metin, hucre):
    """Metnin sığdığı en büyük puntoyu ve satırlarını bulur; sığmıyorsa None."""
    x0, y0, x1, y1 = hucre
    genislik = x1 - x0 - 7
    for boyut in (EN_BUYUK - i / 4 for i in range((EN_BUYUK - EN_KUCUK) * 4 + 1)):
        satirlar = []
        for sozcuk in metin.split():
            uzun = f"{satirlar[-1]} {sozcuk}" if satirlar else sozcuk
            if satirlar and _font().text_length(uzun, boyut) <= genislik:
                satirlar[-1] = uzun
            else:
                satirlar.append(sozcuk)
        if len(satirlar) * boyut * 1.1 <= y1 - y0 - 0.5 and all(
                _font().text_length(s, boyut) <= genislik for s in satirlar):
            return boyut, satirlar
    return None


def yazma_sorunu(metin, hucre):
    """Değer belgedeki kutusuna yazılamıyorsa nedenini, yazılabiliyorsa None döndürür."""
    if any(not _font().has_glyph(ord(c)) for c in "".join(metin.split())):
        return "Belgeye yazılamayan bir karakter var; Latin harfleri kullanın."
    if _yerlestir(metin, hucre) is None:
        return "Belgedeki kutuya sığmıyor; kısaltarak yazın."
    return None


def doldur(sablon, metinler, baslik):
    """Tek sayfalık boş forma (PDF baytları) {hücre: metin} yazar, PDF baytlarını döndürür."""
    with pymupdf.open(stream=sablon, filetype="pdf") as belge:
        sayfa = belge[0]
        yazi = pymupdf.TextWriter(sayfa.rect)
        for hucre, metin in metinler.items():
            boyut, satirlar = _yerlestir(metin, hucre)
            aralik = boyut * 1.1
            y = (hucre[1] + hucre[3] - aralik * len(satirlar)) / 2 + boyut * 0.86
            for satir in satirlar:
                yazi.append((hucre[0] + 4, y), satir, _font(), boyut)
                y += aralik
        yazi.write_text(sayfa)
        belge.set_metadata({"title": baslik, "producer": "Staj Uygulaması"})
        belge.subset_fonts()
        return belge.tobytes(garbage=3, deflate=True)


@sirayla
def ek1_uret(b, staj_gunu):
    """Doldurulmuş kabul formunu PDF baytları olarak döndürür."""
    sablon, hucreler, bolum_boslugu = (
        (oku(Sablon.Tur.DONEM_ICI, DONEM_ICI_SABLON), DONEM_ICI_HUCRELER, DONEM_ICI_BOLUM_BOSLUGU) if b.donem_ici
        else (oku(Sablon.Tur.EK1, SABLON), HUCRELER, BOLUM_BOSLUGU))
    metinler = {hucreler[a]: m for a, m in degerler(b, staj_gunu).items()}
    ad, ek, _ = b.ogrenci.bolum.ad.partition(" Mühendisliği")
    if ek:
        metinler[bolum_boslugu] = ad
    return doldur(sablon, metinler, b.belge_adi)
