from django.core.exceptions import ValidationError
from django.db import models


class DenetimAyari(models.Model):
    """Bölümün değiştirilebilir kural değerleri. Kaydı yoksa varsayılanlar geçerlidir."""

    bolum = models.OneToOneField("hesaplar.Bolum", models.CASCADE, verbose_name="bölüm")
    staj_gunu = models.PositiveSmallIntegerField("staj süresi (iş günü)", default=20)
    en_az_gun_once = models.PositiveSmallIntegerField(
        "belge en az kaç gün önce yüklenmeli", default=20,
        help_text="EK-1'deki nota göre 20. Yönerge 10, el kitabı 15 diyor.",
    )

    buro_eposta = models.EmailField(
        "staj bürosunun e-postası", blank=True,
        help_text="Onaylı öğrencilerin listesi (EK-3) kimlik ve banka bilgileriyle bu adrese gider. Boşsa gönderilemez.")

    class Meta:
        verbose_name = "bölüm ayarı"
        verbose_name_plural = "bölüm ayarları"

    def __str__(self):
        return f"{self.bolum} ayarları"


class StajDonemi(models.Model):
    """Yaz stajı yapılabilecek dönem: bahar bütünlemesinden sonra, güz yarıyılından önce."""

    yil = models.PositiveSmallIntegerField("yıl", unique=True)
    baslangic = models.DateField("ilk gün", help_text="Bahar bütünleme sınavlarının bitiminden sonraki gün.")
    bitis = models.DateField("son gün", help_text="Güz yarıyılının başlangıcından önceki gün.")
    bitis_kesin = models.BooleanField(
        "son gün kesin", default=True,
        help_text="Sonraki yılın takvimi yayımlanmadıysa işareti kaldırın; son günü aşan stajlara komisyon bakar.",
    )
    yaz_ogretimi_baslangic = models.DateField("yaz öğretimi başlangıcı", null=True, blank=True)
    yaz_ogretimi_bitis = models.DateField("yaz öğretimi bitişi", null=True, blank=True, help_text="Sınavlar dahil.")

    basvuru_ilk = models.DateField("başvuru ilk gün", null=True, blank=True)
    basvuru_son = models.DateField("başvuru son gün", null=True, blank=True, help_text="Belge en geç bu gün yüklenir.")

    class Meta:
        verbose_name = "staj dönemi"
        verbose_name_plural = "staj dönemleri"
        ordering = ["-yil"]

    def __str__(self):
        return f"{self.yil} yaz dönemi"

    def clean(self):
        if self.baslangic and self.bitis and not self.baslangic < self.bitis:
            raise ValidationError({"bitis": "Son gün, ilk günden sonra olmalı."})
        if self.baslangic and self.yil and self.baslangic.year != self.yil:
            raise ValidationError({"baslangic": "İlk gün, dönemin yılında olmalı."})
        y1, y2 = self.yaz_ogretimi_baslangic, self.yaz_ogretimi_bitis
        if bool(y1) != bool(y2) or (y1 and y1 > y2):
            raise ValidationError("Yaz öğretiminin başlangıcını ve bitişini birlikte, sırayla girin.")
        if self.basvuru_ilk and self.basvuru_son and self.basvuru_ilk > self.basvuru_son:
            raise ValidationError({"basvuru_son": "Başvurunun son günü, ilk gününden önce olamaz."})


class Yariyil(models.Model):
    """Staj defteri, stajı izleyen yarıyılın ilk 30 günü içinde teslim edilir."""

    ad = models.CharField(max_length=40, help_text="Ör. 2026-2027 Bahar")
    baslangic = models.DateField("ilk gün", unique=True, help_text="Akademik takvimde, Mühendislik Fakültesinin sayfasındaki tarih.")

    class Meta:
        verbose_name = "yarıyıl"
        verbose_name_plural = "yarıyıllar"
        ordering = ["-baslangic"]

    def __str__(self):
        return self.ad


class Tatil(models.Model):
    ad = models.CharField(max_length=80)
    gun = models.PositiveSmallIntegerField("gün")
    ay = models.PositiveSmallIntegerField()
    yil = models.PositiveSmallIntegerField("yıl", null=True, blank=True, help_text="Her yıl aynı gündeyse boş bırakın.")
    yarim_gun = models.BooleanField("yarım gün", default=False, help_text="Arife ve 28 Ekim gibi. İş günü sayılır.")

    class Meta:
        verbose_name = "tatil"
        verbose_name_plural = "tatiller"
        ordering = ["-yil", "ay", "gun"]

    def __str__(self):
        return f"{self.ad} ({self.gun:02d}.{self.ay:02d}{f'.{self.yil}' if self.yil else ', her yıl'})"

    def clean(self):
        from datetime import date
        try:
            date(self.yil or 2024, self.ay or 0, self.gun or 0)
        except ValueError:
            raise ValidationError("Bu gün takvimde yok.")
