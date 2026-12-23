from django.contrib import messages
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from denetim.ayar import ayari_yukle
from hesaplar.models import Kullanici
from hesaplar.yetki import rol_gerekli

from .ek1 import ek1_uret
from .formlar import BasvuruFormu
from .kontrol import denetle_basvuru, gerekli_evrak
from .models import Basvuru, StajNo

ogrenciye_ozel = rol_gerekli(Kullanici.Rol.OGRENCI)


def _getir(istek, pk):
    return get_object_or_404(Basvuru.objects.select_related("ogrenci__bolum"), pk=pk, ogrenci=istek.user)


def _denetle(basvuru):
    return denetle_basvuru(basvuru, ayari_yukle(basvuru.ogrenci.bolum), timezone.localdate())


@ogrenciye_ozel
@require_POST
def baslat(istek, staj_no):
    if staj_no not in StajNo.values:
        raise Http404
    if not istek.user.get_full_name():
        return redirect("profil")
    onceki = istek.user.basvurular.first()
    kisisel = {a: getattr(onceki, a) for a in Basvuru.KISISEL_ALANLAR} if onceki else {}
    basvuru, _ = Basvuru.objects.get_or_create(ogrenci=istek.user, staj_no=staj_no, defaults=kisisel)
    return redirect("basvuru_duzenle", basvuru.pk)


@ogrenciye_ozel
def duzenle(istek, pk):
    basvuru = _getir(istek, pk)
    form = BasvuruFormu(istek.POST or None, instance=basvuru)
    denetim = None
    if form.is_valid():
        # Değişen form yeniden denetlenene kadar taslaktır.
        basvuru.durum = Basvuru.Durum.TASLAK
        basvuru.gereksizleri_temizle()
        if "tamamla" not in istek.POST:
            basvuru.save()
            messages.success(istek, "Taslak kaydedildi. Eksikleri sonra tamamlayabilirsiniz.")
            return redirect("panel")
        denetim = _denetle(basvuru)
        if not denetim.hatalar:
            basvuru.durum = Basvuru.Durum.HAZIR
            basvuru.save()
            return redirect("basvuru_ozet", basvuru.pk)
        basvuru.save()
        for alan, mesajlar in denetim.hatalar.items():
            form.add_error(alan or None, mesajlar)
    return render(istek, "basvuru/duzenle.html", {"basvuru": basvuru, "form": form})


@ogrenciye_ozel
@require_POST
def denetle(istek, pk):
    """Form doldurulurken çağrılır; hiçbir şey kaydetmez."""
    basvuru = _getir(istek, pk)
    form = BasvuruFormu(istek.POST, instance=basvuru)
    form.is_valid()
    d = _denetle(basvuru)
    hatalar = {**d.hatalar, **{alan or "": list(m) for alan, m in form.errors.items()}}
    return JsonResponse({
        "hatalar": hatalar, "uyarilar": d.uyarilar, "staj_gunu": d.staj_gunu,
        "onerilen_bitis": d.onerilen_bitis and f"{d.onerilen_bitis:%d.%m.%Y}",
    })


@ogrenciye_ozel
def ozet(istek, pk):
    basvuru = _getir(istek, pk)
    if not basvuru.hazir:
        return redirect("basvuru_duzenle", pk)
    denetim = _denetle(basvuru)
    return render(istek, "basvuru/ozet.html", {
        "basvuru": basvuru, "denetim": denetim, "evrak": gerekli_evrak(basvuru),
        "hatalar": [m for ms in denetim.hatalar.values() for m in ms],
        "uyarilar": [m for ms in denetim.uyarilar.values() for m in ms],
    })


@ogrenciye_ozel
@never_cache
def ek1(istek, pk):
    basvuru = _getir(istek, pk)
    denetim = _denetle(basvuru)
    if not basvuru.hazir or denetim.hatalar:
        return redirect("basvuru_ozet", pk)  # Neden verilmediği orada yazar.
    dosya = f"EK-1_{basvuru.ogrenci.ogrenci_no}_Staj-{basvuru.staj_no}.pdf"
    return HttpResponse(ek1_uret(basvuru, denetim.staj_gunu), content_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{dosya}"'})


@ogrenciye_ozel
@require_POST
def sil(istek, pk):
    basvuru = _getir(istek, pk)
    if basvuru.hazir:
        messages.error(istek, "Hazır form silinemez; önce düzenleyip taslağa çevirin.")
    else:
        basvuru.delete()
        messages.success(istek, "Taslak silindi.")
    return redirect("panel")
