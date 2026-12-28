from django.contrib.auth.views import LogoutView
from django.urls import path

from . import demo, views

urlpatterns = [
    path("giris/", views.giris, name="giris"),
    path("giris/kod/", views.giris_kod, name="giris_kod"),
    path("demo/", demo.giris, name="demo_giris"),
    path("demo/belge/<str:ad>", demo.belge, name="demo_belge"),
    path("cikis/", LogoutView.as_view(), name="cikis"),
    path("panel/", views.panel, name="panel"),
    path("profil/", views.profil, name="profil"),
    path("ogrenciler/", views.ogrenciler, name="ogrenciler"),
    path("ogrenciler/<int:pk>/", views.ogrenci, name="ogrenci"),
]
