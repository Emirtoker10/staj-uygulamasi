# Adım 6 kontrol ajanı: kural motoru

**Amaç:** `denetim/motor.py`, `belgeler/denetim_kurallari.html` dosyasındaki kuralları doğru uyguluyor mu? Kodu sen yazmadın; hata bulmaya çalış.

**Oku:** `belgeler/denetim_kurallari.html` (Ortak tanımlar; madde 1–8, 11–18, 21, 26; Akademik takvim), `denetim/motor.py`, `denetim/ayar.py`, `denetim/migrations/0002_takvim.py`, `tests/test_kural_motoru.py`.

**Bilinçli kararlar, hata sayma:** (kaynak: `PLAN.md`, Açık kararlar)
- Üçüncü sonuç "emin değil" vardır.
- 21 iş günü ve yarım günler "emin değil"dir.
- Pazartesi başlamama ve bilinmeyen yaz öğretimi yalnızca uyarıdır.
- Yaz öğretimi alan öğrenci çakışırsa sonuç yanlıştır (Yönerge md. 6).
- Madde 0, 9, 10, 19, 20, 22, 25 kapsam dışıdır.

**Yap:** Her maddeyi kural metniyle tek tek karşılaştır. Şüphelendiğin her durumu küçük bir Python denemesiyle çalıştırıp doğrula. Takvim ve tatil verisini tabloyla karşılaştır. Gerçek bir öğrencinin yazabileceği biçimleri dene.

**Yapma:** Projede hiçbir dosyayı değiştirme, commit atma, paket kurma. Deneme dosyalarını proje dışında tut.

**Rapor:** Yalnızca çalıştırarak doğruladığın bulgular, önem sırasıyla. Her biri için: madde, girdi, motorun sonucu, kurala göre beklenen sonuç, kural metnindeki dayanak. Kural metni belirsizse "belirsiz" de. Bulgu yoksa öyle yaz.
