from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Bolum, Kullanici


@admin.register(Bolum)
class BolumAdmin(admin.ModelAdmin):
    list_display = ["ad", "ogrenci_no_kodu", "ilk_ogrenci_yili"]


@admin.register(Kullanici)
class KullaniciAdmin(UserAdmin):
    list_display = ["username", "first_name", "last_name", "rol", "bolum", "is_active"]
    list_filter = ["rol", "bolum", "is_active"]
    search_fields = ["username", "ogrenci_no", "first_name", "last_name", "email"]
    readonly_fields = ["last_login", "date_joined"]
    fieldsets = [
        (None, {"fields": ["username", "password"]}),
        ("Kişi", {"fields": ["first_name", "last_name", "email"]}),
        ("Rol", {"fields": ["rol", "bolum", "ogrenci_no", "danisman", "is_active"]}),
        ("Tarihler", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [
        (None, {"classes": ["wide"], "fields": [
            "username", "usable_password", "password1", "password2",
            "first_name", "last_name", "email", "rol", "bolum", "ogrenci_no"]}),
    ]
