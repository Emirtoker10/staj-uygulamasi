from django.conf import settings
from django.db import models


class StajNo(models.IntegerChoices):
    BIR = 1, "Staj I"
    IKI = 2, "Staj II"


class Basvuru(models.Model):
    """Bir yaz stajı başvurusu. Taslakta alanlar eksik olabilir; kurallar kontrol.py'dedir."""

    class Durum(models.TextChoices):
        TASLAK = "taslak", "Taslak"
        HAZIR = "hazir", "Form hazır"

    ogrenci = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, related_name="basvurular", verbose_name="öğrenci")
    staj_no = models.PositiveSmallIntegerField("staj", choices=StajNo.choices)
    durum = models.CharField(max_length=10, choices=Durum.choices, default=Durum.TASLAK)
    olusturma = models.DateTimeField(auto_now_add=True)
    guncelleme = models.DateTimeField(auto_now=True)

    tc = models.CharField("TC kimlik numarası", max_length=11, blank=True)
    uyruk = models.CharField("uyruk", max_length=40, blank=True, default="T.C.")
    dogum_tarihi = models.DateField("doğum tarihi", null=True, blank=True)
    telefon = models.CharField("cep telefonu", max_length=30, blank=True)
    onceki_staj = models.CharField("daha önce kabul edilen staj", max_length=100, blank=True)

    firma = models.CharField("firma adı", max_length=200, blank=True)
    faaliyet = models.CharField("faaliyet alanı", max_length=200, blank=True)
    firma_adres = models.CharField("firma adresi", max_length=300, blank=True)
    firma_telefon = models.CharField("firma telefonu", max_length=60, blank=True)
    firma_faks = models.CharField("firma faksı", max_length=30, blank=True)
    firma_eposta = models.CharField("firma e-postası", max_length=254, blank=True)
    calisan_sayisi = models.PositiveIntegerField("çalışan sayısı", null=True, blank=True)
    muhendis_sayisi = models.PositiveIntegerField("mühendis sayısı", null=True, blank=True)
    muhendis_alanlari = models.CharField("mühendislerin alanları", max_length=120, blank=True)
    yurt_disi = models.BooleanField("yurt dışı stajı", null=True, blank=True)

    baslama = models.DateField("başlama tarihi", null=True, blank=True)
    bitis = models.DateField("bitiş tarihi", null=True, blank=True)
    cumartesi = models.BooleanField("cumartesi çalışılıyor", null=True, blank=True)
    yaz_ogretimi = models.BooleanField("yaz öğretimi alıyor", null=True, blank=True)

    yetkili_ad = models.CharField("yetkilinin adı soyadı", max_length=120, blank=True)
    yetkili_unvan = models.CharField("yetkilinin görev unvanı", max_length=120, blank=True)
    yetkili_eposta = models.CharField("yetkilinin e-postası", max_length=254, blank=True)
    yetkili_telefon = models.CharField("yetkilinin telefonu", max_length=60, blank=True)

    ucret = models.BooleanField("ücret alıyor", null=True, blank=True)
    devlet_katkisi = models.BooleanField("firma devlet katkısı isteyecek", null=True, blank=True)
    # Yalnızca devlet katkısı istenirse (EK-2 ve EK-3 için).
    ucret_tutari = models.DecimalField("toplam ücret (TL)", max_digits=10, decimal_places=2, null=True, blank=True)
    vergi_no = models.CharField("firma vergi numarası", max_length=11, blank=True)
    vergi_dairesi = models.CharField("vergi dairesi", max_length=80, blank=True)
    firma_sgk_no = models.CharField("firma SGK numarası", max_length=40, blank=True)
    banka = models.CharField("firmanın bankası ve şubesi", max_length=120, blank=True)
    iban = models.CharField("firma IBAN", max_length=34, blank=True)

    KISISEL_ALANLAR = ["tc", "uyruk", "dogum_tarihi", "telefon"]
    KATKI_ALANLARI = ["ucret_tutari", "vergi_no", "vergi_dairesi", "firma_sgk_no", "banka", "iban"]

    class Meta:
        verbose_name = "başvuru"
        verbose_name_plural = "başvurular"
        ordering = ["staj_no"]
        constraints = [models.UniqueConstraint(fields=["ogrenci", "staj_no"], name="ogrencinin_her_staji_tek")]

    def __str__(self):
        return f"{self.ogrenci} · {self.get_staj_no_display()}"

    @property
    def hazir(self):
        return self.durum == self.Durum.HAZIR

    @property
    def katki_istenebilir(self):
        return bool(self.ucret) and not self.yurt_disi

    def gereksizleri_temizle(self):
        """Seçime göre gerekmeyen vergi ve banka bilgilerini saklamaz."""
        if not self.katki_istenebilir:
            self.devlet_katkisi = None
        if not self.devlet_katkisi:
            for alan in self.KATKI_ALANLARI:
                setattr(self, alan, self._meta.get_field(alan).get_default())
