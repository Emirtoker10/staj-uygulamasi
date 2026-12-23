from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError

from denetim.motor import tam_sozcukler

from .models import Kullanici, numaradan_bolum


def ad_dogrula(deger):
    """EK-1 denetim kuralı 2: yalnızca harf ve boşluk, her sözcük en az iki harf."""
    sozcukler = tam_sozcukler(deger)
    if not sozcukler:
        raise ValidationError("Yalnızca harf kullanın; her sözcük en az iki harf olmalı.")
    return " ".join(sozcukler)


def ogrenci_no_ayikla(eposta):
    """Öğrenci adresiyse numarayı, değilse None döndürür."""
    yerel, _, alan = eposta.rpartition("@")
    return yerel if alan == settings.OGRENCI_EPOSTA_ALANI else None


class EpostaFormu(forms.Form):
    eposta = forms.EmailField(
        label="Okul e-posta adresi",
        help_text=f"Öğrenciler: ogrencinumarasi@{settings.OGRENCI_EPOSTA_ALANI}",
        widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": True}),
    )

    def clean_eposta(self):
        eposta = self.cleaned_data["eposta"].lower()
        no = ogrenci_no_ayikla(eposta)
        if no is not None:
            numaradan_bolum(no)
        return eposta


class KodFormu(forms.Form):
    kod = forms.RegexField(
        r"^[0-9]{6}$", label="6 haneli kod", error_messages={"invalid": "Kod 6 rakamdan oluşur."},
        widget=forms.TextInput(attrs={
            "inputmode": "numeric", "autocomplete": "one-time-code", "maxlength": 6, "autofocus": True, "class": "kod"}),
    )


class ProfilFormu(forms.ModelForm):
    class Meta:
        model = Kullanici
        fields = ["first_name", "last_name"]
        labels = {"first_name": "Ad", "last_name": "Soyad"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for alan in self.fields.values():
            alan.required = True

    def clean_first_name(self):
        return ad_dogrula(self.cleaned_data["first_name"])

    def clean_last_name(self):
        return ad_dogrula(self.cleaned_data["last_name"])
