"""Yüklenen şablonun yerleşimi, kodun yazdığı hücrelere uyuyor mu? Uymazsa belge sessizce bozulurdu."""
from io import BytesIO

import pymupdf
from django.core.exceptions import ValidationError
from openpyxl import load_workbook

from . import ek1, ek2, ek3
from .models import Sablon
from .pdf import sirayla

PDFLER = {
    Sablon.Tur.EK1: (ek1.SABLON, ek1.HUCRELER),
    Sablon.Tur.DONEM_ICI: (ek1.DONEM_ICI_SABLON, ek1.DONEM_ICI_HUCRELER),
    Sablon.Tur.EK2: (ek2.SABLON, ek2.HUCRELER),
}
YERLESIM = " Yerleşimi değişen form için koddaki hücre konumları da güncellenmeli."
EN_AZ_ORTAK = 0.9  # sözcüklerin bu kadarı eski yerinde olmalı; revizyon no ve tarihi değişebilir


@sirayla
def sablonu_denetle(tur, icerik):
    try:
        (_excel if tur == Sablon.Tur.EK3 else _pdf)(tur, icerik)
    except ValidationError:
        raise
    except Exception:  # bozuk dosyada kitaplıklar çok farklı hatalar verebiliyor
        raise ValidationError("Dosya açılamadı. EK-3 için Excel (.xlsx), diğerleri için PDF yükleyin.") from None


def _pdf(tur, icerik):
    yol, hucreler = PDFLER[tur]
    with pymupdf.open(yol) as eski, pymupdf.open(stream=icerik, filetype="pdf") as yeni:
        if len(yeni) != 1:
            raise ValidationError("Şablon tek sayfa olmalı.")
        if any(abs(x - y) > 2 for x, y in zip(eski[0].rect, yeni[0].rect)):
            raise ValidationError("Sayfa boyutu şimdiki şablondan farklı." + YERLESIM)
        eskiler, yeniler = eski[0].get_text("words"), yeni[0].get_text("words")
    ortak = sum(any(s[4] == e[4] and abs(s[0] - e[0]) < 3 and abs(s[1] - e[1]) < 3 for s in yeniler) for e in eskiler)
    if ortak < EN_AZ_ORTAK * len(eskiler):
        raise ValidationError("Formun yerleşimi şimdiki şablondan farklı." + YERLESIM)
    ici = lambda sozcukler, h: {s[4] for s in sozcukler if pymupdf.Rect(h).contains(pymupdf.Point((s[0] + s[2]) / 2, (s[1] + s[3]) / 2))}
    dolu = [ad for ad, h in hucreler.items() if ici(yeniler, h) - ici(eskiler, h)]
    if dolu:
        raise ValidationError(f"Boş form yükleyin; şu alanlar dolu: {', '.join(dolu)}.")


def _excel(tur, icerik):
    eski, yeni = load_workbook(ek3.SABLON).active, load_workbook(BytesIO(icerik)).active
    baslik = lambda s: [" ".join(str(h.value or "").split()) for h in s[ek3.ILK_SATIR - 1][:21]]
    if baslik(eski) != baslik(yeni):
        raise ValidationError("Sütun başlıkları şimdiki listeden farklı." + YERLESIM)
    if any(h.value not in (None, "") for satir in yeni.iter_rows(min_row=ek3.ILK_SATIR) for h in satir):
        raise ValidationError("Boş liste yükleyin; başlığın altında dolu satır var.")
