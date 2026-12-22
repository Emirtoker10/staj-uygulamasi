"""Resmî EK-1 şablonundan başlık kutusu farklı boş formlar hazırlar.

Sonrasında taban_uret.ps1 bunları Word ile PDF'e çevirir.
"""
import zipfile
from pathlib import Path

BURASI = Path(__file__).parent
SABLON = BURASI.parent.parent / "belgeler" / "EK-1_KDYS.FR.0296.docx"
ILK = [("<w:t>08.07.2026</w:t>", "<w:t></w:t>"), ("<w:t>01</w:t>", "<w:t>00</w:t>")]
CESITLER = {
    "guncel": [],
    "ilk": ILK,
    "donem": ILK + [("<w:t>Yaz stajı</w:t>", "<w:t>Dönem İçi</w:t>")],
}

(BURASI / "taban").mkdir(exist_ok=True)
for ad, degisimler in CESITLER.items():
    with zipfile.ZipFile(SABLON) as kaynak, zipfile.ZipFile(BURASI / "taban" / f"{ad}.docx", "w", zipfile.ZIP_DEFLATED) as hedef:
        for bilgi in kaynak.infolist():
            icerik = kaynak.read(bilgi)
            if bilgi.filename == "word/header1.xml":
                metin = icerik.decode("utf-8")
                for eski, yeni in degisimler:
                    assert metin.count(eski) == 1, (ad, eski, metin.count(eski))
                    metin = metin.replace(eski, yeni)
                icerik = metin.encode("utf-8")
            hedef.writestr(bilgi, icerik)
    print(ad)
