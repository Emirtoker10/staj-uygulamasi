"""Defter analizini, içine bilerek hata konmuş uydurma defterlerde ölçer (basvuru/defter_analizi.py'deki istekle).

    python poc/defter_olc.py      demo verisiyle: STAJ_DEMO=1 ve STAJ_VERI tanımlı olmalı

Yazılar el yazısına benzeyen Windows yazı tipleriyle, sayfalar eğik ve soluk taranmış gibi üretilir. Gerçek el yazısı
değildir; sonuç yalnızca fikir verir. Veritabanında değişiklik bırakmaz.
"""
import os
import random
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
import pymupdf  # noqa: E402
from django.db import transaction  # noqa: E402

from basvuru import defter_analizi as da  # noqa: E402
from basvuru.demo_belge import ISLER, LACIVERT, _imza, _karekod, _kase  # noqa: E402
from basvuru.models import Defter, SayfaOkumasi  # noqa: E402
from config import gemini  # noqa: E402
from denetim.ayar import ayari_yukle  # noqa: E402
from denetim.motor import is_gunleri  # noqa: E402

YAZILAR = {"Segoe Script": "segoesc.ttf", "Ink Free": "Inkfree.ttf", "Segoe Print": "segoepr.ttf"}
ARALIK = 4.5  # saniye; ücretsiz sürümde dakikada 15 istek
# Konan hatalar: sayfa → uyarıda geçmesi gereken metin
BEKLENEN = {1: "öğrenci numarası", 4: "kaşesi", 6: "imzası", 9: "kaşesi", 11: "neredeyse aynı", 13: "staj günü değil",
            15: "yazılmamış", 18: "sırası", 21: "kare kod"}


def gunleri(b, ayar):
    return [g for g in (b.baslama + timedelta(i) for i in range((b.bitis - b.baslama).days + 1))
            if is_gunleri(g, g, b.cumartesi, ayar, b.gunler)]


def sayfa(b, no, gun, yazi_tipi, vlog):
    with pymupdf.open() as pdf:
        s = pdf.new_page()
        s.insert_font(fontname="el", fontfile=f"C:/Windows/Fonts/{yazi_tipi}")
        s.insert_font(fontname="dm", fontbuffer=pymupdf.Font("tiro").buffer)
        if no == 1:
            numara = b.ogrenci.ogrenci_no[:-1] + str((int(b.ogrenci.ogrenci_no[-1]) + 1) % 10)
            s.insert_textbox((90, 120, 520, 330), "T.C.\nBALIKESİR ÜNİVERSİTESİ\nMÜHENDİSLİK FAKÜLTESİ\nSTAJ DEFTERİ",
                             fontname="dm", fontsize=18, align=1, lineheight=1.6)
            for i, (ad, deger) in enumerate((("BÖLÜM :", b.ogrenci.bolum.ad), ("Adı – Soyadı :", b.ogrenci.get_full_name()),
                                             ("Öğrenci No:", numara), ("Staj Yeri:", b.firma))):
                s.insert_text((90, 400 + i * 36), ad, fontname="dm", fontsize=13)
                s.insert_text((200, 400 + i * 36), deger, fontname="el", fontsize=14, color=LACIVERT)
        else:
            isler = "" if no == 15 else ISLER[5 - 2] if no == 11 else ISLER[no - 2]
            s.insert_text((60, 85), f"{gun.day}.{gun.month}.{gun.year}", fontname="el", fontsize=14, color=LACIVERT)
            s.insert_textbox((60, 110, 535, 480), isler, fontname="el", fontsize=15, color=LACIVERT, lineheight=1.5)
            if no == 21:
                s.insert_text((60, 480), vlog, fontname="el", fontsize=12, color=LACIVERT)
                _karekod(s, (60, 500, 170, 610), "https://video.example/baska")
            s.draw_rect((50, 55, 545, 640), width=0.7)
            if no not in (4, 9):
                _kase(s, 160 + no * 5, 665 + no % 4 * 6, b.firma)
            if no not in (6, 9):
                _imza(s, 330 + no * 3, 695, no)
        zar = random.Random(no)
        egim = s.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5).prerotate(zar.uniform(-2, 2)))
        with pymupdf.open() as tarama:  # soluk ve sıkıştırılmış tarama
            t = tarama.new_page(width=595, height=842)
            t.insert_image(t.rect, stream=egim.tobytes("jpeg", jpg_quality=45))
            t.draw_rect(t.rect, color=None, fill=(0.75, 0.72, 0.62), fill_opacity=0.25)
            return t.get_pixmap(matrix=pymupdf.Matrix(da.GENISLIK / 595, da.GENISLIK / 595)).tobytes("jpeg", jpg_quality=80)


def main():
    d = Defter.objects.select_related("basvuru__ogrenci__bolum").first()
    b, ayar = d.basvuru, ayari_yukle(d.basvuru.ogrenci.bolum)
    gunler = gunleri(b, ayar)
    tarihler = {no: g for no, g in enumerate(gunler, 2)}
    tarihler[13] = next(g for g in (b.baslama + timedelta(i) for i in range(14)) if g.weekday() == 6)
    tarihler[17], tarihler[18] = tarihler[18], tarihler[17]
    eksik = gunler[13 - 2]
    defterler = {ad: {no: sayfa(b, no, tarihler.get(no), dosya, d.vlog) for no in range(1, 22)} for ad, dosya in YAZILAR.items()}
    if len(sys.argv) > 1:  # örnek görüntüleri yaz
        for ad, sayfalar in defterler.items():
            Path(sys.argv[1], f"{ad}.jpg").write_bytes(sayfalar[21])
    okunan, isler, basla = {ad: {} for ad in defterler}, [], time.time()
    with ThreadPoolExecutor(5) as havuz:
        for ad, sayfalar in defterler.items():
            for i in range(1, 22, da.ADIM):
                grup = {no: sayfalar[no] for no in range(i, min(i + da.ADIM, 22))}
                isler.append((ad, grup, havuz.submit(da.oku, grup)))
                time.sleep(ARALIK)
        for ad, grup, is_ in isler:
            try:
                okunan[ad] |= {no: {**o, "karekod": da.karekod(grup[no])} for no, o in is_.result()[0].items()}
            except gemini.GeminiHatasi as hata:
                print(ad, list(grup), hata)
    print(f"{time.time() - basla:.0f} sn")
    for ad, sonuclar in okunan.items():
        if len(sonuclar) < 21:
            print(f"{ad}: eksik okundu, ölçülmedi")
            continue
        with transaction.atomic():
            SayfaOkumasi.objects.filter(sayfa__defter=d).delete()
            for s in d.sayfalar.filter(guncel=True):
                SayfaOkumasi.objects.create(sayfa=s, okunan=sonuclar[s.no], model="ölçüm")
            s = da.sonuc(d, ayar)
            transaction.set_rollback(True)
        uyarilar = {no: " ".join(x) for no, x in s["sayfalar"]}
        kacan = [no for no, metin in BEKLENEN.items() if metin.casefold() not in uyarilar.get(no, "").casefold()]
        fazla = {no: x for no, x in uyarilar.items() if no not in BEKLENEN}
        sozcuk = lambda m: set(re.findall(r"\w+", m.casefold()))  # noqa: E731
        dogru = [len(sozcuk(ISLER[no - 2]) & sozcuk(sonuclar[no]["yazi"])) / len(sozcuk(ISLER[no - 2]))
                 for no in range(2, 22) if no not in (11, 15)]
        print(f"\n{ad}: konan {len(BEKLENEN)} hatadan {len(BEKLENEN) - len(kacan)} bulundu, kaçan {kacan}, "
              f"eksik gün {'bulundu' if any(f'{eksik:%d.%m.%Y}' in g for g in s['genel']) else 'KAÇTI'}, "
              f"yazı doğruluğu %{100 * sum(dogru) / len(dogru):.0f}\n  yanlış uyarı: {fazla or 'yok'}")
        for no, metin in uyarilar.items():
            print("   ", no, metin)
        print("   ", s["genel"])


main()
