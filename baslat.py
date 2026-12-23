"""Uygulamayı tek komutla açar: python baslat.py

İlk çalıştırmada sanal ortamı kurar. Sanal ortam, OneDrive binlerce dosyayı
eşitlemesin diye proje klasörünün dışında, kullanıcı klasöründe tutulur.

    python baslat.py            sunucuyu açar
    python baslat.py demo       uydurma verili demoyu açar (demo sifirla: baştan kurar)
    python baslat.py test       testleri çalıştırır
    python baslat.py <komut>    herhangi bir manage.py komutu
"""
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

KOK = Path(__file__).resolve().parent
ORTAM = Path.home() / ".venvs" / "staj-uygulamasi"
PYTHON = ORTAM / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
GEREKSINIM = KOK / "requirements.txt"
DEMO = KOK / "demo_verisi"
DAMGA = ORTAM / "kurulan.txt"


def calistir(*arguman):
    return subprocess.run([str(PYTHON), *arguman], cwd=KOK, env={**os.environ, "PYTHONUTF8": "1"}).returncode


def ortami_hazirla():
    if not PYTHON.exists():
        print("Sanal ortam kuruluyor:", ORTAM)
        venv.create(ORTAM, with_pip=True)
    istenen = GEREKSINIM.read_text(encoding="utf-8")
    if not DAMGA.exists() or DAMGA.read_text(encoding="utf-8") != istenen:
        print("Paketler indiriliyor; yavaş bağlantıda birkaç dakika sürebilir.")
        if calistir("-m", "pip", "install", "--disable-pip-version-check", "-r", str(GEREKSINIM)):
            sys.exit("Paketler kurulamadı.")
        DAMGA.write_text(istenen, encoding="utf-8")


def demoyu_hazirla(sifirla):
    """Demo ayrı klasörde durur; asıl veritabanına ve belgelere dokunmaz."""
    os.environ.update(STAJ_VERI=str(DEMO), STAJ_DEMO="1")
    os.environ.pop("STAJ_CANLI", None)
    tamam = DEMO / "tamam"  # kurulum yarıda kaldıysa baştan yapılır
    if DEMO.exists() and (sifirla or not tamam.exists()):
        try:
            shutil.rmtree(DEMO)
        except OSError as hata:
            sys.exit(f"Demo klasörü silinemedi; açık demo ve belge varsa kapatın. ({hata})")
    if not DEMO.exists():
        print("Demo hazırlanıyor…")
        DEMO.mkdir()
        if calistir("manage.py", "migrate", "--verbosity", "0") or calistir("manage.py", "demo_veri"):
            sys.exit("Demo hazırlanamadı.")
        tamam.touch()


def main():
    if sys.version_info < (3, 10):
        sys.exit("Python 3.10 veya üstü gerekli.")
    ortami_hazirla()
    if sys.argv[1:] in (["demo"], ["demo", "sifirla"]):
        demoyu_hazirla(sifirla=len(sys.argv) > 2)
    elif len(sys.argv) > 1:
        sys.exit(calistir("manage.py", *sys.argv[1:]))
    if calistir("manage.py", "migrate", "--verbosity", "0"):
        sys.exit("Veritabanı hazırlanamadı.")
    calistir("manage.py", "hatirlat")  # aynı hatırlatma ikinci kez gitmez
    try:
        sys.exit(calistir("manage.py", "runserver"))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
