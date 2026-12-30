# Staj Uygulaması: Geliştirme Planı

Son güncelleme: 23.12.2026

## Nasıl ilerleyeceğiz

- Her seferinde **tek adım** yapılır. Adımın "Bitti sayılır" koşulu sağlanmadan sonrakine geçilmez.
- Her adımın sonunda çalışan sonuç birlikte denenir, bu dosyadaki kutu işaretlenir.
- Kesin kuralla çözülebilen iş kodla yapılır. Yapay zekâ yalnızca gerektiği yerde kullanılır.
- Nihai karar her zaman komisyonundur.
- Geliştirmede yalnızca sentetik ya da anonimleştirilmiş belge kullanılır.

**Kapsam:** Ders projesi, tek geliştirici. Hedef, sentetik verilerle uçtan uca çalışan bir uygulamadır; gerçek öğrenciyle pilot ve üniversite sunucusuna kurulum kapsam dışıdır. **Dersin teslim tarihi 3 Ocak 2027.**

**Örnek senaryo:** 2027 yaz dönemi 03.07.2027 Cumartesi açılıyor, stajlar pazartesi başladığı için ilk başlangıç 05.07.2027. 20 gün kuralıyla son yükleme tarihi 15.06.2027.

## Genel görünüm

| Aşama | Sonuç | Adımlar |
|---|---|---|
| 0. Hazırlık | Kararlar net, yapay zekânın yapabildikleri ölçülmüş | 1–3 |
| 1. Başvuru | Öğrenci başvurur, hatalar form doldurulurken yakalanır | 4–8 |
| 2. Belge denetimi | Yüklenen EK-1 otomatik ön incelemeden geçer | 9–10 |
| 3. Komisyon ve büro | Başvuru uçtan uca sistemde yürür, demo hazır | 11–14 |
| 4. Staj sonrası | Defter, sicil fişi, tamamlama | 15–17 |
| 5. Chatbot | Öğrenci soruları, hoca denetimi | 18–19 |

İlk sürüm (MVP) Aşama 0–3'tür.

---

## Aşama 0: Hazırlık

### [x] Adım 1. Açık kararları netleştir (23.12.2026)
- [x] "Kararlar" tablosundaki soruların hepsi yanıtlandı (23.12.2026).
- [x] Bölüm sayfasındaki şablonları `belgeler/` klasörüne indir (22.12.2026).
- [x] EK-3'ü öğrenci doldurur (karar, 23.12.2026).

**Bitti sayılır:** Şablonlar klasörde; Adım 4 ve 6'dan önce gereken kararlar yanıtlanmış ya da varsayımı onaylanmış.

### [x] Adım 2. Sentetik test belgeleri (22.12.2026, `test_belgeleri/`)
- Uydurma kişi ve firma bilgileriyle 10 kadar EK-1 hazırla: doğru, eksik, el yazılı, kötü taranmış, resim olarak yapıştırılmış kaşe ve imzalı.
- Her belge için 25 maddenin beklenen sonucunu yaz.

**Bitti sayılır:** Belgeler ve beklenen sonuç tablosu hazır.

### [ertelendi] Adım 3. Yapay zekâ denemesi (PoC)
**23.12.2026'da ertelendi; Adım 10'dan önce yapılmalı.** Ölçüm betiği hazır (`poc/dene.py`), model indirilmedi ve gerçek ölçüm yapılmadı. Adım 4–9 buna bağlı değil. Bilgisayar: RTX 3060 6 GB; adaylar `qwen3-vl:4b-instruct` ve `qwen3.5:4b` (3,3'er GB).

- Yerelde çalışan bir veya iki görsel dil modelini bu belgelerde dene.
- Alan okuma doğruluğunu, kaşe/imza tespitini, yanlış uyarı sayısını, belge başına süreyi ve bellek ihtiyacını ölç.

**Bitti sayılır:** Hangi maddelerin otomatik, hangilerinin "hoca baksın" olacağına ölçümle karar verilmiş. Sonuç kötü çıkarsa Aşama 1 ve 3 yine geçerlidir; Aşama 2'nin kapsamı daraltılır.

---

## Aşama 1: Başvuru

### [x] Adım 4. Proje iskeleti (23.12.2026)
- Git deposu, uygulama iskeleti, veritabanı, test düzeni, kısa README.

**Bitti sayılır:** Uygulama tek komutla açılıyor, örnek test geçiyor.

### [x] Adım 5. Kullanıcılar ve roller (23.12.2026)
- Roller: öğrenci, komisyon üyesi, danışman, yönetici. Kayıtlar bölüme bağlı.
- **Giriş:** Kayıt ve parola yok. Öğrenci `ogrencinumarasi@ogr.balikesir.edu.tr` adresini yazar, gelen tek kullanımlık kodla girer; hesap ilk girişte açılır, numara ve bölüm adresten bulunur.
- Komisyon üyesi ve danışmanı yönetici ekler; onlar da kodla girer.
- Kodlar şimdilik sunucunun terminaline yazılır. Gerçek gönderim, SMTP hesabı tanımlanınca (Adım 12).
- Öğrenci adresleri Microsoft 365'te. Bilgi işlem izin verirse ileride "Microsoft ile giriş" eklenebilir.

**Bitti sayılır:** Her rol yalnızca kendi ekranını ve verisini görüyor; bunu denetleyen testler var.

### [x] Adım 6. Kural motoru (23.12.2026)
- Kodla karar verilen 18 madde (1–8, 11–18, 21, 26): `denetim/motor.py`.
- Takvim, tatiller, 20 iş günü ve 20 gün önce yükleme değerleri yönetim panelinden değişir.
- Her sonuç gerekçesiyle döner: doğru, yanlış veya emin değil. Uyarılar (ör. cumartesi stajı) sonucu değiştirmez.
- Aşağıdaki tablodaki 1–6. kararlar uygulandı; 5. kararın yeniden yükleme kısmı Adım 9'da eklendi.
- 2027-28 takvimi yayımlanınca 2027 döneminin son günü panelden güncellenmeli; o zamana kadar 31.08.2027'yi aşan stajlar "hoca baksın" olur.

- Bağımsız kontrol ajanının (`prompts/adim-06-kontrol.md`) bulguları düzeltildi ve teste eklendi.
- Kural metninin açık bırakıp bizim karar verdiklerimiz: kaşede yalnızca faks varsa telefon sayılmaz; `+90 0266 …` kabul edilir; tarihte uzun tire, gün adı ve Türkçe harfsiz ay adı kabul edilir.

**Bitti sayılır:** Kural dosyasındaki ilgili örnekler ve 12 test belgesinin beklenen sonuçları test olarak geçiyor.

### [x] Adım 7. Başvuru formu (23.12.2026, `basvuru/`)
- Öğrenci, firma, tarih, yetkili ve ücret bilgileri tek formda; taslak kaydedilebilir. Staj I ve Staj II ayrı başvurudur, tarihleri çakışamaz.
- Kural motoru form doldurulurken alanın altında sonuç gösterir; 20 iş gününün dolduğu günü önerir. Kurallar yalnızca sunucudadır.
- Madde 9 ve 10 burada kodla denetlenir. Madde 21 yerine belgenin yüklenebileceği tarih aralığı hesaplanır.
- Başvuru dönemi (1 Haziran – 15 Temmuz) yönetim panelinden yıl yıl değişir. Bölüm sayfası yıl belirtmediği için her yıla aynı tarihler girildi.
- "Emin değil" sonuçları ve uyarılar formu engellemez; özet sayfasında "Komisyon bunlara bakacak" diye çıkar.
- Firma vergi, SGK ve banka bilgileri yalnızca firma devlet katkısı isteyecekse sorulur; vazgeçilirse silinir. SGK sicil no, dönem içi stajda da sorulur.
- **Staj dönemi ilk soru:** yaz ya da dönem içi. Dönem içinde çalışılan günler sorulur; haftada en az üç gün olmalı ve ders ya da sınav gününe denk gelmemeli (Yönerge md. 6). Yazın başvuru dönemi dönem içi stajda aranmaz. 2028 ve sonrası Ramazan Bayramı yönetim panelinden girilmeli.
- **Telefonlar** alan kodu ve operatör aralığına göre denetlenir (`basvuru/telefon.py`); dahili numara tek başına kabul edilmez. Kural motorundaki madde 18, kâğıt için dahiliyi kabul etmeye devam eder. Hattın açık olduğu buradan anlaşılamaz.
- Aşağıdaki tablodaki 7–9. kararlar uygulandı.

**Bitti sayılır:** Öğrenci hatalı bilgiyi düzeltmeden formu tamamlayamıyor, geçerli başvuruyu kaydedebiliyor.

### [x] Adım 8. Doldurulmuş EK-1 PDF'i (23.12.2026'da onaylandı)
- Sistem, başvurudaki bilgileri boş resmî formun üzerine yazar (yaz: KDYS.FR.0296 rev. 01, dönem içi: KDYS.FR.0400 rev. 00); şablona dokunmaz: `basvuru/ek1.py`.
- Kaşe, imzalar ve onay tarihi boş kalır. Hazır olmayan ya da süresi geçmiş başvuruya EK-1 verilmez.
- EK-1'deki kutuya sığmayan değer başvuru formunda hata olarak gösterilir.
- Onaylanan örnekler: `belgeler/ornek_doldurulmus_EK-1.pdf` ve `belgeler/ornek_doldurulmus_KDYS.FR.0400.pdf` (uydurma veri).
- Form yenilenirse `basvuru/sablonlar/` içindeki PDF ve `ek1.py` içindeki hücre konumları birlikte güncellenir.
- Hoca hazır doldurulmuş formu kabul etmezse çıktı kaldırılır ve Adım 10'un kapsamı bütün alanların okunmasına genişler.

**Bitti sayılır:** Üretilen PDF resmî şablonla aynı ve hoca onayladı.

---

## Aşama 2: Belge denetimi

### [x] Adım 9. Belge yükleme ve sürümler (23.12.2026, `basvuru/belge.py`)
- PDF yükleme, dosya türü ve boyut kontrolü, sürüm geçmişi, yükleme tarihi.
- Dosyalar yalnızca yetkili kullanıcıya açılır.
- 20 gün kuralı son yükleme tarihine göre hesaplanır. Düzeltilip yeniden yüklenen belgede süre 20 günün altına düşmüşse yükleme engellenmez; kaç gün kaldığı kaydedilir ve hocaya bildirilir (karar 5; e-posta bildirimi Adım 12'de).
- İmzalı kabul formu, devlet katkısı istenecekse imzalı EK-2 de yüklenir. EK-3 yüklenmez; bilgileri sistemdedir.
- Yalnızca açılabilen, parolasız PDF kabul edilir: en çok 10 MB ve 10 sayfa. Belgenin içeriğine Adım 10'da bakılır.
- İlk yükleme yükleme tarihleri dışında yapılamaz. Süresinde belge verilmişse düzeltme, başvuru dönemi kapansa da yüklenebilir; staj daha erkene alınırsa bu hak geçmez (bizim yorumumuz).
- Her sürümle, belgede o gün yazması gereken bilgiler de saklanır. Sonradan belgedeki bir bilgi değişirse öğrenciden yeni belge istenir. Adım 10'daki karşılaştırma bu kayda göre yapılabilir.
- Belgesi olan başvuru silinemez. Komisyon, danışman ve yönetici belgeleri öğrencinin sayfasından açar.
- Dosyalar proje klasöründeki `medya/` içinde durur; depoya girmez ama OneDrive ile eşitlenir. Bu yüzden yalnızca uydurma belge yüklenmeli.
- Demo için: 2027 yaz başvurusu 1 Haziran'da açıldığından yaz stajı belgesi şimdi yüklenemez. Yönetim panelinden "başvuru ilk gün" öne alınmalı ya da dönem içi staj gösterilmeli.

**Bitti sayılır:** Öğrenci belgeyi yeniden yükleyebiliyor, eski sürüm kaybolmuyor.

### [ ] Adım 10. Otomatik ön inceleme
**28.12.2026: kod hazır ve ölçüldü; hata oranının kabulü bekliyor.** 12 uydurma belgede `gemini-3.5-flash-lite`: alan okuma 244/252, form, kaşe ve imza kararı 60/60. İstek metni aynı belgelerle bir kez düzeltildi (öncesi 245/252 ve 57/60), bu yüzden sonuç biraz iyimser olabilir. Boş bırakılan bir E/H alanını dolu okuyabiliyor.

Yerel model yerine Gemini API kullanılıyor (`basvuru/onkontrol.py`), Adım 3'e gerek kalmadı. Ölçüm: `python poc/gemini_olc.py`.

- Kuyruk yok: öğrenci ya da komisyon düğmeye basınca belge bir kez okunur, sonuç saklanır.
- Model yalnızca okur, karşılaştırmayı kod yapar. Beklenen değerler modele gönderilmez.
- Belge Google'a gider; ücretsiz sürümde Google içeriği kullanabilir. Bu yüzden yalnızca uydurma belgeyle, demoda kullanılır.

İlk plan:

- Önce ertelenen Adım 3 tamamlanır.
- İnceleme arka planda, kuyrukta çalışır.
- Modelin baktığı maddeler: belge türü (0; yaz ve dönem içi formu ayrı), başlık kutusu (25), kaşe ve imzalar (19, 20, 22).
- Belgedeki bilgiler sistemdeki başvuruyla karşılaştırılır.
- Emin olunmayan madde "hoca baksın" olur.
- Öğrenci uyarıya rağmen gönderebilir; bu, komisyona açıkça gösterilir.

**Bitti sayılır:** Adım 2'deki belgelerin sonuçları beklenen tabloyla karşılaştırılmış ve hata oranı kabul edilmiş.

---

## Aşama 3: Komisyon ve büro

### [x] Adım 11. Komisyon paneli (23.12.2026)
- Başvuru listesi, filtreler; sorunlu ve sorunsuz başvuruların ayrılması.
- Hocanın karar vermesi gereken başvurular (kararlar 2 ve 5) listede işaretlenir.
- Belge ile madde sonuçları yan yana; onayla, reddet, düzeltme iste.
- Her karar kim, ne zaman, neden bilgisiyle kaydedilir.
- Öğrenci, belgeleri tamamlanınca başvuruyu "Komisyona gönder" ile gönderir. Karar verilene kadar ve onaydan sonra form ile belgeler değişmez; öğrenci karar verilmeden başvuruyu geri çekebilir. Aşamalar: `basvuru/surec.py`.
- Kararı yalnızca bölümün komisyon üyesi verir; danışman (kendi öğrencileri) ve yönetici sayfaları görür. Onaylanan başvuru için sonradan düzeltme istenebilir ya da ret verilebilir.
- Düzeltme ve rette gerekçe zorunludur. Staj bir gün fazlaysa (karar 2), belge geç yüklendiyse (karar 5) ya da belge süresinde yüklenip başvuru geç gönderildiyse onay için de gerekçe istenir.
- **Ret (bizim yorumumuz):** Öğrenci aynı staj için yeniden başvurabilir, ama yeni imzalı belge gerekir ve geç yükleme hakkı sıfırlanır.
- Sonuçlar üçe ayrılır: karar gerekiyor, komisyon baksın, sorunsuz (`basvuru/inceleme.py`). Belge türü, kaşe, imzalar, onay tarihi ve başlık kutusu Adım 10'a kadar her başvuruda "belgede bakın" olarak çıkar; belgede yazanların sistemdekiyle aynı olup olmadığına da komisyon bakar.

**Bitti sayılır:** Bir başvuru gönderim, düzeltme ve onay döngüsünü tamamlıyor.

### [x] Adım 12. Durum takibi ve e-posta (23.12.2026, `basvuru/bildirim.py`)
- E-posta sunucusunu bağla (giriş kodları da buradan gider). Kod hazır ve yerel bir deneme sunucusuyla sınandı; **gerçek SMTP hesabı henüz tanımlanmadı** (README, "E-posta"). O zamana kadar e-postalar terminale yazılır.
- Öğrenci başvurusunun aşamasını görür.
- Hocaya bildirim gider: staj bir iş günü fazlaysa (karar 2) ya da yeniden yüklenen belgede 20 günden az kalmışsa (karar 5). Kararı hoca verir.
- Durum değişince e-posta gider. Telegram ve WhatsApp sonraya kalır.
- Gönderim ve geri çekme bölümün bütün komisyon üyelerine, kararlar öğrenciye gider. Karar 2 ve 5'e giren başvuruda konu "Kararınız gerekiyor" diye başlar.
- Öğrenciye yalnızca okul adresinden yazılır; elle yazdığı iletişim adresi doğrulanmadığı için kullanılmaz.
- Gönderilemeyen e-posta işlemi bozmaz; yönetim panelinde "Bildirimler" listesinde hatasıyla görünür ve oradan yeniden gönderilir.

**Bitti sayılır:** Her durum değişikliğinde doğru kişiye doğru e-posta gidiyor.

### [x] Adım 13. Staj bürosu ve ayarlar (23.12.2026, `basvuru/buro.py`)
- Onaylı öğrencileri toplu seçme, öğrencilerin doldurduğu EK-3'leri tek Excel'de toplama, büroya e-posta ile gönderme.
- İmzalı kabul belgesini yükleyip öğrenciye iletme; e-Devlet işe giriş bildirgesi hatırlatması.
- Yönetici takvimi, tatilleri, büro adresini ve şablonları koda dokunmadan değiştirir.
- Komisyon, "Staj bürosu" sayfasında onaylı öğrencileri seçer; tek EK-3 indirilir ya da büroya gönderilir. Giden her liste saklanır. E-posta gitmezse öğrenciler listede kalır. Yurt dışı stajları SGK girişi istenmediği için listeye girmez.
- Büroya giden bir stajın onayı kalkarsa büroya kendiliğinden e-posta gider; yeniden onaylanınca "Bilgisi değişti" diye yeniden listelenir.
- **Büro adresi bilerek boş bırakıldı.** Liste kimlik ve banka bilgisi içerir; adres tanımlanana kadar gönderilemez. Yönetim paneli, "Bölüm ayarları".
- Komisyonun imzaladığı kabul formu inceleme sayfasından yüklenir, öğrenciye e-posta gider.
- Sigorta hatırlatması: onay e-postasında, öğrencinin sayfasında ve staja en çok 3 gün kala e-postayla (Staj El Kitabı). `python baslat.py hatirlat` gönderir; uygulama her açıldığında da çalışır, aynı hatırlatma iki kez gitmez.
- Şablonlar panelden yenilenir. Yerleşimi değişmiş ya da doldurulmuş form reddedilir; böyle bir formda koddaki hücre konumları da güncellenmelidir.
- 21 iş günlük staj onaylanırsa EK-3'teki "Staj Gün Sayısı", imzalı formdaki gibi 20 yazar. **Karar (28.12.2026):** büroya 20 olarak bildirilir; bitiş tarihi formdaki gibi kalır.
- Excel'in düzeni Microsoft Excel'de üç uydurma öğrenciyle kontrol edildi; staj bürosu henüz görmedi.

**Bitti sayılır:** Büro, üretilen Excel'i düzeltmeden kullanabiliyor.

### [x] Adım 14. Güvenlik kontrolü ve demo (23.12.2026, [DEMO.md](DEMO.md))
- Yetki ve dosya erişimi kontrolü, aynı ağdan gelen giriş istekleri için sınır, yedek alma.
- Sentetik öğrenci, firma ve başvurularla hazır demo verisi, sunum senaryosu.
- Gerçek kullanım için gerekecek KVKK ve sunucu işleri yalnızca belgelenir.
- Bütün sayfaların girişsiz açılmadığı ve başka siteden gelen istekleri reddettiği testle denetlenir; yeni eklenen sayfa da kendiliğinden kapsama girer (`tests/test_guvenlik.py`).
- Aynı ağdan saatte en çok 60 giriş kodu istenir (`GirisKodu.AG_SINIRI`). Kampüste çok öğrenci tek adresten çıkabileceği için geniş tutuldu. IP adresinin kendisi değil özeti saklanır.
- Yönetim paneline parolayla giriş kapatıldı; yönetici de e-posta koduyla girer. Bu yüzden yönetici hesabında e-posta zorunludur.
- `python baslat.py yedekle`: veritabanı ve belgeler tek zip. Yedek şifrelenmez.
- `python baslat.py demo`: ayrı klasörde on bir uydurma başvuru. Tarihler kurulduğu güne göre hesaplanır; yaz başvurusu yalnızca demo takviminde erken açılır.
- KVKK ve sunucu işleri: [belgeler/canliya_alma.md](belgeler/canliya_alma.md).
- Senaryo, sıfırdan kurulan bir kopyada tarayıcıda baştan sona denendi.

**Bitti sayılır:** Demo senaryosu temiz bir kurulumda baştan sona hatasız çalışıyor.

---

## Aşama 4: Staj sonrası

Aşama 4 ve 5, teslim tarihine zaman kalırsa yapılır.

### [x] Adım 15. Staj defteri (28.12.2026, `basvuru/defter.py`)
- Defter, yarıyılın ilk 30 günü içinde sisteme yüklenir (karar 10).
- Yükleme, sayfa bazlı inceleme, yalnızca sorunlu sayfayı yeniden isteme.
- Her staj günü için en az bir sayfa ve son sayfada vlog bağlantısı (en az 10 dakikalık video) kontrol edilir.
- **Teslim:** Stajın bittiği günden, stajı izleyen yarıyılın 30. gününe kadar komisyona gönderilir. Süre dolunca ilk teslim alınmaz (yönerge md. d); süresinde teslim edilmiş defterin düzeltmesi sonradan da alınır (karar 5'teki yaklaşım).
- **Yarıyıl tarihleri** yönetim panelindeki "Yarıyıllar"dadır. 2026-2027 Bahar 08.02.2027'dir (Öğrenci İşleri takvimi, Mühendislik Fakültesinin olduğu EK-2). 2027-2028 Güz tarihi yayımlanınca eklenmeli; tarih yokken süre uygulanmaz.
- Sistem PDF'in kapak ve her staj günü için yeterli sayfası olduğuna, vlog bağlantısının biçimine bakar. İmza, kaşe, içerik, son sayfadaki bağlantı ve videonun süresine komisyon bakar.
- Komisyon sorunlu sayfaları işaretleyip düzeltme ister; öğrenci yalnızca o sayfaları yeniler. Sayfa işaretlenmezse defterin tamamı ya da vlog bağlantısı yenilenir. Yenilenen sayfalar incelemede öne çıkar, eski sürümler silinmez.
- Defterde "ret" yoktur; stajın reddi sonuçlandırma sayfasındadır (Adım 17).

**Bitti sayılır:** Bir defter yükleme, sayfa düzeltme ve kabul sürecini tamamlıyor.

### [x] Adım 16. Defter analizi (29.12.2026, `basvuru/defter_analizi.py`)
Gemini sayfaları beşer beşer okur; eksik gün, tarih, tekrar ve vlog karşılaştırmasını kod yapar, kare kodu da kod okur. Yalnızca komisyon görür. El yazısına benzeyen yazı tipleriyle üretilmiş üç uydurma defterde konan 30 hatanın 30'u bulundu, yanlış uyarı çıkmadı (`python poc/defter_olc.py`). **Gerçek el yazısıyla denenmedi, özetleri hoca henüz okumadı.**

- Önce küçük deneme: el yazısı okuma, özet, eksik ve tutarsızlık tespiti.
- Yeterliyse komisyon ekranına yardımcı bilgi olarak eklenir.

**Bitti sayılır:** Özetleri hoca örnek defterlerle karşılaştırıp yararlı buldu.

### [x] Adım 17. Sicil fişi ve tamamlama (28.12.2026, `basvuru/sonuc.py`)
- Sicil fişini hoca yükler, öğrenci göremez.
- Staj onayı, ortak Excel'e aktarım, danışmana not girişi bildirimi, geçmiş belgelerde arama.
- **Gizlilik:** Sicil fişini ve amirin beş notunu yalnızca bölümün komisyon üyesi yükler ve görür. Öğrenci, danışman ve yönetici göremez; e-postalara ve Excel'e yazılmaz.
- **Sonuç:** Komisyon kabul edilen iş gününü yazar, kalanı reddedilmiş sayılır (yönerge md. 7/1-g). Gün kabul etmek için defterin kabulü ve sicil fişi gerekir; defteri gelmeyen staj 0 günle reddedilebilir. Ret ve değişiklikte gerekçe zorunludur.
- **Eksik günler:** Öğrenci aynı staja yeniden başvurur; kabul edilen gün forma kendiliğinden gelir ve değiştirilemez. Eski başvuru saklanır.
- **İtiraz** (5 iş günü, dilekçe) sonrası komisyon sonucu değiştirebilir; öğrenci eksik günler için yeniden başvurduysa değiştiremez.
- **Bildirim:** Sonuç öğrenciye, tamamlanan staj danışmana gider. Danışmanı atanmamış öğrencinin stajı tamamlanamaz.
- **Arama ve Excel:** "Sonuçlar" sayfasında biten stajlar öğrenci, firma, danışman ve yıla göre aranır, belgeleri açılır. Ekrandaki sonuçlar Excel olarak indirilir; ortak dosyaya elle aktarılır. Ortak Excel'in gerçek düzeni görülmedi, sütunlar hocaya sorulmalı.

**Bitti sayılır:** Bir staj başvurudan danışmana devredilmeye kadar tamamlanıyor.

---

## Aşama 5: Bilgi portalı ve chatbot

### [x] Adım 18. Bilgi portalı, küçük sürüm (28.12.2026, `bilgi/`)
- Yönerge, evraklar, takvim, sık sorulan sorular, adım adım rehber: hepsi giriş yapınca görünen "Staj bilgileri" sayfasında.
- Komisyon rehberi, soruları ve belgeleri siteden ekler, değiştirir, sıralar, yayından kaldırır. Her bölümün içeriği ayrıdır.
- Takvim elle yazılmaz; başvuruları denetleyen kayıtlardan gelir ve yönetim panelinden yönetici günceller.
- Boş sayfada "Hazır içeriği ekle" düğmesi, yönerge ve El Kitabı'ndan hazırlanmış ilk içeriği koyar (`bilgi/baslangic.py`). Kaynakların çeliştiği yerde aşağıdaki kararlar yazıldı. **İçeriği hoca henüz okumadı.**
- El Kitabı portala konmadı: belge süresi (15 gün) ve defter teslimi (2 ay) uygulamadaki kurallarla çelişiyor.
- Küçük sürümde olmayanlar: arama, değişiklik geçmişi. Giriş yapmadan okuma 30.12.2026'da eklendi; sohbet botu yine giriş ister.

- **30.12.2026:** Hüseyin Hoca'nın yönlendirdiği [staj.civa.gen.tr](https://staj.civa.gen.tr) sayfasındaki soru-cevaplar eklendi (`SORULAR`, kaynağı yazılı). Uygulamanın kuralıyla çelişen dört yanıt eklenmedi; hocaya sorulacak:
  - Başvuru en az 10 gün önce (bizde 20).
  - Dönem içi stajın defteri staj bitiminden sonraki 30 gün içinde (bizde izleyen yarıyılın 30. günü).
  - Cumartesi için ayrıca onay gerekmez (bizde komisyon onayına bağlı).
  - Dönem içi formu EK-1A, KDYS.FR.0297 (bizde KDYS.FR.0400).

**Bitti sayılır:** İçeriği hoca kendisi güncelleyebiliyor.

### [x] Adım 19. Chatbot ve hoca denetimi (28.12.2026, `bilgi/bot.py`)
Gemini API ile. Bilgi sayfasındaki yayınlanmış içeriğe dayanır, kaynak göstermediği cevap gösterilmez. Tarihleri kural motoru hesaplar. Cevapsız sorular "İçeriği düzenle" sayfasında komisyona görünür; cevaplanınca bota da girer. Soru kümesi: `python poc/bot_dene.py`.

- Yalnızca onaylı kaynaklardan ve kaynağını göstererek cevap verir.
- Tarih sorularını kural motoru hesaplar.
- Cevabı bilmiyorsa hocaya yönlendirir; hocanın cevabı bilgi tabanına eklenir.

**Bitti sayılır:** Hazırlanan soru kümesinde uydurma cevap yok, kapsam dışı sorular ayrılıyor.

### [x] Adım 20. staj.civa.gen.tr ile karşılaştırınca çıkan eksikler (30.12.2026)
- **Sağlık raporu, değişiklik ve iptal** (`basvuru/talep.py`): öğrenci onaylı stajının sayfasından gönderir, komisyon "Başvurular"ın üstünde görüp karar verir.
  - Kabul edilen raporun iş günleri stajdan sayılmaz: defterde sayfası istenmez, sonuçta kabul edilebilecek en çok gün azalır. Eksik günler için öğrenci yeniden başvurur.
  - Raporun dosyasını ve açıklamasını yalnızca öğrenci ve komisyon görür.
  - Değişiklik kabul edilince başvuru düzeltmeye, iptal edilince başa döner; büroya bildirilmişse büroya haber gider.
- **Dersler:** Dönem içi stajda öğrenci derslerini günleriyle yazar. Devam zorunluluğu olan ders staj gününe gelemez. Ders programı, yalnızca stajı kalmışsa transkript yüklenir.
- **Pazartesi dışında başlama:** Gerekçe yazılırsa komisyon karar verir.
- **Bilgi sayfası** giriş yapmadan da okunur.

**Bitti sayılır:** Beş eksik de uygulamada çalışıyor.

---

## Sonraya bırakılanlar

e-Devlet ve OBS entegrasyonu, firma girişi, mobil uygulama, WhatsApp/Telegram, çok üniversiteli kullanım ve 100.000 kullanıcı ölçeği.

## Kararlar

| # | Soru | Karar | Durum |
|---|---|---|---|
| 1 | Belge kaç gün önce verilmeli? Kaynaklar çelişiyor: yönerge 10, el kitabı 15–30, EK-1 formu ve denetim kuralları 20 gün | 20 gün. Resmî tatiller sayılmaz, hafta sonları sayılır | **Karar (23.12.2026)** |
| 2 | Staj tam 20 iş günü mü olmalı? Denetim kuralları "tam 20" diyor, el kitabı bir gün fazlaya izin veriyor | Tam 20 doğru. 21 ise hocaya bildirim gider, hoca karar verir | **Karar (23.12.2026)** |
| 3 | Pazartesi başlama zorunlu mu? El kitabında var, denetim kurallarında yok | Zorunlu; 30.12.2026'dan beri geçerli gerekçe yazılırsa komisyon onaylayabilir (staj.civa.gen.tr). Pazartesi resmî tatilse o haftanın ilk iş günü | **Karar (23.12.2026)**; tatil istisnası bizim yorumumuz |
| 4 | Arife ve 28 Ekim gibi yarım günler iş günü sayılır mı? | Sayılır | **Karar (23.12.2026)** |
| 5 | Yeniden yüklemede 20 gün hangi tarihe göre sayılır? | Son yükleme tarihi. 20 günden az kalmışsa hocaya bildirim gider, hoca karar verir | **Karar (23.12.2026)** |
| 6 | "Emin değil" sonucu kabul mü? | Evet, hoca bakar | **Karar (23.12.2026)** |
| 7 | Sistem EK-1'i doldurup verebilir mi? | Evet | **Karar (23.12.2026)** |
| 8 | EK-2 başvuruda mı, staj bitiminde mi istenir? EK-1'deki nota göre yalnızca firma devlet katkısı isteyecekse doldurulur ve staj bitiminde dekontla gönderilir; süreç sayfası başvuru belgesi sayıyor. EK-3'ü öğrenci mi doldurur? | EK-2 başvuruda istenir, yalnızca devlet katkısı alınacaksa. EK-3'ü öğrenci doldurur | **Karar (23.12.2026)** |
| 9 | Form listesinde ayrıca KDYS.FR.0400 (Ara Dönem / Yaz Dönemi Zorunlu Staj Kabul Formu) var. Kabul edilecek mi? | İkisi de: yaz stajında 0296, dönem içinde 0400 | **Karar (23.12.2026)** |
| 10 | Defter teslim süresi ve yeri? Yönerge: yarıyılın ilk 30 günü; el kitabı: 2 ay; bölüm sayfası: Teams'e PDF, bu yıl 30 Ekim; süreç sayfası: elden | Yarıyılın ilk 30 günü içinde, sisteme yüklenir | **Karar (23.12.2026)** |
| 11 | Dersin teslim tarihi ne? | 3 Ocak 2027 | **Karar (23.12.2026)** |

## Netleşenler

- **Proje:** Ders projesi, tek geliştirici.
- **EK-2 ve EK-3:** Başvurudaki bilgilerle otomatik doldurulur; EK-2 PDF, EK-3 tek satırlık Excel'dir (23.12.2026). EK-2 yalnızca firma devlet katkısı isteyecekse verilir. Ücretsiz stajda EK-3'e firma adı, adresi, çalışan sayısı ve yetkili telefonu yine yazılır; vergi ve banka bilgileri boş kalır (karar, 23.12.2026).
- **Daha önce kabul edilen staj:** Öğrenci, Staj I ve Staj II için kabul edilen iş günü sayısını ayrı ayrı yazar (23.12.2026). Başvurduğu stajın bir kısmı kabul edilmişse yalnızca kalan günler istenir (ör. 10 gün kabul edilmişse 10 gün); belgelere de bu sayı yazılır, komisyona not düşer.
- **İletişim e-postası:** Kabul formuna öğrencinin güncel kullandığı adres yazılabilir; boş bırakırsa okul e-postası yazılır. Giriş yine yalnızca okul e-postasıyladır.
- **Giriş:** Öğrenciler okul e-postalarıyla girer.
- **Bölüm:** Bilgisayar Mühendisliği. Bölüm sayfası Hüseyin Güneş'i staj sorumlusu olarak gösteriyor; tanım metnindeki "Su Ürünleri" hatalı.
- **Süre:** 20'şer iş günlük iki staj, toplam 40 iş günü.
- **Yaz öğretimi:** Yaz okuluna katılan öğrenci ders ve sınav döneminde staj yapamaz (Yönerge md. 6).
- **Cumartesi:** Cumartesi stajı komisyon onayına bağlıdır (Yönerge md. 5).
- **İşyeri:** Yazılım veya donanım faaliyeti ve sorumlu mühendis şarttır; uygunluğa komisyon karar verir.
- **Yurt dışı:** SGK girişi istenmez, bölüm onayı yeterlidir.
- **Komisyon sonucu:** Kabul, ret veya stajın bir bölümünün tekrarı (Yönerge md. 7/g).

## Teknoloji

- **Karar:** Python, Django 5.2 LTS ve geliştirmede SQLite; gerekirse PostgreSQL. Roller ve yönetim paneli hazır gelir; PDF, görüntü işleme ve yapay zekâ aynı dilde kalır.
- **Çalışma yeri:** Geliştirme ve demo kendi bilgisayarında.
- **Yapay zekâ:** Kurum içinde çalışan yerel model. Gerçek belgeler dış servislere gönderilmez.

## Kaynaklar

- EK-1 Denetim Kuralları, sürüm 1 (17.10.2026): `belgeler/denetim_kurallari.html`
- Proje tanım dokümanı. Proje klasörüne Adım 1'de eklenecek.
- [Bölüm staj sayfası](https://ceng.balikesir.edu.tr/staj)
- [Staj Yönergesi](https://baunwebapi.balikesir.edu.tr/uploads/1737451478850.pdf) ve [Staj El Kitabı (2025)](https://baunwebapi.balikesir.edu.tr/uploads/1777569601865.pdf)
- [Staj başvuru süreci, 17 adım](https://civa.gen.tr/ceng_staj/staj_sureci.html)
- [Üniversite form listesi](https://kalite.balikesir.edu.tr/formlar): EK-1 = KDYS.FR.0296, EK-2 = KDYS.FR.0298
