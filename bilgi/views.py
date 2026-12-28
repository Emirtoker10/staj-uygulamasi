"""Bilgi sayfası: herkes okur, kendi bölümünün içeriğini komisyon düzenler."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from denetim.ayar import ayari_yukle
from hesaplar.models import Bolum, Kullanici
from hesaplar.yetki import rol_gerekli

from . import takvim
from .baslangic import ekle as baslangici_ekle
from .formlar import IcerikFormu
from .models import Icerik

Rol, Tur = Kullanici.Rol, Icerik.Tur
komisyona_ozel = rol_gerekli(Rol.KOMISYON)


def _gorebilecegi(kullanici):
    """Yönetici her bölümü, diğerleri yalnızca kendi bölümünü görür. Taslağı komisyon ve yönetici görür."""
    sorgu = Icerik.objects.all() if kullanici.rol == Rol.YONETICI else Icerik.objects.filter(bolum_id=kullanici.bolum_id)
    return sorgu if kullanici.rol in (Rol.KOMISYON, Rol.YONETICI) else sorgu.filter(yayinda=True)


@login_required
def sayfa(istek):
    bolumler = Bolum.objects.all() if istek.user.rol == Rol.YONETICI else Bolum.objects.filter(pk=istek.user.bolum_id)
    bolum = next((b for b in bolumler if str(b.pk) == istek.GET.get("bolum")), None) or bolumler.first()
    if bolum is None:
        raise Http404
    icerik = list(_gorebilecegi(istek.user).filter(bolum=bolum, yayinda=True))
    bugun = timezone.localdate()
    return render(istek, "bilgi/sayfa.html", {
        "bolum": bolum, "bolumler": bolumler if len(bolumler) > 1 else [], "ayar": ayari_yukle(bolum),
        "rehber": [i for i in icerik if i.tur == Tur.REHBER], "belgeler": [i for i in icerik if i.tur == Tur.BELGE],
        "sorular": [i for i in icerik if i.tur == Tur.SSS],
        "guncelleme": max((i.guncelleme for i in icerik), default=None),
        "donem": takvim.yaz_donemi(bugun), "teslimler": takvim.defter_teslimleri(bugun), "tatiller": takvim.tatiller(bugun)})


@login_required
def dosya(istek, pk):
    kayit = get_object_or_404(_gorebilecegi(istek.user).exclude(dosya=""), pk=pk)
    # Türkçe harfler dosya adında kalabilir; tarayıcı yalnızca PDF'i sayfada açar.
    ad = f"{slugify(kayit.baslik, allow_unicode=True)}.{kayit.uzanti.lower()}"
    return FileResponse(kayit.dosya.open(), as_attachment=kayit.uzanti != "PDF", filename=ad)


@komisyona_ozel
def duzenle(istek):
    icerik = list(_gorebilecegi(istek.user).select_related("guncelleyen"))
    return render(istek, "bilgi/duzenle.html", {
        "bos": not icerik,
        "gruplar": [(tur, ad, [i for i in icerik if i.tur == tur]) for tur, ad in
                    ((Tur.REHBER, "Adım adım rehber"), (Tur.BELGE, "Belgeler"), (Tur.SSS, "Sık sorulan sorular"))]})


@komisyona_ozel
def ekle(istek, tur):
    if tur not in Tur.values:
        raise Http404
    son = Icerik.objects.filter(bolum=istek.user.bolum, tur=tur).last()
    return _form(istek, Icerik(bolum=istek.user.bolum, tur=tur, sira=son.sira + 10 if son else 10))


@komisyona_ozel
def degistir(istek, pk):
    return _form(istek, get_object_or_404(_gorebilecegi(istek.user), pk=pk))


def _form(istek, kayit):
    form = IcerikFormu(istek.POST or None, istek.FILES or None, instance=kayit)
    if form.is_valid():
        form.instance.guncelleyen = istek.user
        form.save()
        messages.success(istek, f"Kaydedildi: {kayit.baslik}")
        return redirect("bilgi_duzenle")
    return render(istek, "bilgi/form.html", {"form": form, "kayit": kayit})


@komisyona_ozel
@require_POST
def sil(istek, pk):
    """Dosyanın kendisi diskte kalır; yedekler tutarlı olsun diye yüklenen dosyalar silinmez."""
    kayit = get_object_or_404(_gorebilecegi(istek.user), pk=pk)
    kayit.delete()
    messages.success(istek, f"Silindi: {kayit.baslik}")
    return redirect("bilgi_duzenle")


@komisyona_ozel
@require_POST
@transaction.atomic
def baslangic(istek):
    """Boş sayfaya, kaynaklardan hazırlanmış ilk içeriği koyar."""
    Bolum.objects.select_for_update().get(pk=istek.user.bolum_id)
    if not Icerik.objects.filter(bolum=istek.user.bolum).exists():
        baslangici_ekle(istek.user.bolum, istek.user)
        messages.success(istek, "Başlangıç içeriği eklendi. Okuyup bölüme uymayanları düzeltin.")
    return redirect("bilgi_duzenle")
