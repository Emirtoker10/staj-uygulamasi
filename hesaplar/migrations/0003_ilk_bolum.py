from django.db import migrations


def ekle(apps, schema_editor):
    apps.get_model("hesaplar", "Bolum").objects.get_or_create(
        ogrenci_no_kodu="13709", defaults={"ad": "Bilgisayar Mühendisliği", "ilk_ogrenci_yili": 2015})


class Migration(migrations.Migration):
    dependencies = [("hesaplar", "0002_rol_bolum_ve_giris_kodu")]
    operations = [migrations.RunPython(ekle, migrations.RunPython.noop)]
