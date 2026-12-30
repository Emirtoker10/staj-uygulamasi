"""Başvurunun komisyon süreci. Aşama yalnızca buradan değişir ve her değişiklik Islem olarak kaydedilip bildirilir."""
from django.core.exceptions import ValidationError
from django.db import transaction

from .belge import belge_durumu, onayli_yukle
from .bildirim import bildir
from .models import Basvuru, Islem, Talep

Asama, Tur = Basvuru.Asama, Islem.Tur

# Komisyon kararı -> (hangi aşamalarda verilebilir, yeni aşama)
KARARLAR = {
    Tur.ONAY: ({Asama.INCELEMEDE}, Asama.ONAY),
    Tur.DUZELTME: ({Asama.INCELEMEDE, Asama.ONAY}, Asama.DUZELTME),
    Tur.RET: ({Asama.INCELEMEDE, Asama.ONAY}, Asama.RET),
}


def verilebilecek_kararlar(b):
    if b.sonuclandi:
        return []
    return [tur for tur, (asamalar, _) in KARARLAR.items() if b.asama in asamalar]


def _gecir(b, tur, yeni, kisi, aciklama=""):
    """Aşama bu arada değişmişse hiçbir şey yazmaz."""
    with transaction.atomic():
        if not Basvuru.objects.filter(pk=b.pk, asama=b.asama, kabul_gun__isnull=True).update(asama=yeni):
            raise ValidationError("Başvurunun durumu bu arada değişti. Sayfayı yenileyin.")
        b.asama = yeni
        if yeni != Asama.ONAY:  # onay kalkınca bekleyen talepler anlamsız kalır
            b.talepler.filter(durum=Talep.Durum.BEKLIYOR).update(durum=Talep.Durum.DUSTU)
        islem = Islem.objects.create(basvuru=b, tur=tur, kisi=kisi, aciklama=aciklama)
        bildir(islem)
        return islem


def gonderim_engeli(b, denetim):
    """Başvuru komisyona gönderilemiyorsa nedeni, gönderilebiliyorsa boş metin."""
    if not b.duzenlenebilir:
        return "Başvuru zaten komisyonda."
    if not b.hazir or denetim.hatalar:
        return "Önce formdaki eksikleri tamamlayın."
    if any(d["gerekli"] and (not d["surumler"] or d["eski"]) for d in belge_durumu(b, denetim.staj_gunu)):
        return "Önce istenen imzalı belgeleri yükleyin."
    if b.asama == Asama.DUZELTME:
        istek = b.asama_islemi.zaman
        if b.guncelleme < istek and not any(s.yukleme >= istek for s in b.belgeler.all()):
            return "Önce komisyonun istediği düzeltmeyi yapın: formu düzeltin ya da yeni belge yükleyin."
    return ""


def gonder(b, denetim):
    if engel := gonderim_engeli(b, denetim):
        raise ValidationError(engel)
    return _gecir(b, Tur.GONDERIM, Asama.INCELEMEDE, b.ogrenci)


def geri_cek(b):
    """Öğrenci, karar verilmeden önce gönderimini geri alıp düzeltebilir."""
    if b.asama != Asama.INCELEMEDE:
        raise ValidationError("Yalnızca incelemedeki başvuru geri çekilebilir.")
    return _gecir(b, Tur.GERI_CEKME, Asama.HAZIRLIK, b.ogrenci)


def ilet(b, dosya, kisi):
    """Komisyonun imzaladığı belgeyi öğrenciye iletir."""
    if b.asama != Asama.ONAY:
        raise ValidationError("Belge yalnızca onaylanmış başvuruya eklenir.")
    with transaction.atomic():
        onayli_yukle(b, dosya)
        return _gecir(b, Tur.ILETIM, Asama.ONAY, kisi)


def karar_ver(b, tur, kisi, aciklama, son_islem, gerekce_sart=False):
    """`son_islem`: komisyon üyesinin sayfasında gördüğü son işlem; eski sayfadan karar verilemez."""
    aciklama = aciklama.strip()
    if tur not in verilebilecek_kararlar(b) or str(b.son_islem.pk) != son_islem:
        raise ValidationError("Başvurunun durumu bu arada değişti. Güncel hâli aşağıda; yeniden bakın.")
    if not aciklama and tur != Tur.ONAY:
        raise ValidationError("Gerekçe yazın; öğrenci nedenini buradan öğrenir.")
    if not aciklama and gerekce_sart:
        raise ValidationError("Bu başvuruda kural dışı bir durum var; neden onayladığınızı yazın.")
    return _gecir(b, tur, KARARLAR[tur][1], kisi, aciklama)
