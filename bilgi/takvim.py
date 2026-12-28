"""Bilgi sayfasındaki tarihler. Kural motorunun kullandığı kayıtlardan gelir, elle yazılmaz."""
from datetime import date, timedelta

from basvuru.defter import TESLIM_GUNU
from denetim.models import StajDonemi, Tatil, Yariyil


def yaz_donemi(bugun):
    return StajDonemi.objects.filter(bitis__gte=bugun).order_by("yil").first()


def defter_teslimleri(bugun):
    """[(yarıyıl, ilk gün, son gün)]: teslim süresi bitmemiş yarıyıllar."""
    return [(y, y.baslangic, y.baslangic + timedelta(TESLIM_GUNU - 1)) for y in
            Yariyil.objects.filter(baslangic__gt=bugun - timedelta(TESLIM_GUNU)).order_by("baslangic")]


def tatiller(bugun):
    """Önümüzdeki bir yılın tatilleri: [(gün, tatil)]."""
    sonuc = []
    for t in Tatil.objects.all():
        for yil in (t.yil,) if t.yil else (bugun.year, bugun.year + 1):
            try:
                gun = date(yil, t.ay, t.gun)
            except ValueError:  # her yıl tekrarlanan 29 Şubat
                continue
            if bugun <= gun < bugun + timedelta(365):
                sonuc.append((gun, t))
    return sorted(sonuc, key=lambda s: (s[0], s[1].pk))
