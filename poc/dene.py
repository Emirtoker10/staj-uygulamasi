"""Yerel görsel dil modelini sentetik EK-1 belgelerinde ölçer (Adım 3).

Kullanım:
    python poc/dene.py qwen3-vl:4b-instruct            bütün belgeler
    python poc/dene.py qwen3-vl:4b-instruct B01 B07    seçilenler
    python poc/dene.py sahte                           modelsiz öz sınama

Model yalnızca okur; karar kodla verilir. Belgeler bu bilgisayardan çıkmaz,
istekler yalnızca yerel Ollama'ya (127.0.0.1) gider. Biten belge yeniden okunmaz.
"""
import base64
import json
import re
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

import pymupdf

KOK = Path(__file__).parent.parent
BELGE = KOK / "test_belgeleri"
SONUC = Path(__file__).parent / "sonuclar"
OLLAMA = "http://127.0.0.1:11434/api/chat"

ORTAK = ("Bu, taranmış bir Türkçe staj formunun bir bölümüdür. Yazanı harfi harfine aktar; "
         "düzeltme, tahmin etme, çevirme. Alan boşsa boş metin (\"\") yaz. ")

# Bölge: sayfaya oranla kırpma (x0, y0, x1, y1), çözünürlük, soru, alanlar
BOLGELER = {
    "baslik": ((0, 0, 1, 0.20), 130, ORTAK + "Başlık kutusunu ve sağ üstteki ek kodunu oku.", {
        "form_basligi": "Ortadaki başlığın son satırı, parantez içi dahil",
        "ek_kodu": "Kutunun altında sağda yazan ek kodu", "dokuman_no": "Doküman No",
        "ilk_yayin": "İlk Yayın Tarihi", "revizyon_tarihi": "Revizyon Tarihi",
        "revizyon_no": "Revizyon No", "sayfa_no": "Sayfa No"}),
    "ogrenci": ((0, 0.25, 1, 0.38), 150, ORTAK + "ÖĞRENCİNİN tablosunu oku.", {
        "tc": "T.C. Kimlik No/ Uyruğu, eğik çizgiden sonrası dahil", "ad": "Adı Soyadı",
        "ogrno": "Öğrenci Numarası", "iletisim": "E-Posta Adresi /Telefon No"}),
    "firma": ((0, 0.34, 1, 0.53), 150, ORTAK + "STAJ YAPILAN YERİN tablosunu oku. Alanların üzerine "
              "mavi kaşe basılmışsa kaşede yazanı yalnızca firma_kasesi alanına yaz.", {
        "firma": "Adı", "faaliyet": "Faaliyet Alanı", "ftel": "Telefon No", "feposta": "E-Posta Adresi",
        "calisan": "Çalışan Sayısı", "muhendis": "Mühendis Sayısı", "yurtdisi": "Yurtdışı Stajı mı",
        "bas": "Staj Başlama Tarihi", "bit": "Staj Bitiş Tarihi", "tur": "Yapacağı Staj Türü ve Gün Sayısı",
        "cumartesi": "Cumartesi günü Çalışılıyor mu", "ucret": "Ücret Alıyor mu",
        "firma_kasesi": "Bu tablonun üzerine basılmış kaşedeki yazı, yoksa boş"}),
    "yetkili": ((0, 0.49, 1, 0.62), 150, ORTAK + "İŞVEREN VEYA YETKİLİNİN tablosunu oku.", {
        "yad": "Adı Soyadı", "yunvan": "Görev Unvanı", "yeposta": "E-Posta adresi", "ytel": "Telefon No"}),
    "onay": ((0, 0.70, 0.55, 0.79), 170, ORTAK + "ÖĞRENCİNİN ONAYI kutusunun altındaki tarihi oku.", {
        "onay_tarihi": "Tarih: yazısının yanındaki tarih"}),
}
IMZA_SORU = ("Bu, bir staj formundaki imza kutusudur. Matbu yazıları yok say. "
             "kase: basılmış bir kaşe (damga) var mı? imza: elle atılmış bir imza çizgisi var mı? "
             "kase_yapistirma ve imza_yapistirma: kaşe ya da imza, çevresinde sayfadan farklı renkte "
             "dikdörtgen zemin bulunan, sonradan yapıştırılmış bir resim mi? Yoksa false yaz.")
IMZA_ALAN = ("kase", "kase_yapistirma", "imza", "imza_yapistirma")
IMZA_BOLGE = {"yetkili_imza": ((0.62, 0.51, 1, 0.61), 200), "ogrenci_imza": ((0.18, 0.70, 0.52, 0.785), 200)}


def kirp(sayfa, oran, dpi):
    r = sayfa.rect
    klip = pymupdf.Rect(oran[0] * r.width, oran[1] * r.height, oran[2] * r.width, oran[3] * r.height)
    return sayfa.get_pixmap(dpi=dpi, clip=klip).tobytes("png")


def sor(model, png, soru, sema):
    govde = {"model": model, "stream": False, "think": False, "format": sema, "keep_alive": "5m",
             "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 700},
             "messages": [{"role": "user", "content": soru, "images": [base64.b64encode(png).decode()]}]}
    istek = urllib.request.Request(OLLAMA, json.dumps(govde).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(istek, timeout=240) as c:
        return json.loads(json.loads(c.read())["message"]["content"])


def nesne(ozellikler):
    return {"type": "object", "properties": ozellikler, "required": list(ozellikler)}


def oku(model, pdf):
    sayfa, okunan = pdf[0], {}
    for oran, dpi, soru, alanlar in BOLGELER.values():
        liste = "\n".join(f"- {k}: {v}" for k, v in alanlar.items())
        okunan |= sor(model, kirp(sayfa, oran, dpi), f"{soru}\nAlanlar:\n{liste}", nesne({k: {"type": "string"} for k in alanlar}))
    for ad, (oran, dpi) in IMZA_BOLGE.items():
        okunan[ad] = sor(model, kirp(sayfa, oran, dpi), IMZA_SORU, nesne({k: {"type": "boolean"} for k in IMZA_ALAN}))
    return okunan


def sahte_oku(b):
    """Kusursuz model gibi davranır; ölçüm kodunun kendisini sınar."""
    y = {m for m, v in b["maddeler"].items() if v["sonuc"] == "yanlis"}
    ilk = b["belge"] in ("B02.pdf", "B09.pdf")
    imza = lambda m: {"imza": not (m in y and b["belge"] == "B08.pdf"), "imza_yapistirma": b["belge"] == "B06.pdf"}
    return dict(b["alanlar"], ek_kodu="EK-1", dokuman_no="KDYS.FR.0296", ilk_yayin="19.03.2025", sayfa_no="1/1",
                form_basligi="ZORUNLU STAJ KABUL FORMU (" + ("Dönem İçi)" if "0" in y else "Yaz stajı)"),
                revizyon_no="00" if ilk else "01",
                revizyon_tarihi="14/07/2026" if "25" in y else "" if ilk else "08.07.2026",
                firma_kasesi="Tel: 0266 200 00 07 bilgi@ornekyazilim.example" if b["belge"] == "B07.pdf" else "",
                yetkili_imza={"kase": b["belge"] != "B08.pdf", "kase_yapistirma": b["belge"] == "B06.pdf", **imza("20")},
                ogrenci_imza={"kase": False, "kase_yapistirma": False, **imza("22")})


def temiz(m):
    m = re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(m))).strip()
    return "" if m.casefold() in {"-", "—", "–", "yok"} else m


def gevsek(m):
    m = unicodedata.normalize("NFKD", temiz(m).replace("ı", "i").replace("İ", "i")).casefold()
    return re.sub(r"[^a-z0-9@]", "", m)


def yapistirilmis(pdf, bolge):
    """PDF'te tam sayfa olmayan ve bölgeye değen ayrı resim nesnesi var mı?"""
    s = pdf[0]
    r, o = s.rect, IMZA_BOLGE[bolge][0]
    alan = pymupdf.Rect(o[0] * r.width, o[1] * r.height, o[2] * r.width, o[3] * r.height)
    return any(pymupdf.Rect(i["bbox"]).intersects(alan) and pymupdf.Rect(i["bbox"]).get_area() < 0.5 * r.get_area()
               for i in s.get_image_info())


def kararlar(o, pdf):
    """Modelin baktığı maddeler (0, 19, 20, 22, 25). Diğerleri kural motorunun işi (Adım 6)."""
    ek, baslik = gevsek(o["ek_kodu"]), gevsek(o["form_basligi"])
    kutu = tuple(gevsek(o[k]) for k in ("dokuman_no", "ilk_yayin", "revizyon_tarihi", "revizyon_no", "sayfa_no"))
    y, g = o["yetkili_imza"], o["ogrenci_imza"]
    yp, gp = yapistirilmis(pdf, "yetkili_imza"), yapistirilmis(pdf, "ogrenci_imza")
    return {
        "0": ek == "ek1" and "yazstaji" in baslik,
        "19": y["kase"] and not (y["kase_yapistirma"] or yp),
        "20": y["imza"] and not (y["imza_yapistirma"] or yp),
        "22": g["imza"] and not (g["imza_yapistirma"] or gp),
        "25": kutu in {("kdysfr0296", "19032025", "", "00", "11"), ("kdysfr0296", "19032025", "08072026", "01", "11")},
    }


def rapor(model, sonuc, veri):
    alanlar = [k for b in BOLGELER.values() for k in b[3] if k in veri[0]["alanlar"]]
    s = [f"# {model}", "", f"Belge: {len(sonuc)}. Belge başına ortalama süre: "
         f"{sum(x['sure'] for x in sonuc.values()) / len(sonuc):.1f} sn.", ""]
    tam = yakin = top = 0
    hata, karar_satir = [], []
    dogru = yanlis_uyari = kacan = karar_top = 0
    for b in veri:
        kod = b["belge"][:3]
        if kod not in sonuc:
            continue
        o = sonuc[kod]["okunan"]
        for k in alanlar:
            g, m = temiz(b["alanlar"][k]), temiz(o.get(k, ""))
            top += 1
            tam += g == m
            yakin += gevsek(g) == gevsek(m)
            if g != m:
                hata.append(f"| {kod} | {k} | {g or '(boş)'} | {m or '(boş)'} | {'yalnız harf/işaret' if gevsek(g) == gevsek(m) else 'FARKLI'} |".replace("\n", " "))
        for m, karar in kararlar(o, pymupdf.open(BELGE / "pdf" / b["belge"])).items():
            bek = b["maddeler"][m]["sonuc"] == "dogru"
            karar_top += 1
            dogru += karar == bek
            yanlis_uyari += bek and not karar
            kacan += karar and not bek
            if karar != bek:
                karar_satir.append(f"- {kod} madde {m}: beklenen {'doğru' if bek else 'yanlış'}, sistem {'doğru' if karar else 'yanlış'}")
    s += [f"- **Alan okuma, birebir:** {tam}/{top} (%{100 * tam / top:.0f})",
          f"- **Alan okuma, büyük/küçük harf, işaret ve Türkçe harf farkı sayılmazsa:** {yakin}/{top} (%{100 * yakin / top:.0f})",
          f"- **Kararlar (madde 0, 19, 20, 22, 25):** {dogru}/{karar_top}; yanlış uyarı {yanlis_uyari}, kaçan hata {kacan}",
          "", "## Hatalı kararlar", "", *(karar_satir or ["Yok."]),
          "", "## Farklı okunan alanlar", "", "| Belge | Alan | Gerçek | Okunan | Tür |", "|---|---|---|---|---|", *hata]
    kasede = sonuc.get("B07")
    if kasede:
        s += ["", f"B07 firma kaşesi okuması: {kasede['okunan']['firma_kasesi']!r}"]
    return "\n".join(s) + "\n"


def main():
    model, secili = sys.argv[1], sys.argv[2:]
    veri = json.loads((BELGE / "beklenen.json").read_text(encoding="utf-8"))
    if model == "sahte":
        sonuc = {b["belge"][:3]: {"okunan": sahte_oku(b), "sure": 0} for b in veri}
        metin = rapor(model, sonuc, veri)
        print(metin)
        assert not re.search(r"^\| B\d", metin, re.M) and "yanlış uyarı 0, kaçan hata 0" in metin
        return
    SONUC.mkdir(exist_ok=True)
    ad = re.sub(r"[^\w.]+", "_", model)
    dosya = SONUC / f"{ad}.json"
    sonuc = json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else {}
    for b in veri:
        kod = b["belge"][:3]
        if kod in sonuc or (secili and kod not in secili):
            continue
        t = time.time()
        okunan = oku(model, pymupdf.open(BELGE / "pdf" / b["belge"]))
        sonuc[kod] = {"okunan": okunan, "sure": round(time.time() - t, 1)}
        dosya.write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
        print(kod, sonuc[kod]["sure"], "sn", flush=True)
    metin = rapor(model, sonuc, veri)
    (SONUC / f"{ad}.md").write_text(metin, encoding="utf-8")
    print(metin)


if __name__ == "__main__":
    main()
