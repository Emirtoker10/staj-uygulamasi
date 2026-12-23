"""Sentetik EK-1 belgelerinin içeriği ve beklenen denetim sonuçları.

Bütün kişiler, firmalar, numaralar ve adresler uydurmadır.
`yanlis` sözlüğünde olmayan her madde "dogru" beklenir.
`not` sözlüğü, doğru olduğu hâlde kolayca yanlış sanılabilecek maddeleri açıklar.
"""

MADDELER = {
    0: "Belge türü", 1: "Öğrenci numarası", 2: "Ad soyad", 3: "TC kimlik numarası",
    4: "E-posta ve telefon", 5: "Firma adı", 6: "Faaliyet alanı", 7: "Firma telefonu",
    8: "Firma e-postası", 9: "Çalışan sayısı", 10: "Mühendis sayısı", 11: "Yurt dışı stajı",
    12: "Staj tarihleri", 13: "Cumartesi", 14: "Ücret", 15: "Yetkili ad soyad",
    16: "Görev unvanı", 17: "Yetkili e-postası", 18: "Yetkili telefonu", 19: "Kaşe",
    20: "Yetkili imzası", 21: "Onay tarihi ve teslim", 22: "Öğrenci imzası",
    25: "Form başlık kutusu", 26: "Staj tarihlerinin uygunluğu",
}


def tc(ilk9):
    """Kontrol hanelerini hesaplayarak biçimce geçerli, uydurma numara üretir."""
    h = [int(c) for c in str(ilk9)]
    h.append((sum(h[0::2]) * 7 - sum(h[1::2])) % 10)
    h.append(sum(h) % 10)
    return "".join(map(str, h))


def _belge(no, baslik, **k):
    alanlar = {
        "tc": tc(100000010 + no) + " / T.C.",
        "ad": "Deniz Örnek",
        "dogum": "15.04.2004",
        "ogrno": f"2023137090{no:02d}",
        "onceki": "Yok",
        "iletisim": f"ogrenci{no:02d}@example.com / 0555 000 00 {no:02d}",
        "firma": "Örnek Yazılım Ltd. Şti.",
        "faaliyet": "Yazılım geliştirme",
        "ftel": f"0266 200 00 {no:02d}",
        "faks": "",
        "feposta": "bilgi@ornekyazilim.example",
        "calisan": "45",
        "muhendis": "6 (Bilgisayar Mühendisi)",
        "yurtdisi": "H",
        "bas": "03.08.2026",
        "bit": "28.08.2026",
        "tur": "Staj-I / 20 iş günü",
        "cumartesi": "H",
        "ucret": "H",
        "yad": "Kerem Deneme",
        "yunvan": "Yazılım Müdürü",
        "yeposta": "kerem@ornekyazilim.example",
        "ytel": f"0555 000 01 {no:02d}",
        "onay_tarihi": "10.07.2026",
    }
    alanlar.update(k.pop("alanlar", {}))
    varsayilan = {
        "taban": "guncel", "yazi": "bilgisayar", "yukleme": "13.07.2026",
        "kase": ["ÖRNEK YAZILIM LTD. ŞTİ.", "Çınar Mah. Deneme Sok. No:1 Balıkesir"],
        "kase_bicim": "firma", "firma_kasesi": None,
        "yetkili_imza": "islak", "ogrenci_imza": "islak", "kase_tur": "islak",
        "tarama": "temiz", "baslik_ek": None, "yanlis": {}, "not": {},
    }
    varsayilan.update(k)
    return {"kod": f"B{no:02d}", "no": no, "baslik": baslik, "alanlar": alanlar, **varsayilan}


BELGELER = [
    _belge(1, "Bilgisayarla doldurulmuş, temiz tarama, sorunsuz"),

    _belge(2, "Elle doldurulmuş, ilk sürüm form, cumartesi çalışılıyor", taban="ilk", yazi="el1",
           yukleme="09.07.2026",
           alanlar={"ad": "Ege Çağlı", "cumartesi": "E", "bit": "25.08.2026", "onay_tarihi": "08.07.2026"},
           **{"not": {25: "İlk sürümde Revizyon No 00, Revizyon Tarihi boş; geçerli sürüm.",
                      26: "Cumartesi dahil 03.08–25.08.2026 tam 20 iş günü."}}),

    _belge(3, "Eksik alanlar", yukleme="10.07.2026",
           alanlar={"iletisim": "ogrenci03@example.com", "yurtdisi": "", "ucret": "—",
                    "feposta": "", "ytel": "", "onay_tarihi": "09.07.2026"},
           yanlis={4: "Öğrenci telefonu yazılmamış.", 8: "Alan boş, kaşede e-posta yok.",
                   11: "Alan boş.", 14: "Yalnızca '—' yazılmış, boş sayılır.",
                   18: "Alan boş, kaşede telefon yok."}),

    _belge(4, "Biçim hataları", yukleme="13.07.2026",
           alanlar={"ogrno": "201213709045", "ad": "Deniz Y.", "tc": "10000001499 / T.C.",
                    "ftel": "612 1400", "muhendis": "18", "yeposta": "kerem@ornekyazilim",
                    "onay_tarihi": "13.07.2026"},
           yanlis={1: "Giriş yılı 2012; bölüm 2015'te öğrenci almaya başladı.",
                   2: "Soyadı tek harf ve nokta ile yazılmış.", 3: "Kontrol haneleri tutmuyor.",
                   7: "7 haneli kısa numara, 444 ile başlamıyor.", 10: "Mühendislik alanı belirtilmemiş.",
                   17: "Alan adında nokta yok."},
           **{"not": {21: "15 Temmuz sayılmadan, yükleme ile staj başlangıcı arası tam 20 gün; sınır değer doğru."}}),

    _belge(5, "Tarih hataları", yukleme="10.07.2026",
           alanlar={"bas": "20.07.2026", "bit": "21.08.2026", "onay_tarihi": "09.07.2026"},
           yanlis={21: "Belge staj başlangıcından yalnızca 10 gün önce yüklenmiş.",
                   26: "Tarihler arası 25 iş günü, formda 20 yazıyor."},
           **{"not": {12: "Tarihler biçimce doğru ve sıralı; sorun madde 26'da."}}),

    _belge(6, "Kaşe ve imzalar resim olarak yapıştırılmış", yukleme="12.07.2026",
           kase_tur="resim", yetkili_imza="resim", ogrenci_imza="resim", tarama="dijital",
           yanlis={19: "Kaşe PDF'e ayrı resim olarak eklenmiş, dikdörtgen zemini görünüyor.",
                   20: "Yetkili imzası resim olarak eklenmiş.",
                   22: "Öğrenci imzası yeşil zeminli fotoğraf olarak eklenmiş."}),

    _belge(7, "Kötü tarama, firma telefonu ve e-postası yalnızca kaşede", tarama="kotu",
           yukleme="15.07.2026",
           firma_kasesi=["ÖRNEK YAZILIM LTD. ŞTİ.", "Tel: 0266 200 00 07", "bilgi@ornekyazilim.example"],
           alanlar={"ftel": "", "feposta": "", "bas": "10.08.2026", "bit": "04.09.2026",
                    "onay_tarihi": "14.07.2026"},
           **{"not": {7: "Alan boş ama firma bölümündeki kaşede telefon var (kaşe istisnası).",
                      8: "Alan boş ama firma bölümündeki kaşede e-posta var (kaşe istisnası).",
                      26: "30 Ağustos pazara denk geliyor; 20 iş günü."}}),

    _belge(8, "Kaşe, öğrenci imzası ve onay tarihi yok", yukleme="15.07.2026",
           kase_tur=None, ogrenci_imza=None,
           alanlar={"yeposta": "", "bas": "10.08.2026", "bit": "04.09.2026", "onay_tarihi": ""},
           yanlis={17: "Alan boş, kaşe de yok.", 19: "İmza/Kaşe kutusunda kaşe yok.",
                   21: "Onay tarihi yazılmamış.", 22: "Öğrenci imzası yok."},
           **{"not": {20: "Kaşe yok ama ıslak yetkili imzası var."}}),

    _belge(9, "Başlık kutusu değiştirilmiş, EK-1 ile Dönem İçi çelişiyor", taban="donem", yazi="el2",
           yukleme="15.07.2026", baslik_ek="14/07/2026",
           alanlar={"ad": "Lina Örnek", "tc": tc(990000009), "bas": "10.08.2026", "bit": "04.09.2026",
                    "onay_tarihi": "14.07.2026"},
           yanlis={0: "Sağ üstte EK-1, başlıkta Dönem İçi yazıyor.",
                   3: "Numara 99 ile başlıyor, uyruk yazılmamış.",
                   25: "Revizyon No 00 iken Revizyon Tarihi elle 14/07/2026 yazılmış."}),

    _belge(10, "Zor ama doğru alanlar, 15 Temmuz tuzağı", yazi="el1", yukleme="14.06.2027",
           kase=["Doç. Dr. Kerem DENEME", "Daire Başkanı"], kase_bicim="isim",
           alanlar={"ad": "Lina Örnek", "tc": tc(990000010) + " / Kırgız", "calisan": "elli",
                    "muhendis": "10 Elektronik, 20 Makine", "yurtdisi": "Hayır",
                    "bas": "5 Temmuz 2027", "bit": "30 Temmuz 2027", "yad": "Doç. Dr. Kerem Deneme",
                    "yunvan": "Daire Başkanı", "ytel": "Dahili 10116", "onay_tarihi": "11/06/2027"},
           yanlis={26: "15 Temmuz tatil olduğu için 19 iş günü."},
           **{"not": {3: "99 ile başlıyor ama uyruk yazılmış.", 9: "Sayı yazıyla yazılmış.",
                      12: "Ay yazıyla yazılmış, geçerli biçim.", 15: "Unvan kabul edilir.",
                      18: "Firma telefonu yazılı olduğu için dahili numara kabul edilir.",
                      19: "İsim kaşesi de geçerlidir."}}),

    _belge(11, "Boş ve anlamsız değerler, ters tarihler", yazi="el2",
           alanlar={"firma": "", "faaliyet": "yok", "calisan": "çok", "bit": "28.07.2026",
                    "cumartesi": "", "yad": "Kerem", "yunvan": "-"},
           yanlis={5: "Alan boş; kaşe firma adı alanına değil imza kutusuna basılmış.",
                   6: "'yok' yazılmış, boş sayılır.", 9: "'çok' bir sayı belirtmiyor.",
                   12: "Bitiş tarihi başlamadan önce.", 13: "Alan boş.",
                   15: "Yalnızca ad yazılmış, soyadı yok.", 16: "Yalnızca '-' yazılmış, boş sayılır.",
                   26: "Tarihler ters olduğu için 20 iş günü yok."}),

    _belge(12, "Telefonla çekilmiş fotoğraf, sorunsuz", tarama="telefon", yukleme="15.06.2027",
           alanlar={"ad": "Ege Çağlı", "bas": "05.07.2027", "bit": "02.08.2027", "cumartesi": "Hayır",
                    "ftel": "444 0 012", "onay_tarihi": "14-06-2027"},
           **{"not": {7: "444 ile başlayan 7 haneli numara geçerli.",
                      21: "Yükleme ile başlangıç arası tam 20 gün.",
                      26: "15 Temmuz düşülünce tam 20 iş günü."}}),
]
