"""Demo için imzalanıp taranmış gibi görünen, uydurma olduğu üzerinde yazan belgeler."""
import math

import pymupdf

from .pdf import sirayla

LACIVERT, SIYAH = (0.1, 0.15, 0.55), (0.1, 0.1, 0.15)


def _imza(sayfa, x, y, tohum):
    noktalar = [(x + i * 2.2, y + 7 * math.sin(i * 1.3 + tohum) * math.cos(i * 0.35 + tohum)) for i in range(24)]
    cizim = sayfa.new_shape()
    for a, b, c, d in zip(noktalar[::3], noktalar[1::3], noktalar[2::3], noktalar[3::3]):
        cizim.draw_bezier(a, b, c, d)
    cizim.finish(color=LACIVERT, width=1.1, closePath=False)
    cizim.commit()


def _kase(sayfa, x, y, firma):
    kutu = pymupdf.Rect(x, y, x + 104, y + 34)
    sayfa.draw_rect(kutu, color=LACIVERT, width=1.2)
    sayfa.insert_font(fontname="dm", fontbuffer=pymupdf.Font("tiro").buffer)
    sayfa.insert_textbox(kutu + (2, 3, -2, 0), f"{firma[:26]}\nDEMO KAŞESİ\nUYDURMADIR", fontsize=7, fontname="dm",
                         color=LACIVERT, align=pymupdf.TEXT_ALIGN_CENTER)


def imzala(pdf, b, tarih, kase=True, komisyon=False):
    """Kabul formunu kaşeler, imzalar ve tek görüntüye çevirir. `kase=False`: işyeri kaşesi unutulmuş belge."""
    with pymupdf.open(stream=pdf) as belge:
        sayfa = belge[0]
        etiket = min(sayfa.search_for("İmza / Kaşe") or sayfa.search_for("İmza"), key=lambda r: r.y0)
        tohum = b.ogrenci.pk
        if kase:
            _kase(sayfa, etiket.x1 + 8, etiket.y0 - 12, b.firma)
        _imza(sayfa, etiket.x1 + 62, etiket.y0 + 8, tohum + 5)
        tarihler = sorted((r for r in sayfa.search_for("Tarih:") if r.y0 > etiket.y1 + 40), key=lambda r: r.x0)
        imzalar = sorted((r for r in sayfa.search_for("İmza:") if r.y0 > etiket.y1 + 40), key=lambda r: r.x0)
        for sira in range(2 if komisyon else 1):
            sayfa.insert_text((tarihler[sira].x1 + 3, tarihler[sira].y1 - 2), f"{tarih:%d.%m.%Y}", fontsize=8, color=SIYAH)
            _imza(sayfa, imzalar[sira].x1 + 4, imzalar[sira].y0 + 4, tohum + 11 * sira)
        goruntu = sayfa.get_pixmap(dpi=140)
        with pymupdf.open() as tarama:
            tarama.new_page(width=sayfa.rect.width, height=sayfa.rect.height).insert_image(
                sayfa.rect, stream=goruntu.tobytes("jpeg", jpg_quality=75))
            return tarama.tobytes(deflate=True)


ISLER = """Ekiple tanışıldı; çalışma düzeni, iş takip panosu ve kullanılan araçlar öğrenildi. Geliştirme ortamı kuruldu.
Projenin kaynak kodu Git deposundan alındı, klasör yapısı incelendi. Yerelde çalıştırırken çıkan ayar hatası giderildi.
Müşteri kayıt ekranındaki hatalar listelendi. Boş bırakılan telefon alanının kaydı bozduğu bulundu.
Telefon alanı için doğrulama yazıldı. Değişiklik kod incelemesine gönderildi, gelen iki yorum düzeltildi.
Veritabanı tabloları ve aralarındaki ilişkiler çizildi. Birleştirme sorgularıyla örnek raporlar çıkarıldı.
Yavaş çalışan sipariş sorgusu ölçüldü. Tarih sütununa dizin eklenince süre dört saniyeden yarım saniyeye indi.
Haftalık toplantıya katılındı. Yeni rapor ekranının gereksinimleri not alındı ve kâğıt üzerinde taslağı çizildi.
Rapor ekranının HTML ve CSS iskeleti hazırlandı. Dar ekranda taşan tablo kaydırılabilir yapıldı.
Rapor verisini döndüren REST uç noktası Python ile yazıldı. Tarih aralığı ve sayfalama desteği eklendi.
Uç nokta için birim testleri yazıldı. Boş sonuç dönen durumda oluşan hata testle yakalanıp düzeltildi.
Ekran JavaScript ile sunucuya bağlandı. Yüklenirken bekleme göstergesi, hata olunca açıklama gösterildi.
Kullanıcı yetkileri incelendi. Raporu yalnızca yöneticilerin görebilmesi için denetim eklendi.
Excel dosyasına aktarma özelliği araştırıldı, uygun kütüphane seçildi ve küçük bir deneme yapıldı.
Raporun Excel çıktısı tamamlandı. Türkçe harflerin ve para biçiminin doğru göründüğü kontrol edildi.
Sunucu günlükleri okundu. Gece çalışan yedekleme görevinin disk dolduğu için durduğu anlaşıldı.
Docker öğrenildi. Uygulama ve veritabanı tek komutla açılacak biçimde kapsayıcılara konuldu.
Otomatik test hattı kuruldu. Her gönderimde testlerin kendiliğinden çalışması sağlandı.
Kullanıcı denemesi izlendi. Düğme adlarının anlaşılmadığı görülünce metinler sadeleştirildi.
Rapor ekranının kullanım kılavuzu yazıldı, ekran görüntüleri eklendi. Kalan küçük hatalar kapatıldı.
Yapılan işler ekibe sunuldu, kod teslim edildi. Staj boyunca öğrenilenler danışman mühendisle değerlendirildi.""".splitlines()


@sirayla
def _karekod(sayfa, kutu, metin):
    m = pymupdf.mupdf
    sayfa.insert_image(kutu, pixmap=pymupdf.Pixmap(m.fz_new_barcode_pixmap(m.FZ_BARCODE_QRCODE, metin, 120, 4, 1, 0)))


def defter_sayfasi(pdf, b, no, gun=None, kase=True, vlog=""):
    """Defterin bir sayfasını `pdf`e ekler. `gun` yoksa kapaktır."""
    s = pdf.new_page()
    s.insert_font(fontname="dm", fontbuffer=pymupdf.Font("tiro").buffer)
    ogrenci = b.ogrenci
    if gun is None:
        satirlar = ["T.C.", "BALIKESİR ÜNİVERSİTESİ", "MÜHENDİSLİK FAKÜLTESİ", "STAJ DEFTERİ", "", f"Bölüm: {ogrenci.bolum}",
                    f"Adı – Soyadı: {ogrenci.get_full_name()}", f"Öğrenci No: {ogrenci.ogrenci_no}",
                    f"Staj Türü: {b.get_staj_no_display()}", f"Staj Yeri: {b.firma}", "", "DEMO: UYDURMA DEFTER"]
        s.insert_textbox((70, 180, 525, 600), "\n".join(satirlar), fontname="dm", fontsize=17, lineheight=1.7, align=1)
    else:
        metin = f"{no - 1}. iş günü, {gun:%d.%m.%Y}\n\nYapılan iş (uydurma örnek):\n{ISLER[(no - 2) % len(ISLER)]}"
        s.insert_textbox((60, 70, 535, 620), metin + (f"\n\nVlog: {vlog}" if vlog else ""), fontname="dm", fontsize=13, lineheight=1.6)
        if vlog:
            _karekod(s, (60, 500, 170, 610), vlog)
        s.draw_rect((50, 55, 545, 640), color=SIYAH, width=0.7)
        s.insert_text((60, 700), "İşyeri yetkilisi:", fontname="dm", fontsize=11)
        if kase:
            _kase(s, 160, 670, b.firma)
        _imza(s, 280, 695, no)
    s.insert_text((290, 815), str(no), fontname="dm", fontsize=10)


def ders_belgesi(b):
    """Dönem içi stajda istenen, uydurma ders programı ya da transkript."""
    return _yazi(b.ders_belgesi_adi.upper(), [f"Adı-Soyadı: {b.ogrenci.get_full_name()}", f"Öğrenci No: {b.ogrenci.ogrenci_no}", "",
                                              *(b.ders_satirlari or ["Bütün dersler tamamlandı. Kalan: zorunlu staj."])])


def saglik_raporu(b, ilk, son):
    return _yazi("İSTİRAHAT RAPORU", [f"Adı-Soyadı: {b.ogrenci.get_full_name()}", f"Rapor: {ilk:%d.%m.%Y} - {son:%d.%m.%Y}"])


def _yazi(baslik, satirlar):
    with pymupdf.open() as pdf:
        s = pdf.new_page()
        s.insert_font(fontname="dm", fontbuffer=pymupdf.Font("tiro").buffer)
        s.insert_textbox((60, 70, 535, 620), "\n".join([baslik, "DEMO: UYDURMA BELGE", "", *satirlar]), fontname="dm",
                         fontsize=13, lineheight=1.7)
        return pdf.tobytes(garbage=4, deflate=True)


def sicil_fisi(b, notlar):
    """Amirin doldurduğu gizli fişin taraması. `notlar`: [(ölçüt, harf)]."""
    with pymupdf.open() as pdf:
        s = pdf.new_page()
        s.insert_font(fontname="dm", fontbuffer=pymupdf.Font("tiro").buffer)
        ogrenci = b.ogrenci
        satirlar = ["- GİZLİ -", "BİLGİSAYAR MÜHENDİSLİĞİ BÖLÜMÜ STAJ SİCİL FİŞİ", "DEMO: UYDURMA BELGE", "",
                    f"Adı-Soyadı: {ogrenci.get_full_name()}", f"Öğrenci No: {ogrenci.ogrenci_no}", f"İşletme Adı: {b.firma}",
                    f"Staj Tarihleri: {b.baslama:%d.%m.%Y} - {b.bitis:%d.%m.%Y}", "",
                    "AMİRİN DEĞERLENDİRMESİ", *[f"{ad}: {harf}" for ad, harf in notlar], "", f"Amir: {b.yetkili_ad}, {b.yetkili_unvan}"]
        s.insert_textbox((60, 70, 535, 620), "\n".join(satirlar), fontname="dm", fontsize=13, lineheight=1.7)
        s.draw_rect((50, 55, 545, 640), color=SIYAH, width=0.7)
        _kase(s, 160, 670, b.firma)
        _imza(s, 280, 695, ogrenci.pk)
        return pdf.tobytes(garbage=4, deflate=True)
