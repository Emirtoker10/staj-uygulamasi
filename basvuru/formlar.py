import re

from django import forms

from .models import Basvuru

EVET_HAYIR = ["yurt_disi", "cumartesi", "yaz_ogretimi", "ucret", "devlet_katkisi"]

BOLUMLER = [
    ("Öğrenci", ["tc", "uyruk", "dogum_tarihi", "telefon", "onceki_staj"]),
    ("Staj yapılacak yer", [
        "firma", "faaliyet", "firma_adres", "firma_telefon", "firma_faks", "firma_eposta",
        "calisan_sayisi", "muhendis_sayisi", "muhendis_alanlari", "yurt_disi"]),
    ("Tarihler", ["cumartesi", "yaz_ogretimi", "baslama", "bitis"]),
    ("Firma yetkilisi", ["yetkili_ad", "yetkili_unvan", "yetkili_eposta", "yetkili_telefon"]),
    ("Ücret", ["ucret", "devlet_katkisi", *Basvuru.KATKI_ALANLARI]),
]


class BasvuruFormu(forms.ModelForm):
    """Yalnızca değerlerin türüne bakar; boş ve kurala uymayan alanlar taslakta kalabilir."""

    class Meta:
        model = Basvuru
        fields = [a for _, alanlar in BOLUMLER for a in alanlar]
        labels = {
            "tc": "TC kimlik numarası", "uyruk": "Uyruk", "dogum_tarihi": "Doğum tarihi", "telefon": "Cep telefonunuz",
            "onceki_staj": "Daha önce kabul edilen stajınız (varsa)", "firma": "Firma adı", "faaliyet": "Faaliyet alanı",
            "firma_adres": "Adres", "firma_telefon": "Telefon", "firma_faks": "Faks (varsa)", "firma_eposta": "E-posta",
            "calisan_sayisi": "Çalışan sayısı", "muhendis_sayisi": "Mühendis sayısı",
            "muhendis_alanlari": "Mühendislerin alanları", "yurt_disi": "Staj yurt dışında mı?",
            "baslama": "Başlama tarihi", "bitis": "Bitiş tarihi", "cumartesi": "Cumartesi günleri çalışacak mısınız?",
            "yaz_ogretimi": "O yaz, yaz öğretiminden ders alacak mısınız?", "yetkili_ad": "Ad soyad",
            "yetkili_unvan": "Görev unvanı", "yetkili_eposta": "E-posta", "yetkili_telefon": "Telefon",
            "ucret": "Firmadan ücret alacak mısınız?",
            "devlet_katkisi": "Firma, ücretin bir kısmını devletten isteyecek mi?",
            "ucret_tutari": "Toplam ücret (TL)", "vergi_no": "Firmanın vergi numarası", "vergi_dairesi": "Vergi dairesi",
            "firma_sgk_no": "Firmanın SGK numarası", "banka": "Firmanın bankası ve şubesi", "iban": "Firmanın IBAN'ı",
        }
        help_texts = {
            "tc": "Yabancı öğrenciler 99 ile başlayan numarayı yazar.",
            "onceki_staj": "Ör. Staj I / 20 iş günü",
            "firma_telefon": "Alan koduyla yazın.",
            "muhendis_alanlari": "Ör. 2 Bilgisayar, 1 Elektronik",
            "cumartesi": "Cumartesi stajı komisyon onayına bağlıdır.",
            "yaz_ogretimi": "Yaz öğretimi alan öğrenci, ders ve sınavlar sürerken staj yapamaz.",
            "yetkili_telefon": "Firmanın dahili numarası da olabilir.",
            "devlet_katkisi": "Kamu kurumları isteyemez. Bilmiyorsanız firmaya sorun.",
        }
        widgets = {
            **{a: forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}) for a in ("dogum_tarihi", "baslama", "bitis")},
            "tc": forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"}),
            "telefon": forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for ad in EVET_HAYIR:
            eski = self.fields[ad]
            self.fields[ad] = forms.TypedChoiceField(
                label=eski.label, help_text=eski.help_text, required=False, empty_value=None,
                choices=[("True", "Evet"), ("False", "Hayır")], coerce=lambda v: v == "True", widget=forms.RadioSelect)
        # Boşluklu yazılan numaralar da sığsın; boşluklar aşağıda atılır.
        for ad in ("tc", "vergi_no", "iban"):
            self.fields[ad] = forms.CharField(
                label=self.fields[ad].label, help_text=self.fields[ad].help_text, required=False,
                max_length=50, widget=forms.TextInput(attrs={"autocomplete": "off"}))

    def bolumler(self):
        return [(baslik, [self[a] for a in alanlar]) for baslik, alanlar in BOLUMLER]

    def _bosluksuz(self, ad, en_cok):
        deger = re.sub(r"\s", "", self.cleaned_data[ad]).upper()
        if len(deger) > en_cok:
            raise forms.ValidationError(f"En fazla {en_cok} karakter olabilir.")
        return deger

    def clean_tc(self):
        return self._bosluksuz("tc", 11)

    def clean_vergi_no(self):
        return self._bosluksuz("vergi_no", 11)

    def clean_iban(self):
        return self._bosluksuz("iban", 34)

    def clean(self):
        for ad in ("dogum_tarihi", "baslama", "bitis"):
            tarih = self.cleaned_data.get(ad)
            if tarih and not 1900 <= tarih.year <= 2100:
                self.add_error(ad, "Yılı kontrol edin.")
        return super().clean()
