"""Staj Uygulaması ayarları.

Ortam değişkenleri:
    STAJ_CANLI=1           hata ayrıntılarını gizler, gizli anahtarı zorunlu kılar
    STAJ_GIZLI_ANAHTAR     canlı ortamda zorunlu
    STAJ_VERI              veritabanı ve belgelerin klasörü; boşsa proje klasörü
    STAJ_DEMO=1            demo ortamı (baslat.py demo); e-posta hiçbir zaman gerçekten gönderilmez
    STAJ_DEMO_KODU         yayındaki demonun erişim kodu (yayin/kur.py üretir)
    STAJ_ALAN_ADLARI       virgülle ayrılmış alan adları
    STAJ_ADRES             e-postalardaki bağlantıların başı (ör. https://staj.example.com)
    STAJ_EPOSTA_SUNUCU     SMTP sunucusu; boşsa e-postalar terminale yazılır
    STAJ_EPOSTA_PORT       587 (STARTTLS, varsayılan) ya da 465 (SSL)
    STAJ_EPOSTA_KULLANICI, STAJ_EPOSTA_PAROLA
    STAJ_EPOSTA_GONDEREN   gönderen adresi; boşsa kullanıcı adı
    STAJ_GEMINI_ANAHTARI   belge ön incelemesi için; boşsa gemini_anahtari.txt okunur, o da yoksa özellik kapalıdır
    STAJ_GEMINI_MODELLERI  virgülle ayrılmış; kotası dolan modelden sonrakine geçilir
"""
import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get("STAJ_CANLI") != "1"
DEMO = os.environ.get("STAJ_DEMO") == "1"
DEMO_KODU = os.environ.get("STAJ_DEMO_KODU", "")
DEMO_SURESI = 60 * 60 * 24 * 30  # erişim kodunun hatırlandığı süre, saniye
VERI = Path(os.environ.get("STAJ_VERI") or BASE_DIR)
SECRET_KEY = os.environ.get("STAJ_GIZLI_ANAHTAR", "yalnizca-gelistirme-icin" if DEBUG else "")
if not SECRET_KEY:
    raise ImproperlyConfigured("Canlı ortamda STAJ_GIZLI_ANAHTAR tanımlanmalı.")
if DEMO and not DEBUG and not (DEMO_KODU and os.environ.get("STAJ_VERI")):
    # Demoda parolasız girilir; kodsuz ya da asıl verinin üstünde yayınlanmasın.
    raise ImproperlyConfigured("Yayındaki demoda STAJ_DEMO_KODU ve STAJ_VERI tanımlanmalı.")
ALLOWED_HOSTS = [a for a in os.environ.get("STAJ_ALAN_ADLARI", "").split(",") if a]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "hesaplar",
    "denetim",
    "basvuru",
    "bilgi",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "hesaplar.yetki.demo_mu",
            ],
        },
    },
]

DATABASES = {
    "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": VERI / "db.sqlite3"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "hesaplar.Kullanici"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{ad}"}
    for ad in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]

LOGIN_URL = "giris"
LOGIN_REDIRECT_URL = "panel"
LOGOUT_REDIRECT_URL = "anasayfa"
OGRENCI_EPOSTA_ALANI = "ogr.balikesir.edu.tr"  # adresin başı öğrenci numarasıdır

# Bağlantılar istekteki Host başlığından değil buradan kurulur; başlık değiştirilebilir.
SITE_ADRESI = os.environ.get("STAJ_ADRES", "http://127.0.0.1:8000").rstrip("/")

EMAIL_HOST = "" if DEMO else os.environ.get("STAJ_EPOSTA_SUNUCU", "")
EMAIL_BACKEND = f"django.core.mail.backends.{'smtp' if EMAIL_HOST else 'console'}.EmailBackend"
EMAIL_PORT = int(os.environ.get("STAJ_EPOSTA_PORT") or 587)
EMAIL_USE_SSL = EMAIL_PORT == 465
EMAIL_USE_TLS = not EMAIL_USE_SSL  # parola hiçbir zaman şifresiz gitmez
EMAIL_HOST_USER = os.environ.get("STAJ_EPOSTA_KULLANICI", "")
EMAIL_HOST_PASSWORD = os.environ.get("STAJ_EPOSTA_PAROLA", "")
EMAIL_TIMEOUT = 10  # saniye; sunucu yanıt vermezse sayfa takılı kalmasın
DEFAULT_FROM_EMAIL = f"Staj Uygulaması <{os.environ.get('STAJ_EPOSTA_GONDEREN') or EMAIL_HOST_USER or 'staj@example.com'}>"

# Belge ön incelemesi (basvuru/onkontrol.py). Testler dışarıya istek göndermesin diye anahtar okunmaz.
_anahtar_dosyasi = BASE_DIR / "gemini_anahtari.txt"
GEMINI_ANAHTARI = "" if "test" in sys.argv else (os.environ.get("STAJ_GEMINI_ANAHTARI") or (
    _anahtar_dosyasi.read_text(encoding="utf-8-sig") if _anahtar_dosyasi.is_file() else "")).strip()
GEMINI_MODELLERI = [m.strip() for m in os.environ.get(
    "STAJ_GEMINI_MODELLERI", "gemini-3.5-flash-lite,gemini-3.8-flash").split(",") if m.strip()]

LANGUAGE_CODE = "tr"
TIME_ZONE = "Europe/Istanbul"
USE_I18N = True
USE_TZ = True

# Yüklenen belgeler. Doğrudan adresi yoktur; yalnızca yetki denetiminden geçerek açılır (basvuru.views.belge_ac).
MEDIA_ROOT = VERI / "medya"

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "toplanan_static"

if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    CSRF_TRUSTED_ORIGINS = [SITE_ADRESI]  # HTTPS'i öndeki web sunucusu sağlar
