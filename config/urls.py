from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView, TemplateView

admin.site.site_header = admin.site.site_title = "Staj Uygulaması Yönetimi"

urlpatterns = [
    path("", TemplateView.as_view(template_name="anasayfa.html"), name="anasayfa"),
    path("", include("hesaplar.urls")),
    path("basvuru/", include("basvuru.urls")),
    path("bilgi/", include("bilgi.urls")),
    # Yönetici de e-posta koduyla girer; parola deneyerek girilebilecek ikinci bir kapı kalmasın.
    path("yonetim/login/", RedirectView.as_view(pattern_name="giris", query_string=True)),
    path("yonetim/", admin.site.urls),
]
