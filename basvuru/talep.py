"""Onaylı stajda öğrencinin talepleri: sağlık raporu, tarih ya da işyeri değişikliği, iptal.

Rapor kabul edilince denk geldiği iş günleri stajdan sayılmaz; eksik kalan günler sonuçta reddedilmiş sayılır ve
öğrenci onlar için yeniden başvurur. Değişiklik kabul edilince başvuru düzeltmeye, iptal edilince başa döner.
"""
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction

from denetim.motor import is_gunleri, tarih_oku

from .belge import EN_BUYUK_MB, EN_COK_SAYFA, pdf_denetle
from .models import Basvuru, Islem, Talep
from .surec import _gecir

Asama, Tur, Durum = Basvuru.Asama, Talep.Tur, Talep.Durum
BILDIRIM_GUNU = 5  # değişiklik ve vazgeçme, stajdan en az bu kadar gün önce fakülteye de bildirilir


def acik_turler(b, bugun):
    """Öğrencinin şu an gönderebileceği talepler."""
    if b.asama != Asama.ONAY or b.sonuclandi:
        return []
    turler = [Tur.RAPOR] if b.baslama <= bugun else []
    if bugun <= b.bitis and not any(t.bekliyor and t.tur != Tur.RAPOR for t in b.talepler.all()):
        turler += [Tur.DEGISIKLIK, Tur.IPTAL]
    return turler


def _raporu_denetle(b, ilk, son, bugun):
    if not ilk or not son:
        raise ValidationError("Raporun ilk ve son gününü yazın.")
    if son < ilk:
        raise ValidationError("Raporun son günü ilk gününden önce olamaz.")
    if ilk > bugun:
        raise ValidationError("Raporun ilk günü henüz gelmedi.")
    if son < b.baslama or ilk > b.bitis:
        raise ValidationError(f"Rapor, staj tarihlerine ({b.baslama:%d.%m.%Y} – {b.bitis:%d.%m.%Y}) denk gelmiyor.")
    for t in b.talepler.filter(tur=Tur.RAPOR, durum__in=(Durum.BEKLIYOR, Durum.KABUL)):
        if ilk <= t.son and t.ilk <= son:
            raise ValidationError(f"Bu günler için zaten rapor bildirdiniz ({t.ilk:%d.%m.%Y} – {t.son:%d.%m.%Y}).")


@transaction.atomic
def gonder(b, tur, veri, dosya, bugun):
    """Öğrencinin talebini kaydeder ve komisyona bildirir."""
    b = Basvuru.objects.select_for_update().get(pk=b.pk)  # aynı anda iki talep açılmasın
    if tur not in acik_turler(b, bugun):
        raise ValidationError("Bu talep şu an gönderilemez.")
    t = Talep(basvuru=b, tur=tur, aciklama=veri.get("aciklama", "").strip()[:2000])
    if tur == Tur.RAPOR:
        t.ilk, t.son = _tarih(veri.get("ilk")), _tarih(veri.get("son"))
        _raporu_denetle(b, t.ilk, t.son, bugun)
        t.ozet, _ = pdf_denetle(dosya, EN_BUYUK_MB, EN_COK_SAYFA, "yalnızca raporu yükleyin")
        t.dosya = dosya
    elif len(t.aciklama) < 10:
        raise ValidationError("Neden istediğinizi yazın; komisyon buna göre karar verir.")
    t.save()
    # Raporun açıklaması sağlık bilgisi içerebilir; herkesin gördüğü geçmişe yalnızca tarihleri yazılır.
    _gecir(b, Islem.Tur.TALEP, Asama.ONAY, b.ogrenci,
           t.baslik + (f": {t.aciklama}" if t.aciklama and tur != Tur.RAPOR else ""))
    return t


def _tarih(metin):
    """Tarih kutusu YYYY-AA-GG gönderir; elle yazılan GG.AA.YYYY de okunur."""
    parca = (metin or "").strip().split("-")
    return tarih_oku(".".join(reversed(parca)) if len(parca) == 3 else metin or "")


@transaction.atomic
def karar_ver(t, kabul, kisi, notu, ayar):
    notu = notu.strip()[:1500]
    if not kabul and not notu:
        raise ValidationError("Gerekçe yazın; öğrenci nedenini buradan öğrenir.")
    if not Talep.objects.filter(pk=t.pk, durum=Durum.BEKLIYOR).update(
            durum=Durum.KABUL if kabul else Durum.RET, karar_notu=notu):
        raise ValidationError("Bu talep için bu arada karar verilmiş.")
    b = Basvuru.objects.select_related("ogrenci__bolum").get(pk=t.basvuru_id)
    if b.asama != Asama.ONAY:
        raise ValidationError("Başvurunun durumu bu arada değişti. Sayfayı yenileyin.")
    if not kabul:
        return _gecir(b, Islem.Tur.TALEP_RET, Asama.ONAY, kisi, f"{t.baslik}\n{notu}")
    if t.tur == Tur.RAPOR:
        gun = len(rapor_gunleri(b, ayar, [t]))
        return _gecir(b, Islem.Tur.TALEP_KABUL, Asama.ONAY, kisi,
                      f"{t.baslik}: {gun} iş günü stajdan sayılmayacak.\n{notu}".strip())
    if t.tur == Tur.IPTAL:
        return _gecir(b, Islem.Tur.IPTAL, Asama.IPTAL, kisi, notu)
    return _gecir(b, Islem.Tur.DUZELTME, Asama.DUZELTME, kisi,
                  "Değişiklik talebiniz kabul edildi. Bilgileri değiştirin, yeni formu imzalatıp yükleyin ve başvuruyu "
                  f"yeniden gönderin. Yeni onay gelmeden staja başlamayın.\n{notu}".strip())


def rapor_gunleri(b, ayar, raporlar=None):
    """Raporlu olduğu için stajdan sayılmayan iş günleri. `raporlar` verilmezse kabul edilenlerin hepsi."""
    if raporlar is None:
        raporlar = [t for t in b.talepler.all() if t.tur == Tur.RAPOR and t.durum == Durum.KABUL]
    gunler = set()
    for t in raporlar:
        ilk, son = max(t.ilk, b.baslama), min(t.son, b.bitis)
        gunler |= {g for g in (ilk + timedelta(i) for i in range((son - ilk).days + 1))
                   if is_gunleri(g, g, b.cumartesi, ayar, b.gunler)}
    return gunler


def en_cok_gun(b, ayar):
    """Kabul edilebilecek en çok iş günü: yapılması gereken gün, raporlu günler çıkınca kalanı aşamaz."""
    tam, raporlu = b.kalan_gun(ayar.staj_gunu), len(rapor_gunleri(b, ayar))
    return min(tam, max(is_gunleri(b.baslama, b.bitis, b.cumartesi, ayar, b.gunler) - raporlu, 0)) if raporlu else tam
