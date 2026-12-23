"""Bölümün staj sayfası: yaz stajı başvuruları 1 Haziran – 15 Temmuz. Sayfa yıl belirtmiyor."""
from datetime import date

from django.db import migrations


def ekle(apps, schema_editor):
    for d in apps.get_model("denetim", "StajDonemi").objects.filter(basvuru_ilk=None, basvuru_son=None):
        d.basvuru_ilk, d.basvuru_son = date(d.yil, 6, 1), date(d.yil, 7, 15)
        d.save()


class Migration(migrations.Migration):
    dependencies = [("denetim", "0003_basvuru_donemi")]
    operations = [migrations.RunPython(ekle, migrations.RunPython.noop)]
