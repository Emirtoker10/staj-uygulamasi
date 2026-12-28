"""Gemini ön incelemesini 12 uydurma belgede ölçer (basvuru/onkontrol.py'deki istekle).

    python poc/gemini_olc.py [model] [B01 B07 ...]

Anahtar gemini_anahtari.txt dosyasından okunur. Okunan belge yeniden gönderilmez; sonuçlar poc/sonuclar/ içindedir.
"""
import json
import os
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.conf import settings  # noqa: E402

from basvuru import onkontrol as ok  # noqa: E402
from config import gemini  # noqa: E402

ARALIK = 5  # saniye; hafif modelin dakikalık sınırına takılmasın
ADLAR = {"tc": "tc", "ad": "ad", "ogrno": "ogrenci_no", "iletisim": "iletisim", "firma": "firma", "faaliyet": "faaliyet",
         "ftel": "firma_telefon", "feposta": "firma_eposta", "calisan": "calisan_sayisi", "muhendis": "muhendis_alanlari",
         "yurtdisi": "yurt_disi", "bas": "baslama", "bit": "bitis", "tur": "tur", "cumartesi": "cumartesi", "ucret": "ucret",
         "yad": "yetkili_ad", "yunvan": "yetkili_unvan", "yeposta": "yetkili_eposta", "ytel": "yetkili_telefon",
         "onay_tarihi": "onay_tarihi"}


def main():
    model = next((a for a in sys.argv[1:] if a.startswith("gemini")), settings.GEMINI_MODELLERI[0])
    secili = [a for a in sys.argv[1:] if a.startswith("B")]
    if not gemini.acik():
        sys.exit("Önce proje klasöründeki gemini_anahtari.txt dosyasına anahtarı koyun.")
    veri = [b for b in json.loads((KOK / "test_belgeleri/beklenen.json").read_text(encoding="utf-8"))
            if not secili or b["belge"][:3] in secili]
    dosya = KOK / "poc/sonuclar" / f"{model}.json"
    dosya.parent.mkdir(exist_ok=True)
    kayit = json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else {}
    son = 0
    for b in veri:
        if b["belge"] in kayit:
            continue
        time.sleep(max(0, son + (ARALIK if "lite" in model else 13) - time.time()))
        son = time.time()
        pdf = (KOK / "test_belgeleri/pdf" / b["belge"]).read_bytes()
        try:
            okunan, _ = ok.oku(pdf, [model], (5, 10, 15, 20))
        except gemini.GeminiHatasi as hata:
            print(b["belge"], hata)
            break
        okunan["resim_eklenmis"] = ok.yapistirilan_resim(pdf)
        kayit[b["belge"]] = okunan
        dosya.write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")
        print(b["belge"], f"{time.time() - son:.0f} sn", flush=True)

    alan = alan_dogru = karar = yanlis_uyari = kacan = 0
    for b in veri:
        o = kayit.get(b["belge"])
        if not o:
            continue
        for kisa, ad in ADLAR.items():
            alan += 1
            if ok.gevsek(b["alanlar"][kisa]) == ok.gevsek(o[ad]):
                alan_dogru += 1
            else:
                print(f"  {b['belge']} {ad}: belgede {b['alanlar'][kisa]!r}, okunan {o[ad]!r}")
        bulunan = {**ok._form(o, False), 19: ok._isaret(o, "kase"), 20: ok._isaret(o, "yetkili_imza"),
                   22: ok._isaret(o, "ogrenci_imza")}
        for no, sorun in bulunan.items():
            sorun = bool(sorun or (no in (19, 20, 22) and o["resim_eklenmis"]))
            beklenen = b["maddeler"][str(no)]["sonuc"] == "yanlis"
            karar += 1
            yanlis_uyari += sorun and not beklenen
            kacan += beklenen and not sorun
            if sorun != beklenen:
                print(f"  {b['belge']} madde {no}: {'yanlış uyarı' if sorun else 'KAÇAN HATA'}")
    print(f"\n{model}: {len([b for b in veri if b['belge'] in kayit])}/{len(veri)} belge. Alan okuma {alan_dogru}/{alan}. "
          f"Form, kaşe ve imza kararı {karar - yanlis_uyari - kacan}/{karar} (yanlış uyarı {yanlis_uyari}, kaçan {kacan}).")


if __name__ == "__main__":
    main()
