"""Kaynak: Öğrenci İşleri Daire Başkanlığı, 2026-2027 akademik takvimi (Mühendislik Fakültesinin olduğu EK-2)
ve belgeler/denetim_kurallari.html. 2027-2028 güz başlangıcı, takvim yayımlanınca yönetim panelinden eklenir."""
from datetime import date

from django.db import migrations

YARIYILLAR = [
    ("2023-2024 Güz", date(2023, 10, 2)), ("2024-2025 Güz", date(2024, 9, 9)), ("2025-2026 Güz", date(2025, 9, 22)),
    ("2026-2027 Güz", date(2026, 9, 14)), ("2026-2027 Bahar", date(2027, 2, 8)),
]


def ekle(apps, schema_editor):
    Yariyil = apps.get_model("denetim", "Yariyil")
    for ad, baslangic in YARIYILLAR:
        Yariyil.objects.get_or_create(baslangic=baslangic, defaults={"ad": ad})


class Migration(migrations.Migration):
    dependencies = [("denetim", "0008_yariyil")]
    operations = [migrations.RunPython(ekle, migrations.RunPython.noop)]
