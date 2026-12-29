# Staj Uygulaması

Balıkesir Üniversitesi Bilgisayar Mühendisliği için staj başvuru ve takip uygulaması. Ders projesi, geliştirme aşamasında.

## Çalıştırma

Python 3.10 veya üstü yeterli. İlk açılış, paketleri indirdiği için internet ister ve bağlantı hızına göre birkaç dakika sürebilir.

```powershell
python baslat.py
```

Sonra tarayıcıda http://127.0.0.1:8000 açılır. Durdurmak için Ctrl+C.

| Komut | İş |
|---|---|
| `python baslat.py demo` | Hazır uydurma verili demoyu ayrı klasörde açar; `demo sifirla` baştan kurar ([DEMO.md](DEMO.md)) |
| `python baslat.py yedekle` | Veritabanını ve belgeleri `yedekler/` klasöründe tek zip yapar; kişisel veri içerir |
| `python baslat.py test` | Testleri çalıştırır |
| `python baslat.py ornek_veri` | Her rolden uydurma kullanıcı ekler ve adreslerini listeler |
| `python baslat.py hatirlat` | Stajına 3 gün kalanlara sigorta kontrolünü hatırlatır; açılışta da çalışır |
| `python baslat.py createsuperuser` | İlk yönetici hesabını açar |
| `python baslat.py makemigrations` | Model değişikliğini migration'a çevirir |

## Giriş

Kayıt ve parola yoktur. `/giris/` sayfasına e-posta adresi yazılır, gelen 6 haneli kodla girilir. Öğrencinin hesabı ilk girişte açılır; diğer rolleri yönetici `/yonetim/` sayfasından ekler.

**E-posta sunucusu tanımlanmadıysa e-posta gönderilmez; kod, `baslat.py` komutunun çalıştığı terminalde görünür.**

## E-posta

Gerçek gönderim için uygulamayı açmadan önce aynı terminalde şu değişkenler tanımlanır. Bağlantı her zaman şifrelidir. Parola dosyaya ya da depoya yazılmaz.

```powershell
$env:STAJ_EPOSTA_SUNUCU = "smtp.example.com"
$env:STAJ_EPOSTA_PORT = "587"
$env:STAJ_EPOSTA_KULLANICI = "adres@example.com"
$env:STAJ_EPOSTA_PAROLA = "parola"
$env:STAJ_ADRES = "http://127.0.0.1:8000"
```

`python baslat.py sendtestemail kendi@adresiniz.com` deneme e-postası yollar. Örnek kullanıcıların adresleri uydurmadır; öğrenci numarası biçimindeki adreslere gerçek sunucuyla e-posta göndermeyin, başkasına ait olabilir.

Gönderilemeyen bildirimler `/yonetim/` sayfasındaki "Bildirimler" listesinden yeniden gönderilir.

## Yapay zekâ

- **Ön inceleme:** Yüklenen kabul formunu Gemini'ye okutur, sistemdeki bilgilerle karşılaştırır.
- **Defter incelemesi:** Staj defterini okutur; eksik kaşe, imza ve günleri, tekrarlanan sayfaları ve vlog kare kodunu denetler, defteri özetler.
- **Sohbet botu:** "Soru sor" sayfasında staj sorularını, bilgi sayfasındaki kaynaklara dayanarak cevaplar.

Açmak için Google AI Studio'dan alınan API anahtarını proje klasöründeki `gemini_anahtari.txt` dosyasına yazın ve uygulamayı yeniden başlatın. Dosya yoksa hiçbiri görünmez. Dosya depoya ve yayın paketine girmez.

Belgeler ve sorular Google'a gönderilir; gerçek öğrenci verisiyle kullanmayın.

## Klasörler

| Klasör | İçerik |
|---|---|
| `config/` | Django ayarları ve adresler |
| `hesaplar/` | Kullanıcılar, giriş, roller ve yetki |
| `basvuru/` | Staj başvurusu formu, evrak listesi, doldurulmuş kabul formu, EK-2 ve EK-3 çıktıları, imzalı belge yükleme, komisyon incelemesi, kararları, bildirimler, staj bürosuna gönderim, staj defteri, sicil fişi ve staj sonucu |
| `bilgi/` | Bilgi portalı: rehber, takvim, belgeler ve sık sorulan sorular |
| `denetim/` | EK-1 kural motoru, akademik takvim ve tatiller |
| `prompts/` | Alt ajanlara verilen görev metinleri |
| `templates/`, `static/` | Sayfalar ve stil |
| `tests/` | Testler |
| `belgeler/` | Resmî şablonlar, yönerge, denetim kuralları |
| `test_belgeleri/` | Sentetik EK-1 belgeleri ve beklenen sonuçlar |
| `medya/` | Yüklenen belgeler, staj defterleri, sicil fişleri ve büroya giden listeler; ilk yüklemede oluşur, depoya girmez |
| `demo_verisi/`, `yedekler/` | Demo ortamı ve yedekler; depoya girmez |
| `poc/` | Yapay zekâ ön incelemesinin ölçüm betikleri |

Yol haritası [PLAN.md](PLAN.md), gerçek kullanım için gerekenler [belgeler/canliya_alma.md](belgeler/canliya_alma.md) dosyasındadır. Depoya gerçek kişisel veri konmaz.
