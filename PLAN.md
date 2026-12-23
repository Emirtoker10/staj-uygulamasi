# Staj Uygulaması: Geliştirme Planı

Son güncelleme: 23.12.2026

## Nasıl ilerleyeceğiz

- Her seferinde **tek adım** yapılır. Adımın "Bitti sayılır" koşulu sağlanmadan sonrakine geçilmez.
- Her adımın sonunda çalışan sonuç birlikte denenir, bu dosyadaki kutu işaretlenir.
- Kesin kuralla çözülebilen iş kodla yapılır. Yapay zekâ yalnızca gerektiği yerde kullanılır.
- Nihai karar her zaman komisyonundur.
- Geliştirmede yalnızca sentetik ya da anonimleştirilmiş belge kullanılır.

**Kapsam:** Ders projesi, tek geliştirici. Hedef, sentetik verilerle uçtan uca çalışan bir uygulamadır; gerçek öğrenciyle pilot ve üniversite sunucusuna kurulum kapsam dışıdır. Dersin teslim tarihi henüz belli değil.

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

### [ ] Adım 1. Açık kararları netleştir
- Aşağıdaki "Açık kararlar" tablosunu hocayla doldur.
- [x] Bölüm sayfasındaki şablonları `belgeler/` klasörüne indir (22.12.2026).
- EK-3 listesinin büroya gönderilen Excel olup olmadığını hocayla doğrula.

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
- Kodlar şimdilik sunucunun terminaline yazılır. Gerçek gönderim Adım 12'de.
- Öğrenci adresleri Microsoft 365'te. Bilgi işlem izin verirse ileride "Microsoft ile giriş" eklenebilir.

**Bitti sayılır:** Her rol yalnızca kendi ekranını ve verisini görüyor; bunu denetleyen testler var.

### [x] Adım 6. Kural motoru (23.12.2026)
- Kodla karar verilen 18 madde (1–8, 11–18, 21, 26): `denetim/motor.py`.
- Takvim, tatiller, 20 iş günü ve 20 gün önce yükleme değerleri yönetim panelinden değişir.
- Her sonuç gerekçesiyle döner: doğru, yanlış veya emin değil. Uyarılar (ör. pazartesi başlamama) sonucu değiştirmez.
- Açık kararlar 1–6 için aşağıdaki tablodaki varsayımlar uygulandı.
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
- Firma vergi, SGK ve banka bilgileri yalnızca firma devlet katkısı isteyecekse sorulur; vazgeçilirse silinir.
- Açık kararlar 7–9 için aşağıdaki varsayımlar uygulandı.

**Bitti sayılır:** Öğrenci hatalı bilgiyi düzeltmeden formu tamamlayamıyor, geçerli başvuruyu kaydedebiliyor.

### [ ] Adım 8. Doldurulmuş EK-1 PDF'i (23.12.2026'da yazıldı, hoca onayı bekleniyor)
- Sistem, başvurudaki bilgileri boş resmî formun (KDYS.FR.0296, revizyon 01) üzerine yazar; şablona dokunmaz: `basvuru/ek1.py`.
- Kaşe, imzalar ve onay tarihi boş kalır. Hazır olmayan ya da süresi geçmiş başvuruya EK-1 verilmez.
- EK-1'deki kutuya sığmayan değer başvuru formunda hata olarak gösterilir.
- Hocaya gösterilecek örnek: `belgeler/ornek_doldurulmus_EK-1.pdf` (uydurma veri).
- Form yenilenirse `basvuru/sablonlar/` içindeki PDF ve `ek1.py` içindeki hücre konumları birlikte güncellenir.
- Hoca hazır doldurulmuş formu kabul etmezse çıktı kaldırılır ve Adım 10'un kapsamı bütün alanların okunmasına genişler.

**Bitti sayılır:** Üretilen PDF resmî şablonla aynı ve hoca onayladı.

---

## Aşama 2: Belge denetimi

### [ ] Adım 9. Belge yükleme ve sürümler
- PDF yükleme, dosya türü ve boyut kontrolü, sürüm geçmişi, yükleme tarihi.
- Dosyalar yalnızca yetkili kullanıcıya açılır.

**Bitti sayılır:** Öğrenci belgeyi yeniden yükleyebiliyor, eski sürüm kaybolmuyor.

### [ ] Adım 10. Otomatik ön inceleme
- Önce ertelenen Adım 3 tamamlanır.
- İnceleme arka planda, kuyrukta çalışır.
- Modelin baktığı maddeler: belge türü (0), başlık kutusu (25), kaşe ve imzalar (19, 20, 22).
- Belgedeki bilgiler sistemdeki başvuruyla karşılaştırılır.
- Emin olunmayan madde "hoca baksın" olur.
- Öğrenci uyarıya rağmen gönderebilir; bu, komisyona açıkça gösterilir.

**Bitti sayılır:** Adım 2'deki belgelerin sonuçları beklenen tabloyla karşılaştırılmış ve hata oranı kabul edilmiş.

---

## Aşama 3: Komisyon ve büro

### [ ] Adım 11. Komisyon paneli
- Başvuru listesi, filtreler; sorunlu ve sorunsuz başvuruların ayrılması.
- Belge ile madde sonuçları yan yana; onayla, reddet, düzeltme iste.
- Her karar kim, ne zaman, neden bilgisiyle kaydedilir.

**Bitti sayılır:** Bir başvuru gönderim, düzeltme ve onay döngüsünü tamamlıyor.

### [ ] Adım 12. Durum takibi ve e-posta
- E-posta sunucusunu bağla (giriş kodları da buradan gider).
- Öğrenci başvurusunun aşamasını görür.
- Durum değişince e-posta gider. Telegram ve WhatsApp sonraya kalır.

**Bitti sayılır:** Her durum değişikliğinde doğru kişiye doğru e-posta gidiyor.

### [ ] Adım 13. Staj bürosu ve ayarlar
- Onaylı öğrencileri toplu seçme, EK-3 düzeninde Excel üretme, büroya e-posta ile gönderme.
- İmzalı kabul belgesini yükleyip öğrenciye iletme; e-Devlet işe giriş bildirgesi hatırlatması.
- Yönetici takvimi, tatilleri, büro adresini ve şablonları koda dokunmadan değiştirir.

**Bitti sayılır:** Büro, üretilen Excel'i düzeltmeden kullanabiliyor.

### [ ] Adım 14. Güvenlik kontrolü ve demo
- Yetki ve dosya erişimi kontrolü, aynı ağdan gelen giriş istekleri için sınır, yedek alma.
- Sentetik öğrenci, firma ve başvurularla hazır demo verisi, sunum senaryosu.
- Gerçek kullanım için gerekecek KVKK ve sunucu işleri yalnızca belgelenir.

**Bitti sayılır:** Demo senaryosu temiz bir kurulumda baştan sona hatasız çalışıyor.

---

## Aşama 4: Staj sonrası

Aşama 4 ve 5, teslim tarihine zaman kalırsa yapılır.

### [ ] Adım 15. Staj defteri
- Yükleme, sayfa bazlı inceleme, yalnızca sorunlu sayfayı yeniden isteme.
- Her staj günü için en az bir sayfa ve son sayfada vlog bağlantısı (en az 10 dakikalık video) kontrol edilir.

**Bitti sayılır:** Bir defter yükleme, sayfa düzeltme ve kabul sürecini tamamlıyor.

### [ ] Adım 16. Defter analizi
- Önce küçük deneme: el yazısı okuma, özet, eksik ve tutarsızlık tespiti.
- Yeterliyse komisyon ekranına yardımcı bilgi olarak eklenir.

**Bitti sayılır:** Özetleri hoca örnek defterlerle karşılaştırıp yararlı buldu.

### [ ] Adım 17. Sicil fişi ve tamamlama
- Sicil fişini hoca yükler, öğrenci göremez.
- Staj onayı, ortak Excel'e aktarım, danışmana not girişi bildirimi, geçmiş belgelerde arama.

**Bitti sayılır:** Bir staj başvurudan danışmana devredilmeye kadar tamamlanıyor.

---

## Aşama 5: Bilgi portalı ve chatbot

### [ ] Adım 18. Bilgi portalı
- Yönerge, evraklar, takvim, sık sorulan sorular, adım adım rehber.

**Bitti sayılır:** İçeriği hoca kendisi güncelleyebiliyor.

### [ ] Adım 19. Chatbot ve hoca denetimi
- Yalnızca onaylı kaynaklardan ve kaynağını göstererek cevap verir.
- Tarih sorularını kural motoru hesaplar.
- Cevabı bilmiyorsa hocaya yönlendirir; hocanın cevabı bilgi tabanına eklenir.

**Bitti sayılır:** Hazırlanan soru kümesinde uydurma cevap yok, kapsam dışı sorular ayrılıyor.

---

## Sonraya bırakılanlar

e-Devlet ve OBS entegrasyonu, firma girişi, mobil uygulama, WhatsApp/Telegram, çok üniversiteli kullanım ve 100.000 kullanıcı ölçeği.

## Açık kararlar

| # | Soru | Şimdilik varsayım | Ne zaman gerekli |
|---|---|---|---|
| 1 | Belge kaç gün önce verilmeli? Kaynaklar çelişiyor: yönerge 10, el kitabı 15–30, EK-1 formu ve denetim kuralları 20 gün | 20 gün, ayarlardan değişir | Adım 6'dan önce |
| 2 | Staj tam 20 iş günü mü olmalı? Denetim kuralları "tam 20" diyor, el kitabı bir gün fazlaya izin veriyor | Tam 20 doğru, 21 "hoca baksın" | Adım 6'dan önce |
| 3 | Pazartesi başlama zorunlu mu? El kitabında var, denetim kurallarında yok | Uyarı verilir, engellenmez | Adım 6'dan önce |
| 4 | Arife ve 28 Ekim gibi yarım günler iş günü sayılır mı? | "Hoca baksın" | Adım 6'dan önce |
| 5 | Yeniden yüklemede 20 gün hangi tarihe göre sayılır? | Son yükleme tarihi | Adım 6'dan önce |
| 6 | "Emin değil" sonucu kabul mü? | Evet, hoca bakar | Adım 6'dan önce |
| 7 | Sistem EK-1'i doldurup verebilir mi? | Evet | Adım 7'den önce |
| 8 | EK-2 başvuruda mı, staj bitiminde mi istenir? EK-1'deki nota göre yalnızca firma devlet katkısı isteyecekse doldurulur ve staj bitiminde dekontla gönderilir; süreç sayfası başvuru belgesi sayıyor. EK-3'ü öğrenci mi doldurur? | EK-2 yalnızca devlet katkısı istenirse; EK-3'ü sistem üretir; yalnızca EK-1 denetlenir | Adım 7'den önce |
| 9 | Form listesinde ayrıca KDYS.FR.0400 (Ara Dönem / Yaz Dönemi Zorunlu Staj Kabul Formu) var. Kabul edilecek mi? | Hayır, yalnızca KDYS.FR.0296 | Adım 7'den önce |
| 10 | Defter teslim süresi ve yeri? Yönerge: yarıyılın ilk 30 günü; el kitabı: 2 ay; bölüm sayfası: Teams'e PDF, bu yıl 30 Ekim; süreç sayfası: elden | Yönergedeki süre, sisteme yükleme | Adım 15'ten önce |
| 11 | Dersin teslim tarihi ne? | Belli değil | Adım 4'ten önce |

## Netleşenler

- **Proje:** Ders projesi, tek geliştirici.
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
