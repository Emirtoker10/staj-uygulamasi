import zipfile
from pathlib import Path

from django import forms
from django.core.exceptions import ValidationError

from .models import Icerik

Tur = Icerik.Tur
EN_BUYUK_MB = 20
OFFICE = {".docx": "word/document.xml", ".xlsx": "xl/workbook.xml"}


def dosya_denetle(dosya):
    """Uzantı ile içerik uyuşmalı; makro taşıyabilen eski Office biçimleri alınmaz."""
    uzanti = Path(dosya.name).suffix.lower()
    if dosya.size > EN_BUYUK_MB * 1024 * 1024:
        raise ValidationError(f"Dosya {EN_BUYUK_MB} MB'tan büyük olamaz.")
    uygun = False
    if uzanti == ".pdf":
        uygun = b"%PDF-" in dosya.read(1024)
    elif uzanti in OFFICE:
        try:
            with zipfile.ZipFile(dosya) as arsiv:
                uygun = OFFICE[uzanti] in arsiv.namelist()
        except zipfile.BadZipFile:
            pass
    dosya.seek(0)
    if not uygun:
        raise ValidationError("PDF, Word (.docx) ya da Excel (.xlsx) dosyası seçin.")


class IcerikFormu(forms.ModelForm):
    class Meta:
        model = Icerik
        fields = ["baslik", "metin", "dosya", "baglanti", "kaynak", "sira", "yayinda"]
        widgets = {"metin": forms.Textarea(attrs={"rows": 9}), "dosya": forms.FileInput(attrs={"accept": ".pdf,.docx,.xlsx"})}
        help_texts = {
            "metin": 'Satırın başına "- " yazarsanız madde olur. İnternet adresleri kendiliğinden bağlantıya dönüşür.',
            "dosya": f"PDF, Word ya da Excel; en çok {EN_BUYUK_MB} MB. Var olan dosya, yenisini seçmezseniz kalır.",
            "baglanti": "Dosya yerine internet adresi verilebilir (https:// ile başlar).",
            "kaynak": "Ör. Staj Yönergesi md. 6. Boş bırakılabilir.",
            "sira": "Küçük sayı üstte görünür.",
            "yayinda": "İşareti kaldırırsanız yalnızca komisyon görür.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        tur = self.instance.tur
        if tur == Tur.BELGE:
            self.fields["baslik"].label, self.fields["metin"].label = "Belgenin adı", "Açıklama"
            self.fields["metin"].widget.attrs["rows"] = 3
        else:
            del self.fields["dosya"], self.fields["baglanti"]
            self.fields["metin"].required = True
            if tur == Tur.SSS:
                self.fields["baslik"].label, self.fields["metin"].label = "Soru", "Cevap"

    def clean_dosya(self):
        dosya = self.cleaned_data["dosya"]
        if "dosya" in self.files:
            dosya_denetle(dosya)
        return dosya

    def clean(self):
        veri = super().clean()
        if self.instance.tur == Tur.BELGE and not self.errors and not veri.get("dosya") and not veri.get("baglanti"):
            raise ValidationError("Dosya yükleyin ya da bağlantı yazın.")
        return veri
