"""Komisyon, danışman ve yöneticinin gördüğü sayfalar. Kararı yalnızca komisyon üyesi verir."""
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from config import gemini
from denetim.ayar import ayari_yukle
from denetim.motor import sadelestir
from hesaplar.models import Kullanici
from hesaplar.yetki import rol_gerekli

from . import buro, onkontrol, talep_sayfalari
from .inceleme import incele
from .models import Basvuru, Belge, BuroGonderimi, Donem, StajNo
from .surec import ilet, karar_ver, verilebilecek_kararlar
from .talep import rapor_gunleri

Rol = Kullanici.Rol
SONUCLAR = [("karar", "Karar gerekiyor"), ("bak", "Komisyon baksın"), ("sorunsuz", "Sorunsuz")]


def _basvurular(kullanici):
    """Kullanıcının görebileceği, en az bir kez komisyona gönderilmiş başvurular."""
    return (Basvuru.objects
            .filter(ogrenci__in=Kullanici.objects.gorebilecegi_ogrenciler(kullanici), islemler__isnull=False).distinct()
            .select_related("ogrenci__bolum", "ogrenci__danisman").prefetch_related("belgeler", "islemler__kisi", "buro_gonderimleri"))


@rol_gerekli(Rol.KOMISYON, Rol.DANISMAN, Rol.YONETICI)
def liste(istek):
    # Filtresiz açılışta bekleyen işler görünür; "Hepsi" boş değerle seçilir.
    f = {ad: istek.GET.get(ad, "").strip() for ad in ("ara", "staj", "donem", "sonuc")}
    f["asama"] = istek.GET.get("asama", Basvuru.Asama.INCELEMEDE)
    sorgu = _basvurular(istek.user)
    if f["asama"] in Basvuru.Asama.values:
        sorgu = sorgu.filter(asama=f["asama"])
    if f["staj"] in map(str, StajNo.values):
        sorgu = sorgu.filter(staj_no=f["staj"])
    if f["donem"] in Donem.values:
        sorgu = sorgu.filter(donem=f["donem"])
    # SQLite, Türkçe harflerde büyük-küçük ayrımını yok saymaz; arama bu yüzden burada yapılır.
    aranan = sadelestir(f["ara"]).split()
    ayarlar, satirlar = {}, []
    for b in sorgu.order_by("baslama", "pk"):  # stajı en yakın olan önce
        metin = sadelestir(f"{b.ogrenci.get_full_name()} {b.ogrenci.ogrenci_no} {b.firma}")
        if not all(sozcuk in metin for sozcuk in aranan):
            continue
        bolum = b.ogrenci.bolum
        if bolum.pk not in ayarlar:
            ayarlar[bolum.pk] = ayari_yukle(bolum)
        b.inceleme = incele(b, ayarlar[bolum.pk])
        if f["sonuc"] not in dict(SONUCLAR) or (b.inceleme and b.inceleme.sonuc == f["sonuc"]):
            satirlar.append(b)
    return render(istek, "basvuru/liste.html", {
        "talepler": talep_sayfalari.bekleyenler(istek.user) if istek.user.rol == Rol.KOMISYON else [],
        "satirlar": satirlar, "f": f, "asamalar": Basvuru.Asama.choices, "sonuclar": SONUCLAR,
        "stajlar": [(str(no), ad) for no, ad in StajNo.choices], "donemler": Donem.choices,
    })


def _sayfa(istek, b, inceleme, hata="", aciklama=""):
    belgeler = list(b.belgeler.all())
    kabul = next(s for s in belgeler if s.tur == Belge.Tur.KABUL)
    secilen = next((s for s in belgeler if str(s.pk) == istek.GET.get("belge")), kabul)
    talepler = list(b.talepler.all())
    for t in talepler:
        if t.bekliyor and t.ilk:
            t.is_gunu = len(rapor_gunleri(b, ayari_yukle(b.ogrenci.bolum), [t]))
    return render(istek, "basvuru/inceleme.html", {
        "talepler": talepler,
        "on": onkontrol.sonuc(secilen),
        "on_belge": secilen if gemini.acik() and secilen.tur == Belge.Tur.KABUL and istek.user.rol == Rol.KOMISYON else None,
        "b": b, "i": inceleme, "belgeler": belgeler, "secilen": secilen, "hata": hata, "aciklama": aciklama,
        "kararlar": [k.value for k in verilebilecek_kararlar(b)] if istek.user.rol == Rol.KOMISYON else [],
    })


@rol_gerekli(Rol.KOMISYON, Rol.DANISMAN, Rol.YONETICI)
@never_cache
def inceleme(istek, pk):
    b = get_object_or_404(_basvurular(istek.user), pk=pk)
    return _sayfa(istek, b, incele(b, ayari_yukle(b.ogrenci.bolum)))


@rol_gerekli(Rol.KOMISYON)
@require_POST
def karar(istek, pk):
    b = get_object_or_404(_basvurular(istek.user), pk=pk)
    sonuc = incele(b, ayari_yukle(b.ogrenci.bolum))
    aciklama = istek.POST.get("aciklama", "")
    try:
        islem = karar_ver(b, istek.POST.get("karar"), istek.user, aciklama, istek.POST.get("son_islem"),
                          gerekce_sart=bool(sonuc and sonuc.kararlar))
    except ValidationError as hata:
        return _sayfa(istek, b, sonuc, hata.messages[0], aciklama)
    messages.success(istek, f"{b.ogrenci}, {b.get_staj_no_display()}: {islem.get_tur_display().lower()}.")
    return redirect("basvurular")


@rol_gerekli(Rol.KOMISYON)
@require_POST
def onayli_belge(istek, pk):
    b = get_object_or_404(_basvurular(istek.user), pk=pk)
    try:
        ilet(b, istek.FILES.get("dosya"), istek.user)
        messages.success(istek, "Belge yüklendi, öğrenciye bildirildi.")
    except ValidationError as hata:
        messages.error(istek, hata.messages[0])
    return redirect("inceleme", pk)


def _bolum(istek):
    if istek.user.bolum is None:
        raise PermissionDenied
    return istek.user.bolum


@rol_gerekli(Rol.KOMISYON)
@never_cache
def buro_sayfasi(istek):
    bolum = _bolum(istek)
    return render(istek, "basvuru/buro.html", {
        "bekleyenler": buro.bekleyenler(bolum), "alici": buro.buro_epostasi(bolum),
        "gidenler": BuroGonderimi.objects.filter(bolum=bolum, gonderim__isnull=False).select_related("kisi")})


@rol_gerekli(Rol.KOMISYON)
@require_POST
@never_cache
def buro_excel(istek):
    """Seçilenlerin listesini göndermeden indirir; hiçbir şey kaydetmez."""
    try:
        secilen = buro.secilenler(_bolum(istek), istek.POST.getlist("basvuru"))
    except ValidationError as hata:
        messages.error(istek, hata.messages[0])
        return redirect("buro")
    return HttpResponse(buro.excel(secilen), content_type=buro.XLSX,
                        headers={"Content-Disposition": f'attachment; filename="{buro.dosya_adi(secilen)}"'})


@rol_gerekli(Rol.KOMISYON)
@require_POST
def buro_gonder(istek):
    try:
        kayit = buro.gonder(_bolum(istek), istek.user, istek.POST.getlist("basvuru"))
        messages.success(istek, f"{kayit.sayi} öğrencinin listesi {kayit.alici} adresine gönderildi.")
    except ValidationError as hata:
        messages.error(istek, hata.messages[0])
    return redirect("buro")


@rol_gerekli(Rol.KOMISYON)
@never_cache
def buro_dosyasi(istek, pk):
    kayit = get_object_or_404(BuroGonderimi, pk=pk, bolum=_bolum(istek))
    return FileResponse(kayit.dosya.open(), content_type=buro.XLSX, as_attachment=True,
                        filename=f"EK-3_{timezone.localtime(kayit.zaman):%Y-%m-%d}_{kayit.sayi}-ogrenci.xlsx")
