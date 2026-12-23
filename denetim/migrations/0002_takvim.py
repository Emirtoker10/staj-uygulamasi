"""Takvim, belgeler/denetim_kurallari.html içindeki akademik takvim ve bayram tablolarındandır."""
from datetime import date, timedelta

from django.db import migrations

DONEMLER = [
    # yıl, ilk gün, son gün, son gün kesin mi, yaz öğretimi (sınavlar dahil)
    (2023, date(2023, 7, 8), date(2023, 10, 1), True, None),
    (2024, date(2024, 6, 15), date(2024, 9, 8), True, None),
    (2025, date(2025, 6, 21), date(2025, 9, 21), True, None),
    (2026, date(2026, 7, 15), date(2026, 9, 13), True, (date(2026, 7, 27), date(2026, 9, 2))),
    # 2027-28 takvimi yayımlanmadı; 31 Ağustos'u aşan stajlara komisyon bakar.
    (2027, date(2027, 7, 3), date(2027, 8, 31), False, (date(2027, 7, 19), date(2027, 8, 20))),
]
HER_YIL = [
    ("Yılbaşı", 1, 1, False), ("Ulusal Egemenlik ve Çocuk Bayramı", 23, 4, False),
    ("Emek ve Dayanışma Günü", 1, 5, False), ("Atatürk'ü Anma, Gençlik ve Spor Bayramı", 19, 5, False),
    ("Demokrasi ve Millî Birlik Günü", 15, 7, False), ("Zafer Bayramı", 30, 8, False),
    ("Cumhuriyet Bayramı arifesi", 28, 10, True), ("Cumhuriyet Bayramı", 29, 10, False),
]
KURBAN_AREFE = [date(2023, 6, 27), date(2024, 6, 15), date(2025, 6, 5), date(2026, 5, 26), date(2027, 5, 15)]


def ekle(apps, schema_editor):
    Donem, Tatil = apps.get_model("denetim", "StajDonemi"), apps.get_model("denetim", "Tatil")
    for yil, ilk, son, kesin, yaz in DONEMLER:
        Donem.objects.create(yil=yil, baslangic=ilk, bitis=son, bitis_kesin=kesin,
                             yaz_ogretimi_baslangic=yaz and yaz[0], yaz_ogretimi_bitis=yaz and yaz[1])
    for ad, gun, ay, yarim in HER_YIL:
        Tatil.objects.create(ad=ad, gun=gun, ay=ay, yarim_gun=yarim)
    for arefe in KURBAN_AREFE:
        for i in range(5):
            g = arefe + timedelta(i)
            Tatil.objects.create(ad="Kurban Bayramı arifesi" if i == 0 else f"Kurban Bayramı {i}. gün",
                                 gun=g.day, ay=g.month, yil=g.year, yarim_gun=i == 0)


class Migration(migrations.Migration):
    dependencies = [("denetim", "0001_initial")]
    operations = [migrations.RunPython(ekle, migrations.RunPython.noop)]
