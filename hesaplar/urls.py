from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("giris/", views.giris, name="giris"),
    path("giris/kod/", views.giris_kod, name="giris_kod"),
    path("cikis/", LogoutView.as_view(), name="cikis"),
    path("panel/", views.panel, name="panel"),
    path("profil/", views.profil, name="profil"),
    path("ogrenciler/", views.ogrenciler, name="ogrenciler"),
    path("ogrenciler/<int:pk>/", views.ogrenci, name="ogrenci"),
]
