import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser, UserManager
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac


class Bolum(models.Model):
    ad = models.CharField(max_length=120, unique=True)
    ogrenci_no_kodu = models.CharField(
        "öğrenci numarası kodu", max_length=5, unique=True,
        help_text="Öğrenci numarasının 5–9. haneleri: öğretim, fakülte ve bölüm (ör. 13709).",
    )
    ilk_ogrenci_yili = models.PositiveSmallIntegerField("ilk öğrenci yılı")

    class Meta:
        verbose_name = "bölüm"
        verbose_name_plural = "bölümler"
        ordering = ["ad"]

    def __str__(self):
        return self.ad


def numaradan_bolum(ogrenci_no):
    """EK-1 denetim kuralı 1: YYYY + bölüm kodu + sıra no. Uymuyorsa ValidationError."""
    if not re.fullmatch(r"[0-9]{12}", ogrenci_no or ""):
        raise ValidationError("Öğrenci numarası 12 rakamdan oluşmalı.")
    bolum = Bolum.objects.filter(ogrenci_no_kodu=ogrenci_no[4:9]).first()
    if bolum is None:
        raise ValidationError("Bu numara, uygulamayı kullanan bir bölüme ait değil.")
    if not bolum.ilk_ogrenci_yili <= int(ogrenci_no[:4]) <= timezone.localdate().year:
        raise ValidationError("Numaranın başındaki giriş yılı geçerli değil.")
    return bolum


class KullaniciYoneticisi(UserManager):
    def create_superuser(self, username, email=None, password=None, **alanlar):
        if not email:
            raise ValueError("Yönetici de kodla girer; e-posta adresi yazın.")
        alanlar["rol"] = Kullanici.Rol.YONETICI
        return super().create_superuser(username, email, password, **alanlar)

    def gorebilecegi_ogrenciler(self, kullanici):
        """Yetki kuralının tek yeri: kim hangi öğrencinin verisini görebilir?"""
        ogrenciler = self.filter(rol=Kullanici.Rol.OGRENCI, is_active=True)
        if not kullanici.is_authenticated:
            return ogrenciler.none()
        if kullanici.rol == Kullanici.Rol.YONETICI:
            return ogrenciler
        if kullanici.rol == Kullanici.Rol.KOMISYON and kullanici.bolum_id:
            return ogrenciler.filter(bolum_id=kullanici.bolum_id)
        if kullanici.rol == Kullanici.Rol.DANISMAN:
            return ogrenciler.filter(danisman=kullanici)
        if kullanici.rol == Kullanici.Rol.OGRENCI:
            return ogrenciler.filter(pk=kullanici.pk)
        return ogrenciler.none()


class Kullanici(AbstractUser):
    class Rol(models.TextChoices):
        OGRENCI = "ogrenci", "Öğrenci"
        KOMISYON = "komisyon", "Staj komisyonu üyesi"
        DANISMAN = "danisman", "Danışman"
        YONETICI = "yonetici", "Yönetici"

    rol = models.CharField(max_length=10, choices=Rol.choices, default=Rol.OGRENCI)
    bolum = models.ForeignKey(Bolum, models.PROTECT, null=True, blank=True, verbose_name="bölüm")
    ogrenci_no = models.CharField("öğrenci numarası", max_length=12, unique=True, null=True, blank=True)
    danisman = models.ForeignKey(
        "self", models.SET_NULL, null=True, blank=True, related_name="danistigi_ogrenciler",
        limit_choices_to={"rol": Rol.DANISMAN}, verbose_name="danışman",
    )

    objects = KullaniciYoneticisi()

    class Meta:
        verbose_name = "kullanıcı"
        verbose_name_plural = "kullanıcılar"
        ordering = ["first_name", "last_name", "username"]

    def __str__(self):
        return self.get_full_name() or self.username

    def clean(self):
        super().clean()
        if self.rol == self.Rol.OGRENCI:
            try:
                self.bolum = numaradan_bolum(self.ogrenci_no)
            except ValidationError as hata:
                raise ValidationError({"ogrenci_no": hata.messages})
            self.email = f"{self.ogrenci_no}@{settings.OGRENCI_EPOSTA_ALANI}"
        else:
            # Giriş kodu bu adrese gittiği için adres zorunlu ve tekildir.
            if not self.email or Kullanici.objects.filter(email__iexact=self.email).exclude(pk=self.pk).exists():
                raise ValidationError({"email": "Başka hesapta kullanılmayan bir e-posta adresi yazın."})
            if self.ogrenci_no:
                raise ValidationError({"ogrenci_no": "Yalnızca öğrencilerin numarası olur."})
            if self.rol != self.Rol.YONETICI and not self.bolum_id:
                raise ValidationError({"bolum": "Komisyon üyesi ve danışman için bölüm seçilmeli."})

    def save(self, *args, **kwargs):
        # Yönetim paneli yetkisinin tek kaynağı roldür.
        self.is_staff = self.is_superuser = self.rol == self.Rol.YONETICI
        super().save(*args, **kwargs)


class GirisKodu(models.Model):
    """Okul e-postasına gönderilen tek kullanımlık giriş kodu. Kodun kendisi saklanmaz."""

    GECERLILIK = timedelta(minutes=10)
    EN_COK_DENEME = 5
    SAATLIK_SINIR = 5
    AG_SINIRI = 60  # aynı ağdan saatte; kampüste çok öğrenci tek adresten çıktığı için geniş tutuldu

    eposta = models.EmailField(db_index=True)
    ozet = models.CharField(max_length=64)
    olusturma = models.DateTimeField(default=timezone.now)
    deneme = models.PositiveSmallIntegerField(default=0)
    kullanildi = models.BooleanField(default=False)
    ag = models.CharField(max_length=64, blank=True, db_index=True)  # IP adresinin özeti; kendisi saklanmaz

    @staticmethod
    def _ozetle(eposta, kod):
        return salted_hmac("hesaplar.giris_kodu", f"{eposta}:{kod}", algorithm="sha256").hexdigest()

    @classmethod
    def olustur(cls, eposta, ip=""):
        """(kayıt, kod) döndürür; adres ya da ağ saatlik sınırı aştıysa (None, None)."""
        simdi = timezone.now()
        cls.objects.filter(olusturma__lt=simdi - timedelta(days=1)).delete()
        son_saat = cls.objects.filter(olusturma__gt=simdi - timedelta(hours=1))
        ag = salted_hmac("hesaplar.ag", ip, algorithm="sha256").hexdigest() if ip else ""
        if son_saat.filter(eposta=eposta).count() >= cls.SAATLIK_SINIR or (
                ag and son_saat.filter(ag=ag).count() >= cls.AG_SINIRI):
            return None, None
        kod = f"{secrets.randbelow(10**6):06d}"
        return cls.objects.create(eposta=eposta, ozet=cls._ozetle(eposta, kod), ag=ag), kod

    def dene(self, kod):
        """Kodu bir kez dener. Deneme hakkı, karşılaştırmadan önce veritabanında düşülür."""
        hak = GirisKodu.objects.filter(
            pk=self.pk, kullanildi=False, deneme__lt=self.EN_COK_DENEME,
            olusturma__gt=timezone.now() - self.GECERLILIK,
        ).update(deneme=models.F("deneme") + 1)
        if not hak or not constant_time_compare(self.ozet, self._ozetle(self.eposta, kod)):
            return False
        return bool(GirisKodu.objects.filter(pk=self.pk, kullanildi=False).update(kullanildi=True))
