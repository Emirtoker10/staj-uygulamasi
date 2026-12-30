from uuid import uuid4

from django.conf import settings
from django.db import models


class StajNo(models.IntegerChoices):
    BIR = 1, "Staj I"
    IKI = 2, "Staj II"


class Donem(models.TextChoices):
    YAZ = "yaz", "Yaz dönemi"
    DONEM_ICI = "donem_ici", "Dönem içi"


class Ogrenim(models.TextChoices):
    DERS = "ders", "Derslerim devam ediyor"
    STAJ = "staj", "Bütün derslerimi geçtim, yalnızca stajım kaldı"


class Basvuru(models.Model):
    """Bir staj başvurusu. Taslakta alanlar eksik olabilir; kurallar kontrol.py'dedir."""

    class Durum(models.TextChoices):
        TASLAK = "taslak", "Taslak"
        HAZIR = "hazir", "Form hazır"

    class Asama(models.TextChoices):
        """Komisyon süreci; yalnızca surec.py değiştirir. `durum` ise formun kendisidir."""
        HAZIRLIK = "hazirlik", "Öğrenci hazırlıyor"
        INCELEMEDE = "incelemede", "Komisyon incelemesinde"
        DUZELTME = "duzeltme", "Düzeltme istendi"
        ONAY = "onay", "Onaylandı"
        RET = "ret", "Reddedildi"
        IPTAL = "iptal", "İptal edildi"  # öğrencinin talebiyle

    ogrenci = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, related_name="basvurular", verbose_name="öğrenci")
    staj_no = models.PositiveSmallIntegerField("staj", choices=StajNo.choices)
    durum = models.CharField(max_length=10, choices=Durum.choices, default=Durum.TASLAK)
    asama = models.CharField("aşama", max_length=10, choices=Asama.choices, default=Asama.HAZIRLIK)
    olusturma = models.DateTimeField(auto_now_add=True)
    guncelleme = models.DateTimeField(auto_now=True)

    donem = models.CharField("staj dönemi", max_length=10, choices=Donem.choices, blank=True)

    tc = models.CharField("TC kimlik numarası", max_length=11, blank=True)
    uyruk = models.CharField("uyruk", max_length=40, blank=True, default="T.C.")
    dogum_tarihi = models.DateField("doğum tarihi", null=True, blank=True)
    telefon = models.CharField("cep telefonu", max_length=30, blank=True)
    # Boşsa okul e-postası kullanılır; giriş her zaman okul e-postasıyladır.
    eposta = models.CharField("iletişim e-postası", max_length=254, blank=True)
    # Komisyonun daha önce kabul ettiği iş günleri; bir kısmı reddedilmiş olabilir.
    onceki_gun_1 = models.PositiveSmallIntegerField("kabul edilen Staj I günü", null=True, blank=True)
    onceki_gun_2 = models.PositiveSmallIntegerField("kabul edilen Staj II günü", null=True, blank=True)

    firma = models.CharField("firma adı", max_length=200, blank=True)
    faaliyet = models.CharField("faaliyet alanı", max_length=200, blank=True)
    firma_sgk_no = models.CharField("işyeri SGK sicil no", max_length=40, blank=True)  # dönem içi formu ve EK-2 ister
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
    # Yalnızca dönem içi stajda: haftanın çalışılan günleri (0 pazartesi – 4 cuma).
    calisma_gunleri = models.JSONField("çalışılacak günler", default=list, blank=True)
    ogrenim = models.CharField("öğrenim durumu", max_length=10, choices=Ogrenim.choices, blank=True)
    # [{"ad", "gunler": [0–4], "devam": devam zorunlu mu}]; yalnızca dersi olan öğrencide.
    dersler = models.JSONField("dersler", default=list, blank=True)
    ders_cakismasi = models.BooleanField("o günlerde devam zorunlu ders veya sınav var", null=True, blank=True)
    baslama_gerekcesi = models.CharField("pazartesi başlamama gerekçesi", max_length=500, blank=True)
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
    banka = models.CharField("firmanın bankası ve şubesi", max_length=120, blank=True)
    iban = models.CharField("firma IBAN", max_length=34, blank=True)

    # Staj bitince komisyonun kararı (sonuc.py). Boşsa staj sonuçlanmamıştır.
    kabul_gun = models.PositiveSmallIntegerField("kabul edilen iş günü", null=True, blank=True)
    ret_gun = models.PositiveSmallIntegerField("reddedilen iş günü", null=True, blank=True)

    KISISEL_ALANLAR = ["tc", "uyruk", "dogum_tarihi", "telefon", "eposta"]
    KATKI_ALANLARI = ["ucret_tutari", "vergi_no", "vergi_dairesi", "banka", "iban"]

    class Meta:
        verbose_name = "başvuru"
        verbose_name_plural = "başvurular"
        ordering = ["staj_no", "pk"]
        # Reddedilen günler için aynı staja yeni başvuru açılır; sonuçlanan eskisi saklanır.
        constraints = [models.UniqueConstraint(
            fields=["ogrenci", "staj_no"], condition=models.Q(kabul_gun__isnull=True), name="ogrencinin_her_staji_tek")]

    def __str__(self):
        return f"{self.ogrenci} · {self.get_staj_no_display()}"

    @property
    def hazir(self):
        return self.durum == self.Durum.HAZIR

    @property
    def duzenlenebilir(self):
        """Komisyondayken ve onaylandıktan sonra form ve belgeler değişmez."""
        return self.asama not in (self.Asama.INCELEMEDE, self.Asama.ONAY)

    @property
    def son_islem(self):
        return next(iter(self.islemler.all()), None)

    @property
    def asama_islemi(self):
        """Başvuruyu şimdiki aşamasına getiren işlem."""
        return next((i for i in self.islemler.all() if i.tur not in Islem.ASAMA_DISI), None)

    @property
    def onayli_belge(self):
        """Komisyonun imzalayıp yüklediği belge; onay kalkıp yeniden verildiyse eskisi sayılmaz."""
        if self.asama != self.Asama.ONAY:
            return None
        return next((s for s in self.belgeler.all()
                     if s.tur == Belge.Tur.ONAYLI and s.yukleme >= self.asama_islemi.zaman), None)

    @property
    def buroya_gonderim(self):
        """Şimdiki onayla büroya gönderildiyse zamanı."""
        if self.asama != self.Asama.ONAY:
            return None
        return max((g.gonderim for g in self.buro_gonderimleri.all()
                    if g.gonderim and g.zaman > self.asama_islemi.zaman), default=None)

    @property
    def son_ret(self):
        """Retten ya da iptalden önceki belgeler yeni başvuru için geçmez."""
        return next((i.zaman for i in self.islemler.all() if i.tur in (Islem.Tur.RET, Islem.Tur.IPTAL)), None)

    @property
    def sonuclandi(self):
        return self.kabul_gun is not None

    @property
    def sonuc_islemi(self):
        return next((i for i in self.islemler.all() if i.tur == Islem.Tur.SONUC), None)

    @property
    def sonuc_adi(self):
        if not self.sonuclandi:
            return ""
        return ("Staj kabul edildi" if not self.ret_gun else "Stajın bir kısmı kabul edildi" if self.kabul_gun
                else "Staj reddedildi")

    @property
    def sonuc_metni(self):
        if not self.sonuclandi:
            return ""
        return ", ".join(f"{gun} iş günü {ad} edildi" for gun, ad in ((self.kabul_gun, "kabul"), (self.ret_gun, "ret")) if gun)

    @property
    def toplam_kabul(self):
        """Bu stajda, önceki başvurularla birlikte kabul edilen gün."""
        return (getattr(self, f"onceki_gun_{self.staj_no}") or 0) + (self.kabul_gun or 0)

    @property
    def onceki_staj(self):
        """Formdaki "daha önce kabul edilen staj gün sayıları ve türleri" kutusunun metni."""
        gunler = ((StajNo.BIR, self.onceki_gun_1), (StajNo.IKI, self.onceki_gun_2))
        return ", ".join(f"{no.label} / {gun} iş günü" for no, gun in gunler if gun)

    def kalan_gun(self, staj_gunu):
        """Bir kısmı kabul edilmiş stajda yalnızca eksik günler yapılır (Yönerge md. 7/1-g)."""
        kabul = (self.onceki_gun_1 if self.staj_no == StajNo.BIR else self.onceki_gun_2) or 0
        return staj_gunu - kabul if kabul < staj_gunu else staj_gunu

    @property
    def iletisim_eposta(self):
        return self.eposta or self.ogrenci.email

    @property
    def donem_ici(self):
        return self.donem == Donem.DONEM_ICI

    @property
    def gunler(self):
        """Hafta içi çalışılan günler; yaz stajında hepsi."""
        return tuple(self.calisma_gunleri) if self.donem_ici else (0, 1, 2, 3, 4)

    @property
    def ders_belgesi_adi(self):
        return "Transkript" if self.ogrenim == Ogrenim.STAJ else "Ders programı"

    @property
    def ders_satirlari(self):
        adlar = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma")
        return [f"{d['ad']}: {', '.join(adlar[g] for g in d['gunler'])} ({'devam zorunlu' if d['devam'] else 'devam zorunlu değil'})"
                for d in self.dersler]

    @property
    def sgk_no_gerekli(self):
        return not self.yurt_disi and (self.donem_ici or bool(self.katki_istenebilir and self.devlet_katkisi))

    @property
    def belge_adi(self):
        return ("Ara Dönem / Yaz Dönemi Zorunlu Staj Kabul Formu (KDYS.FR.0400)" if self.donem_ici
                else "EK-1 Zorunlu Staj Kabul Formu (KDYS.FR.0296)")

    @property
    def katki_istenebilir(self):
        return bool(self.ucret) and not self.yurt_disi

    def gereksizleri_temizle(self):
        """Seçime göre gerekmeyen bilgileri saklamaz."""
        if self.donem_ici:
            self.yaz_ogretimi = None
        else:
            self.calisma_gunleri, self.ogrenim = [], ""
        if self.ogrenim != Ogrenim.DERS:
            self.dersler, self.ders_cakismasi = [], None
        if not self.katki_istenebilir:
            self.devlet_katkisi = None
        if not self.devlet_katkisi:
            for alan in self.KATKI_ALANLARI:
                setattr(self, alan, self._meta.get_field(alan).get_default())
        if not self.sgk_no_gerekli:
            self.firma_sgk_no = ""


def _dosya_yolu(belge, ad):
    return f"belgeler/{uuid4().hex}.pdf"  # öğrencinin verdiği dosya adı kullanılmaz


class Belge(models.Model):
    """Öğrencinin yüklediği imzalı belgenin bir sürümü. Yükleme kuralları belge.py'dedir."""

    class Tur(models.TextChoices):
        KABUL = "kabul", "Kabul formu"
        EK2 = "ek2", "EK-2"
        DERS = "ders", "Ders programı ya da transkript"  # yalnızca dönem içi stajda
        ONAYLI = "onayli", "Komisyon onaylı kabul formu"  # komisyon yükler

    OGRENCI_TURLERI = (Tur.KABUL, Tur.EK2, Tur.DERS)

    basvuru = models.ForeignKey(Basvuru, models.PROTECT, related_name="belgeler", verbose_name="başvuru")
    tur = models.CharField("tür", max_length=10, choices=Tur.choices)
    surum = models.PositiveSmallIntegerField("sürüm")
    dosya = models.FileField(upload_to=_dosya_yolu)
    ozet = models.CharField("SHA-256", max_length=64)
    yukleme = models.DateTimeField("yükleme zamanı", auto_now_add=True)
    # Yükleme anındaki durum: form ya da ayarlar sonradan değişse de aynı kalır.
    baslama = models.DateField("başlama tarihi")
    kalan_gun = models.PositiveSmallIntegerField("staja kalan gün", help_text="Resmî tatiller sayılmaz.")
    gec = models.BooleanField("son yükleme gününden sonra", default=False)
    bilgiler = models.JSONField("belgede yazması gerekenler")

    class Meta:
        verbose_name = "belge"
        verbose_name_plural = "belgeler"
        ordering = ["basvuru", "tur", "-surum"]
        constraints = [models.UniqueConstraint(fields=["basvuru", "tur", "surum"], name="belge_surumu_tek")]

    def __str__(self):
        return f"{self.basvuru} · {self.get_tur_display()} · {self.surum}. sürüm"


class OnKontrol(models.Model):
    """Yapay zekânın bir belge sürümünde okudukları. Karşılaştırma onkontrol.py'dedir."""

    belge = models.OneToOneField(Belge, models.CASCADE, related_name="on_kontrol")
    okunan = models.JSONField()
    model = models.CharField(max_length=80)
    zaman = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "ön inceleme"
        verbose_name_plural = "ön incelemeler"

    def __str__(self):
        return str(self.belge)


class Islem(models.Model):
    """Başvurunun geçmişi: kim, ne zaman, ne yaptı, neden? Kayıtlar değiştirilmez."""

    class Tur(models.TextChoices):
        GONDERIM = "gonderim", "Komisyona gönderildi"
        GERI_CEKME = "geri_cekme", "Öğrenci geri çekti"
        DUZELTME = "duzeltme", "Düzeltme istendi"
        ONAY = "onay", "Onaylandı"
        RET = "ret", "Reddedildi"
        ILETIM = "iletim", "Onaylı belge öğrenciye iletildi"
        DEFTER_GONDERIM = "defter_gonderim", "Defter komisyona gönderildi"
        DEFTER_DUZELTME = "defter_duzeltme", "Defterde düzeltme istendi"
        DEFTER_KABUL = "defter_kabul", "Defter kabul edildi"
        SICIL = "sicil", "Sicil fişi yüklendi"
        SONUC = "sonuc", "Staj sonuçlandırıldı"
        TALEP = "talep", "Öğrenci talep gönderdi"
        TALEP_KABUL = "talep_kabul", "Talep kabul edildi"
        TALEP_RET = "talep_ret", "Talep reddedildi"
        IPTAL = "iptal", "Staj iptal edildi"

    DEFTER_TURLERI = (Tur.DEFTER_GONDERIM, Tur.DEFTER_DUZELTME, Tur.DEFTER_KABUL)
    TALEP_TURLERI = (Tur.TALEP, Tur.TALEP_KABUL, Tur.TALEP_RET)
    ASAMA_DISI = (Tur.ILETIM, *DEFTER_TURLERI, *TALEP_TURLERI, Tur.SICIL, Tur.SONUC)  # başvurunun aşamasını değiştirmeyenler

    basvuru = models.ForeignKey(Basvuru, models.PROTECT, related_name="islemler", verbose_name="başvuru")
    tur = models.CharField("işlem", max_length=20, choices=Tur.choices)
    kisi = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, related_name="+", verbose_name="kişi")
    zaman = models.DateTimeField(auto_now_add=True)
    aciklama = models.TextField("gerekçe", max_length=2000, blank=True)

    class Meta:
        verbose_name = "işlem"
        verbose_name_plural = "işlemler"
        ordering = ["-pk"]

    def __str__(self):
        return f"{self.basvuru} · {self.get_tur_display()}"


def _rapor_yolu(talep, ad):
    return f"raporlar/{uuid4().hex}.pdf"


class Talep(models.Model):
    """Onaylı stajda öğrencinin bildirdiği sağlık raporu ya da istediği değişiklik/iptal. Kurallar talep.py'dedir."""

    class Tur(models.TextChoices):
        RAPOR = "rapor", "Sağlık raporu"
        DEGISIKLIK = "degisiklik", "Tarih ya da işyeri değişikliği"
        IPTAL = "iptal", "Stajın iptali"

    class Durum(models.TextChoices):
        BEKLIYOR = "bekliyor", "Komisyonun kararı bekleniyor"
        KABUL = "kabul", "Kabul edildi"
        RET = "ret", "Reddedildi"
        DUSTU = "dustu", "Başvurunun durumu değiştiği için düştü"

    basvuru = models.ForeignKey(Basvuru, models.PROTECT, related_name="talepler", verbose_name="başvuru")
    tur = models.CharField("tür", max_length=10, choices=Tur.choices)
    durum = models.CharField(max_length=10, choices=Durum.choices, default=Durum.BEKLIYOR)
    aciklama = models.TextField("açıklama", max_length=2000, blank=True)
    # Yalnızca raporda. Dosyayı öğrenci ve komisyondan başkası göremez.
    ilk = models.DateField("raporun ilk günü", null=True, blank=True)
    son = models.DateField("raporun son günü", null=True, blank=True)
    dosya = models.FileField(upload_to=_rapor_yolu, blank=True)
    ozet = models.CharField("SHA-256", max_length=64, blank=True)
    zaman = models.DateTimeField(auto_now_add=True)
    karar_notu = models.TextField("komisyonun açıklaması", max_length=2000, blank=True)

    class Meta:
        verbose_name = "talep"
        verbose_name_plural = "talepler"
        ordering = ["-pk"]

    def __str__(self):
        return f"{self.basvuru} · {self.baslik}"

    @property
    def baslik(self):
        aralik = f", {self.ilk:%d.%m.%Y} – {self.son:%d.%m.%Y}" if self.ilk else ""
        return self.get_tur_display() + aralik

    @property
    def bekliyor(self):
        return self.durum == self.Durum.BEKLIYOR


class Bildirim(models.Model):
    """Bir işlem için bir kişiye giden e-posta. `gonderim` boşsa henüz gönderilememiştir."""

    islem = models.ForeignKey(Islem, models.PROTECT, related_name="bildirimler", verbose_name="işlem")
    alici = models.EmailField("alıcı")
    konu = models.CharField(max_length=400)
    govde = models.TextField("metin")
    olusturma = models.DateTimeField("oluşturma", auto_now_add=True)
    gonderim = models.DateTimeField("gönderim", null=True, blank=True)
    hata = models.CharField(max_length=300, blank=True)

    class Meta:
        verbose_name = "bildirim"
        verbose_name_plural = "bildirimler"
        ordering = ["-pk"]

    def __str__(self):
        return f"{self.alici}: {self.konu}"


def _liste_yolu(gonderim, ad):
    return f"buro/{uuid4().hex}.xlsx"


class BuroGonderimi(models.Model):
    """Staj bürosuna e-postayla giden bir EK-3 listesi. `gonderim` boşsa e-posta henüz gitmemiştir."""

    bolum = models.ForeignKey("hesaplar.Bolum", models.PROTECT, related_name="+", verbose_name="bölüm")
    kisi = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, related_name="+", verbose_name="gönderen")
    basvurular = models.ManyToManyField(Basvuru, related_name="buro_gonderimleri", verbose_name="başvurular")
    sayi = models.PositiveSmallIntegerField("öğrenci sayısı")
    alici = models.EmailField("alıcı")
    dosya = models.FileField(upload_to=_liste_yolu)
    zaman = models.DateTimeField(auto_now_add=True)
    gonderim = models.DateTimeField("gönderim", null=True, blank=True)

    class Meta:
        verbose_name = "büro gönderimi"
        verbose_name_plural = "büro gönderimleri"
        ordering = ["-pk"]

    def __str__(self):
        return f"{self.bolum}, {self.sayi} öğrenci"


def _sablon_yolu(sablon, ad):
    return f"sablonlar/{sablon.tur}-{uuid4().hex}{'.xlsx' if sablon.tur == Sablon.Tur.EK3 else '.pdf'}"


class Sablon(models.Model):
    """Yöneticinin yenilediği boş resmî form. Kayıt silinirse uygulamayla gelen şablona dönülür."""

    class Tur(models.TextChoices):
        EK1 = "ek1", "EK-1 kabul formu, yaz (KDYS.FR.0296)"
        DONEM_ICI = "donem_ici", "Kabul formu, dönem içi (KDYS.FR.0400)"
        EK2 = "ek2", "EK-2 (KDYS.FR.0298)"
        EK3 = "ek3", "EK-3 listesi (Excel)"

    tur = models.CharField("form", max_length=10, choices=Tur.choices, unique=True)
    dosya = models.FileField(upload_to=_sablon_yolu, help_text="Boş form. EK-3 için Excel (.xlsx), diğerleri için PDF.")
    guncelleme = models.DateTimeField("güncelleme", auto_now=True)

    class Meta:
        verbose_name = "şablon"
        verbose_name_plural = "şablonlar"

    def __str__(self):
        return self.get_tur_display()


class Defter(models.Model):
    """Onaylı stajın defteri. Kurallar ve aşama değişiklikleri defter.py'dedir."""

    class Asama(models.TextChoices):
        HAZIRLIK = "hazirlik", "Gönderilmedi"
        INCELEMEDE = "incelemede", "Komisyon incelemesinde"
        DUZELTME = "duzeltme", "Düzeltme istendi"
        KABUL = "kabul", "Kabul edildi"

    basvuru = models.OneToOneField(Basvuru, models.PROTECT, related_name="defter", verbose_name="başvuru")
    asama = models.CharField("aşama", max_length=10, choices=Asama.choices, default=Asama.HAZIRLIK)
    vlog = models.CharField("vlog bağlantısı", max_length=300, blank=True)
    degisim = models.DateTimeField("öğrencinin son yüklemesi", null=True, blank=True)

    class Meta:
        verbose_name = "staj defteri"
        verbose_name_plural = "staj defterleri"

    def __str__(self):
        return f"{self.basvuru} · defter"


def _defter_yolu(dosya, ad):
    return f"defterler/{uuid4().hex}.pdf"


class DefterDosyasi(models.Model):
    """Öğrencinin yüklediği PDF: defterin tamamı ya da tek sayfası. Silinmez."""

    defter = models.ForeignKey(Defter, models.PROTECT, related_name="dosyalar")
    dosya = models.FileField(upload_to=_defter_yolu)
    ozet = models.CharField("SHA-256", max_length=64)
    yukleme = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]


class DefterSayfasi(models.Model):
    """Defterin bir sayfasının bir sürümü; görüntüsü `kaynak` dosyanın `kaynak_no`. sayfasıdır."""

    defter = models.ForeignKey(Defter, models.PROTECT, related_name="sayfalar")
    no = models.PositiveSmallIntegerField("sayfa")
    surum = models.PositiveSmallIntegerField("sürüm")
    kaynak = models.ForeignKey(DefterDosyasi, models.PROTECT, related_name="+")
    kaynak_no = models.PositiveSmallIntegerField()
    yukleme = models.DateTimeField(auto_now_add=True)
    guncel = models.BooleanField(default=True)
    sorun = models.CharField(max_length=300, blank=True)  # komisyonun notu

    class Meta:
        ordering = ["no", "surum"]
        constraints = [
            models.UniqueConstraint(fields=["defter", "no", "surum"], name="defter_sayfa_surumu_tek"),
            models.UniqueConstraint(fields=["defter", "no"], condition=models.Q(guncel=True), name="guncel_sayfa_tek"),
        ]


class SayfaOkumasi(models.Model):
    """Yapay zekânın bir defter sayfasında okudukları. Karşılaştırma defter_analizi.py'dedir."""

    sayfa = models.OneToOneField(DefterSayfasi, models.CASCADE, related_name="okuma")
    okunan = models.JSONField()
    model = models.CharField(max_length=80)
    zaman = models.DateTimeField(auto_now_add=True)


class DefterOzeti(models.Model):
    """Yapay zekânın defter özeti; `sayfalar` değiştiyse eskimiştir."""

    defter = models.OneToOneField(Defter, models.CASCADE, related_name="ozeti")
    metin = models.TextField(blank=True)
    sayfalar = models.JSONField()
    model = models.CharField(max_length=80, blank=True)
    zaman = models.DateTimeField(auto_now=True)


def _sicil_yolu(fis, ad):
    return f"sicil/{uuid4().hex}.pdf"


class SicilFisi(models.Model):
    """İşyeri amirinin gizli değerlendirmesi. Yalnızca komisyon yükler ve görür; geçerli olan son sürümdür."""

    class Not(models.TextChoices):
        A = "A", "A (pekiyi)"
        B = "B", "B (iyi)"
        C = "C", "C (orta)"
        D = "D", "D (başarısız)"

    OLCUTLER = (("devam", "Devam durumu"), ("sorumluluk", "Sorumluluk duygusu"), ("zaman", "İşi vaktinde ve tam yapma"),
                ("grup", "Grup çalışmasına yatkınlık"), ("gelisim", "Kendisini geliştirme isteği"))

    basvuru = models.ForeignKey(Basvuru, models.PROTECT, related_name="sicil_fisleri", verbose_name="başvuru")
    surum = models.PositiveSmallIntegerField("sürüm")
    dosya = models.FileField(upload_to=_sicil_yolu)
    ozet = models.CharField("SHA-256", max_length=64)
    notlar = models.JSONField()
    kisi = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, related_name="+", verbose_name="yükleyen")
    yukleme = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["basvuru", "-surum"]
        constraints = [models.UniqueConstraint(fields=["basvuru", "surum"], name="sicil_surumu_tek")]

    @property
    def not_listesi(self):
        return [(ad, self.notlar[alan]) for alan, ad in self.OLCUTLER]

    @property
    def basarisiz(self):
        return self.Not.D in self.notlar.values()
