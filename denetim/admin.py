from django.contrib import admin

from .models import DenetimAyari, StajDonemi, Tatil, Yariyil


@admin.register(DenetimAyari)
class DenetimAyariAdmin(admin.ModelAdmin):
    list_display = ["bolum", "staj_gunu", "en_az_gun_once", "buro_eposta"]


@admin.register(StajDonemi)
class StajDonemiAdmin(admin.ModelAdmin):
    list_display = ["yil", "baslangic", "bitis", "bitis_kesin", "yaz_ogretimi_baslangic", "yaz_ogretimi_bitis"]


@admin.register(Yariyil)
class YariyilAdmin(admin.ModelAdmin):
    list_display = ["ad", "baslangic"]


@admin.register(Tatil)
class TatilAdmin(admin.ModelAdmin):
    list_display = ["ad", "gun", "ay", "yil", "yarim_gun"]
    list_filter = ["yil", "yarim_gun"]
