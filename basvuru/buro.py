"""Onaylı öğrencilerin staj bürosuna tek EK-3 listesiyle gönderilmesi."""
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.mail import EmailMessage
from django.db import transaction
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils import timezone

from denetim.ayar import ayari_yukle, buro_epostasi
from hesaplar.models import Bolum

from .ek3 import liste_uret
from .models import Basvuru, BuroGonderimi, Islem

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# Gönderim sürerken program kapanırsa öğrenciler bu süre sonunda yeniden listelenir.
YARIM_KALMA = timedelta(minutes=10)


def bekleyenler(bolum):
    """Onaylanmış ama büroya gönderilmemiş başvurular. `degisen`: eski bilgisi büroya daha önce gitmiş."""
    sonuc = []
    gecerli = set(BuroGonderimi.objects.filter(
        Q(gonderim__isnull=False) | Q(zaman__gt=timezone.now() - YARIM_KALMA)).values_list("pk", flat=True))
    # Yurt dışı stajında SGK girişi yapılmaz; büroya bildirilmez.
    for b in (Basvuru.objects.filter(ogrenci__bolum=bolum, asama=Basvuru.Asama.ONAY).exclude(yurt_disi=True)
              .select_related("ogrenci__bolum").prefetch_related("islemler", "buro_gonderimleri")
              .order_by("baslama", "ogrenci__first_name", "pk")):
        onay = next(i.zaman for i in b.islemler.all() if i.tur == Islem.Tur.ONAY)
        gidenler = [g for g in b.buro_gonderimleri.all() if g.pk in gecerli]
        if not any(g.zaman > onay for g in gidenler):
            b.degisen = bool(gidenler)
            sonuc.append(b)
    return sonuc


def excel(basvurular):
    ayar = ayari_yukle(basvurular[0].ogrenci.bolum)
    return liste_uret([(b, b.kalan_gun(ayar.staj_gunu)) for b in basvurular])


def dosya_adi(basvurular):
    return f"EK-3_{timezone.localdate():%Y-%m-%d}_{len(basvurular)}-ogrenci.xlsx"


def gonder(bolum, kisi, secim):
    """Seçilenleri büroya yollar. E-posta gitmezse kayıt kalmaz ve ValidationError verir."""
    alici = buro_epostasi(bolum)
    if not alici:
        raise ValidationError("Staj bürosunun e-posta adresi tanımlı değil. Yönetici, yönetim panelinden ekler.")
    with transaction.atomic():
        # Aynı listeye iki kez basılırsa ikincisi burada bekler ve öğrencileri artık bulamaz.
        Bolum.objects.select_for_update().get(pk=bolum.pk)
        basvurular = secilenler(bolum, secim)
        icerik, ad = excel(basvurular), dosya_adi(basvurular)
        kayit = BuroGonderimi(bolum=bolum, kisi=kisi, alici=alici, sayi=len(basvurular))
        kayit.dosya.save(ad, ContentFile(icerik), save=False)
        kayit.save()
        kayit.basvurular.set(basvurular)
    ileti = EmailMessage(
        f"Zorunlu staj listesi: {bolum}, {len(basvurular)} öğrenci",
        render_to_string("basvuru/eposta_buro.txt", {
            "bolum": bolum, "kisi": kisi, "basvurular": basvurular, "degisenler": [b for b in basvurular if b.degisen]}),
        to=[alici], reply_to=[kisi.email] if kisi.email else None)
    ileti.attach(ad, icerik, XLSX)
    try:
        ileti.send()
    except Exception as hata:  # sunucu kapalı, adres reddedildi, ağ yok…
        kayit.dosya.delete(save=False)
        kayit.delete()
        raise ValidationError(f"E-posta gönderilemedi, liste büroya ulaşmadı: {hata}") from hata
    kayit.gonderim = timezone.now()
    kayit.save(update_fields=["gonderim"])
    return kayit


def secilenler(bolum, secim):
    bekleyen = [b for b in bekleyenler(bolum) if str(b.pk) in secim]
    if not secim:
        raise ValidationError("En az bir öğrenci seçin.")
    if len(bekleyen) != len(set(secim)):
        raise ValidationError("Seçtiklerinizden biri artık bu listede değil. Güncel liste aşağıda; yeniden seçin.")
    return bekleyen
