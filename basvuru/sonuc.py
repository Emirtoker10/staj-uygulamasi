"""Stajın sonuçlandırılması: gizli sicil fişi, kabul/ret günleri ve sonuç listesi (Excel).

Yönerge md. 7/1-g: stajın tamamı ya da bir bölümü reddedilebilir; eksik günler için öğrenci aynı staja
yeniden başvurur. Sonuçlanan başvurunun formu, defteri ve kararı artık değişmez.
"""
from io import BytesIO

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from .belge import pdf_denetle
from .bildirim import bildir
from .models import Basvuru, Defter, Islem, SicilFisi
from .talep import en_cok_gun


def degerlendirme_engeli(b, bugun):
    if b.asama != Basvuru.Asama.ONAY:
        return "Yalnızca onaylanmış staj değerlendirilir."
    if b.bitis > bugun:
        return f"Staj {b.bitis:%d.%m.%Y} günü bitiyor; ondan önce değerlendirilemez."
    return ""


def eksikler(b):
    """Gün kabul edilmeden önce tamamlanması gerekenler."""
    d = Defter.objects.filter(basvuru=b).first()
    return [metin for eksik, metin in (
        (d is None or d.asama != Defter.Asama.KABUL, "Staj defteri henüz kabul edilmedi."),
        (not b.sicil_fisleri.exists(), "Sicil fişi henüz yüklenmedi."),
    ) if eksik]


@transaction.atomic
def sicil_yukle(b, dosya, notlar, kisi, bugun):
    """Zarftan çıkan fişi ve amirin verdiği notları kaydeder. Dosya seçilmezse önceki fişin notları düzeltilir."""
    b = Basvuru.objects.select_for_update().get(pk=b.pk)
    if engel := degerlendirme_engeli(b, bugun):
        raise ValidationError(engel)
    son = b.sicil_fisleri.first()
    if any(notlar.get(alan) not in SicilFisi.Not.values for alan, _ in SicilFisi.OLCUTLER):
        raise ValidationError("Fişteki beş notun hepsini seçin.")
    notlar = {alan: notlar[alan] for alan, _ in SicilFisi.OLCUTLER}
    if dosya is None and son:
        if notlar == son.notlar:
            raise ValidationError("Değişen bir şey yok.")
        dosya, ozet = son.dosya.name, son.ozet
    else:
        ozet, _ = pdf_denetle(dosya, 10, 4, "yalnızca sicil fişini yükleyin")
    fis = SicilFisi.objects.create(basvuru=b, surum=son.surum + 1 if son else 1, dosya=dosya, ozet=ozet,
                                   notlar=notlar, kisi=kisi)
    Islem.objects.create(basvuru=b, tur=Islem.Tur.SICIL, kisi=kisi)  # gizlidir: kimseye bildirilmez
    return fis


@transaction.atomic
def sonuclandir(b, gun, kisi, aciklama, son_islem, ayar, bugun):
    """`gun`: kabul edilen iş günü; kalanı reddedilmiş sayılır. Sonuç sonradan (ör. itirazla) değiştirilebilir."""
    b = Basvuru.objects.select_for_update().select_related("ogrenci__bolum", "ogrenci__danisman").get(pk=b.pk)
    aciklama = aciklama.strip()
    if str(b.son_islem.pk) != son_islem:
        raise ValidationError("Stajın durumu bu arada değişti. Güncel hâli aşağıda; yeniden bakın.")
    if engel := degerlendirme_engeli(b, bugun):
        raise ValidationError(engel)
    tam = b.kalan_gun(ayar.staj_gunu)
    if not str(gun).isdecimal() or int(gun) > tam:
        raise ValidationError(f"Kabul edilen gün 0 ile {tam} arasında olmalı.")
    gun = int(gun)
    if any(t.bekliyor for t in b.talepler.all()):
        raise ValidationError("Öğrencinin bekleyen talebi var; önce ona karar verin.")
    if gun > (en_cok := en_cok_gun(b, ayar)):
        raise ValidationError(f"Raporlu günler stajdan sayılmaz; en çok {en_cok} gün kabul edilebilir.")
    if gun and (eksik := eksikler(b)):
        raise ValidationError(" ".join(eksik))
    if b.sonuclandi:
        if gun == b.kabul_gun:
            raise ValidationError("Sonuç zaten böyle.")
        if Basvuru.objects.filter(ogrenci=b.ogrenci, staj_no=b.staj_no, pk__gt=b.pk).exists():
            raise ValidationError("Öğrenci eksik günler için yeniden başvurmuş; bu sonuç artık değiştirilemez.")
    if not aciklama and (gun < tam or b.sonuclandi):
        raise ValidationError("Gerekçe yazın; öğrenci nedenini buradan öğrenir.")
    if gun == tam and not b.ogrenci.danisman:
        raise ValidationError("Öğrencinin danışmanı atanmamış; not girişi bildirilemez. Yönetici danışmanı atayınca sonuçlandırın.")
    b.kabul_gun, b.ret_gun = gun, tam - gun
    Basvuru.objects.filter(pk=b.pk).update(kabul_gun=b.kabul_gun, ret_gun=b.ret_gun)
    islem = Islem.objects.create(basvuru=b, tur=Islem.Tur.SONUC, kisi=kisi,
                                 aciklama="\n".join(filter(None, [f"{b.sonuc_metni}.", aciklama])))
    bildir(islem)
    return islem


# --- Excel

SUTUNLAR = [("Sıra", 6), ("Öğrenci no", 15), ("Adı soyadı", 26), ("Staj", 9), ("Dönem", 13), ("Firma", 34), ("Başlama", 12),
            ("Bitiş", 12), ("Kabul edilen gün", 11), ("Reddedilen gün", 11), ("Sonuç", 30), ("Sonuç tarihi", 13), ("Danışman", 26)]


def excel(basvurular):
    """Sonuçlanan stajların listesi. TC kimlik numarası ve sicil notları yazılmaz."""
    kitap = Workbook()
    sayfa = kitap.active
    sayfa.title = "Staj sonuçları"
    sayfa.append([ad for ad, _ in SUTUNLAR])
    for sutun, (_, genislik) in enumerate(SUTUNLAR, 1):
        sayfa.column_dimensions[get_column_letter(sutun)].width = genislik
        hucre = sayfa.cell(1, sutun)
        hucre.font, hucre.alignment = Font(bold=True), Alignment(wrap_text=True, vertical="center")
    for sira, b in enumerate(basvurular, 1):
        degerler = [sira, b.ogrenci.ogrenci_no, b.ogrenci.get_full_name(), b.get_staj_no_display(), b.get_donem_display(),
                    b.firma, b.baslama, b.bitis, b.kabul_gun, b.ret_gun, b.sonuc_adi,
                    timezone.localdate(b.sonuc_islemi.zaman), str(b.ogrenci.danisman or "")]
        for sutun, deger in enumerate(degerler, 1):
            hucre = sayfa.cell(sira + 1, sutun, deger)
            if isinstance(deger, str):
                hucre.data_type = "s"  # "=" ile başlayan metin formül olmasın
            elif hasattr(deger, "year"):
                hucre.number_format = "dd.mm.yyyy"
    sayfa.freeze_panes = "A2"
    sayfa.auto_filter.ref = sayfa.dimensions
    sayfa.page_setup.orientation, sayfa.page_setup.fitToWidth, sayfa.page_setup.fitToHeight = "landscape", 1, 0
    sayfa.sheet_properties.pageSetUpPr.fitToPage = True
    kitap.properties.creator = kitap.properties.lastModifiedBy = "Staj Uygulaması"
    cikti = BytesIO()
    kitap.save(cikti)
    return cikti.getvalue()
