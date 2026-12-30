"""Rapor, değişiklik ve iptal taleplerinin sayfa işlemleri."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from denetim.ayar import ayari_yukle
from hesaplar.models import Kullanici
from hesaplar.yetki import rol_gerekli

from . import talep
from .models import Basvuru, Talep

Rol = Kullanici.Rol


def bekleyenler(kullanici):
    return (Talep.objects.filter(durum=Talep.Durum.BEKLIYOR,
                                 basvuru__ogrenci__in=Kullanici.objects.gorebilecegi_ogrenciler(kullanici))
            .select_related("basvuru__ogrenci").order_by("pk"))


@rol_gerekli(Rol.OGRENCI)
@require_POST
def gonder(istek, pk, tur):
    b = get_object_or_404(Basvuru, pk=pk, ogrenci=istek.user)
    if tur not in Talep.Tur.values:
        raise Http404
    try:
        t = talep.gonder(b, tur, istek.POST, istek.FILES.get("dosya"), timezone.localdate())
        messages.success(istek, f"Komisyona gönderildi: {t.baslik}.")
    except ValidationError as hata:
        messages.error(istek, hata.messages[0])
    return redirect(reverse("basvuru_ozet", args=[pk]) + "#talepler")


@rol_gerekli(Rol.KOMISYON)
@require_POST
def karar(istek, pk):
    t = get_object_or_404(Talep.objects.select_related("basvuru__ogrenci__bolum"), pk=pk,
                          basvuru__ogrenci__in=Kullanici.objects.gorebilecegi_ogrenciler(istek.user))
    if istek.POST.get("karar") not in ("kabul", "ret"):
        raise Http404
    try:
        talep.karar_ver(t, istek.POST["karar"] == "kabul", istek.user, istek.POST.get("aciklama", ""),
                        ayari_yukle(t.basvuru.ogrenci.bolum))
        messages.success(istek, "Karar kaydedildi, öğrenciye bildirildi.")
    except ValidationError as hata:
        messages.error(istek, hata.messages[0])
    return redirect("inceleme", t.basvuru_id)


@login_required
@never_cache
def dosya(istek, pk):
    """Sağlık raporunu yalnızca öğrencinin kendisi ve bölümünün komisyonu açar."""
    t = get_object_or_404(Talep.objects.exclude(dosya="").select_related("basvuru__ogrenci"), pk=pk,
                          basvuru__ogrenci__in=Kullanici.objects.gorebilecegi_ogrenciler(istek.user))
    if istek.user.rol not in (Rol.OGRENCI, Rol.KOMISYON):
        raise Http404
    return FileResponse(t.dosya.open(), content_type="application/pdf",
                        filename=f"Rapor_{t.basvuru.ogrenci.ogrenci_no}_{t.ilk:%Y-%m-%d}.pdf")
