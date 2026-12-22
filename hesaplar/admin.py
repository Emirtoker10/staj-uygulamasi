from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Kullanici

admin.site.register(Kullanici, UserAdmin)
