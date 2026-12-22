# Sentetik test belgeleri

Belge denetimini ölçmek için 12 adet EK-1. Bütün kişi, firma ve numaralar uydurmadır.

- `pdf/`: belgeler (B01–B12)
- `BEKLENEN.md`: madde madde beklenen sonuçlar, okumak için
- `beklenen.json`: aynı bilgi ve alanların gerçek değerleri, programla karşılaştırmak için
- `uretici/`: belgeleri üreten kod

## Yeniden üretme

Senaryolar `uretici/senaryolar.py` içindedir. `pymupdf` ve `numpy` gerekir.

```powershell
python uretici/uret.py
python uretici/kontrol.py
```

Yalnızca form şablonu değişirse önce `taban_hazirla.py`, sonra `taban_uret.ps1` çalıştırılır (Microsoft Word gerekir).

## Sınırları

- El yazısı, el yazısı görünümlü yazı tipidir; gerçek el yazısından kolay okunur.
- Islak kaşe ve imza benzetimdir. Madde 19, 20 ve 22'de alınan sonuç gerçek belgelerdeki başarıyı kanıtlamaz.
- Yapıştırılıp yazdırılan ve yeniden taranan imza örneği yoktur; bu hile PDF yapısından anlaşılamaz.
- "İlk sürüm" formu, güncel şablonun başlık kutusu değiştirilerek hazırlandı; eski formun gövdesi farklı olabilir.
