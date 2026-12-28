from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.validators import URLValidator
from django.db import models


def _dosya_yolu(icerik, ad):
    return f"bilgi/{uuid4().hex}{Path(ad).suffix.lower()}"


class Icerik(models.Model):
    """Bilgi sayfasının bir parçası. Komisyon siteden düzenler; takvim ise yönetim panelindeki kayıtlardan gelir."""

    class Tur(models.TextChoices):
        REHBER = "rehber", "Rehber adımı"
        BELGE = "belge", "Belge"
        SSS = "sss", "Soru"

    bolum = models.ForeignKey("hesaplar.Bolum", models.CASCADE, related_name="+", verbose_name="bölüm")
    tur = models.CharField("tür", max_length=10, choices=Tur.choices)
    baslik = models.CharField("başlık", max_length=200)
    metin = models.TextField("metin", max_length=5000, blank=True)
    dosya = models.FileField("dosya", upload_to=_dosya_yolu, blank=True)
    baglanti = models.CharField("bağlantı", max_length=300, blank=True, validators=[URLValidator(schemes=["http", "https"])])
    kaynak = models.CharField("kaynak", max_length=120, blank=True)
    sira = models.PositiveSmallIntegerField("sıra", default=0)
    yayinda = models.BooleanField("yayında", default=True)
    guncelleme = models.DateTimeField("güncelleme", auto_now=True)
    guncelleyen = models.ForeignKey(settings.AUTH_USER_MODEL, models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        verbose_name = "bilgi"
        verbose_name_plural = "bilgiler"
        ordering = ["tur", "sira", "pk"]

    def __str__(self):
        return self.baslik

    @property
    def uzanti(self):
        return Path(self.dosya.name).suffix[1:].upper() if self.dosya else ""


class CevapsizSoru(models.Model):
    """Sohbet botunun kaynaklarda cevabını bulamadığı soru. Komisyon cevaplayınca sayfaya eklenir ve buradan silinir."""

    bolum = models.ForeignKey("hesaplar.Bolum", models.CASCADE, related_name="+", verbose_name="bölüm")
    soru = models.CharField(max_length=600)
    zaman = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "cevapsız soru"
        verbose_name_plural = "cevapsız sorular"
        ordering = ["-zaman", "-pk"]

    def __str__(self):
        return self.soru
