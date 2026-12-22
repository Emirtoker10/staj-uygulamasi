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
| `python baslat.py createsuperuser` | `/yonetim/` için yönetici hesabı açar |
| `python baslat.py makemigrations` | Model değişikliğini migration'a çevirir |

## Klasörler

| Klasör | İçerik |
|---|---|
| `config/` | Django ayarları ve adresler |
| `hesaplar/` | Kullanıcılar |
| `templates/`, `static/` | Sayfalar ve stil |
| `tests/` | Testler |
| `belgeler/` | Resmî şablonlar, yönerge, denetim kuralları |
| `test_belgeleri/` | Sentetik EK-1 belgeleri ve beklenen sonuçlar |
| `poc/` | Ertelenen yapay zekâ denemesi |

Yol haritası [PLAN.md](PLAN.md) dosyasındadır. Depoya gerçek kişisel veri konmaz.
