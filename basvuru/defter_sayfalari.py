"""Staj defterinin öğrenci ve komisyon sayfaları."""
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from config import gemini
from denetim.ayar import ayari_yukle
from denetim.motor import sadelestir
from hesaplar.models import Kullanici
from hesaplar.yetki import rol_gerekli

from . import defter, defter_analizi
from .models import Basvuru, Defter, DefterSayfasi

Rol, Asama = Kullanici.Rol, Defter.Asama
ogrenciye_ozel = rol_gerekli(Rol.OGRENCI)
calisana_ozel = rol_gerekli(Rol.KOMISYON, Rol.DANISMAN, Rol.YONETICI)
SABLONLAR = {"kapak": "staj_defteri_kapak.docx", "sayfa": "staj_defteri_sayfa.docx"}


def _defterler(kullanici):
    """Kullanıcının görebileceği defterler. Öğrencinin henüz göndermediğini başkası görmez."""
    sorgu = (Defter.objects.select_related("basvuru__ogrenci__bolum", "basvuru__ogrenci__danisman")
             .filter(basvuru__ogrenci__in=Kullanici.objects.gorebilecegi_ogrenciler(kullanici)))
    return sorgu if kullanici.rol == Rol.OGRENCI else sorgu.exclude(asama=Asama.HAZIRLIK)


def _onayli(istek, pk):
    return get_object_or_404(Basvuru.objects.select_related("ogrenci__bolum"), pk=pk, ogrenci=istek.user,
                             asama=Basvuru.Asama.ONAY)


# --- Öğrenci

@ogrenciye_ozel
@never_cache
def ogrenci_sayfasi(istek, pk, hata="", vlog=None):
    b = _onayli(istek, pk)
    d, bugun = defter.defteri(b), timezone.localdate()
    ilk, son = defter.teslim_suresi(b)
    istenenler = defter.istenen_sayfalar(d) if d else []
    return render(istek, "basvuru/defter.html", {
        "b": b, "d": d, "ilk": ilk, "son": son, "hata": hata, "istenenler": istenenler,
        "en_az": defter.en_az_sayfa(b, ayari_yukle(b.ogrenci.bolum)), "en_buyuk_mb": defter.EN_BUYUK_MB,
        "sayfalar": d.sayfalar.filter(guncel=True) if d else [],
        "son_islem": next((i for i in b.islemler.all() if i.tur in i.DEFTER_TURLERI), None),
        "tamami_engeli": defter.tamami_engeli(b, d, bugun),
        "gonderilebilir": not defter.gonderim_engeli(b, d, bugun),
        "vlog": vlog if vlog is not None else d.vlog if d else "",
    })


@ogrenciye_ozel
@require_POST
def yukle(istek, pk):
    b = _onayli(istek, pk)
    try:
        sayi = defter.yukle(b, istek.FILES.get("dosya"), ayari_yukle(b.ogrenci.bolum), timezone.localdate())
    except ValidationError as hata:
        return ogrenci_sayfasi(istek, pk, hata.messages[0])
    messages.success(istek, f"Defter yüklendi ({sayi} sayfa). Sayfaları kontrol edip komisyona gönderin.")
    return redirect("defter", pk)


@ogrenciye_ozel
@require_POST
def sayfa_yukle(istek, pk, no):
    b = _onayli(istek, pk)
    try:
        defter.sayfa_yukle(b, no, istek.FILES.get("dosya"), timezone.localdate())
    except ValidationError as hata:
        return ogrenci_sayfasi(istek, pk, f"{no}. sayfa: {hata.messages[0]}")
    messages.success(istek, f"{no}. sayfa yenilendi.")
    return redirect("defter", pk)


@ogrenciye_ozel
@require_POST
def gonder(istek, pk):
    b, vlog = _onayli(istek, pk), istek.POST.get("vlog", "")
    try:
        defter.gonder(b, vlog, timezone.localdate())
    except ValidationError as hata:
        return ogrenci_sayfasi(istek, pk, hata.messages[0], vlog)
    messages.success(istek, "Defteriniz komisyona gönderildi.")
    return redirect("defter", pk)


@login_required
def sablon(istek, tur):
    if tur not in SABLONLAR:
        raise Http404
    yol = Path(__file__).parent / "sablonlar" / SABLONLAR[tur]
    return FileResponse(yol.open("rb"), as_attachment=True, filename=yol.name)


# --- Ortak

@login_required
@never_cache
def goruntu(istek, pk):
    s = get_object_or_404(DefterSayfasi.objects.select_related("kaynak"), pk=pk, defter__in=_defterler(istek.user))
    return HttpResponse(defter.goruntu(s, 260 if "kucuk" in istek.GET else 1300), content_type="image/jpeg")


@login_required
@never_cache
def pdf(istek, pk):
    d = get_object_or_404(_defterler(istek.user), basvuru=pk)
    ad = f"Staj-defteri_{d.basvuru.ogrenci.ogrenci_no}_Staj-{d.basvuru.staj_no}.pdf"
    return HttpResponse(defter.birlesik_pdf(d), content_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{ad}"'})


# --- Komisyon

BEKLENEN = "bekleniyor"  # süresi gelmiş ama komisyona gönderilmemiş defter


@calisana_ozel
def liste(istek):
    asama, ara = istek.GET.get("asama", Asama.INCELEMEDE), istek.GET.get("ara", "").strip()
    asamalar = [(BEKLENEN, "Teslim edilmedi"), *[a for a in Asama.choices if a[0] != Asama.HAZIRLIK]]
    satirlar = []
    for b in (Basvuru.objects.filter(ogrenci__in=Kullanici.objects.gorebilecegi_ogrenciler(istek.user),
                                     asama=Basvuru.Asama.ONAY, bitis__lte=timezone.localdate())
              .select_related("ogrenci", "defter").prefetch_related("islemler").order_by("bitis", "pk")):
        d = getattr(b, "defter", None)
        b.defter_asamasi = BEKLENEN if d is None or d.asama == Asama.HAZIRLIK else d.asama
        metin = sadelestir(f"{b.ogrenci.get_full_name()} {b.ogrenci.ogrenci_no} {b.firma}")
        if asama in ("", b.defter_asamasi) and all(s in metin for s in sadelestir(ara).split()):
            b.defter_asama_adi = dict(asamalar)[b.defter_asamasi]
            b.teslim_son = defter.teslim_suresi(b)[1]
            b.gecikti = b.defter_asamasi == BEKLENEN and b.teslim_son and b.teslim_son < timezone.localdate()
            b.gonderim = next((i for i in b.islemler.all() if i.tur == i.Tur.DEFTER_GONDERIM), None)
            satirlar.append(b)
    return render(istek, "basvuru/defterler.html", {
        "satirlar": satirlar, "asama": asama, "ara": ara, "asamalar": asamalar, "beklenen": BEKLENEN})


def _inceleme_sayfasi(istek, d, hata="", aciklama=""):
    b = d.basvuru
    sayfalar = list(d.sayfalar.filter(guncel=True))
    # Yeniden gönderilen defterde yalnızca değişen sayfalara bakmak yeterli olsun.
    istek_zamani = defter.istek_zamani(d)
    for s in sayfalar:
        s.yeni = bool(istek_zamani and s.yukleme > istek_zamani)
    ilk = next((s for s in sayfalar if s.yeni), sayfalar[0])
    sira = next((i for i, s in enumerate(sayfalar) if str(s.no) == istek.GET.get("sayfa")), sayfalar.index(ilk))
    secilen = sayfalar[sira]
    yetkili, ayar = istek.user.rol == Rol.KOMISYON, ayari_yukle(b.ogrenci.bolum)
    return render(istek, "basvuru/defter_inceleme.html", {
        "b": b, "d": d, "sayfalar": sayfalar, "secilen": secilen, "hata": hata, "aciklama": aciklama,
        "onceki": sayfalar[sira - 1] if sira else None, "sonraki": sayfalar[sira + 1] if sira + 1 < len(sayfalar) else None,
        "eskiler": d.sayfalar.filter(guncel=False, no=secilen.no).order_by("-surum"),
        "staj_gunu": defter.en_az_sayfa(b, ayar) - 1,
        "sorunlular": [s for s in sayfalar if s.sorun],
        "islemler": [i for i in b.islemler.select_related("kisi") if i.tur in i.DEFTER_TURLERI],
        "kararlar": defter.verilebilecek_kararlar(d) if yetkili else [],
        "isaretlenebilir": yetkili and not b.sonuclandi and d.asama in defter.INCELENEBILIR,
        "analiz": defter_analizi.sonuc(d, ayar) if yetkili else None,
        "okutulabilir": yetkili and gemini.acik() and d.asama in defter.INCELENEBILIR,
    })


@calisana_ozel
@never_cache
def inceleme(istek, pk):
    return _inceleme_sayfasi(istek, get_object_or_404(_defterler(istek.user), basvuru=pk))


@rol_gerekli(Rol.KOMISYON)
@require_POST
def isaretle(istek, pk):
    """`pk`: sayfanın numarası değil kaydıdır; arada değişen sayfa yanlışlıkla işaretlenmez."""
    s = get_object_or_404(DefterSayfasi.objects.select_related("defter__basvuru"), pk=pk, defter__in=_defterler(istek.user))
    sorun = "" if "kaldir" in istek.POST else istek.POST.get("sorun", "")
    no = s.no
    if "kaldir" not in istek.POST and not sorun.strip():
        messages.error(istek, "Sayfadaki sorunu yazın.")
    else:
        try:
            defter.isaretle(s, sorun)
        except ValidationError as hata:
            messages.error(istek, hata.messages[0])
    return redirect(f"{reverse('defter_inceleme', args=[s.defter.basvuru_id])}?sayfa={no}")


@rol_gerekli(Rol.KOMISYON)
@require_POST
def analiz(istek, pk):
    """Defterin birkaç sayfasını Gemini'ye okutur. `adim` varsa sayfadaki betik sürdürür ve JSON bekler."""
    d = get_object_or_404(_defterler(istek.user), basvuru=pk)
    if not gemini.acik():
        raise Http404
    hata = ""
    if d.asama not in defter.INCELENEBILIR:  # öğrenci bu sırada sayfa değiştirebilir
        hata = "Defterin durumu bu arada değişti. Sayfayı yenileyin."
    else:
        try:
            defter_analizi.adim(d)
        except gemini.GeminiHatasi as sorun:
            hata = str(sorun)
    if "adim" in istek.POST:
        return JsonResponse({"hata": hata, **defter_analizi.ilerleme(d)})
    if hata:
        messages.error(istek, hata)
    return redirect("defter_inceleme", pk)


@rol_gerekli(Rol.KOMISYON)
@require_POST
def karar(istek, pk):
    d, aciklama = get_object_or_404(_defterler(istek.user), basvuru=pk), istek.POST.get("aciklama", "")
    try:
        islem = defter.karar_ver(d, istek.POST.get("karar"), istek.user, aciklama, istek.POST.get("son_islem"))
    except ValidationError as hata:
        d.refresh_from_db()
        return _inceleme_sayfasi(istek, d, hata.messages[0], aciklama)
    messages.success(istek, f"{d.basvuru.ogrenci}, {d.basvuru.get_staj_no_display()}: {islem.get_tur_display().lower()}.")
    return redirect("defterler")
