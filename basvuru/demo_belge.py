"""Demo için imzalanıp taranmış gibi görünen, uydurma olduğu üzerinde yazan belgeler."""
import math

import pymupdf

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
