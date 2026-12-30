# Sunum senaryosu

Demo, uydurma kişi ve firmalarla ayrı bir klasörde (`demo_verisi/`) çalışır. Asıl veritabanına dokunmaz ve hiçbir zaman gerçek e-posta göndermez.

## Hazırlık

```powershell
python baslat.py demo sifirla
```

- Tarayıcıda http://127.0.0.1:8000 açılır. `sifirla`, demoyu ilk hâline getirir; kaldığı yerden açmak için yalnızca `python baslat.py demo` yazılır.
- **Demoyu sunum günü sıfırlayın.** Tarihler kurulduğu güne göre hesaplanır.
- Bilgisayarda paketler hiç kurulmadıysa ilk açılış internet ister ve yavaş bağlantıda birkaç dakika sürebilir. Sunumdan önce en az bir kez açın.
- Öğrenci ve komisyon için iki ayrı pencere kullanın: biri normal, biri gizli pencere.
- Giriş kodu ve e-postalar komutun çalıştığı terminalde görünür; terminali de ekranda tutun.

| Rol | Giriş adresi |
|---|---|
| Öğrenci Deniz | `202313709901@ogr.balikesir.edu.tr` |
| Öğrenci Selin (yedek) | `202313709905@ogr.balikesir.edu.tr` |
| Öğrenci Ceren (defter) | `202313709910@ogr.balikesir.edu.tr` |
| Komisyon üyesi | `komisyon@example.com` |
| Yönetici | `yonetici@example.com` |

Yüklenecek hazır belgeler `demo_verisi/belgeler/` klasöründedir.

## İnternetteki demo

Hoca siteye kendi bilgisayarından bakar. Giriş için e-posta kodu gerekmez: erişim kodlu bağlantıyı açar, rolünü seçer, yüklenecek belgeleri aynı sayfadan indirir.

PythonAnywhere'e kurmak için:

1. `python yayin/kur.py paket` ile `staj_yayin.zip` dosyasını hazırlayın, "Files" sekmesinden yükleyin.
2. "Web" sekmesinde "Manual configuration" ile bir web uygulaması açın.
3. Bash konsolunda: `unzip -o staj_yayin.zip && python3 staj/yayin/kur.py`
4. Komutun yazdığı `/static/` satırını "Web" sekmesindeki "Static files" bölümüne ekleyip "Reload"a basın.

Komut, hocaya gönderilecek bağlantıyı yazar. Demoyu ilk hâline döndürmek için: `python3 staj/yayin/kur.py sifirla`, sonra "Reload". Güncellemek için 1., 3. adım ve "Reload" yeterlidir. Ücretsiz hesapta site bir ay sonra kapanır; "Web" sekmesinden uzatılır.

## Akış

**1. Öğrenci hatasını form doldururken görür (Deniz)**
- Deniz olarak girin, "Staj I" taslağını açın.
- TC kimlik numarasının geçersiz olduğu, sayfa açılınca alanın altında yazar. Numarayı `10000000146` yapın; uyarı kaybolur.
- İsterseniz bitiş tarihini bir gün geri alın: 20 iş günü kuralı hemen uyarır. Eski tarihi geri yazın.
- "Formu tamamla"ya basın.

**2. Belge**
- "Kabul formunu indir" ile resmî formun doldurulmuş hâlini gösterin.
- İmzalı belge yerine `deniz_imzali.pdf` dosyasını yükleyin ve "Komisyona gönder"e basın.
- Terminalde komisyona giden e-postayı gösterin.

**3. Komisyon (gizli pencere)**
- Komisyon üyesi olarak girin. Listede beş başvuru vardır: Ege ve Deniz sorunsuz, Naz "komisyon baksın" (cumartesi), Lina ile Mert "karar gerekiyor".
- Lina'yı açın: staj 21 iş günü. Gerekçesiz onaylamayı deneyin; sistem gerekçe ister.
- Mert'i açın: düzeltilmiş belge geç yüklenmiş. Belgenin eski ve yeni sürümünü, geçmişi gösterin.
- Deniz'i açın, "Düzeltme iste"ye gerekçesiz basın, sonra başvuruyu onaylayın.

**4. Staj bürosu**
- "Staj bürosu" sayfasında onaylanmış iki öğrenci bekler: Deniz ve Kaan. "Excel'i indir" ile EK-3 listesini açın, sonra "Büroya gönder"e basın.
- Deniz'in inceleme sayfasından `deniz_komisyon_onayli.pdf` dosyasını yükleyin.

**5. Öğrenci sonucu görür**
- Deniz'in penceresini yenileyin: bütün adımlar tamamlanmış, onaylı form ve e-Devlet hatırlatması görünür.

**6. Staj defteri (Ceren)**
- Komisyon penceresinde "Defterler" sayfasından Ceren'in defterini açın. Gemini anahtarı tanımlıysa "Defteri yapay zekâyla incele"ye basın: yarım dakikada defteri özetler ve kaşesi eksik sayfayı bulur.
- 8. sayfaya geçin: işyeri kaşesi yok.
- Sorunu yazıp "Sorunlu işaretle"ye, sonra "Düzeltme iste"ye basın.
- Öğrenci penceresinde Ceren olarak girin, onaylı stajın sayfasından "Staj defteri"ni açın. Yalnızca 8. sayfa istenir; `ceren_defter_sayfa_8.pdf` dosyasını yükleyip gönderin.
- Komisyon penceresinde defter doğrudan yenilenen sayfada açılır. "Defteri kabul et"e basın.

**7. Sicil fişi ve sonuç (Ceren)**
- Komisyon penceresinde "Sonuçlar" sayfasından Ceren'i açın. `ceren_sicil_fisi.pdf` dosyasını seçip notları fişteki gibi girin (A, B, A, B, A) ve kaydedin.
- Kabul edilen gün 20 iken "Stajı sonuçlandır"a basın. Terminalde öğrenciye giden sonuç ve danışmana giden not girişi e-postası görünür.
- Öğrenci penceresini yenileyin: sonuç var, sicil fişi yok.
- "Sonuçlar"da durumu "Kabul edildi" yapıp Excel'i indirin.

**8. Bilgi portalı**
- Öğrenci penceresinde "Staj bilgileri"ni açın: rehber, takvim, belgeler ve sorular.
- Komisyon penceresinde aynı sayfada "İçeriği düzenle"ye basıp bir soru ekleyin. Öğrenci penceresini yenileyince görünür.

**9. Sohbet botu (Gemini anahtarı tanımlıysa)**
- "Soru sor" sayfasında "5 Temmuz 2027'de başlarsam stajım ne zaman biter?" diye sorun: tarihi kural motoru hesaplar, cevabın kaynağı altındadır.
- "Staj komisyonunun telefon numarası kaç?" diye sorun: kaynaklarda olmadığı için uydurmaz. Komisyon penceresinde "İçeriği düzenle" sayfasında bu soru görünür, "Cevapla" ile sayfaya eklenir.

**10. Sağlık raporu ve değişiklik talebi (Ekin, Zeynep)**
- Öğrenci penceresinde Ekin olarak girin, onaylı stajı açın. "Sağlık raporu bildir"de `ekin_saglik_raporu.pdf` dosyasını ve içindeki tarihleri girip gönderin.
- Komisyon penceresinde "Başvurular"ın üstünde bu rapor ve Zeynep'in değişiklik talebi görünür. Raporu kabul edin: kaç iş gününün sayılmayacağını sistem hesaplar. Zeynep'inkini kabul edince başvurusu düzeltmeye döner.

**11. Yönetici (isteğe bağlı)**
- Yönetim panelinde takvimi, "Yarıyıllar"ı, "Bölüm ayarları"nı, "Şablonlar"ı ve "Bildirimler"i gösterin.

## Hazır başvurular

| Öğrenci | Durum | Neyi gösterir |
|---|---|---|
| Deniz | Taslak, TC hatalı | Canlı başvuru |
| Ege | İncelemede | Sorunsuz başvuru |
| Naz | İncelemede | Cumartesi stajı komisyon onayına bağlı |
| Lina | İncelemede | 21 iş günü, hoca karar verir |
| Mert | İncelemede | Geç yüklenen düzeltme, dönem içi staj, ders programı |
| Selin | Düzeltme istendi | Eksik kaşe; `selin_duzeltilmis.pdf` ile yeniden gönderilebilir |
| Kaan | Onaylı | Devlet katkısı, EK-2, büroya gönderilmeyi bekliyor |
| Zeynep | Onaylı | Bütün yol tamamlanmış; değişiklik talebi karar bekliyor |
| Ekin | Onaylı, stajı sürüyor | Sağlık raporu bildirme, iptal isteme |
| Ceren | Onaylı, stajı bitmiş | Defter incelemesi, sicil fişi ve sonuç |
| Bora | Staj sonuçlanmış | Danışmana kadar tamamlanan yol |
| Arda | Reddedildi | Uygun olmayan işyeri |

## Sorulursa

- **Yaz başvurusu neden aralıkta açık?** Gerçekte 1 Haziran'da açılır. Demo kendi takviminde tarihi öne alır; yönetici de panelden aynısını yapabilir.
- **Kaşe ve imzayı sistem denetliyor mu?** Gemini anahtarı tanımlıysa "Belgeyi yapay zekâyla kontrol et" düğmesi kaşe ve imzaya da bakar. Sonuç öneridir, kararı komisyon verir.
- **Gerçek kullanıma hazır mı?** Hayır. Gerekenler: [belgeler/canliya_alma.md](belgeler/canliya_alma.md).
