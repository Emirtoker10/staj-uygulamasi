"""Sentetik EK-1 PDF'lerini ve beklenen sonuç dosyalarını üretir.

Gerekenler: pymupdf, numpy ve taban/ klasöründeki boş form PDF'leri.
Çalıştırma: python uret.py          (hepsi)
            python uret.py B07 B12  (yalnızca seçilenler)
"""
import json
import math
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pymupdf

from senaryolar import BELGELER, MADDELER

BURASI = Path(__file__).parent
CIKTI = BURASI.parent
FONT = Path("C:/Windows/Fonts")
DPI = 200
P = 72 / 110  # hücre konumları 110 dpi önizlemeden ölçüldü

HUCRE = {
    "tc": (241, 357, 425, 379), "ad": (241, 379, 425, 401), "dogum": (241, 401, 425, 437),
    "ogrno": (241, 437, 425, 460), "onceki": (610, 357, 856, 437), "iletisim": (610, 437, 856, 460),
    "firma": (217, 479, 398, 507), "faaliyet": (217, 507, 398, 530), "ftel": (217, 530, 398, 552),
    "faks": (217, 552, 398, 574), "feposta": (217, 574, 398, 597), "calisan": (217, 597, 398, 619),
    "muhendis": (217, 619, 398, 655), "yurtdisi": (661, 479, 856, 507), "bas": (661, 507, 856, 530),
    "bit": (661, 530, 856, 552), "tur": (661, 552, 856, 597), "cumartesi": (661, 597, 856, 619),
    "ucret": (661, 619, 856, 655), "yad": (185, 674, 856, 696), "yunvan": (185, 696, 585, 719),
    "yeposta": (185, 719, 585, 741), "ytel": (185, 741, 585, 763), "onay_tarihi": (98, 972, 215, 991),
}
BASLIK_TARIH = (715, 100, 856, 121)
YAZILAR = {  # yazı tipi, boyut, renk, titreme
    "bilgisayar": ("times.ttf", 10, (0, 0, 0), 0),
    "el1": ("segoepr.ttf", 9.5, (0.08, 0.12, 0.45), 0.5),
    "el2": ("Inkfree.ttf", 11.5, (0.1, 0.1, 0.14), 0.6),
}
KASE_RENK = (0.16, 0.2, 0.62)
IMZA_RENK = (0.05, 0.1, 0.42)
TARAMA = {
    "temiz": dict(dpi=200, aci=0.25, bulanik=0, gurultu=3, kalite=88),
    "kotu": dict(dpi=130, aci=-1.8, bulanik=1, gurultu=13, kalite=45, soluk=0.72, golge=0.22),
    "telefon": dict(dpi=170, aci=1.1, bulanik=0, gurultu=5, kalite=78, golge=0.32, perspektif=0.035),
}


def kutu(c):
    return pymupdf.Rect(*(v * P for v in c))


def yaz(sayfa, c, metin, stil, rng):
    if not metin:
        return
    dosya, boyut, renk, titreme = YAZILAR[stil]
    font = pymupdf.Font(fontfile=str(FONT / dosya))
    r = kutu(c)
    while font.text_length(metin, boyut) > r.width - 7:
        boyut -= 0.25
    x, taban = r.x0 + 4, (r.y0 + r.y1) / 2 + boyut * 0.32
    tw = pymupdf.TextWriter(sayfa.rect, color=renk)
    if titreme:
        for harf in metin:
            tw.append((x, taban + rng.normal(0, titreme * 0.6)), harf, font, boyut * (1 + rng.normal(0, 0.025)))
            x += font.text_length(harf, boyut)
    else:
        tw.append((x, taban), metin, font, boyut)
    tw.write_text(sayfa)


def kase_ciz(sayfa, merkez, satirlar, bicim, aci, genislik=112):
    font = pymupdf.Font(fontfile=str(FONT / "timesbd.ttf"))
    boylar = []
    for i, s in enumerate(satirlar):
        b = 9.0 if i == 0 else 7.5
        while font.text_length(s, b) > genislik - 8:
            b -= 0.2
        boylar.append(b)
    yuk = sum(b * 1.25 for b in boylar) + 7
    m = pymupdf.Point(merkez)
    donus = (m, pymupdf.Matrix(aci))
    if bicim == "firma":
        sh = sayfa.new_shape()
        for pay, kalin in ((0, 1.2), (2, 0.5)):
            sh.draw_rect(pymupdf.Rect(m.x - genislik / 2 + pay, m.y - yuk / 2 + pay,
                                      m.x + genislik / 2 - pay, m.y + yuk / 2 - pay))
            sh.finish(color=(0, 0, 0), width=kalin, morph=donus)
        sh.commit()
    y = m.y - yuk / 2 + 3.5
    for s, b in zip(satirlar, boylar):
        y += b * 1.25
        tw = pymupdf.TextWriter(sayfa.rect)
        tw.append((m.x - font.text_length(s, b) / 2, y - b * 0.35), s, font, b)
        tw.write_text(sayfa, morph=donus)


def imza_ciz(sayfa, merkez, tohum, genislik=62, yukseklik=22):
    """Her kişi için tohumdan türeyen, kalınlığı değişen kalem çizgisi."""
    rng = np.random.default_rng(tohum)
    t = np.linspace(0, 1, 260)
    x = t * 0.8 + sum(rng.uniform(0.04, 0.12) * np.sin(2 * math.pi * f * t + rng.uniform(0, 6)) for f in (2, 4, 5))
    y = sum(rng.uniform(0.3, 1) / k * np.sin(2 * math.pi * f * t + rng.uniform(0, 6)) for k, f in ((1, 3), (1.4, 5), (2, 8)))
    y = y * (1.15 - 0.8 * t)
    x, y = (x - x.min()) / np.ptp(x), (y - y.min()) / np.ptp(y)
    xs = merkez[0] + (x - 0.5) * genislik
    ys = merkez[1] + (y - 0.5) * yukseklik
    hiz = np.hypot(np.gradient(xs), np.gradient(ys))
    kalin = 1.5 - 0.95 * hiz / hiz.max()
    sh = sayfa.new_shape()
    for i in range(len(t) - 1):
        sh.draw_line((xs[i], ys[i]), (xs[i + 1], ys[i + 1]))
        sh.finish(color=(0, 0, 0), width=float(kalin[i]), lineCap=1)
    sh.draw_line((xs.min(), merkez[1] + yukseklik * 0.45), (xs.max() + 5, merkez[1] + yukseklik * 0.28))
    sh.finish(color=(0, 0, 0), width=0.9, lineCap=1)
    sh.commit()


def dizi(pix):
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)[..., :3].astype(np.float32) / 255


def bulaniklastir(a, n=1):
    for _ in range(n):
        for eksen in (0, 1):
            a = (np.roll(a, 1, eksen) + 2 * a + np.roll(a, -1, eksen)) / 4
    return a


def benek(sekil, rng, hucre):
    """Düşük frekanslı gürültü: mürekkep koyuluğu ve gölge değişimi için."""
    h, w = sekil
    kaba = rng.random((h // hucre + 2, w // hucre + 2)).astype(np.float32)
    y, x = np.arange(h) / hucre, np.arange(w) / hucre
    yi, xi = y.astype(int), x.astype(int)
    fy, fx = (y - yi)[:, None], (x - xi)[None]
    k = lambda a, b: kaba[np.ix_(yi + a, xi + b)]
    return (k(0, 0) * (1 - fy) * (1 - fx) + k(1, 0) * fy * (1 - fx) + k(0, 1) * (1 - fy) * fx + k(1, 1) * fy * fx).astype(np.float32)


def murekkep(goruntu, rect, ciz, renk, rng):
    """Kaşe ya da imzayı kâğıda ıslak mürekkep gibi, alttaki baskıyla karışarak basar."""
    gecici = pymupdf.open()
    s = gecici.new_page(width=rect.width, height=rect.height)
    ciz(s)
    alfa = 1 - dizi(s.get_pixmap(dpi=DPI))[..., 0]
    alfa = bulaniklastir(alfa)
    yogunluk = 0.5 + 0.35 * benek(alfa.shape, rng, 26) + 0.25 * benek(alfa.shape, rng, 4)
    alfa = np.clip(alfa * yogunluk, 0, 0.95)[..., None]
    return goruntu * (1 - alfa * (1 - np.array(renk, np.float32)))


def carpit(a, aci, perspektif):
    """Sayfayı döndürür, istenirse telefonla çekilmiş gibi yamultur."""
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = x - w / 2, y - h / 2
    c, s = math.cos(math.radians(aci)), math.sin(math.radians(aci))
    olcek = 1 + (0.06 if perspektif else 0.0)
    payda = 1 + perspektif * y / (h / 2)
    kx = (c * x + s * y) * olcek * payda + w / 2
    ky = (-s * x + c * y) * olcek * payda + h / 2
    disari = (kx < 0) | (ky < 0) | (kx > w - 2) | (ky > h - 2)
    kx, ky = np.clip(kx, 0, w - 2.001), np.clip(ky, 0, h - 2.001)
    xi, yi = kx.astype(int), ky.astype(int)
    fx, fy = (kx - xi)[..., None], (ky - yi)[..., None]
    b = (a[yi, xi] * (1 - fx) * (1 - fy) + a[yi, xi + 1] * fx * (1 - fy)
         + a[yi + 1, xi] * (1 - fx) * fy + a[yi + 1, xi + 1] * fx * fy)
    b[disari] = (0.42, 0.36, 0.31) if perspektif else (0.97, 0.97, 0.97)
    return b


def tara(a, rng, aci, bulanik, gurultu, soluk=1.0, golge=0.0, perspektif=0.0, **_):
    a = 1 - (1 - a) * soluk
    a = carpit(a, aci, perspektif)
    a = bulaniklastir(a, bulanik)
    if golge:
        h, w = a.shape[:2]
        egim = np.linspace(0, 1, w)[None] * 0.6 + np.linspace(0, 1, h)[:, None] * 0.4
        a = a * (1 - golge * (0.65 * egim + 0.35 * benek((h, w), rng, 420)))[..., None]
    a = a + rng.normal(0, gurultu / 255, a.shape[:2])[..., None]
    return np.clip(a, 0, 1)


def pixmap(a):
    a = np.ascontiguousarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return pymupdf.Pixmap(pymupdf.csRGB, a.shape[1], a.shape[0], a.tobytes(), False)


def yapistir(sayfa, hedef, ciz, renk, zemin, rng):
    """Kaşe ya da imzayı düz zeminli, ayrı bir resim nesnesi olarak ekler."""
    r = pymupdf.Rect(hedef)
    g = np.ones((round(r.height * 150 / 72), round(r.width * 150 / 72), 3), np.float32) * np.array(zemin, np.float32)
    gecici = pymupdf.open()
    s = gecici.new_page(width=r.width, height=r.height)
    ciz(s)
    alfa = 1 - dizi(s.get_pixmap(dpi=150))[: g.shape[0], : g.shape[1], :1]
    g = g[: alfa.shape[0], : alfa.shape[1]]
    g = g * (1 - alfa) + np.array(renk, np.float32) * alfa + rng.normal(0, 0.012, g.shape)
    sayfa.insert_image(r, stream=pixmap(g).tobytes("jpg", jpg_quality=70), keep_proportion=False)


def uret(b):
    rng = np.random.default_rng(zlib.crc32(b["kod"].encode()))
    doc = pymupdf.open(BURASI / "taban" / f"{b['taban']}.pdf")
    sayfa = doc[0]
    for ad, c in HUCRE.items():
        yaz(sayfa, c, b["alanlar"][ad], b["yazi"], rng)
    if b["baslik_ek"]:
        yaz(sayfa, BASLIK_TARIH, b["baslik_ek"], "el2", rng)
    sayfa.insert_text((36, 822), "SENTETİK TEST BELGESİ: kişi, firma ve numaralar uydurmadır.",
                      fontfile=str(FONT / "arial.ttf"), fontname="ar", fontsize=6.5, color=(0.45, 0.45, 0.45))

    kase_yeri, imza_yeri, ogr_yeri = (497, 474), (528, 484), (218, 634)
    tohum_y, tohum_o = 1000 + b["no"], 2000 + b["no"]
    hedef = CIKTI / "pdf" / f"{b['kod']}.pdf"

    if b["tarama"] == "dijital":
        kr = (440, 455, 556, 496)
        yapistir(sayfa, kr, lambda s: kase_ciz(s, (58, 20.5), b["kase"], b["kase_bicim"], 0, 106), KASE_RENK, (0.93, 0.93, 0.9), rng)
        yapistir(sayfa, (500, 476, 560, 503), lambda s: imza_ciz(s, (30, 13), tohum_y, 48, 19), IMZA_RENK, (0.97, 0.97, 0.99), rng)
        yapistir(sayfa, (172, 617, 262, 647), lambda s: imza_ciz(s, (45, 15), tohum_o, 62, 21), IMZA_RENK, (0.72, 0.84, 0.7), rng)
        doc.save(hedef, garbage=3, deflate=True)
        return

    rect = sayfa.rect
    g = dizi(sayfa.get_pixmap(dpi=DPI))
    if b["firma_kasesi"]:
        g = murekkep(g, rect, lambda s: kase_ciz(s, (201, 369), b["firma_kasesi"], "firma", 1.5, 116), KASE_RENK, rng)
    if b["kase_tur"]:
        g = murekkep(g, rect, lambda s: kase_ciz(s, kase_yeri, b["kase"], b["kase_bicim"], float(rng.uniform(-5, 5))), KASE_RENK, rng)
    if b["yetkili_imza"]:
        g = murekkep(g, rect, lambda s: imza_ciz(s, imza_yeri, tohum_y), IMZA_RENK, rng)
    if b["ogrenci_imza"]:
        g = murekkep(g, rect, lambda s: imza_ciz(s, ogr_yeri, tohum_o), IMZA_RENK, rng)

    t = TARAMA[b["tarama"]]
    pix = pixmap(tara(g, rng, **t))
    if t["dpi"] != DPI:
        o = t["dpi"] / DPI
        pix = pymupdf.Pixmap(pix, round(pix.width * o), round(pix.height * o))
    cikti = pymupdf.open()
    s = cikti.new_page(width=rect.width, height=rect.height)
    s.insert_image(rect, stream=pix.tobytes("jpg", jpg_quality=t["kalite"]), keep_proportion=False)
    cikti.save(hedef, deflate=True)


def beklenen_yaz():
    veri = []
    for b in BELGELER:
        veri.append({
            "belge": f"{b['kod']}.pdf", "aciklama": b["baslik"], "yukleme_tarihi": b["yukleme"],
            "alanlar": b["alanlar"],
            "firma_kasesi": "\n".join(b["firma_kasesi"] or []),
            "yetkili_kasesi": "\n".join(b["kase"]) if b["kase_tur"] else "",
            "maddeler": {str(m): {"sonuc": "yanlis" if m in b["yanlis"] else "dogru",
                                  "gerekce": b["yanlis"].get(m) or b["not"].get(m, "")} for m in MADDELER},
        })
    (CIKTI / "beklenen.json").write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")

    s = ["# Beklenen sonuçlar", "", "`uret.py` tarafından üretilir, elle düzenlenmez. ✗ = yanlış, · = doğru.", "",
         "| Madde | " + " | ".join(b["kod"] for b in BELGELER) + " |", "|---|" + ":-:|" * len(BELGELER)]
    for m, ad in MADDELER.items():
        s.append(f"| {m}. {ad} | " + " | ".join("✗" if m in b["yanlis"] else "·" for b in BELGELER) + " |")
    for b in BELGELER:
        s += ["", f"## {b['kod']}: {b['baslik']}", "", f"Yükleme tarihi: {b['yukleme']}", ""]
        s += [f"- **✗ Madde {m}, {MADDELER[m]}:** {g}" for m, g in b["yanlis"].items()] or ["- Bütün maddeler doğru."]
        s += [f"- Doğru, dikkat: madde {m}, {MADDELER[m]}. {g}" for m, g in b["not"].items()]
    (CIKTI / "BEKLENEN.md").write_text("\n".join(s) + "\n", encoding="utf-8")


if __name__ == "__main__":
    (CIKTI / "pdf").mkdir(exist_ok=True)
    secili = [b for b in BELGELER if len(sys.argv) == 1 or b["kod"] in sys.argv[1:]]
    with ProcessPoolExecutor(max_workers=4) as havuz:
        for b, _ in zip(secili, havuz.map(uret, secili)):
            print(b["kod"], b["baslik"])
    beklenen_yaz()
