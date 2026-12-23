from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

admin.site.site_header = admin.site.site_title = "Staj Uygulaması Yönetimi"

urlpatterns = [
    path("", TemplateView.as_view(template_name="anasayfa.html"), name="anasayfa"),
    path("", include("hesaplar.urls")),
    path("basvuru/", include("basvuru.urls")),
    path("yonetim/", admin.site.urls),
]
