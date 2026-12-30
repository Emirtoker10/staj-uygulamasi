from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_POST

from config import gemini
from denetim.ayar import ayari_yukle
from hesaplar.models import Kullanici
from hesaplar.yetki import rol_gerekli

from . import onkontrol, surec, talep
from .belge import adimlar, belge_durumu, gerekli_mi, yukle
from .ek1 import ek1_uret
from .ek2 import ek2_uret
from .ek3 import ek3_uret
from .formlar import BasvuruFormu
from .kontrol import denetle_basvuru, gerekli_evrak
from .models import Basvuru, Belge, StajNo

ogrenciye_ozel = rol_gerekli(Kullanici.Rol.OGRENCI)


def _getir(istek, pk, kilitle=False):
    sorgu = Basvuru.objects.select_related("ogrenci__bolum")
    if kilitle:  # form kaydedilirken aynı anda komisyona gönderilmesin
        sorgu = sorgu.select_for_update(of=("self",))
    return get_object_or_404(sorgu, pk=pk, ogrenci=istek.user)


def _denetle(basvuru):
    return denetle_basvuru(basvuru, ayari_yukle(basvuru.ogrenci.bolum), timezone.localdate())


@ogrenciye_ozel
@require_POST
def baslat(istek, staj_no):
    if staj_no not in StajNo.values:
        raise Http404
    if not istek.user.get_full_name():
        return redirect("profil")
    eskiler = list(istek.user.basvurular.order_by("pk"))
    bilinen = {a: getattr(eskiler[-1], a) for a in Basvuru.KISISEL_ALANLAR} if eskiler else {}
    for b in eskiler:
        if b.sonuclandi:
            bilinen[f"onceki_gun_{b.staj_no}"] = b.toplam_kabul or None
            if b.staj_no == staj_no and not b.ret_gun:
                messages.error(istek, f"{b.get_staj_no_display()} stajınız tamamlandı.")
                return redirect("panel")
    basvuru, _ = Basvuru.objects.get_or_create(ogrenci=istek.user, staj_no=staj_no, kabul_gun=None, defaults=bilinen)
    return redirect("basvuru_duzenle", basvuru.pk)


@ogrenciye_ozel
@transaction.atomic
def duzenle(istek, pk):
    basvuru = _getir(istek, pk, kilitle=True)
    if not basvuru.duzenlenebilir:
        return redirect("basvuru_ozet", pk)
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
            if not denetim.gerekce_gerekli:
                basvuru.baslama_gerekcesi = ""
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
        "gerekce_gerekli": d.gerekce_gerekli,
        "onerilen_bitis": d.onerilen_bitis and f"{d.onerilen_bitis:%d.%m.%Y}",
    })


@ogrenciye_ozel
def ozet(istek, pk):
    basvuru = _getir(istek, pk)
    if not basvuru.hazir and basvuru.duzenlenebilir:
        return redirect("basvuru_duzenle", pk)
    return _ozet_sayfasi(istek, basvuru, _denetle(basvuru))


def _ozet_sayfasi(istek, basvuru, denetim, hatali_tur=None, belge_hatasi=None):
    belgeler = belge_durumu(basvuru, denetim.staj_gunu)
    kabul = next((d["surumler"][0] for d in belgeler if d["tur"] == Belge.Tur.KABUL and d["surumler"]), None)
    return render(istek, "basvuru/ozet.html", {
        "on": kabul and onkontrol.sonuc(kabul), "on_belge": kabul if gemini.acik() else None,
        "adimlar": adimlar(basvuru, belgeler),
        "basvuru": basvuru, "denetim": denetim, "evrak": gerekli_evrak(basvuru),
        "belgeler": belgeler, "hatali_tur": hatali_tur, "belge_hatasi": belge_hatasi,
        "talepler": basvuru.talepler.all(), "talep_turleri": [t.value for t in talep.acik_turler(basvuru, timezone.localdate())],
        "bildirim_gunu": talep.BILDIRIM_GUNU,
        "gonderilebilir": not surec.gonderim_engeli(basvuru, denetim),
        "yukleme_acik": basvuru.duzenlenebilir and not denetim.hatalar and not (denetim.yukleme_ilk and timezone.localdate() < denetim.yukleme_ilk),
        "hatalar": [m for ms in denetim.hatalar.values() for m in ms],
        "uyarilar": [m for ms in denetim.uyarilar.values() for m in ms],
    })


def _belge_ver(istek, pk, form_adi, uret, uzanti="pdf", tur="application/pdf", kosul=lambda b: True):
    basvuru = _getir(istek, pk)
    denetim = _denetle(basvuru)
    if not basvuru.hazir or denetim.hatalar or not kosul(basvuru):
        return redirect("basvuru_ozet", pk)  # Neden verilmediği orada yazar.
    dosya = f"{form_adi(basvuru)}_{basvuru.ogrenci.ogrenci_no}_Staj-{basvuru.staj_no}.{uzanti}"
    return HttpResponse(uret(basvuru, denetim.staj_gunu), content_type=tur,
                        headers={"Content-Disposition": f'attachment; filename="{dosya}"'})


@ogrenciye_ozel
@never_cache
def ek1(istek, pk):
    return _belge_ver(istek, pk, lambda b: "KDYS.FR.0400" if b.donem_ici else "EK-1", ek1_uret)


@ogrenciye_ozel
@never_cache
def ek2(istek, pk):
    """Yalnızca firma devlet katkısı isteyecekse gerekir."""
    return _belge_ver(istek, pk, lambda b: "EK-2", ek2_uret, kosul=lambda b: b.devlet_katkisi)


@ogrenciye_ozel
@never_cache
def ek3(istek, pk):
    return _belge_ver(istek, pk, lambda b: "EK-3", ek3_uret, "xlsx",
                      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@ogrenciye_ozel
@require_POST
@transaction.atomic
def belge_yukle(istek, pk, tur):
    basvuru = _getir(istek, pk, kilitle=True)
    if tur not in Belge.OGRENCI_TURLERI:
        raise Http404
    denetim = _denetle(basvuru)
    if not basvuru.hazir or not basvuru.duzenlenebilir or denetim.hatalar or not gerekli_mi(basvuru, tur):
        return redirect("basvuru_ozet", pk)  # Neden yüklenemediği orada yazar.
    try:
        belge = yukle(basvuru, tur, istek.FILES.get("dosya"), ayari_yukle(basvuru.ogrenci.bolum), denetim,
                      timezone.localdate())
    except ValidationError as hata:
        return _ozet_sayfasi(istek, basvuru, denetim, tur, hata.messages[0])
    messages.success(istek, f"{belge.get_tur_display()} yüklendi ({belge.surum}. sürüm).")
    return redirect("basvuru_ozet", pk)


def _surec_islemi(istek, islem, mesaj, *args):
    try:
        islem(*args)
        messages.success(istek, mesaj)
    except ValidationError as hata:
        messages.error(istek, hata.messages[0])


@ogrenciye_ozel
@require_POST
@transaction.atomic
def gonder(istek, pk):
    basvuru = _getir(istek, pk, kilitle=True)
    _surec_islemi(istek, surec.gonder, "Başvurunuz komisyona gönderildi.", basvuru, _denetle(basvuru))
    return redirect("basvuru_ozet", pk)


@ogrenciye_ozel
@require_POST
def geri_cek(istek, pk):
    _surec_islemi(istek, surec.geri_cek, "Başvuru geri çekildi. Düzeltip yeniden gönderebilirsiniz.", _getir(istek, pk))
    return redirect("basvuru_ozet", pk)


@login_required
@never_cache
@xframe_options_sameorigin  # inceleme sayfası belgeyi çerçevede gösterir
def belge_ac(istek, pk):
    """Belgeyi, öğrencisini görmeye yetkili olan açar; diğerleri kaydın varlığını da öğrenmez (404)."""
    belge = get_object_or_404(
        Belge.objects.select_related("basvuru__ogrenci"), pk=pk,
        basvuru__ogrenci__in=Kullanici.objects.gorebilecegi_ogrenciler(istek.user))
    ad = f"{belge.get_tur_display()}_{belge.basvuru.ogrenci.ogrenci_no}_Staj-{belge.basvuru.staj_no}_v{belge.surum}.pdf"
    return FileResponse(belge.dosya.open(), content_type="application/pdf", filename=ad.replace(" ", "-"))


@login_required
@require_POST
def on_kontrol(istek, pk):
    """Kabul formunu Gemini'ye okutur. İstek uzun sürebilir; bu sırada veritabanı kilitlenmez."""
    belge = get_object_or_404(
        Belge.objects.select_related("basvuru"), pk=pk, tur=Belge.Tur.KABUL,
        basvuru__ogrenci__in=Kullanici.objects.gorebilecegi_ogrenciler(istek.user))
    if not gemini.acik() or istek.user.rol not in (Kullanici.Rol.OGRENCI, Kullanici.Rol.KOMISYON):
        raise Http404
    try:
        onkontrol.calistir(belge)
    except gemini.GeminiHatasi as hata:
        messages.error(istek, str(hata))
    if istek.user.rol == Kullanici.Rol.OGRENCI:
        return redirect(reverse("basvuru_ozet", args=[belge.basvuru_id]) + "#belgeler")
    return redirect(f"{reverse('inceleme', args=[belge.basvuru_id])}?belge={belge.pk}")


@ogrenciye_ozel
@require_POST
def sil(istek, pk):
    basvuru = _getir(istek, pk)
    if basvuru.hazir:
        messages.error(istek, "Hazır form silinemez; önce düzenleyip taslağa çevirin.")
    elif basvuru.belgeler.exists():
        messages.error(istek, "Belge yüklenmiş başvuru silinemez.")
    else:
        basvuru.delete()
        messages.success(istek, "Taslak silindi.")
    return redirect("panel")
