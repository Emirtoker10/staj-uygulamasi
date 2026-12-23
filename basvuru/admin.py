from django import forms
from django.contrib import admin, messages

from .bildirim import gonder
from .models import Bildirim, Sablon
from .sablon_denetimi import sablonu_denetle


class SablonFormu(forms.ModelForm):
    def clean(self):
        veri = super().clean()
        dosya, tur = veri.get("dosya"), veri.get("tur")
        if dosya and tur:
            icerik = dosya.read()
            dosya.seek(0)
            sablonu_denetle(tur, icerik)
        return veri


@admin.register(Sablon)
class SablonAdmin(admin.ModelAdmin):
    """Kaydı olmayan form için uygulamayla gelen şablon kullanılır."""

    form = SablonFormu
    list_display = ["tur", "guncelleme"]


@admin.register(Bildirim)
class BildirimAdmin(admin.ModelAdmin):
    """Yalnızca okunur; gönderilemeyen e-postalar buradan yeniden gönderilir."""

    list_display = ["konu", "alici", "olusturma", "gonderim", "hata"]
    list_filter = [("gonderim", admin.EmptyFieldListFilter), "islem__tur"]
    search_fields = ["alici", "konu"]
    actions = ["yeniden_gonder"]

    @admin.action(description="Gönderilmemiş olanları yeniden gönder")
    def yeniden_gonder(self, istek, sorgu):
        bekleyen = list(sorgu.filter(gonderim=None))
        sayi = gonder(bekleyen)
        self.message_user(istek, f"{len(bekleyen)} bildirimden {sayi} tanesi gönderildi.",
                          messages.SUCCESS if sayi == len(bekleyen) else messages.ERROR)

    def has_add_permission(self, istek):
        return False

    def has_change_permission(self, istek, nesne=None):
        return False

    def has_delete_permission(self, istek, nesne=None):
        return False
