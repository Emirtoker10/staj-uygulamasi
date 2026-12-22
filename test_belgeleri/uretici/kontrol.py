"""beklenen.json içindeki hesaplanabilir sonuçları bağımsız olarak doğrular.

Hesap gerektiren maddeler (1, 3, 12, 21, 26) yeniden hesaplanır; madde kapsamı
ve PDF'lerin yapısı da kontrol edilir. Tam kural motoru değildir (Adım 6).
"""
import json
import re
from datetime import date, timedelta
from pathlib import Path

import pymupdf

KOK = Path(__file__).parent.parent
AYLAR = "ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık".split()
DONEM = {2026: (date(2026, 7, 15), date(2026, 9, 13)), 2027: (date(2027, 7, 3), None)}


def tarih(m):
    p = re.split(r"[./\-\s]+", m.strip())
    if len(p) != 3:
        return None
    ay = AYLAR.index(p[1].lower()) + 1 if p[1].lower() in AYLAR else int(p[1])
    return date(int(p[2]), ay, int(p[0]))


def is_gunu(bas, bit, cumartesi):
    n = 0
    while bas <= bit:
        tatil = (bas.month, bas.day) in {(7, 15), (8, 30)}
        n += not tatil and bas.weekday() < (6 if cumartesi else 5)
        bas += timedelta(1)
    return n


def tc_gecerli(m):
    no = re.match(r"\d*", m).group()
    if len(no) != 11 or no[0] == "0":
        return False
    h = list(map(int, no))
    kontrol = (sum(h[0:9:2]) * 7 - sum(h[1:8:2])) % 10 == h[9] and sum(h[:10]) % 10 == h[10]
    return kontrol and (no[:2] != "99" or bool(re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü]", m)))


hatalar, ozet = [], []
veri = json.loads((KOK / "beklenen.json").read_text(encoding="utf-8"))
for b in veri:
    a, yukleme = b["alanlar"], tarih(b["yukleme_tarihi"])
    bas, bit, onay = tarih(a["bas"]), tarih(a["bit"]), tarih(a["onay_tarihi"])
    gun = is_gunu(bas, bit, a["cumartesi"] in ("E", "Evet"))
    ilk, son = DONEM[bas.year]
    hesap = {
        1: bool(re.fullmatch(r"\d{4}13709\d{3}", a["ogrno"])) and 2015 <= int(a["ogrno"][:4]) <= yukleme.year,
        3: tc_gecerli(a["tc"]),
        12: bas < bit,
        21: onay is not None and onay <= yukleme and (bas - yukleme).days >= 20,
        26: gun == 20 and bas >= ilk and (son is None or bit <= son),
    }
    for m, dogru in hesap.items():
        if (b["maddeler"][str(m)]["sonuc"] == "dogru") != dogru:
            hatalar.append(f"{b['belge']} madde {m}: beklenen dosyayla hesap uyuşmuyor")
    pdf = pymupdf.open(KOK / "pdf" / b["belge"])
    resim = len(pdf[0].get_images())
    ozet.append(f"{b['belge']}: {gun:>2} iş günü, {(bas - yukleme).days:>2} gün önce, sayfa {pdf.page_count}, resim {resim}, metin {'var' if pdf[0].get_text().strip() else 'yok'}")
    if pdf.page_count != 1:
        hatalar.append(f"{b['belge']}: tek sayfa değil")

for m in veri[0]["maddeler"]:
    if {b["maddeler"][m]["sonuc"] for b in veri} != {"dogru", "yanlis"}:
        hatalar.append(f"Madde {m}: hem doğru hem yanlış örneği yok")

print("\n".join(ozet))
print("Yanlış beklenen madde sayısı:", sum(x["sonuc"] == "yanlis" for b in veri for x in b["maddeler"].values()), "/", sum(len(b["maddeler"]) for b in veri))
print("\n".join(hatalar) or "Bütün kontroller geçti.")
raise SystemExit(bool(hatalar))
