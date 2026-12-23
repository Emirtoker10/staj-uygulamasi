from django.urls import path

from . import views

urlpatterns = [
    path("yeni/<int:staj_no>/", views.baslat, name="basvuru_baslat"),
    path("<int:pk>/", views.ozet, name="basvuru_ozet"),
    path("<int:pk>/duzenle/", views.duzenle, name="basvuru_duzenle"),
    path("<int:pk>/denetle/", views.denetle, name="basvuru_denetle"),
    path("<int:pk>/ek-1/", views.ek1, name="basvuru_ek1"),
    path("<int:pk>/sil/", views.sil, name="basvuru_sil"),
]
