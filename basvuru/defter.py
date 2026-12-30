"""Staj defteri: yükleme, sayfa sayfa inceleme, yalnızca sorunlu sayfayı yeniden isteme.

Defter, onaylanmış başvuruya bağlıdır. Yüklenen hiçbir dosya ya da sayfa silinmez; yenisi gelen sayfa
`guncel=False` olur. Aşama yalnızca buradan değişir ve her değişiklik Islem olarak kaydedilip bildirilir.
"""
from datetime import timedelta

import pymupdf
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.utils import timezone

from denetim.models import Yariyil
from denetim.motor import is_gunleri

from .belge import pdf_denetle
from .bildirim import bildir
from .models import Basvuru, Defter, DefterDosyasi, DefterSayfasi, Islem
from .pdf import sirayla
from .talep import rapor_gunleri

Asama, Tur = Defter.Asama, Islem.Tur
TESLIM_GUNU = 30  # Yönerge: "stajı izleyen yarıyılın ilk otuz günü içinde"
EN_BUYUK_MB, EN_COK_SAYFA = 50, 100


# --- Süre ve durum

def teslim_suresi(b):
    """(ilk gün, son gün). Sonraki yarıyılın tarihi takvimde yoksa son gün None'dır."""
    yariyil = Yariyil.objects.filter(baslangic__gt=b.bitis).order_by("baslangic").first()
    return b.bitis, yariyil and yariyil.baslangic + timedelta(TESLIM_GUNU - 1)


def en_az_sayfa(b, ayar):
    """Kapak ve her staj günü için bir sayfa; raporlu günler yazılmaz."""
    return 1 + is_gunleri(b.baslama, b.bitis, b.cumartesi, ayar, b.gunler) - len(rapor_gunleri(b, ayar))


def defteri(b):
    return Defter.objects.filter(basvuru=b).first()


def durum_metni(b):
    """Onaylı stajın defter durumu; staj bitmediyse boş."""
    if b.asama != Basvuru.Asama.ONAY or b.bitis > timezone.localdate():
        return ""
    d = defteri(b)
    return f"Defter: {d.get_asama_display().lower()}" if d and d.asama != Asama.HAZIRLIK else "Defter bekleniyor"


def istek_zamani(d):
    """Son düzeltme isteğinin zamanı."""
    return d.basvuru.islemler.filter(tur=Tur.DEFTER_DUZELTME).values_list("zaman", flat=True).first()


def istenen_sayfalar(d):
    """Düzeltmede yalnızca bu sayfalar değişir. Boşsa komisyon sayfa göstermemiştir, defterin tamamı yüklenir."""
    if d.asama != Asama.DUZELTME:
        return []
    istek = istek_zamani(d)
    oncekiler = {(s.no, s.surum): s for s in d.sayfalar.filter(guncel=False)}
    sonuc = []
    for s in d.sayfalar.filter(guncel=True):
        onceki = oncekiler.get((s.no, s.surum - 1))
        s.yenilendi = bool(not s.sorun and s.yukleme >= istek and onceki and onceki.sorun)
        s.istenen = s.sorun or (onceki.sorun if s.yenilendi else "")
        if s.istenen:
            sonuc.append(s)
    return sonuc


def _yukleme_engeli(b, d, bugun):
    ilk, son = teslim_suresi(b)
    if b.asama != Basvuru.Asama.ONAY:
        return "Defter yalnızca onaylanmış staj için teslim edilir."
    if b.sonuclandi:
        return "Staj sonuçlandı; defter artık değiştirilemez."
    if d and d.asama in (Asama.INCELEMEDE, Asama.KABUL):
        return "Defter komisyonda; şu an değiştirilemez."
    if bugun < ilk:
        return f"Defter, stajın bittiği {ilk:%d.%m.%Y} gününden itibaren yüklenir."
    # Süresinde teslim edilmiş defterin düzeltilmişi sonradan da yüklenir (karar 5 ile aynı yaklaşım).
    if son and bugun > son and not (d and d.asama == Asama.DUZELTME):
        return f"Defter teslim süresi {son:%d.%m.%Y} günü doldu. Yönergeye göre geciken staj dosyası kabul edilmez."
    return ""


def tamami_engeli(b, d, bugun):
    """Defterin tamamı yüklenemiyorsa nedeni."""
    if engel := _yukleme_engeli(b, d, bugun):
        return engel
    return "Yalnızca komisyonun istediği sayfaları yükleyin." if d and istenen_sayfalar(d) else ""


def gonderim_engeli(b, d, bugun):
    if engel := _yukleme_engeli(b, d, bugun):
        return engel
    if d is None or not d.sayfalar.exists():
        return "Önce defteri yükleyin."
    if d.asama == Asama.DUZELTME and any(s.sorun for s in istenen_sayfalar(d)):
        return "Önce komisyonun istediği bütün sayfaları yükleyin."
    return ""


# --- Öğrenci

@transaction.atomic
def yukle(b, dosya, ayar, bugun):
    """Defterin tamamını yükler."""
    ozet, sayi = pdf_denetle(dosya, EN_BUYUK_MB, EN_COK_SAYFA, "defteri daha düşük çözünürlükte tarayın")
    d, _ = Defter.objects.get_or_create(basvuru=b)
    d = Defter.objects.select_for_update().get(pk=d.pk)
    if engel := tamami_engeli(b, d, bugun):
        raise ValidationError(engel)
    gereken = en_az_sayfa(b, ayar)
    if sayi < gereken:
        raise ValidationError(f"PDF {sayi} sayfa. Kapak ve {gereken - 1} staj gününün her biri için en az bir sayfa "
                              f"olmak üzere en az {gereken} sayfa olmalı.")
    son = d.dosyalar.first()
    if son and son.ozet == ozet:
        raise ValidationError("Bu dosya son yüklediğinizle aynı.")
    surumler = {}
    for s in d.sayfalar.order_by("surum"):
        surumler[s.no] = s.surum
    d.sayfalar.filter(guncel=True).update(guncel=False)
    kaynak = DefterDosyasi.objects.create(defter=d, dosya=dosya, ozet=ozet)
    DefterSayfasi.objects.bulk_create(
        DefterSayfasi(defter=d, no=no, surum=surumler.get(no, 0) + 1, kaynak=kaynak, kaynak_no=no)
        for no in range(1, sayi + 1))
    _degisti(d)
    return sayi


@transaction.atomic
def sayfa_yukle(b, no, dosya, bugun):
    """Komisyonun istediği tek sayfanın yenisini yükler."""
    ozet, _ = pdf_denetle(dosya, 10, 1, "yalnızca istenen sayfayı tarayın")
    d = Defter.objects.select_for_update().filter(basvuru=b).first()
    if engel := _yukleme_engeli(b, d, bugun):
        raise ValidationError(engel)
    eski = next((s for s in istenen_sayfalar(d) if s.no == no), None) if d else None
    if eski is None:
        raise ValidationError("Komisyon bu sayfayı istemedi.")
    if eski.kaynak.ozet == ozet:
        raise ValidationError("Bu dosya son yüklediğinizle aynı.")
    if eski.yenilendi:  # öğrenci yanlış sayfa yüklemişse gönderene kadar değiştirebilir
        surum, eski.kaynak = eski.surum, DefterDosyasi.objects.create(defter=d, dosya=dosya, ozet=ozet)
        eski.kaynak_no, eski.yukleme = 1, timezone.now()
        eski.save(update_fields=["kaynak", "kaynak_no", "yukleme"])
    else:
        surum = eski.surum + 1
        DefterSayfasi.objects.filter(pk=eski.pk).update(guncel=False)
        DefterSayfasi.objects.create(defter=d, no=no, surum=surum, kaynak_no=1,
                                     kaynak=DefterDosyasi.objects.create(defter=d, dosya=dosya, ozet=ozet))
    _degisti(d)


def _degisti(d):
    d.degisim = timezone.now()
    d.save(update_fields=["degisim"])


def vlog_denetle(adres):
    adres = adres.strip()
    try:
        URLValidator(schemes=["https", "http"])(adres)
    except ValidationError:
        raise ValidationError("Vlog bağlantısını tam adresiyle yazın (https:// ile başlar).") from None
    if len(adres) > 300:
        raise ValidationError("Bağlantı çok uzun.")
    return adres


@transaction.atomic
def gonder(b, vlog, bugun):
    vlog = vlog_denetle(vlog)
    d = Defter.objects.select_for_update().filter(basvuru=b).first()
    if engel := gonderim_engeli(b, d, bugun):
        raise ValidationError(engel)
    if d.asama == Asama.DUZELTME and vlog == d.vlog and d.degisim < istek_zamani(d):
        raise ValidationError("Önce komisyonun istediği düzeltmeyi yapın: defteri ya da vlog bağlantısını yenileyin.")
    d.vlog = vlog
    d.save(update_fields=["vlog"])
    return _gecir(d, Tur.DEFTER_GONDERIM, Asama.INCELEMEDE, b.ogrenci)


# --- Komisyon

INCELENEBILIR = (Asama.INCELEMEDE, Asama.KABUL)


def isaretle(sayfa, sorun):
    """Sayfadaki sorunu yazar; boş metin işareti kaldırır. Öğrenci, düzeltme istenene kadar görmez."""
    if sayfa.defter.asama not in INCELENEBILIR or sayfa.defter.basvuru.sonuclandi or not sayfa.guncel:
        raise ValidationError("Defterin durumu bu arada değişti. Güncel hâli aşağıda.")
    DefterSayfasi.objects.filter(pk=sayfa.pk).update(sorun=" ".join(sorun.split())[:300])


def verilebilecek_kararlar(d):
    if d.basvuru.asama != Basvuru.Asama.ONAY or d.basvuru.sonuclandi:
        return []
    return {Asama.INCELEMEDE: ["kabul", "duzeltme"], Asama.KABUL: ["duzeltme"]}.get(d.asama, [])


@transaction.atomic
def karar_ver(d, karar, kisi, aciklama, son_islem):
    """`son_islem`: üyenin sayfasında gördüğü son işlem; eski sayfadan karar verilemez."""
    d = Defter.objects.select_for_update().select_related("basvuru__ogrenci__bolum").get(pk=d.pk)
    aciklama = aciklama.strip()
    if karar not in verilebilecek_kararlar(d) or str(d.basvuru.son_islem.pk) != son_islem:
        raise ValidationError("Defterin durumu bu arada değişti. Güncel hâli aşağıda; yeniden bakın.")
    sorunlar = [f"{s.no}. sayfa: {s.sorun}" for s in d.sayfalar.filter(guncel=True).exclude(sorun="")]
    if karar == "kabul":
        if sorunlar:
            raise ValidationError("Sorunlu işaretlenmiş sayfa var. Düzeltme isteyin ya da işareti kaldırın.")
        return _gecir(d, Tur.DEFTER_KABUL, Asama.KABUL, kisi, aciklama)
    if not sorunlar and not aciklama:
        raise ValidationError("Sorunlu sayfayı işaretleyin ya da neyin düzeltileceğini açıklamaya yazın.")
    return _gecir(d, Tur.DEFTER_DUZELTME, Asama.DUZELTME, kisi, "\n".join([*sorunlar, *([aciklama] if aciklama else [])]))


def _gecir(d, tur, yeni, kisi, aciklama=""):
    if not Defter.objects.filter(pk=d.pk, asama=d.asama).update(asama=yeni):
        raise ValidationError("Defterin durumu bu arada değişti. Sayfayı yenileyin.")
    d.asama = yeni
    islem = Islem.objects.create(basvuru=d.basvuru, tur=tur, kisi=kisi, aciklama=aciklama)
    bildir(islem)
    return islem


# --- Çıktılar

def _icerik(kaynak):
    with kaynak.dosya.open() as dosya:
        return dosya.read()


@sirayla
def goruntu(sayfa, genislik):
    """Sayfanın JPEG görüntüsü. Ölçü ne olursa olsun görüntünün boyutu sınırlıdır."""
    with pymupdf.open(stream=_icerik(sayfa.kaynak), filetype="pdf") as pdf:
        s = pdf[sayfa.kaynak_no - 1]
        oran = min(genislik / s.rect.width, 2 * genislik / s.rect.height)
        return s.get_pixmap(matrix=pymupdf.Matrix(oran, oran), alpha=False).tobytes("jpeg", jpg_quality=80)


@sirayla
def birlesik_pdf(d):
    """Defterin güncel sayfaları tek dosyada."""
    kaynaklar = {}
    with pymupdf.open() as cikti:
        for s in d.sayfalar.filter(guncel=True).select_related("kaynak"):
            if s.kaynak_id not in kaynaklar:
                kaynaklar[s.kaynak_id] = pymupdf.open(stream=_icerik(s.kaynak), filetype="pdf")
            cikti.insert_pdf(kaynaklar[s.kaynak_id], from_page=s.kaynak_no - 1, to_page=s.kaynak_no - 1)
        return cikti.tobytes(garbage=3, deflate=True)
