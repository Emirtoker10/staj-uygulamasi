import sqlite3
import tempfile
import zipfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone


class Command(BaseCommand):
    help = "Veritabanını ve yüklenen belgeleri tek zip dosyasına yedekler. Uygulama açıkken de çalışır."

    def add_arguments(self, ayrac):
        ayrac.add_argument("--klasor", default=settings.BASE_DIR / "yedekler", type=Path)

    def handle(self, *args, klasor, **secenekler):
        if connection.vendor != "sqlite":
            raise CommandError("Bu komut yalnızca SQLite içindir; diğer veritabanlarının kendi yedek aracını kullanın.")
        klasor.mkdir(parents=True, exist_ok=True)
        hedef = klasor / f"yedek_{timezone.localtime():%Y-%m-%d_%H%M%S}.zip"
        medya = Path(settings.MEDIA_ROOT)
        # Önce veritabanı: belgeler hiç silinmediği için yedekteki her kaydın dosyası da bulunur.
        with tempfile.TemporaryDirectory() as gecici, zipfile.ZipFile(hedef, "x", zipfile.ZIP_DEFLATED) as arsiv:
            kopya = Path(gecici) / "db.sqlite3"
            connection.ensure_connection()
            cikti = sqlite3.connect(kopya)
            try:
                connection.connection.backup(cikti)  # dosyayı kopyalamaktan farklı olarak yazma sürerken de tutarlıdır
            finally:
                cikti.close()
            arsiv.write(kopya, "db.sqlite3")
            for dosya in sorted(medya.rglob("*")) if medya.exists() else ():
                if dosya.is_file():
                    arsiv.write(dosya, Path("medya") / dosya.relative_to(medya))
        self.stdout.write(f"Yedek hazır: {hedef}\nKişisel veri içerir; paylaşmayın.")
