"""Durum değişikliklerinin e-postaları.

Bildirim, işlemle aynı anda veritabanına yazılır; e-posta kayıt tamamlandıktan sonra gönderilir. Sunucuya
ulaşılamazsa işlem bozulmaz, bildirim "gönderilmedi" kalır ve yönetim panelinden yeniden gönderilir.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMessage, get_connection
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from denetim.ayar import ayari_yukle
from hesaplar.models import Kullanici

from .inceleme import incele
from .models import Basvuru, Bildirim, Islem

gunluk = logging.getLogger(__name__)
KOMISYONA = {Islem.Tur.GONDERIM, Islem.Tur.GERI_CEKME, Islem.Tur.DEFTER_GONDERIM, Islem.Tur.TALEP}  # diğer işlemler öğrenciye bildirilir

OGRENCI_KONUSU = {
    Islem.Tur.DUZELTME: "başvurunuzda düzeltme istendi",
    Islem.Tur.ONAY: "başvurunuz onaylandı",
    Islem.Tur.RET: "başvurunuz reddedildi",
    Islem.Tur.ILETIM: "belgeniz komisyonca onaylandı",
    Islem.Tur.DEFTER_DUZELTME: "defterinizde düzeltme istendi",
    Islem.Tur.DEFTER_KABUL: "defteriniz kabul edildi",
    Islem.Tur.TALEP_KABUL: "talebiniz kabul edildi",
    Islem.Tur.TALEP_RET: "talebiniz reddedildi",
    Islem.Tur.IPTAL: "iptal edildi",
}
HATIRLATMA_KONUSU = "Staj başlamadan sigorta girişinizi kontrol edin"
HATIRLATMA_GUNU = 3  # Staj El Kitabı: "başlamasına 3 gün kala"


def bildir(islem):
    """İşlemi ilgilisine bildirir. İşlemin kaydedildiği transaction içinde çağrılır."""
    if islem.tur == Islem.Tur.SONUC:
        return _sonucu_bildir(islem)
    b, kararlar = islem.basvuru, []
    staj = b.get_staj_no_display()
    if islem.tur in KOMISYONA:
        alicilar = Kullanici.objects.filter(rol=Kullanici.Rol.KOMISYON, bolum=b.ogrenci.bolum, is_active=True)
        adresler = [k.email for k in alicilar if k.email]
        if islem.tur == Islem.Tur.GONDERIM:
            kararlar = incele(b, ayari_yukle(b.ogrenci.bolum)).kararlar
            konu = f"{'Kararınız gerekiyor' if kararlar else 'Yeni başvuru'}: {b.ogrenci}, {staj}"
        elif islem.tur == Islem.Tur.DEFTER_GONDERIM:
            konu = f"Staj defteri: {b.ogrenci}, {staj}"
        elif islem.tur == Islem.Tur.TALEP:
            konu = f"Kararınız gerekiyor: {b.ogrenci}, {staj} talebi"
        else:
            konu = f"Geri çekildi: {b.ogrenci}, {staj}"
        sablon, sayfa = "basvuru/eposta_komisyon.txt", "inceleme"
    else:
        # Öğrencinin elle yazdığı iletişim adresi doğrulanmadığı için yalnızca okul adresine gider.
        adresler = [b.ogrenci.email]
        konu = f"{staj} {OGRENCI_KONUSU[islem.tur]}"
        sablon, sayfa = "basvuru/eposta_ogrenci.txt", "basvuru_ozet"
    if islem.tur in Islem.DEFTER_TURLERI:
        sablon, sayfa = "basvuru/eposta_defter.txt", "defter_inceleme" if islem.tur in KOMISYONA else "defter"
    elif islem.tur in (*Islem.TALEP_TURLERI, Islem.Tur.IPTAL):
        sablon = "basvuru/eposta_talep.txt"
    if not adresler:
        gunluk.warning("İşlem %s için bildirilecek kimse yok.", islem.pk)
    govde = render_to_string(sablon, {
        "islem": islem, "b": b, "kararlar": kararlar, "adres": settings.SITE_ADRESI + reverse(sayfa, args=[b.pk])})
    kayitlar = [Bildirim.objects.create(islem=islem, alici=a, konu=konu, govde=govde) for a in adresler]
    if islem.tur in (Islem.Tur.DUZELTME, Islem.Tur.RET, Islem.Tur.IPTAL) and (buro := _bilen_buro(islem)):
        kayitlar.append(Bildirim.objects.create(
            islem=islem, alici=buro, konu=f"Staj onayı kaldırıldı: {b.ogrenci}, {staj}",
            govde=render_to_string("basvuru/eposta_buro_iptal.txt", {"b": b})))
    transaction.on_commit(lambda: gonder(kayitlar))


def _sonucu_bildir(islem):
    """Sonuç öğrenciye, tamamlanan staj not girişi için danışmana gider."""
    b, danisman = islem.basvuru, islem.basvuru.ogrenci.danisman
    staj = b.get_staj_no_display()

    def kayit(alici, konu, sablon, sayfa, **ek):
        govde = render_to_string(sablon, {
            "islem": islem, "b": b, "adres": settings.SITE_ADRESI + reverse(sayfa, args=[b.pk]), **ek})
        return Bildirim.objects.create(islem=islem, alici=alici, konu=konu, govde=govde)

    kayitlar = [kayit(b.ogrenci.email, f"{staj} sonucunuz: {b.sonuc_metni}", "basvuru/eposta_sonuc.txt", "basvuru_ozet")]
    # Eksik kalan staj, danışmana yalnızca daha önce "tamamlandı" denmişse bildirilir.
    if danisman and (not b.ret_gun or Bildirim.objects.filter(
            islem__basvuru=b, islem__tur=Islem.Tur.SONUC, alici=danisman.email).exists()):
        konu = "Staj sonucu değişti" if b.ret_gun else "Not girişi"
        toplamlar = {o.get_staj_no_display(): o.toplam_kabul for o in b.ogrenci.basvurular.filter(kabul_gun__isnull=False)}
        kayitlar.append(kayit(danisman.email, f"{konu}: {b.ogrenci}, {staj}", "basvuru/eposta_danisman.txt", "inceleme",
                              toplamlar=toplamlar.items()))
    transaction.on_commit(lambda: gonder(kayitlar))


def _bilen_buro(islem):
    """Kaldırılan onayla büroya liste gittiyse o listenin adresi."""
    onceki = next((i for i in islem.basvuru.islemler.all() if i.pk < islem.pk and i.tur not in Islem.ASAMA_DISI), None)
    if onceki is None or onceki.tur != Islem.Tur.ONAY:
        return None
    giden = islem.basvuru.buro_gonderimleri.filter(gonderim__isnull=False, zaman__gt=onceki.zaman).first()
    return giden and giden.alici


def sigorta_hatirlat():
    """Stajı yaklaşan onaylı öğrencilere bir kez hatırlatır. Yurt dışında SGK girişi yapılmaz."""
    bugun = timezone.localdate()
    kayitlar = []
    for b in Basvuru.objects.filter(
            asama=Basvuru.Asama.ONAY, baslama__range=(bugun, bugun + timedelta(HATIRLATMA_GUNU)),
    ).exclude(yurt_disi=True).select_related("ogrenci"):
        onay = b.asama_islemi
        if not onay.bildirimler.filter(konu=HATIRLATMA_KONUSU).exists():
            govde = render_to_string("basvuru/eposta_hatirlatma.txt", {
                "b": b, "adres": settings.SITE_ADRESI + reverse("basvuru_ozet", args=[b.pk])})
            kayitlar.append(Bildirim.objects.create(islem=onay, alici=b.ogrenci.email, konu=HATIRLATMA_KONUSU, govde=govde))
    if kayitlar:
        gonder(kayitlar)
    return len(kayitlar)


def gonder(bildirimler):
    """Gönderilen sayısını döndürür; hata fırlatmaz."""
    sayi = 0
    baglanti = get_connection()
    try:
        baglanti.open()
    except Exception as hata:  # sunucu kapalı, parola yanlış, ağ yok…
        for b in bildirimler:
            _basarisiz(b, hata)
        return 0
    for b in bildirimler:
        try:
            EmailMessage(b.konu, b.govde, to=[b.alici], connection=baglanti).send()
        except Exception as hata:
            _basarisiz(b, hata)
        else:
            b.gonderim, b.hata = timezone.now(), ""
            b.save(update_fields=["gonderim", "hata"])
            sayi += 1
    try:
        baglanti.close()
    except Exception:
        gunluk.exception("E-posta bağlantısı kapatılamadı.")
    return sayi


def _basarisiz(b, hata):
    gunluk.error("Bildirim %s gönderilemedi: %s", b.pk, hata)
    b.hata = f"{type(hata).__name__}: {hata}"[:300]
    b.save(update_fields=["hata"])
