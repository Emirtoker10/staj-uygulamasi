# Staj Uygulaması

Balıkesir Üniversitesi Bilgisayar Mühendisliği için staj başvuru ve takip uygulaması. Ders projesi, geliştirme aşamasında.

## Çalıştırma

Python 3.10 veya üstü yeterli. İlk açılış, paketleri kurduğu için bir dakika kadar sürebilir.

```powershell
python baslat.py
```

Sonra tarayıcıda http://127.0.0.1:8000 açılır. Durdurmak için Ctrl+C.

| Komut | İş |
|---|---|
| `python baslat.py test` | Testleri çalıştırır |
| `python baslat.py ornek_veri` | Her rolden uydurma kullanıcı ekler ve adreslerini listeler |
| `python baslat.py createsuperuser` | İlk yönetici hesabını açar |
| `python baslat.py makemigrations` | Model değişikliğini migration'a çevirir |

## Giriş

Kayıt ve parola yoktur. `/giris/` sayfasına e-posta adresi yazılır, gelen 6 haneli kodla girilir. Öğrencinin hesabı ilk girişte açılır; diğer rolleri yönetici `/yonetim/` sayfasından ekler.

**Geliştirmede e-posta gönderilmez; kod, `baslat.py` komutunun çalıştığı terminalde görünür.**

## Klasörler

| Klasör | İçerik |
|---|---|
| `config/` | Django ayarları ve adresler |
| `hesaplar/` | Kullanıcılar, giriş, roller ve yetki |
| `basvuru/` | Staj başvurusu formu, evrak listesi ve doldurulmuş EK-1 çıktısı |
| `denetim/` | EK-1 kural motoru, akademik takvim ve tatiller |
| `prompts/` | Alt ajanlara verilen görev metinleri |
| `templates/`, `static/` | Sayfalar ve stil |
| `tests/` | Testler |
| `belgeler/` | Resmî şablonlar, yönerge, denetim kuralları |
| `test_belgeleri/` | Sentetik EK-1 belgeleri ve beklenen sonuçlar |
| `poc/` | Ertelenen yapay zekâ denemesi |

Yol haritası [PLAN.md](PLAN.md) dosyasındadır. Depoya gerçek kişisel veri konmaz.
