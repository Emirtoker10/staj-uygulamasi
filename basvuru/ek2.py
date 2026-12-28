"""EK-2 Staj Ücretlerine İşsizlik Fonu Katkısı Bilgi Formu (KDYS.FR.0298, revizyon 02).

Şablon, belgeler/ içindeki Word dosyasının PDF hâlidir; yalnızca tarih ve ücret yerindeki noktalar silinmiştir.
"""
from .ek1 import SABLON as EK1_SABLON
from .ek1 import doldur
from .models import Sablon
from .pdf import sirayla
from .sablon import oku

SABLON = EK1_SABLON.with_name("EK-2_KDYS.FR.0298.pdf")

# (x0, y0, x1, y1), PDF noktası.
HUCRELER = {
    "ust_tarihler": (388, 107.5, 487, 120), "ad": (218, 219.4, 541, 231.6), "tc": (218, 231.8, 541, 244.0),
    "dogum_tarihi": (218, 244.2, 541, 261.6), "ogrenci_no": (218, 261.8, 541, 274.0), "bolum": (218, 274.2, 541, 286.4),
    "telefon": (218, 286.6, 318, 298.8), "eposta": (349, 286.6, 541, 298.8),
    "vergi_no": (253, 410.5, 541.5, 436.6), "firma_sgk_no": (253, 437, 541.5, 463.3),
    "vergi_dairesi": (253, 463.7, 541.5, 489.9), "firma": (253, 490.3, 541.5, 516.4),
    "calisan_sayisi": (253, 516.8, 541.5, 543.1), "firma_telefon": (253, 543.5, 541.5, 569.7),
    "firma_adres": (253, 570.1, 541.5, 596.2), "banka": (253, 596.6, 541.5, 622.9),
    "iban": (269, 623.3, 541.5, 649.5), "ucret_tutari": (372, 649.9, 436.5, 676.2),
    "tarihler": (253, 676.6, 541.5, 702.8), "staj_gunu": (253, 703.2, 541.5, 729.5),
}


def tutar_metni(tutar):
    return f"{tutar:,.2f}".translate(str.maketrans(",.", ".,"))


def degerler(b, staj_gunu):
    """Forma yazılacak metinler. İmza, kaşe ve imza tarihleri elle atılır."""
    iban = b.iban[2:]  # "TR" formda basılı
    return {
        "ust_tarihler": f"{b.baslama:%d.%m.%Y}-{b.bitis:%d.%m.%Y}", "ad": b.ogrenci.get_full_name(), "tc": b.tc,
        "dogum_tarihi": f"{b.dogum_tarihi:%d.%m.%Y}", "ogrenci_no": b.ogrenci.ogrenci_no, "bolum": b.ogrenci.bolum.ad,
        "telefon": b.telefon, "eposta": b.iletisim_eposta, "vergi_no": b.vergi_no, "firma_sgk_no": b.firma_sgk_no,
        "vergi_dairesi": b.vergi_dairesi, "firma": b.firma, "calisan_sayisi": str(b.calisan_sayisi),
        "firma_telefon": f"{b.firma_telefon} / {b.firma_faks or '-'}", "firma_adres": b.firma_adres, "banka": b.banka,
        "iban": " ".join([iban[:2], *(iban[i:i + 4] for i in range(2, len(iban), 4))]),
        "ucret_tutari": tutar_metni(b.ucret_tutari), "tarihler": f"{b.baslama:%d.%m.%Y} - {b.bitis:%d.%m.%Y}",
        "staj_gunu": str(staj_gunu),
    }


@sirayla
def ek2_uret(b, staj_gunu):
    return doldur(oku(Sablon.Tur.EK2, SABLON), {HUCRELER[a]: m for a, m in degerler(b, staj_gunu).items()}, "EK-2 (KDYS.FR.0298)")
