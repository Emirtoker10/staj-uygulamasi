"""Komisyona gösterilen denetim sonuçları: hangi maddeye bakmalı, hangisi kuralla doğrulandı?"""
from dataclasses import dataclass, field

from django.utils import timezone

from denetim.motor import is_gunleri, kalan_gun

from .belge import beklenen_bilgiler, gerekli_mi
from .kontrol import denetle_basvuru
from .models import Basvuru, Belge, Islem

# Madde no, ad, formdaki alanlar, belgedeki hücreler. Alan listesi None: kod bakamaz, komisyon belgede bakar.
MADDELER = [
    (0, "Belge türü", None, []),
    (1, "Öğrenci numarası", [""], ["ogrenci_no"]),
    (2, "Ad soyad", [""], ["ad"]),
    (3, "TC kimlik numarası", ["tc", "uyruk"], ["tc"]),
    (4, "E-posta ve telefon", ["telefon", "eposta"], ["iletisim"]),
    (5, "Firma adı", ["firma"], ["firma"]),
    (6, "Faaliyet alanı", ["faaliyet"], ["faaliyet"]),
    (7, "Firma telefonu", ["firma_telefon"], ["firma_telefon"]),
    (8, "Firma e-postası", ["firma_eposta"], ["firma_eposta"]),
    (9, "Çalışan sayısı", ["calisan_sayisi"], ["calisan_sayisi"]),
    (10, "Mühendis sayısı", ["muhendis_sayisi", "muhendis_alanlari"], ["muhendis_alanlari"]),
    (11, "Yurt dışı stajı", ["yurt_disi"], ["yurt_disi"]),
    (12, "Başlama ve bitiş tarihi", [], ["baslama", "bitis"]),
    (13, "Cumartesi çalışma", ["cumartesi"], ["cumartesi"]),
    (14, "Ücret", ["ucret"], ["ucret"]),
    (15, "Yetkili ad soyad", ["yetkili_ad"], ["yetkili_ad"]),
    (16, "Görev unvanı", ["yetkili_unvan"], ["yetkili_unvan"]),
    (17, "Yetkili e-postası", ["yetkili_eposta"], ["yetkili_eposta"]),
    (18, "Yetkili telefonu", ["yetkili_telefon"], ["yetkili_telefon"]),
    (19, "Kaşe", None, []),
    (20, "Yetkili imzası", None, []),
    (21, "Onay tarihi ve teslim", None, []),
    (22, "Öğrenci imzası", None, []),
    (25, "Form başlık kutusu", None, []),
    (26, "Staj tarihlerinin uygunluğu",
     ["baslama", "bitis", "calisma_gunleri", "ogrenim", "dersler", "ders_cakismasi", "yaz_ogretimi"], ["tur"]),
]
ELLE = {
    19: "Islak kaşe var mı? Resim olarak yapıştırılmamalı.",
    20: "Islak imza var mı? Resim olarak yapıştırılmamalı.",
    22: "Islak imza var mı? Resim olarak yapıştırılmamalı.",
    25: "Başlık kutusundaki doküman ve revizyon bilgileri değiştirilmemiş olmalı.",
}


@dataclass
class Inceleme:
    kararlar: list = field(default_factory=list)  # kural dışı; onay için gerekçe istenir (PLAN.md, kararlar 2 ve 5)
    notlar: list = field(default_factory=list)    # komisyonun bakması gereken diğer noktalar
    bakilacak: list = field(default_factory=list)
    uygun: list = field(default_factory=list)

    @property
    def sonuc(self):
        return "karar" if self.kararlar else "bak" if self.notlar else "sorunsuz"


def incele(b, ayar):
    """Öğrenci formu düzeltirken (inceleme dışı aşamalarda) sonuç üretilmez, None döner."""
    if b.asama not in (Basvuru.Asama.INCELEMEDE, Basvuru.Asama.ONAY):
        return None
    belge = next(s for s in b.belgeler.all() if s.tur == Belge.Tur.KABUL)
    gonderim = next(i for i in b.islemler.all() if i.tur == Islem.Tur.GONDERIM)
    gonderim_gunu = timezone.localdate(gonderim.zaman)
    d = denetle_basvuru(b, ayar, timezone.localdate(belge.yukleme))
    i = Inceleme()

    # Karar 2: bir gün fazla
    if is_gunleri(b.baslama, b.bitis, b.cumartesi, ayar, b.gunler) == d.staj_gunu + 1:
        i.kararlar.append(f"Staj {d.staj_gunu + 1} iş günü; olması gerekenden bir gün fazla.")
    if d.gerekce_gerekli:
        i.kararlar.append(f"Staj haftanın ilk iş gününde başlamıyor. Öğrencinin gerekçesi: {b.baslama_gerekcesi}")
    # Karar 5: geç yüklenen düzeltme
    if belge.gec:
        i.kararlar.append(f"Düzeltilmiş belge son yükleme gününden sonra, staja {belge.kalan_gun} gün kala yüklendi.")
    elif gonderim_gunu > d.yukleme_son:
        i.kararlar.append(f"Belge süresinde yüklendi ama başvuru staja {kalan_gun(gonderim_gunu, b.baslama, ayar)} gün kala gönderildi.")

    for tur in Belge.OGRENCI_TURLERI:
        son = next((s for s in b.belgeler.all() if s.tur == tur), None)
        if son and gerekli_mi(b, tur) and son.bilgiler != beklenen_bilgiler(b, tur, d.staj_gunu):
            i.notlar.append(f"{tur.label} yüklendikten sonra sistemdeki bir bilgi değişmiş; belge güncel olmayabilir.")
    i.notlar += [m for ms in (*d.hatalar.values(), *d.uyarilar.values()) for m in ms if "bir gün fazla" not in m]

    for no, ad, alanlar, hucreler in MADDELER:
        satir = {"no": no, "ad": ad, "deger": " – ".join(belge.bilgiler.get(h, "") for h in hucreler)}
        if alanlar is None:
            satir["mesajlar"] = [{
                0: f"Belge şu form olmalı: {b.belge_adi}.",
                21: f"Belge staja {belge.kalan_gun} gün kala yüklendi. Öğrencinin yazdığı onay tarihine belgede bakın.",
            }.get(no) or ELLE[no]]
            satir["durum"] = "belge"
        else:
            hatalar = [m for a in alanlar for m in d.hatalar.get(a, [])]
            uyarilar = [m for a in alanlar for m in d.uyarilar.get(a, [])]
            satir["mesajlar"] = hatalar + uyarilar
            satir["durum"] = "hatali" if hatalar else "bak" if uyarilar else "uygun"
        (i.uygun if satir["durum"] == "uygun" else i.bakilacak).append(satir)
    i.bakilacak.sort(key=lambda s: s["durum"] == "belge")
    return i
