from django.urls import path

from . import views

urlpatterns = [
    path("", views.sayfa, name="bilgi"),
    path("dosya/<int:pk>/", views.dosya, name="bilgi_dosya"),
    path("duzenle/", views.duzenle, name="bilgi_duzenle"),
    path("duzenle/baslangic/", views.baslangic, name="bilgi_baslangic"),
    path("duzenle/yeni/<str:tur>/", views.ekle, name="bilgi_ekle"),
    path("duzenle/<int:pk>/", views.degistir, name="bilgi_degistir"),
    path("duzenle/<int:pk>/sil/", views.sil, name="bilgi_sil"),
]
