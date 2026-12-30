import re

from django import forms
from django.template.loader import render_to_string

from .models import Basvuru, Donem, Ogrenim

EVET_HAYIR = ["yurt_disi", "cumartesi", "ders_cakismasi", "yaz_ogretimi", "ucret", "devlet_katkisi"]

GUNLER = list(enumerate(["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma"]))

BOLUMLER = [
    ("Staj dönemi", ["donem"]),
    ("Öğrenci", ["tc", "uyruk", "dogum_tarihi", "telefon", "eposta", "onceki_gun_1", "onceki_gun_2"]),
    ("Staj yapılacak yer", [
        "firma", "faaliyet", "firma_adres", "firma_telefon", "firma_faks", "firma_eposta",
        "calisan_sayisi", "muhendis_sayisi", "muhendis_alanlari", "yurt_disi", "firma_sgk_no"]),
    ("Tarihler", ["calisma_gunleri", "ogrenim", "dersler", "ders_cakismasi", "cumartesi", "yaz_ogretimi", "baslama", "baslama_gerekcesi", "bitis"]),
    ("Firma yetkilisi", ["yetkili_ad", "yetkili_unvan", "yetkili_eposta", "yetkili_telefon"]),
    ("Ücret", ["ucret", "devlet_katkisi", *Basvuru.KATKI_ALANLARI]),
]


class DersTablosu(forms.Widget):
    """Her satırı bir ders: adı, günleri ve devam zorunluluğu. Betik, boş satırları istendikçe açar."""

    SATIR = 15
    use_fieldset = True

    def value_from_datadict(self, data, files, name):
        dersler = []
        for i in range(self.SATIR):
            gunler = data.getlist(f"{name}-{i}-gun") if hasattr(data, "getlist") else data.get(f"{name}-{i}-gun", [])
            ders = {"ad": " ".join(data.get(f"{name}-{i}-ad", "").split())[:80],
                    "gunler": sorted({int(g) for g in gunler if g in ("0", "1", "2", "3", "4")}),
                    "devam": bool(data.get(f"{name}-{i}-devam"))}
            if ders["ad"] or ders["gunler"]:
                dersler.append(ders)
        return dersler

    def value_omitted_from_data(self, data, files, name):
        return False

    def id_for_label(self, id_):
        return ""

    def render(self, name, value, attrs=None, renderer=None):
        dersler = value or []
        satirlar = [dersler[i] if i < len(dersler) else {} for i in range(self.SATIR)]
        return render_to_string("basvuru/dersler.html", {
            "ad": name, "gunler": GUNLER, "satirlar": satirlar, "acik": max(len(dersler) + 1, 3)})


class DerslerAlani(forms.Field):
    widget = DersTablosu

    def has_changed(self, initial, data):
        return (initial or []) != (data or [])


class BasvuruFormu(forms.ModelForm):
    """Yalnızca değerlerin türüne bakar; boş ve kurala uymayan alanlar taslakta kalabilir."""

    class Meta:
        model = Basvuru
        fields = [a for _, alanlar in BOLUMLER for a in alanlar]
        labels = {
            "donem": "Stajınızı ne zaman yapacaksınız?", "calisma_gunleri": "Haftanın hangi günleri çalışacaksınız?",
            "ders_cakismasi": "Seçtiğiniz günlerde devam zorunluluğu olan dersiniz veya sınavınız var mı?",
            "tc": "TC kimlik numarası", "uyruk": "Uyruk", "dogum_tarihi": "Doğum tarihi", "telefon": "Cep telefonunuz",
            "eposta": "İletişim e-postanız",
            "onceki_gun_1": "Daha önce kabul edilen Staj I günü (varsa)",
            "onceki_gun_2": "Daha önce kabul edilen Staj II günü (varsa)", "firma": "Firma adı", "faaliyet": "Faaliyet alanı",
            "firma_adres": "Adres", "firma_telefon": "Telefon", "firma_faks": "Faks (varsa)", "firma_eposta": "E-posta",
            "calisan_sayisi": "Çalışan sayısı", "muhendis_sayisi": "Mühendis sayısı",
            "muhendis_alanlari": "Mühendislerin alanları", "yurt_disi": "Staj yurt dışında mı?",
            "baslama_gerekcesi": "Neden haftanın ilk iş gününde başlamıyorsunuz?",
            "baslama": "Başlama tarihi", "bitis": "Bitiş tarihi", "cumartesi": "Cumartesi günleri çalışacak mısınız?",
            "yaz_ogretimi": "O yaz, yaz öğretiminden ders alacak mısınız?", "yetkili_ad": "Ad soyad",
            "yetkili_unvan": "Görev unvanı", "yetkili_eposta": "E-posta", "yetkili_telefon": "Telefon",
            "ucret": "Firmadan ücret alacak mısınız?",
            "devlet_katkisi": "Firma, ücretin bir kısmını devletten isteyecek mi?",
            "ucret_tutari": "Toplam ücret (TL)", "vergi_no": "Firmanın vergi numarası", "vergi_dairesi": "Vergi dairesi",
            "firma_sgk_no": "İşyeri SGK sicil numarası", "banka": "Firmanın bankası ve şubesi", "iban": "Firmanın IBAN'ı",
        }
        help_texts = {
            "tc": "Yabancı öğrenciler 99 ile başlayan numarayı yazar.",
            "eposta": "Kabul formuna bu adres yazılır; güncel kullandığınız adres olabilir. Boş bırakırsanız okul e-postanız yazılır.",
            "onceki_gun_1": "Komisyonun kabul ettiği iş günü sayısı (ör. 20). Yoksa boş bırakın.",
            "onceki_gun_2": "Yoksa boş bırakın.",
            "donem": "Kabul formunuz bu seçime göre hazırlanır.",
            "calisma_gunleri": "Cumartesi dahil haftada en az üç gün.",
            "baslama_gerekcesi": "Yalnızca staj pazartesi başlamayacaksa yazın. Geçerli olup olmadığına komisyon karar verir.",
            "firma_telefon": "Alan koduyla yazın. Yurt dışındaysa ülke koduyla (+49 …).",
            "muhendis_alanlari": "Ör. 2 Bilgisayar, 1 Elektronik",
            "cumartesi": "Cumartesi stajı komisyon onayına bağlıdır.",
            "yaz_ogretimi": "Yaz öğretimi alan öğrenci, ders ve sınavlar sürerken staj yapamaz.",
            "yetkili_telefon": "Tam numara yazın; dahili varsa sonuna ekleyin (ör. 0266 … dahili 101).",
            "devlet_katkisi": "Kamu kurumları isteyemez. Bilmiyorsanız firmaya sorun.",
        }
        widgets = {
            **{a: forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}) for a in ("dogum_tarihi", "baslama", "bitis")},
            "tc": forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"}),
            "telefon": forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}),
            "eposta": forms.TextInput(attrs={"type": "email", "autocomplete": "email"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["eposta"].widget.attrs["placeholder"] = self.instance.ogrenci.email
        for ad in EVET_HAYIR:
            eski = self.fields[ad]
            self.fields[ad] = forms.TypedChoiceField(
                label=eski.label, help_text=eski.help_text, required=False, empty_value=None,
                choices=[("True", "Evet"), ("False", "Hayır")], coerce=lambda v: v == "True", widget=forms.RadioSelect)
        self.fields["donem"] = forms.ChoiceField(
            label=self.fields["donem"].label, help_text=self.fields["donem"].help_text, required=False,
            choices=Donem.choices, widget=forms.RadioSelect)
        self.fields["ogrenim"] = forms.ChoiceField(
            label="Öğrenim durumunuz", help_text="Dersiniz varsa ders programınızı, yoksa transkriptinizi yüklemeniz istenir.",
            required=False, choices=Ogrenim.choices, widget=forms.RadioSelect)
        self.fields["dersler"] = DerslerAlani(
            label="Bu dönem aldığınız dersler", required=False,
            help_text="Devam zorunluluğu olmayan dersin gününde staj yapabilirsiniz.")
        self.fields["calisma_gunleri"] = forms.TypedMultipleChoiceField(
            label=self.fields["calisma_gunleri"].label, help_text=self.fields["calisma_gunleri"].help_text,
            required=False, choices=GUNLER, coerce=int, empty_value=[], widget=forms.CheckboxSelectMultiple)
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
