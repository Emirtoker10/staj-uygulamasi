"""Boş resmî formlar: yönetici yenisini yüklediyse o, yüklemediyse sablonlar/ klasöründeki kullanılır."""
from .models import Sablon


def oku(tur, varsayilan):
    kayit = Sablon.objects.filter(tur=tur).first()
    if kayit is None:
        return varsayilan.read_bytes()
    with kayit.dosya.open() as dosya:
        return dosya.read()
