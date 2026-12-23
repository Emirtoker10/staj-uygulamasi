"""EK-3 listesi (Excel): öğrencinin tek satırı ya da büroya giden toplu liste. Boş liste sablonlar/EK-3.xlsx'tir."""
from copy import copy
from io import BytesIO
from math import ceil

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Side
from openpyxl.utils import get_column_letter

from .ek1 import SABLON as EK1_SABLON
from .models import Sablon
from .sablon import oku

SABLON = EK1_SABLON.with_name("EK-3.xlsx")
ILK_SATIR = 3
_CIZGI = Side(style="thin")


def satir(b, staj_gunu, sira=1):
    """A–U sütunları. Vergi ve banka bilgileri yalnızca devlet katkısı istenecekse doludur."""
    kimlik = b.tc if b.tc[:2] != "99" else f"{b.uyruk} {b.tc}"
    return [
        sira, b.ogrenci.get_full_name(), kimlik, b.ogrenci.bolum.ad, b.ogrenci.ogrenci_no, b.telefon, b.dogum_tarihi,
        "Dahil" if b.cumartesi else "Değil", b.baslama, b.bitis, staj_gunu, b.iletisim_eposta, b.get_staj_no_display(),
        b.firma, b.firma_adres, b.calisan_sayisi, f"{b.yetkili_ad} {b.yetkili_telefon}",
        b.vergi_no, b.vergi_dairesi, b.banka, b.iban,
    ]


def _genislik(sayfa, sutun):
    """Sütunun karakter cinsinden genişliği; dosyada aynı genişlikteki sütunlar tek kayıttır."""
    for olcu in sayfa.column_dimensions.values():
        if olcu.min and olcu.min <= sutun <= olcu.max:
            return olcu.width
    return sayfa.column_dimensions[get_column_letter(sutun)].width


def ek3_uret(b, staj_gunu):
    return liste_uret([(b, staj_gunu)])


def liste_uret(kayitlar):
    """[(başvuru, staj günü)] için sıra numaralı tek liste."""
    kitap = load_workbook(BytesIO(oku(Sablon.Tur.EK3, SABLON)), rich_text=True)
    sayfa = kitap.active
    for sira, (b, staj_gunu) in enumerate(kayitlar, 1):
        _satir_yaz(sayfa, ILK_SATIR + sira - 1, satir(b, staj_gunu, sira))
    kitap.properties.creator = kitap.properties.lastModifiedBy = "Staj Uygulaması"
    cikti = BytesIO()
    kitap.save(cikti)
    return cikti.getvalue()


def _satir_yaz(sayfa, no, degerler):
    satir_sayisi = 1
    for sutun, deger in enumerate(degerler, 1):
        hucre = sayfa.cell(no, sutun)
        hucre.font = copy(sayfa.cell(no, 1).font)  # şablonun ilk e-posta hücresi bağlantı biçimindedir
        hucre.value = deger
        if isinstance(deger, str):
            hucre.data_type = "s"  # "=" ile başlayan metin formül olmasın
            hucre.number_format = "@"
        elif hasattr(deger, "year"):
            hucre.number_format = "dd.mm.yyyy"
        # Excel satırı kendiliğinden yükseltmez; uzun metin kesilmesin.
        genislik = _genislik(sayfa, sutun) * 0.8
        satir_sayisi = max(satir_sayisi, ceil(len(str(deger)) / genislik) if isinstance(deger, str) else 1)
        hucre.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        hucre.border = Border(left=_CIZGI, right=_CIZGI, top=_CIZGI, bottom=_CIZGI)
    sayfa.row_dimensions[no].height = 16 * satir_sayisi + 4
