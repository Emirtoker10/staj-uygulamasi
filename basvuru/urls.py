from django.urls import path

from . import defter_sayfalari as defter
from . import komisyon, views

urlpatterns = [
    path("liste/", komisyon.liste, name="basvurular"),
    path("buro/", komisyon.buro_sayfasi, name="buro"),
    path("buro/excel/", komisyon.buro_excel, name="buro_excel"),
    path("buro/gonder/", komisyon.buro_gonder, name="buro_gonder"),
    path("buro/<int:pk>/", komisyon.buro_dosyasi, name="buro_dosyasi"),
    path("defterler/", defter.liste, name="defterler"),
    path("defter/sablon/<str:tur>/", defter.sablon, name="defter_sablonu"),
    path("defter/sayfa/<int:pk>/", defter.goruntu, name="defter_goruntu"),
    path("defter/sayfa/<int:pk>/isaretle/", defter.isaretle, name="defter_isaretle"),
    path("<int:pk>/defter/", defter.ogrenci_sayfasi, name="defter"),
    path("<int:pk>/defter/yukle/", defter.yukle, name="defter_yukle"),
    path("<int:pk>/defter/yukle/<int:no>/", defter.sayfa_yukle, name="defter_sayfa_yukle"),
    path("<int:pk>/defter/gonder/", defter.gonder, name="defter_gonder"),
    path("<int:pk>/defter/pdf/", defter.pdf, name="defter_pdf"),
    path("<int:pk>/defter/inceleme/", defter.inceleme, name="defter_inceleme"),
    path("<int:pk>/defter/karar/", defter.karar, name="defter_karar"),
    path("<int:pk>/onayli-belge/", komisyon.onayli_belge, name="onayli_belge"),
    path("<int:pk>/inceleme/", komisyon.inceleme, name="inceleme"),
    path("<int:pk>/karar/", komisyon.karar, name="karar_ver"),
    path("<int:pk>/gonder/", views.gonder, name="basvuru_gonder"),
    path("<int:pk>/geri-cek/", views.geri_cek, name="basvuru_geri_cek"),
    path("yeni/<int:staj_no>/", views.baslat, name="basvuru_baslat"),
    path("<int:pk>/", views.ozet, name="basvuru_ozet"),
    path("<int:pk>/duzenle/", views.duzenle, name="basvuru_duzenle"),
    path("<int:pk>/denetle/", views.denetle, name="basvuru_denetle"),
    path("<int:pk>/ek-1/", views.ek1, name="basvuru_ek1"),
    path("<int:pk>/ek-2/", views.ek2, name="basvuru_ek2"),
    path("<int:pk>/ek-3/", views.ek3, name="basvuru_ek3"),
    path("<int:pk>/yukle/<str:tur>/", views.belge_yukle, name="belge_yukle"),
    path("belge/<int:pk>/", views.belge_ac, name="belge_ac"),
    path("<int:pk>/sil/", views.sil, name="basvuru_sil"),
]
