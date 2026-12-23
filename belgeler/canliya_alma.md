# Gerçek kullanım için gerekenler

Ders projesinin kapsamı dışındadır; hiçbiri yapılmadı. Hukuki maddeler hukuk görüşü değildir, üniversitenin KVKK birimiyle netleştirilmelidir.

## Kişisel veriler (KVKK)

Sistemde tutulanlar: ad, öğrenci numarası, TC kimlik numarası, doğum tarihi, uyruk, telefon, e-posta, imzalı belgeler; firma yetkilisinin adı ve iletişim bilgileri; işlem geçmişi.

- [ ] Veri sorumlusu ve işleme amacı belirlenmeli; aydınlatma metni ilk girişte gösterilmeli.
- [ ] Firma yetkilisinin bilgisi kendisinden değil öğrenciden alınıyor; ona nasıl bilgi verileceği belirlenmeli.
- [ ] Saklama süresi belirlenmeli. Uygulama şu an hiçbir başvuruyu, belgeyi ya da büro listesini silmiyor; süresi dolanı silen bir komut yazılmalı.
- [ ] Erişim, düzeltme ve silme isteklerinin nasıl karşılanacağı yazılmalı.
- [ ] EK-3 listesi e-postayla açık gidiyor (TC ve banka bilgisi içerir). Kurum içi paylaşım alanı ya da parolalı dosya değerlendirilmeli.
- [ ] Belgeler kimin hangi belgeyi açtığını kaydetmiyor; erişim kaydı gerekip gerekmediğine karar verilmeli.

## Sunucu

- [ ] Veriler OneDrive gibi eşitlenen bir klasörde durmamalı; `STAJ_VERI` ile ayrı, diski şifreli bir klasöre alınmalı.
- [ ] `STAJ_CANLI=1`, `STAJ_GIZLI_ANAHTAR`, `STAJ_ALAN_ADLARI` ve `STAJ_ADRES` tanımlanmalı.
- [ ] `baslat.py` geliştirme sunucusudur. Yerine bir uygulama sunucusu ve önünde HTTPS sağlayan bir web sunucusu kullanılmalı; durağan dosyalar `collectstatic` ile sunulmalı.
- [ ] HTTPS yönlendirmesi ve HSTS web sunucusunda açılmalı (`check --deploy` bu iki uyarıyı verir).
- [ ] Araya web sunucusu girince bütün istekler aynı IP'den görünür. Ağ başına giriş sınırının doğru çalışması için gerçek istemci adresi güvenilir biçimde aktarılmalı.
- [ ] Eşzamanlı kullanım artarsa SQLite yerine PostgreSQL'e geçilmeli; `yedekle` komutu yalnızca SQLite içindir.
- [ ] `yedekle` ve `hatirlat` her gün zamanlanmalı. Yedekler başka bir yerde, şifreli ve sınırlı süre saklanmalı.
- [ ] E-postalar isteğin içinde gönderiliyor. Bu, sunucu yavaşsa sayfayı bekletir ve personel adreslerinde kod isteğinin süresinden adresin kayıtlı olduğu anlaşılabilir; gönderim arka plan kuyruğuna alınmalı.

## Şu an koruma altında olanlar

- Parola yok; giriş kodu 10 dakika geçerli, tek kullanımlık, 5 deneme hakkı var. Adres başına saatte 5, ağ başına 60 kod istenebilir.
- Her sayfa giriş ister; kimin neyi gördüğü rol ve bölüme göre denetlenir, testleri vardır.
- Yüklenen belgelerin doğrudan adresi yoktur; her açılışta yetki denetlenir.
- PDF'ler tür, boyut ve sayfa sayısı bakımından denetlenir, virüs taraması yapılmaz.
