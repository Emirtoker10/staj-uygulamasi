"""Başvurudaki bilgileri boş resmî EK-1 formunun (KDYS.FR.0296, revizyon 01) üzerine yazar.

Şablon yenilenirse sablonlar/ içindeki PDF ile aşağıdaki hücre konumları birlikte güncellenir.
"""
from functools import cache
from pathlib import Path

import pymupdf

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


@cache
def _font():
    return pymupdf.Font("tiro")  # PyMuPDF ile gelen, Türkçe harfli Times


def degerler(b, staj_gunu):
    """Formun hücrelerine yazılacak metinler. Onay tarihi ve imzalar elle atılır."""
    tarih = lambda t: f"{t:%d.%m.%Y}"
    eh = lambda v: "E" if v else "H"
    return {
        "tc": f"{b.tc} / {b.uyruk}", "ad": b.ogrenci.get_full_name(), "dogum_tarihi": tarih(b.dogum_tarihi),
        "ogrenci_no": b.ogrenci.ogrenci_no, "onceki_staj": b.onceki_staj or "-",
        "iletisim": f"{b.ogrenci.email} / {b.telefon}", "firma": b.firma, "faaliyet": b.faaliyet,
        "firma_telefon": b.firma_telefon, "firma_faks": b.firma_faks or "-", "firma_eposta": b.firma_eposta,
        "calisan_sayisi": str(b.calisan_sayisi), "muhendis_alanlari": f"{b.muhendis_sayisi} ({b.muhendis_alanlari})",
        "yurt_disi": eh(b.yurt_disi), "baslama": tarih(b.baslama), "bitis": tarih(b.bitis),
        "tur": f"{b.get_staj_no_display()} / {staj_gunu} iş günü", "cumartesi": eh(b.cumartesi), "ucret": eh(b.ucret),
        "yetkili_ad": b.yetkili_ad, "yetkili_unvan": b.yetkili_unvan, "yetkili_eposta": b.yetkili_eposta,
        "yetkili_telefon": b.yetkili_telefon,
    }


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


def yazma_sorunu(alan, metin):
    """Değer EK-1'deki kutusuna yazılamıyorsa nedenini, yazılabiliyorsa None döndürür."""
    if any(not _font().has_glyph(ord(c)) for c in "".join(metin.split())):
        return "EK-1 çıktısına yazılamayan bir karakter var; Latin harfleri kullanın."
    if _yerlestir(metin, HUCRELER[alan]) is None:
        return "EK-1'deki kutuya sığmıyor; kısaltarak yazın."
    return None


def ek1_uret(b, staj_gunu):
    """Doldurulmuş formu PDF baytları olarak döndürür."""
    with pymupdf.open(SABLON) as belge:
        sayfa = belge[0]
        yazi = pymupdf.TextWriter(sayfa.rect)
        metinler = {HUCRELER[a]: m for a, m in degerler(b, staj_gunu).items()}
        ad, ek, _ = b.ogrenci.bolum.ad.partition(" Mühendisliği")
        if ek:
            metinler[BOLUM_BOSLUGU] = ad
        for hucre, metin in metinler.items():
            boyut, satirlar = _yerlestir(metin, hucre)
            aralik = boyut * 1.1
            y = (hucre[1] + hucre[3] - aralik * len(satirlar)) / 2 + boyut * 0.86
            for satir in satirlar:
                yazi.append((hucre[0] + 4, y), satir, _font(), boyut)
                y += aralik
        yazi.write_text(sayfa)
        belge.set_metadata({"title": "EK-1 Zorunlu Staj Kabul Formu", "producer": "Staj Uygulaması"})
        belge.subset_fonts()
        return belge.tobytes(garbage=3, deflate=True)
