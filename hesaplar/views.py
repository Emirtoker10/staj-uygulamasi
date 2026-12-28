import logging
from smtplib import SMTPException

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache

from basvuru.belge import durum_metni
from basvuru.defter import durum_metni as defter_durumu
from basvuru.models import Belge, StajNo
from denetim.ayar import ayari_yukle

from .formlar import EpostaFormu, KodFormu, ProfilFormu, ogrenci_no_ayikla
from .models import GirisKodu, Kullanici, numaradan_bolum
from .yetki import rol_gerekli

Rol = Kullanici.Rol
gunluk = logging.getLogger(__name__)


def _girebilir(eposta):
    """Öğrenci ilk girişte açılır; diğer rolleri önce yönetici ekler."""
    no = ogrenci_no_ayikla(eposta)
    if no is not None:
        return not Kullanici.objects.filter(username=no).exclude(is_active=True, rol=Rol.OGRENCI).exists()
    return Kullanici.objects.filter(email__iexact=eposta, is_active=True).exclude(rol=Rol.OGRENCI).exists()


def _kullaniciyi_getir(eposta):
    no = ogrenci_no_ayikla(eposta)
    if no is None:
        return Kullanici.objects.exclude(rol=Rol.OGRENCI).get(email__iexact=eposta)
    kullanici, yeni = Kullanici.objects.get_or_create(
        username=no, defaults={"ogrenci_no": no, "email": eposta, "bolum": numaradan_bolum(no)})
    if yeni:
        kullanici.set_unusable_password()
        kullanici.save()
    return kullanici


def _kod_gonder(eposta, kod):
    govde = render_to_string("hesaplar/kod_epostasi.txt", {"kod": kod})
    try:
        send_mail("Staj Uygulaması giriş kodunuz", govde, None, [eposta])
    except (OSError, SMTPException):
        gunluk.exception("Giriş kodu gönderilemedi.")
        return False
    return True


@never_cache
def giris(istek):
    if istek.user.is_authenticated:
        return redirect("panel")
    if settings.DEMO and not settings.DEBUG:
        return redirect("demo_giris")  # yayındaki demoda e-posta gitmez, kod kimseye ulaşmaz
    form = EpostaFormu(istek.POST or None)
    if form.is_valid():
        eposta = form.cleaned_data["eposta"]
        kayit, kod = GirisKodu.olustur(eposta, istek.META.get("REMOTE_ADDR", ""))
        if kayit is None:
            form.add_error("eposta", "Bu adrese ya da ağınıza çok fazla kod istendi. Bir saat sonra yeniden deneyin.")
        # Hesabı olmayan adrese kod gitmez; bu, ekranda belli edilmez.
        elif _girebilir(eposta) and not _kod_gonder(eposta, kod):
            kayit.delete()  # ulaşmayan kod, saatlik sınıra sayılmasın
            form.add_error("eposta", "Kod gönderilemedi. Birkaç dakika sonra yeniden deneyin.")
        else:
            istek.session["giris_kodu"] = kayit.pk
            istek.session["giris_sonrasi"] = istek.GET.get("next", "")
            return redirect("giris_kod")
    return render(istek, "hesaplar/giris.html", {"form": form})


@never_cache
def giris_kod(istek):
    kayit = GirisKodu.objects.filter(pk=istek.session.get("giris_kodu")).first()
    if kayit is None:
        return redirect("giris")
    form = KodFormu(istek.POST or None)
    if form.is_valid():
        if kayit.dene(form.cleaned_data["kod"]) and _girebilir(kayit.eposta):
            sonra = istek.session.pop("giris_sonrasi", "")
            del istek.session["giris_kodu"]
            login(istek, _kullaniciyi_getir(kayit.eposta))
            guvenli = url_has_allowed_host_and_scheme(sonra, {istek.get_host()}, require_https=istek.is_secure())
            return redirect(sonra if guvenli else "panel")
        form.add_error("kod", "Kod yanlış ya da süresi dolmuş. Birkaç denemeden sonra yeni kod isteyin.")
    return render(istek, "hesaplar/giris_kod.html", {"form": form, "eposta": kayit.eposta})


@login_required
def panel(istek):
    if istek.user.rol != Rol.OGRENCI:
        return redirect("basvurular")
    if not istek.user.get_full_name():
        return redirect("profil")
    basvurular = list(istek.user.basvurular.all())
    ayar = ayari_yukle(istek.user.bolum)
    for b in basvurular:
        b.durum_metni = b.sonuc_adi or defter_durumu(b) or durum_metni(b, ayar)
    return render(istek, "hesaplar/panel_ogrenci.html", {
        "basvurular": basvurular,
        "baslatilabilir": [s for s in StajNo if s not in {b.staj_no for b in basvurular if not b.ret_gun}],
    })


@rol_gerekli(Rol.OGRENCI)
def profil(istek):
    # Form, doğrulama hatasında sayfadaki kullanıcıyı değiştirmesin diye ayrı nesne kullanılır.
    form = ProfilFormu(istek.POST or None, instance=Kullanici.objects.get(pk=istek.user.pk))
    if form.is_valid():
        form.save()
        messages.success(istek, "Bilgileriniz kaydedildi.")
        return redirect("panel")
    return render(istek, "hesaplar/profil.html", {"form": form})


@rol_gerekli(Rol.KOMISYON, Rol.DANISMAN, Rol.YONETICI)
def ogrenciler(istek):
    liste = Kullanici.objects.gorebilecegi_ogrenciler(istek.user).select_related("bolum", "danisman")
    return render(istek, "hesaplar/ogrenciler.html", {"ogrenciler": liste})


@login_required
def ogrenci(istek, pk):
    # Yetkisi olmayan kişi, kaydın var olduğunu da öğrenmez (404).
    kayit = get_object_or_404(
        Kullanici.objects.gorebilecegi_ogrenciler(istek.user).select_related("bolum", "danisman"), pk=pk)
    return render(istek, "hesaplar/ogrenci.html", {
        "ogrenci": kayit, "belgeler": Belge.objects.filter(basvuru__ogrenci=kayit).select_related("basvuru"),
        "basvurular": kayit.basvurular.filter(islemler__isnull=False).distinct()})
