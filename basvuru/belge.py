"""İmzalı belgelerin yüklenmesi ve sürümleri. Yüklenen hiçbir sürüm silinmez ya da değiştirilmez."""
import hashlib

import pymupdf
from django.core.exceptions import ValidationError
from django.db import transaction

from denetim.motor import kalan_gun

from . import ek1, ek2
from .models import Basvuru, Belge
from .pdf import sirayla

EN_BUYUK_MB = 10
EN_COK_SAYFA = 10


def dosyayi_denetle(dosya):
    return pdf_denetle(dosya, EN_BUYUK_MB, EN_COK_SAYFA, "yalnızca imzalı belgeyi yükleyin")[0]


@sirayla
def pdf_denetle(dosya, en_buyuk_mb, en_cok_sayfa, oneri):
    """(özet, sayfa sayısı). Dosya açılabilen bir PDF değilse ValidationError. İçeriğine burada bakılmaz."""
    if dosya is None:
        raise ValidationError("Yüklenecek PDF dosyasını seçin.")
    if dosya.size > en_buyuk_mb * 1024 * 1024:
        raise ValidationError(f"Dosya {en_buyuk_mb} MB'tan büyük olamaz. Daha düşük çözünürlükte tarayın.")
    icerik = dosya.read()
    dosya.seek(0)
    # Uzantıya ve tarayıcının bildirdiği türe güvenilmez.
    if b"%PDF-" not in icerik[:1024]:
        raise ValidationError("Bu dosya PDF değil. Fotoğraf çektiyseniz önce PDF'e dönüştürün.")
    try:
        with pymupdf.open(stream=icerik, filetype="pdf") as pdf:
            sifreli, sayfa = pdf.needs_pass, pdf.page_count
            if not sifreli and sayfa:
                pdf[0].get_text()
    except Exception:  # bozuk dosyada kitaplık çok farklı hatalar verebiliyor
        raise ValidationError("PDF açılamadı; dosya bozuk olabilir. Yeniden tarayıp yükleyin.") from None
    if sifreli:
        raise ValidationError("PDF parolalı. Parolasını kaldırıp yükleyin.")
    if not 1 <= sayfa <= en_cok_sayfa:
        sinir = "tek" if en_cok_sayfa == 1 else f"en az 1, en çok {en_cok_sayfa}"
        raise ValidationError(f"PDF {sinir} sayfa olabilir; {oneri}.")
    return hashlib.sha256(icerik).hexdigest(), sayfa


def gerekli_mi(b, tur):
    """Başvurudaki seçimlere göre öğrenci bu belgeyi yüklemeli mi?"""
    return tur == Belge.Tur.KABUL or bool(b.devlet_katkisi if tur == Belge.Tur.EK2 else b.donem_ici)


def beklenen_bilgiler(b, tur, staj_gunu):
    """Belgede yazması gereken bilgiler: sistemin o an vereceği formun hücreleri. Ders belgesinde yalnızca türü."""
    if tur == Belge.Tur.DERS:
        return {"tur": b.ders_belgesi_adi}
    return (ek2 if tur == Belge.Tur.EK2 else ek1).degerler(b, staj_gunu)


def yukle(b, tur, dosya, ayar, denetim, bugun):
    """Belgeyi yeni sürüm olarak kaydeder; yüklenemiyorsa ValidationError."""
    if denetim.yukleme_ilk and bugun < denetim.yukleme_ilk:
        raise ValidationError(f"Belgeler {denetim.yukleme_ilk:%d.%m.%Y} gününden itibaren yüklenebilir.")
    ozet = dosyayi_denetle(dosya)
    with transaction.atomic():
        Basvuru.objects.select_for_update().get(pk=b.pk)  # aynı anda iki yükleme aynı sürüm numarasını almasın
        son = b.belgeler.filter(tur=tur).first()
        if son and son.ozet == ozet:
            raise ValidationError("Bu dosya son yüklediğinizle aynı. Düzeltilmiş belgeyi seçin.")
        return Belge.objects.create(
            basvuru=b, tur=tur, surum=son.surum + 1 if son else 1, dosya=dosya, ozet=ozet, baslama=b.baslama,
            kalan_gun=kalan_gun(bugun, b.baslama, ayar), gec=denetim.gec_yukleme,
            bilgiler=beklenen_bilgiler(b, tur, denetim.staj_gunu))


def onayli_yukle(b, dosya):
    """Komisyonun imzaladığı kabul formunu kaydeder. Yalnızca onaylı başvuruda, surec.ilet çağırır."""
    ozet = dosyayi_denetle(dosya)
    son = b.belgeler.filter(tur=Belge.Tur.ONAYLI).first()
    if son and son.ozet == ozet:
        raise ValidationError("Bu dosya son yüklediğinizle aynı.")
    return Belge.objects.create(basvuru=b, tur=Belge.Tur.ONAYLI, surum=son.surum + 1 if son else 1, dosya=dosya,
                                ozet=ozet, baslama=b.baslama, kalan_gun=0, bilgiler={})


def belge_durumu(b, staj_gunu):
    """Özet sayfasındaki yükleme bölümleri. `eski`: yeni belge gerekiyor, çünkü belgedeki bir bilgi değişmiş ya da başvuru reddedilmiş."""
    sonuc = []
    for tur in Belge.OGRENCI_TURLERI:
        surumler = [s for s in b.belgeler.all() if s.tur == tur]
        gerekli = gerekli_mi(b, tur)
        if gerekli or surumler:
            retli = gerekli and tur != Belge.Tur.DERS and bool(surumler and b.son_ret) and surumler[0].yukleme <= b.son_ret
            eski = retli or gerekli and bool(surumler) and surumler[0].bilgiler != beklenen_bilgiler(b, tur, staj_gunu)
            sonuc.append({"tur": tur, "surumler": surumler, "gerekli": gerekli, "eski": eski, "retli": retli,
                          "ad": b.ders_belgesi_adi if tur == Belge.Tur.DERS else tur.label})
    return sonuc


ADIMLAR = ["Form", "İmzalı belge", "Komisyona gönderim", "İnceleme", "Onay"]


def adimlar(b, belgeler):
    """Öğrenciye gösterilen yol: [(ad, "bitti" | "simdi" | "")]. `belgeler`: belge_durumu sonucu."""
    if b.asama == Basvuru.Asama.ONAY:
        sira = len(ADIMLAR)
    elif b.asama == Basvuru.Asama.INCELEMEDE:
        sira = 3
    elif not b.hazir:
        sira = 0
    else:
        sira = 1 if any(d["gerekli"] and (not d["surumler"] or d["eski"]) for d in belgeler) else 2
    return [(ad, "bitti" if i < sira else "simdi" if i == sira else "") for i, ad in enumerate(ADIMLAR)]


def durum_metni(b, ayar):
    """Öğrencinin listesinde görünen durum."""
    if b.asama != Basvuru.Asama.HAZIRLIK:
        return b.get_asama_display()
    if not b.hazir:
        return b.get_durum_display()
    gerekliler = [d for d in belge_durumu(b, b.kalan_gun(ayar.staj_gunu)) if d["gerekli"]]
    if any(d["eski"] for d in gerekliler):
        return "Yeni belge bekleniyor"
    if all(d["surumler"] for d in gerekliler):
        return "Belge yüklendi, komisyona gönderilmedi"
    return "Form hazır, belge bekleniyor"
