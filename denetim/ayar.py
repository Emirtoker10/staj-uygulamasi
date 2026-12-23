from .models import DenetimAyari, StajDonemi, Tatil
from .motor import Ayar, Donem


def ayari_yukle(bolum):
    """Yönetim panelindeki değerleri kural motorunun beklediği biçime çevirir."""
    d = DenetimAyari.objects.filter(bolum=bolum).first() or DenetimAyari(bolum=bolum)
    tatiller = {True: set(), False: set()}
    for t in Tatil.objects.all():
        tatiller[t.yarim_gun].add((t.yil, t.ay, t.gun))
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
        tatiller=frozenset(tatiller[False]),
        yarim_gunler=frozenset(tatiller[True]),
    )
