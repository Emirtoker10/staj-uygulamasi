"""Bilgi sayfasının ilk içeriği. Kaynak: Staj Yönergesi, Staj El Kitabı ve PLAN.md'deki kararlar.

Kaynakların çeliştiği yerde (ör. belge süresi, defter teslimi) uygulamanın uyguladığı kural yazılıdır.
Bir kez eklenir; sonrasında komisyon siteden düzenler.
"""
from django.conf import settings
from django.core.files.base import ContentFile

from .models import Icerik

Tur = Icerik.Tur

REHBER = [
    ("Staj yeri bulun", "El Kitabı", """Staj yerini bulmak öğrencinin sorumluluğundadır. İşyerinde:
- Yazılım ya da donanım alanında bilgisayar mühendisliği faaliyeti yürütülmeli.
- Bilgisayar ya da yazılım mühendisi, yoksa bu alanda çalışan başka daldan bir sorumlu mühendis bulunmalı.
İşyeri isterse aşağıdaki belgelerden staj zorunluluk yazısını verin. İşyerinin uygunluğuna staj komisyonu karar verir."""),
    ("Başvuru formunu doldurun", "", """"Stajım" sayfasından Staj I ya da Staj II başvurusu başlatın. Sistem bilgileri siz yazarken denetler ve kabul formunu doldurulmuş olarak verir.
- Staj I ve Staj II ayrı başvurulardır; her biri 20 iş günüdür.
- Staj pazartesi başlar. O gün resmî tatilse haftanın ilk iş günü başlar."""),
    ("Formu imzalatıp yükleyin", "", """Formu yazdırın, kendiniz imzalayın, işyerine kaşeletip imzalatın. Tarayıp PDF olarak yükleyin ve "Komisyona gönder"e basın.
- Belge, staj başlamadan en az 20 gün önce yüklenmiş olmalı. Resmî tatiller bu süreye sayılmaz.
- Firma devlet katkısı isteyecekse EK-2'yi de yükleyin."""),
    ("Onayı bekleyin", "", """Komisyonun kararı okul e-postanıza gelir. Düzeltme istenirse gerekçesini okuyup düzeltin ve yeniden gönderin. Komisyonun imzaladığı formu başvuru sayfanızdan indirip bir nüshasını işyerine verin."""),
    ("Sigorta girişini kontrol edin", "El Kitabı", """Staja 3 gün kala e-Devlet'teki "4A İşe Giriş Çıkış Bildirimi" sayfasına bakın. Belge yoksa hemen komisyona yazın; giriş yapılmadan staja başlanamaz. Belge oluşunca stajı OBS'ye de girin.
Yurt dışı stajında SGK girişi yapılmaz."""),
    ("Stajınızı yapın, defterinizi günlük tutun", "El Kitabı, Staj Yönergesi md. 7", """- Her staj günü için en az bir sayfa yazın.
- Her sayfayı işyeri yetkilisine imzalatıp kaşeletin.
- En az 10 dakikalık bir vlog hazırlayın; stajın ilk, orta ve son gününden bölümler içersin. İşyerinde yalnızca izin verilen yerlerde çekim yapın.
- Vlog bağlantısını defterin son sayfasına hem yazı hem kare kod olarak ekleyin.
- Sicil fişindeki kendi bölümünüzü doldurun, fotoğrafınızı yapıştırıp öğrenci işlerine mühürletin ve işyerine verin."""),
    ("Defteri ve sicil fişini teslim edin", "Staj Yönergesi md. 7", """Defteri tek PDF olarak, stajınızın sayfasındaki "Staj defteri" bağlantısından yükleyin. Son gün, stajı izleyen yarıyılın 30. günüdür; geciken defter kabul edilmez.
Sicil fişini işyeri doldurur. Fiş, işyerinin kapattığı zarfla fakülteye ulaşır; siz açmayın."""),
    ("Sonucu öğrenin", "Staj Yönergesi md. 7", """Komisyonun sonucu e-postayla bildirilir. Stajın bir bölümü reddedilirse yalnızca eksik günler için yeniden başvurursunuz. Sonuca beş iş günü içinde bölüm başkanlığına dilekçeyle itiraz edebilirsiniz."""),
]

SORULAR = [
    ("Toplam kaç gün staj yapmalıyım?", "El Kitabı", "Toplam 40 iş günü: 20'şer iş günlük iki staj."),
    ("Stajlarımı ne zaman yapmalıyım?", "El Kitabı", "En uygunu, Staj I'i 2. sınıftan, Staj II'yi 3. sınıftan sonraki yazdır. Koşulları sağlıyorsanız dönem içinde ya da 4. sınıftan sonra da yapabilirsiniz."),
    ("Hafta sonları ve resmî tatiller staj gününden sayılır mı?", "Staj Yönergesi md. 5", "Hayır. Resmî tatiller ve pazar günleri sayılmaz. İşyeri cumartesi çalışıyorsa ve komisyon uygun bulursa cumartesi sayılır. Arife ve 28 Ekim gibi yarım günler sayılır.\nFormda başlangıç tarihini yazınca bitiş tarihini sistem hesaplar."),
    ("Dönem içinde staj yapabilir miyim?", "El Kitabı", "Evet, haftada en az üç gün çalışacaksanız. O günlerde devam zorunluluğu olan dersiniz ya da sınavınız olmamalı."),
    ("Yaz öğretimi alıyorum, staj yapabilir miyim?", "Staj Yönergesi md. 6", "Yaz öğretiminin dersleri ve sınavları sürerken staj yapılamaz. Tarihlerinizi yaz öğretiminin dışında seçin."),
    ("Yalnızca stajım kaldı, yaz dışında yapabilir miyim?", "El Kitabı", "Bütün derslerini geçmiş ve yalnızca stajı kalmış öğrenciler yıl boyunca staj yapabilir. Durumunuzu komisyona yazın."),
    ("Gönüllü staj yapabilir miyim?", "El Kitabı", "Bölümde gönüllü staj yoktur; yalnızca zorunlu staj yapılır."),
    ("Sigortamı kim yaptırıyor?", "", "Onaylanan başvurular SGK girişi için staj bürosuna gönderilir. Yurt dışı stajında SGK girişi yapılmaz; sigortanızı kendiniz yaptırırsınız."),
    ("Staj ücreti alacaksam ne yapmalıyım?", "", "Formda ücret alacağınızı ve firmanın devlet katkısı isteyip istemeyeceğini belirtin. Katkı istenecekse sistem EK-2'yi de hazırlar; işyerine imzalatıp yükleyin."),
    ("Onaylanan stajımda bir bilgi değişti, ne yapmalıyım?", "", "Onaydan sonra formu kendiniz değiştiremezsiniz. Komisyona yazın; düzeltme istenince form yeniden açılır."),
]

BELGELER = [
    ("Staj Yönergesi", "Stajın bütün kuralları. Başvurmadan önce okuyun.", "staj_yonergesi.pdf"),
    ("Staj zorunluluk yazısı", "Stajın zorunlu olduğunu gösterir; işyeri isterse verin.", "staj_zorunluluk_belgesi.pdf"),
    ("Staj sicil fişi", "İşyeri doldurur ve kapalı zarfla verir.", "staj_sicil_fisi.docx"),
    ("Staj defteri kapağı", "Defterin ilk sayfası.", "staj_defteri_kapak.docx"),
    ("Staj defteri sayfası", "Her staj günü için bir tane.", "staj_defteri_sayfa.docx"),
]
SAYFALAR = [
    ("Bölüm staj sayfası", "Duyurular ve açıklamalar.", "https://ceng.balikesir.edu.tr/staj"),
    ("Fakülte staj evrakları", "Formların güncel hâlleri.", "https://mf.balikesir.edu.tr/staj-evraklari"),
]


def ekle(bolum, kisi=None):
    ortak = {"bolum": bolum, "guncelleyen": kisi}
    for tur, kayitlar in ((Tur.REHBER, REHBER), (Tur.SSS, SORULAR)):
        for sira, (baslik, kaynak, metin) in enumerate(kayitlar, 1):
            Icerik.objects.create(tur=tur, baslik=baslik, kaynak=kaynak, metin=metin, sira=sira * 10, **ortak)
    for sira, (ad, aciklama, dosya) in enumerate(BELGELER, 1):
        kayit = Icerik(tur=Tur.BELGE, baslik=ad, metin=aciklama, sira=sira * 10, **ortak)
        kayit.dosya.save(dosya, ContentFile((settings.BASE_DIR / "belgeler" / dosya).read_bytes()))
    for sira, (ad, aciklama, adres) in enumerate(SAYFALAR, len(BELGELER) + 1):
        Icerik.objects.create(tur=Tur.BELGE, baslik=ad, metin=aciklama, baglanti=adres, sira=sira * 10, **ortak)
