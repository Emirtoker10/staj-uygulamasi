"""Biten stajların listesi, arama, sicil fişi ve sonuçlandırma. Sicil fişini yalnızca komisyon görür."""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_POST

from denetim.ayar import ayari_yukle
from denetim.motor import sadelestir
from hesaplar.models import Kullanici
from hesaplar.yetki import rol_gerekli

from . import sonuc
from .buro import XLSX
from .models import Basvuru, Belge, Defter, SicilFisi
from .talep import en_cok_gun

Rol = Kullanici.Rol
calisana_ozel = rol_gerekli(Rol.KOMISYON, Rol.DANISMAN, Rol.YONETICI)
komisyona_ozel = rol_gerekli(Rol.KOMISYON)
DURUMLAR = [("bekliyor", "Sonuç bekliyor"), ("kabul", "Kabul edildi"), ("kismen", "Kısmen kabul edildi"), ("ret", "Reddedildi")]


def _stajlar(kullanici):
    """Kullanıcının görebileceği, onaylanmış ve bitmiş stajlar."""
    return (Basvuru.objects.filter(ogrenci__in=Kullanici.objects.gorebilecegi_ogrenciler(kullanici),
                                   asama=Basvuru.Asama.ONAY, bitis__lte=timezone.localdate())
            .select_related("ogrenci__bolum", "ogrenci__danisman", "defter"))


def _suz(istek):
    f = {"durum": istek.GET.get("durum", "bekliyor"), "yil": istek.GET.get("yil", ""), "ara": istek.GET.get("ara", "").strip()}
    aranan, satirlar = sadelestir(f["ara"]).split(), []
    for b in _stajlar(istek.user).prefetch_related("belgeler", "islemler", "sicil_fisleri").order_by("-bitis", "pk"):
        durum = ("bekliyor" if not b.sonuclandi else "kabul" if not b.ret_gun else "kismen" if b.kabul_gun else "ret")
        metin = sadelestir(f"{b.ogrenci.get_full_name()} {b.ogrenci.ogrenci_no} {b.firma} {b.ogrenci.danisman or ''}")
        if f["durum"] in ("", durum) and f["yil"] in ("", str(b.bitis.year)) and all(s in metin for s in aranan):
            satirlar.append(b)
    return f, satirlar


@calisana_ozel
@never_cache
def liste(istek):
    f, satirlar = _suz(istek)
    for b in satirlar:
        d = getattr(b, "defter", None)
        b.teslim_defter = d if d and d.asama != Defter.Asama.HAZIRLIK else None
        b.kabul_formu = b.onayli_belge or next((s for s in b.belgeler.all() if s.tur == Belge.Tur.KABUL), None)
    return render(istek, "basvuru/sonuclar.html", {
        "satirlar": satirlar, "f": f, "durumlar": DURUMLAR, "sorgu": istek.GET.urlencode(),
        "yillar": [str(t.year) for t in _stajlar(istek.user).dates("bitis", "year", order="DESC")],
        "sonuclanan": sum(b.sonuclandi for b in satirlar)})


@calisana_ozel
@never_cache
def excel(istek):
    """Ekrandaki filtreye uyan, sonuçlanmış stajlar."""
    satirlar = [b for b in _suz(istek)[1] if b.sonuclandi]
    ad = f"Staj-sonuclari_{timezone.localdate():%Y-%m-%d}.xlsx"
    return HttpResponse(sonuc.excel(satirlar), content_type=XLSX,
                        headers={"Content-Disposition": f'attachment; filename="{ad}"'})


def _sayfa(istek, pk, hata="", sicil_hatasi=""):
    b = get_object_or_404(_stajlar(istek.user), pk=pk)
    fis, girilen = b.sicil_fisleri.first(), istek.POST if hata or sicil_hatasi else {}
    ayar = ayari_yukle(b.ogrenci.bolum)
    tam, en_cok = b.kalan_gun(ayar.staj_gunu), en_cok_gun(b, ayar)
    raporlu = "" if en_cok == tam else f"{tam - en_cok} iş günü sağlık raporu nedeniyle stajdan sayılmadı."
    notlar = fis.notlar if fis else {}
    return render(istek, "basvuru/sonuc.html", {
        "b": b, "fis": fis, "tam": tam, "en_cok": en_cok, "raporlu": raporlu, "eksikler": sonuc.eksikler(b), "hata": hata, "sicil_hatasi": sicil_hatasi,
        "defter": Defter.objects.filter(basvuru=b).exclude(asama=Defter.Asama.HAZIRLIK).first(),
        "olcutler": [(alan, ad, girilen.get(alan) or notlar.get(alan, "")) for alan, ad in SicilFisi.OLCUTLER],
        "harfler": SicilFisi.Not.choices, "aciklama": girilen.get("aciklama", "" if b.sonuclandi else raporlu),
        "gun": girilen.get("gun") or (b.kabul_gun if b.sonuclandi else en_cok),
    })


@komisyona_ozel
@never_cache
def sayfa(istek, pk):
    return _sayfa(istek, pk)


@komisyona_ozel
@require_POST
@never_cache
def sicil_yukle(istek, pk):
    b = get_object_or_404(_stajlar(istek.user), pk=pk)
    try:
        sonuc.sicil_yukle(b, istek.FILES.get("dosya"), istek.POST, istek.user, timezone.localdate())
    except ValidationError as hata:
        return _sayfa(istek, pk, sicil_hatasi=hata.messages[0])
    messages.success(istek, "Sicil fişi kaydedildi.")
    return redirect("sonuc", pk)


@komisyona_ozel
@require_POST
@never_cache
def ver(istek, pk):
    b = get_object_or_404(_stajlar(istek.user), pk=pk)
    try:
        sonuc.sonuclandir(b, istek.POST.get("gun", ""), istek.user, istek.POST.get("aciklama", ""),
                          istek.POST.get("son_islem"), ayari_yukle(b.ogrenci.bolum), timezone.localdate())
    except ValidationError as hata:
        return _sayfa(istek, pk, hata=hata.messages[0])
    messages.success(istek, f"{b.ogrenci}, {b.get_staj_no_display()} sonuçlandırıldı ve bildirildi.")
    return redirect("sonuclar")


@komisyona_ozel
@never_cache
@xframe_options_sameorigin
def sicil_ac(istek, pk):
    fis = get_object_or_404(SicilFisi.objects.select_related("basvuru__ogrenci"), pk=pk, basvuru__in=_stajlar(istek.user))
    return FileResponse(fis.dosya.open(), content_type="application/pdf",
                        filename=f"Sicil-fisi_{fis.basvuru.ogrenci.ogrenci_no}_Staj-{fis.basvuru.staj_no}.pdf")
