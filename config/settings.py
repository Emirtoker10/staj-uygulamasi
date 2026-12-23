"""Staj Uygulaması ayarları.

Ortam değişkenleri:
    STAJ_CANLI=1           hata ayrıntılarını gizler, gizli anahtarı zorunlu kılar
    STAJ_GIZLI_ANAHTAR     canlı ortamda zorunlu
    STAJ_ALAN_ADLARI       virgülle ayrılmış alan adları
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get("STAJ_CANLI") != "1"
SECRET_KEY = os.environ.get("STAJ_GIZLI_ANAHTAR", "yalnizca-gelistirme-icin" if DEBUG else "")
if not SECRET_KEY:
    raise ImproperlyConfigured("Canlı ortamda STAJ_GIZLI_ANAHTAR tanımlanmalı.")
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
            ],
        },
    },
]

DATABASES = {
    "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"},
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

# E-postalar şimdilik gönderilmez, sunucunun terminaline yazılır (gerçek gönderim Adım 12).
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = "Staj Uygulaması <staj@example.com>"

LANGUAGE_CODE = "tr"
TIME_ZONE = "Europe/Istanbul"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "toplanan_static"

if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
