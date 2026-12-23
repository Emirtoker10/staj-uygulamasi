"""Dönem içi staj da yapılabildiği için Ramazan Bayramı da gerekli (kaynak: Diyanet 2027 takvimi)."""
from django.db import migrations

GUNLER = [("Ramazan Bayramı arifesi", 8), *((f"Ramazan Bayramı {i}. gün", 8 + i) for i in (1, 2, 3))]


def ekle(apps, schema_editor):
    Tatil = apps.get_model("denetim", "Tatil")
    for ad, gun in GUNLER:
        Tatil.objects.get_or_create(yil=2027, ay=3, gun=gun, defaults={"ad": ad, "yarim_gun": gun == 8})


class Migration(migrations.Migration):
    dependencies = [("denetim", "0004_basvuru_tarihleri")]
    operations = [migrations.RunPython(ekle, migrations.RunPython.noop)]
