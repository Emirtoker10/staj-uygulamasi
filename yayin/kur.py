"""Demoyu PythonAnywhere'e kurar. Sunucudaki Bash konsolunda, proje klasöründen çalıştırılır.

    python3 yayin/kur.py              kurar ya da uygulamayı günceller; demo verisi kalır
    python3 yayin/kur.py sifirla      demo verisini baştan kurar
    python yayin/kur.py paket         (kendi bilgisayarınızda) yüklenecek staj_yayin.zip dosyasını hazırlar

Önce Web sekmesinde "Manual configuration" ile bir web uygulaması açılmış olmalıdır.
Gizli anahtar ve erişim kodu sunucuda üretilir, yalnızca ~/staj_demo/ayarlar.json içinde durur.
"""
import json
import os
import secrets
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
import baslat  # noqa: E402

EV = Path.home() / "staj_demo"
AYARLAR = EV / "ayarlar.json"
VERI = EV / "veri"
DISARIDA = ("poc/", "prompts/", "test_belgeleri/", "tests/", "PLAN.md",
            "belgeler/canliya_alma.md", "belgeler/denetim_kurallari", "belgeler/ornek_")

WSGI = '''"""yayin/kur.py üretti; elle değiştirmeyin."""
import json
import os
import site
import sys

site.addsitedir({paketler!r})
sys.path.insert(0, {kok!r})
with open({ayarlar!r}, encoding="utf-8") as dosya:
    os.environ.update(json.load(dosya))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()
'''


def paketle():
    """Yalnızca git'in izlediği ve yeni eklenen dosyalar girer; veritabanı ve yüklenen belgeler girmez."""
    cikti = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=KOK,
                           capture_output=True, check=True).stdout.decode("utf-8")
    hedef = KOK / "staj_yayin.zip"
    with zipfile.ZipFile(hedef, "w", zipfile.ZIP_DEFLATED) as z:
        for ad in filter(None, cikti.split("\0")):
            if not ad.startswith(DISARIDA) and (KOK / ad).is_file():
                z.write(KOK / ad, f"staj/{ad}")
    print(f"Hazır: {hedef} ({hedef.stat().st_size // 1024} KB)")


def ayarlari_hazirla(alan):
    EV.mkdir(mode=0o700, exist_ok=True)
    ayar = json.loads(AYARLAR.read_text(encoding="utf-8")) if AYARLAR.exists() else {
        "STAJ_GIZLI_ANAHTAR": secrets.token_urlsafe(50), "STAJ_DEMO_KODU": secrets.token_hex(5)}
    ayar.update(STAJ_CANLI="1", STAJ_DEMO="1", STAJ_VERI=str(VERI), STAJ_ALAN_ADLARI=alan, STAJ_ADRES=f"https://{alan}")
    AYARLAR.write_text(json.dumps(ayar, indent=1), encoding="utf-8")
    AYARLAR.chmod(0o600)
    os.environ.update(ayar)
    return ayar


def veriyi_hazirla(sifirla):
    tamam = VERI / "tamam"  # kurulum yarıda kaldıysa baştan yapılır
    if VERI.exists() and (sifirla or not tamam.exists()):
        shutil.rmtree(VERI)
    VERI.mkdir(exist_ok=True)
    if baslat.calistir("manage.py", "migrate", "--verbosity", "0"):
        sys.exit("Veritabanı hazırlanamadı.")
    if not tamam.exists():
        if baslat.calistir("manage.py", "demo_veri"):
            sys.exit("Demo verisi hazırlanamadı.")
        tamam.touch()


def main():
    if sys.argv[1:] == ["paket"]:
        return paketle()
    if sys.argv[1:] not in ([], ["sifirla"]):
        sys.exit(__doc__)
    bulunan = sorted(Path(os.environ.get("STAJ_WSGI_KLASORU", "/var/www")).glob("*_wsgi.py"))
    if len(bulunan) != 1:
        sys.exit("Önce Web sekmesinde bir web uygulaması açın (Manual configuration).")
    wsgi = bulunan[0]
    alan = wsgi.name.removesuffix("_wsgi.py").replace("_", ".").lower()
    os.environ["PIP_NO_CACHE_DIR"] = "1"  # ücretsiz hesapta disk 512 MB
    baslat.ortami_hazirla()
    ayar = ayarlari_hazirla(alan)
    veriyi_hazirla("sifirla" in sys.argv)
    if baslat.calistir("manage.py", "collectstatic", "--noinput", "--verbosity", "0"):
        sys.exit("Durağan dosyalar toplanamadı.")
    paketler = subprocess.run([str(baslat.PYTHON), "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
                              capture_output=True, text=True, check=True).stdout.strip()
    wsgi.write_text(WSGI.format(paketler=paketler, kok=str(KOK), ayarlar=str(AYARLAR)), encoding="utf-8")
    print(f"""
Kuruldu. Web sekmesinde "Static files" satırı: /static/ -> {KOK / "toplanan_static"}
Sonra "Reload"a basın.
Hocaya gönderilecek bağlantı: https://{alan}/demo/?kod={ayar["STAJ_DEMO_KODU"]}""")


if __name__ == "__main__":
    main()
