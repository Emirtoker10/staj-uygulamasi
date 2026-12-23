from .models import DenetimAyari, StajDonemi, Tatil
from .motor import Ayar, Donem


def ayari_yukle(bolum):
    """Yönetim panelindeki değerleri kural motorunun beklediği biçime çevirir."""
    d = DenetimAyari.objects.filter(bolum=bolum).first() or DenetimAyari(bolum=bolum)
    return Ayar(
        bolum_kodu=bolum.ogrenci_no_kodu,
        ilk_ogrenci_yili=bolum.ilk_ogrenci_yili,
        staj_gunu=d.staj_gunu,
        en_az_gun_once=d.en_az_gun_once,
        donemler={s.yil: Donem(
            s.baslangic, s.bitis, s.bitis_kesin,
            (s.yaz_ogretimi_baslangic, s.yaz_ogretimi_bitis) if s.yaz_ogretimi_baslangic else None,
            s.basvuru_ilk, s.basvuru_son,
        ) for s in StajDonemi.objects.all()},
        tatiller=frozenset(Tatil.objects.filter(yarim_gun=False).values_list("yil", "ay", "gun")),
    )


def buro_epostasi(bolum):
    return DenetimAyari.objects.filter(bolum=bolum).values_list("buro_eposta", flat=True).first() or ""
