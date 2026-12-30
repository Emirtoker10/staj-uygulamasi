"""Demoda e-posta kodu olmadan, hazır rollerden biriyle giriş. Demo dışında adresleri 404 verir."""
from pathlib import Path

from django.conf import settings
from django.contrib.auth import login
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache

from .models import Kullanici

CEREZ = "demo_erisim"
ROLLER = [  # kullanıcı adı, başlık, ne denenir
    ("202313709901", "Öğrenci Deniz", "Yarım kalmış başvuruyu tamamlar, imzalı formu yükleyip komisyona gönderir."),
    ("komisyon", "Komisyon üyesi", "Başvuruları inceler, onaylar ya da düzeltme ister; defterlere ve sonuçlara bakar."),
    ("202313709910", "Öğrenci Ceren", "Stajı bitmiştir; staj defterini gönderir ve sonucunu görür."),
    ("202313709905", "Öğrenci Selin", "Düzeltme istenen belgeyi yeniden yükler."),
    ("202313709912", "Öğrenci Ekin", "Stajı sürüyor; sağlık raporu bildirir, değişiklik ya da iptal ister."),
    ("danisman", "Danışman", "Kendi öğrencilerinin staj durumunu görür."),
    ("yonetici", "Yönetici", "Takvimi, bölüm ayarlarını ve bildirimleri yönetir."),
]
BELGELER = [
    ("deniz_imzali.pdf", "Deniz'in imzalı kabul formu"),
    ("deniz_komisyon_onayli.pdf", "Deniz'in komisyon onaylı formu (komisyon yükler)"),
    ("selin_duzeltilmis.pdf", "Selin'in düzeltilmiş kabul formu"),
    ("ceren_defter_sayfa_8.pdf", "Ceren'in düzeltilmiş 8. defter sayfası"),
    ("ekin_saglik_raporu.pdf", "Ekin'in sağlık raporu"),
    ("ceren_sicil_fisi.pdf", "Ceren'in sicil fişi (komisyon yükler)"),
]


def _erisebilir(istek):
    """Yayındaki demo, kodu bilene açılır; bilgisayardaki demoda kod yoktur."""
    if not settings.DEMO_KODU:
        return True
    return constant_time_compare(istek.get_signed_cookie(CEREZ, "", max_age=settings.DEMO_SURESI), settings.DEMO_KODU)


@never_cache
def giris(istek):
    if not settings.DEMO:
        raise Http404
    verilen = istek.POST.get("kod") or istek.GET.get("kod")
    if verilen and settings.DEMO_KODU and constant_time_compare(verilen.strip(), settings.DEMO_KODU):
        yanit = redirect("demo_giris")  # kod adres çubuğunda kalmasın
        yanit.set_signed_cookie(CEREZ, settings.DEMO_KODU, max_age=settings.DEMO_SURESI, httponly=True,
                                secure=not settings.DEBUG, samesite="Lax")
        return yanit
    if not _erisebilir(istek):
        return render(istek, "hesaplar/demo_kod.html", {"hatali": bool(verilen)})
    if istek.method == "POST":
        ad = istek.POST.get("rol")
        if ad not in {r[0] for r in ROLLER}:
            raise Http404
        login(istek, get_object_or_404(Kullanici, username=ad, is_active=True))
        return redirect("panel")
    return render(istek, "hesaplar/demo_giris.html", {"roller": ROLLER, "belgeler": BELGELER})


def belge(istek, ad):
    if not settings.DEMO or not _erisebilir(istek) or ad not in {b[0] for b in BELGELER}:
        raise Http404
    yol = Path(settings.VERI) / "belgeler" / ad
    if not yol.exists():
        raise Http404
    return FileResponse(yol.open("rb"), as_attachment=True, filename=ad)
