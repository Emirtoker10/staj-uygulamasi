"""EK-1 kural motoru: kararı kodla verilen 18 madde.

Kaynak: belgeler/denetim_kurallari.html. Veritabanına dokunmaz; değerler `Ayar` ile
gelir (bkz. ayar.py). Madde 0, 9, 10, 19, 20, 22 ve 25 burada denetlenmez.

Üç sonuç vardır: doğru, yanlış, emin değil ("hoca baksın"). Uyarılar sonucu değiştirmez.
"""
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum

AYLAR = ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran",
         "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık"]
GUNLER = "pazartesi|salı|çarşamba|perşembe|cuma|cumartesi|pazar"
# Adın başında noktasız da yazılabilen unvanlar. Noktalı kısaltmaların ("Bilg.", "Müh.") hepsi unvan sayılır.
UNVANLAR = {"prof", "doç", "dr", "yrd", "öğr", "gör", "arş", "uzm", "av", "müh", "mim", "op", "üyesi",
            "profesör", "doçent", "doktor", "öğretim", "görevlisi", "uzman", "müdür", "mühendis", "mühendisi",
            "bilgisayar", "genel", "avukat", "mimar", "sayın", "sn"}


class Durum(str, Enum):
    DOGRU = "dogru"
    EMIN_DEGIL = "emin_degil"
    YANLIS = "yanlis"


@dataclass(frozen=True)
class Donem:
    baslangic: date
    bitis: date
    bitis_kesin: bool = True
    yaz_ogretimi: tuple | None = None  # (ilk gün, son gün)
    basvuru_ilk: date | None = None
    basvuru_son: date | None = None


@dataclass(frozen=True)
class Ayar:
    bolum_kodu: str
    ilk_ogrenci_yili: int
    staj_gunu: int = 20
    en_az_gun_once: int = 20
    donemler: dict = field(default_factory=dict)  # yıl -> Donem
    tatiller: frozenset = frozenset()             # (yıl ya da None, ay, gün); yarım günler iş günüdür, burada yer almaz


@dataclass
class Alanlar:
    """Formda yazanlar, yazıldığı gibi. Kaşe alanları, o bölüme basılan kaşedeki metindir."""

    ogrenci_no: str = ""
    ad: str = ""
    tc: str = ""
    eposta: str = ""
    telefon: str = ""
    firma: str = ""
    faaliyet: str = ""
    firma_telefon: str = ""
    firma_eposta: str = ""
    yurt_disi: str = ""
    baslama: str = ""
    bitis: str = ""
    tur: str = ""
    cumartesi: str = ""
    ucret: str = ""
    yetkili_ad: str = ""
    yetkili_unvan: str = ""
    yetkili_eposta: str = ""
    yetkili_telefon: str = ""
    onay_tarihi: str = ""
    firma_kasesi: str = ""
    yetkili_kasesi: str = ""
    # Kâğıtta yok; başvuru ekranında sorulur.
    yaz_ogretimi_aliyor: bool | None = None
    donem_ici: bool = False
    calisma_gunleri: tuple = (0, 1, 2, 3, 4)  # 0 pazartesi; cumartesi ayrı sorulur
    baslama_gerekceli: bool = False  # haftanın ilk iş gününde başlamıyor ama nedeni yazılmış; komisyon karar verir


@dataclass
class Sonuc:
    durum: Durum
    gerekce: str = ""
    uyarilar: list = field(default_factory=list)


def _dogru(uyarilar=()):
    return Sonuc(Durum.DOGRU, "", list(uyarilar))


def _yanlis(gerekce):
    return Sonuc(Durum.YANLIS, gerekce)


def _emin_degil(gerekce):
    return Sonuc(Durum.EMIN_DEGIL, gerekce)


# --- Ortak tanımlar -------------------------------------------------------

def temizle(metin):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", metin or "")).strip()


def kucult(metin):
    return temizle(metin).replace("I", "ı").replace("İ", "i").lower()


def bos_mu(metin):
    return bool(re.fullmatch(r"[-–—\s]*|yok", kucult(metin)))


def sadelestir(metin):
    """Küçük harf ve Türkçe harfsiz yazım; 'Agustos' ile 'AĞUSTOS' aynı olsun diye."""
    return kucult(metin).translate(str.maketrans("çğıöşü", "cgiosu"))


def tarih_oku(metin):
    """Gün, ay, yıl sırasındaki gerçek bir tarihi okur; değilse None. Sondaki nokta ve gün adı atılır."""
    m = re.sub(rf"[ ,]+({GUNLER})$", "", kucult(metin)).rstrip(" .")
    m = sadelestir(m)
    aylar = [sadelestir(a) for a in AYLAR]
    if e := re.fullmatch(r"([0-9]{1,2}) ?[./–—-] ?([0-9]{1,2}) ?[./–—-] ?([0-9]{4})", m):
        gun, ay, yil = map(int, e.groups())
    elif (e := re.fullmatch(r"([0-9]{1,2})[ ./–—-]{1,3}([a-z]+)[ ./–—-]{1,3}([0-9]{4})", m)) and e[2] in aylar:
        gun, ay, yil = int(e[1]), aylar.index(e[2]) + 1, int(e[3])
    else:
        return None
    try:
        return date(yil, ay, gun)
    except ValueError:
        return None


def eposta_gecerli(metin):
    m = temizle(metin)
    yerel, at, alan = m.partition("@")
    parcalar = alan.split(".")
    return bool(at and yerel) and "@" not in alan and " " not in m and len(parcalar) >= 2 and all(parcalar)


_ARA = r"[ \t().–-]{0,2}"
_TELEFON = re.compile(
    rf"(?<![0-9])(?P<onek>(?:(?:\+|00)?90{_ARA})?(?:\(?0{_ARA})?)"
    rf"(?P<no>(?:[2-5][0-9]{{2}}|850)(?:{_ARA}[0-9]){{7}}|444(?:{_ARA}[0-9]){{4}})(?![0-9])"
)


def telefon_sadelestir(metin):
    """Ülke kodu ve işaretler atılmış numara; metnin tamamı bir telefon değilse None."""
    m = re.sub(r"[\s\-–().]", "", metin or "")
    e = re.fullmatch(r"(?:(?:\+|00)?90)?0?([2-5][0-9]{9}|850[0-9]{7}|444[0-9]{4})", m)
    return e[1] if e else None


def telefonlar(metin):
    """Alandaki geçerli numaralar. Birden fazla numara, etiket ve dahili eki olabilir."""
    if tek := telefon_sadelestir(metin):
        return [tek]
    return [re.sub(r"[^0-9]", "", e["no"]) for e in _TELEFON.finditer(metin or "")]


def kasedeki_telefon(kase):
    """Kaşede telefon var mı? Vergi ve sicil numarası ile yalnızca faks olarak yazılan numara sayılmaz."""
    son = 0
    for e in _TELEFON.finditer(kase or ""):
        etiket = sadelestir(re.split(r"[0-9]", kase[son:e.start()])[-1])
        son = e.end()
        if re.search(r"tel|gsm|cep", etiket):
            return True
        if re.search(r"faks|fax", etiket):
            continue
        # Alan kodunun başındaki 0 ya da +90, numaranın vergi numarası olmadığını gösterir.
        if e["onek"] or not re.search(r"vergi|\bv\.? ?d\b|\bv\.? ?k\.? ?n\b|sicil|mersis", etiket):
            return True
    return False


def kasedeki_eposta(kase):
    return any(eposta_gecerli(p.strip(".,;:()")) for p in (kase or "").split() if "@" in p)


def iletisim_ayir(metin):
    """'E-Posta Adresi /Telefon No' hücresini (e-posta, telefon) olarak ayırır."""
    m = re.sub(r"(@\S*?)[-–](?=\+?[0-9]{7})", r"\1 ", temizle(metin))  # a@b.com-0555...
    epostalar = re.findall(r"[^\s/,;|:]*@[^\s/,;|]*", m)
    for e in epostalar:
        m = m.replace(e, " ", 1)
    m = re.sub(r"\b(?:e-?posta|e-?mail|mail|telefon|tel|cep|gsm|no)\b[.:]*", " ", m, flags=re.IGNORECASE)
    return " ".join(epostalar), temizle(re.sub(r"[/,;|:]", " ", m))


def tam_sozcukler(metin):
    """Yalnızca harften oluşan, en az iki harfli sözcükler; başka bir şey varsa None."""
    sozcukler = temizle(metin).split()
    return sozcukler if all(s.isalpha() and len(s) >= 2 for s in sozcukler) else None


# --- İş günü --------------------------------------------------------------

def _listede(gun, gunler):
    return (gun.year, gun.month, gun.day) in gunler or (None, gun.month, gun.day) in gunler


HAFTA_ICI = (0, 1, 2, 3, 4)


def is_gunleri(baslama, bitis, cumartesi, ayar, gunler=HAFTA_ICI):
    """İki uç dahil iş günü sayısı."""
    calisilan = {*gunler, 5} if cumartesi else set(gunler)
    aralik = (baslama + timedelta(i) for i in range((bitis - baslama).days + 1))
    return sum(gun.weekday() in calisilan and not _listede(gun, ayar.tatiller) for gun in aralik)


def bitis_oner(baslama, cumartesi, ayar, gunler=HAFTA_ICI):
    """Stajın gün sayısına ulaştığı ilk gün."""
    for i in range(ayar.staj_gunu - 1, 366):
        gun = baslama + timedelta(i)
        if is_gunleri(baslama, gun, cumartesi, ayar, gunler) == ayar.staj_gunu:
            return gun
    return None


def kalan_gun(yukleme, baslama, ayar):
    """Yükleme ile başlangıç arasındaki gün sayısı. Hafta sonları sayılır, resmî tatiller sayılmaz."""
    return sum(not _listede(yukleme + timedelta(i), ayar.tatiller) for i in range((baslama - yukleme).days))


def son_yukleme(baslama, ayar):
    """Belgenin yüklenebileceği son gün."""
    gun = baslama - timedelta(ayar.en_az_gun_once)
    while kalan_gun(gun, baslama, ayar) < ayar.en_az_gun_once:
        gun -= timedelta(1)
    return gun


def baslama_gunu_sorunu(baslama, ayar, gunler=HAFTA_ICI):
    """Staj pazartesi başlar. Pazartesi tatilse ya da dönem içinde o gün çalışılmıyorsa haftanın ilk iş günü başlar."""
    haftanin_gunleri = (baslama + timedelta(g - baslama.weekday()) for g in sorted(gunler))
    if baslama == next((g for g in haftanin_gunleri if not _listede(g, ayar.tatiller)), None):
        return ""
    if tuple(sorted(gunler)) != HAFTA_ICI:
        return "Staj, haftanın seçtiğiniz ilk çalışma gününde başlamalı."
    return "Staj pazartesi günü başlamalı; pazartesi resmî tatilse o haftanın ilk iş günü başlar."


def en_erken_baslama(yukleme, ayar, gunler=HAFTA_ICI):
    """Bu gün yüklenen belgeyle stajın başlayabileceği ilk gün."""
    gun = yukleme + timedelta(ayar.en_az_gun_once)
    while kalan_gun(yukleme, gun, ayar) < ayar.en_az_gun_once or baslama_gunu_sorunu(gun, ayar, gunler):
        gun += timedelta(1)
    return gun


# --- Maddeler -------------------------------------------------------------

def madde_1(a, ayar, yukleme):
    no = temizle(a.ogrenci_no)
    if not re.fullmatch(r"[0-9]{12}", no):
        return _yanlis("Öğrenci numarası 12 rakamdan oluşmalı.")
    if no[4:9] != ayar.bolum_kodu:
        return _yanlis(f"Numaranın 5–9. haneleri {ayar.bolum_kodu} olmalı.")
    if not ayar.ilk_ogrenci_yili <= int(no[:4]) <= yukleme.year:
        return _yanlis(f"Giriş yılı {ayar.ilk_ogrenci_yili} ile {yukleme.year} arasında olmalı.")
    return _dogru()


def madde_2(a, ayar, yukleme):
    if bos_mu(a.ad):
        return _yanlis("Ad soyad yazılmamış.")
    sozcukler = tam_sozcukler(a.ad)
    if sozcukler is None:
        return _yanlis("Ad soyad yalnızca harften oluşmalı, her sözcük en az iki harf olmalı.")
    return _dogru() if len(sozcukler) >= 2 else _yanlis("Ad ve soyad birlikte yazılmalı.")


def madde_3(a, ayar, yukleme):
    e = re.match(r"([0-9]*)(.*)", temizle(a.tc))
    no, ek = e.groups()
    if len(no) != 11 or no[0] == "0" or re.search(r"[0-9]", ek):
        return _yanlis("TC kimlik numarası 11 rakamdan oluşmalı ve 0 ile başlamamalı.")
    h = [int(c) for c in no]
    if (sum(h[0:9:2]) * 7 - sum(h[1:8:2])) % 10 != h[9] or sum(h[:10]) % 10 != h[10]:
        return _yanlis("TC kimlik numarası geçerli değil; bir hanesi yanlış yazılmış olabilir.")
    uyruk = set(re.findall(r"[^\W\d_]+", kucult(ek))) - {"yok", "kimlik", "no", "numarası", "uyruk", "uyruğu"}
    if no.startswith("99") and not uyruk:
        return _yanlis("99 ile başlayan yabancı kimlik numarasının yanına uyruk yazılmalı.")
    return _dogru()


def madde_4(a, ayar, yukleme):
    hatalar = []
    if bos_mu(a.eposta):
        hatalar.append("Öğrencinin e-posta adresi yazılmamış.")
    elif not eposta_gecerli(a.eposta):
        hatalar.append("Öğrencinin e-posta adresi geçerli biçimde değil.")
    if bos_mu(a.telefon):
        hatalar.append("Öğrencinin telefonu yazılmamış.")
    else:
        if not any(len(no) == 10 and no[0] == "5" for no in telefonlar(a.telefon)):
            hatalar.append("Öğrencinin telefonu 5 ile başlayan 10 haneli bir cep numarası olmalı.")
    return _yanlis(" ".join(hatalar)) if hatalar else _dogru()


def _dolu(alan, ad):
    return lambda a, ayar, yukleme: _yanlis(f"{ad} yazılmamış.") if bos_mu(getattr(a, alan)) else _dogru()


def _e_h(alan, ad):
    def madde(a, ayar, yukleme):
        deger = getattr(a, alan)
        if bos_mu(deger):
            return _yanlis(f"{ad} alanı boş; E ya da H yazılmalı.")
        return _dogru() if evet_mi(deger) is not None else _yanlis(f"{ad} alanına E ya da H yazılmalı.")
    return madde


def evet_mi(metin):
    return {"e": True, "evet": True, "h": False, "hayir": False}.get(sadelestir(metin).rstrip("."))


def madde_7(a, ayar, yukleme):
    if bos_mu(a.firma_telefon):
        return _dogru() if kasedeki_telefon(a.firma_kasesi) else _yanlis("Firma telefonu yazılmamış, firma kaşesinde de yok.")
    if telefonlar(a.firma_telefon):
        return _dogru()
    return _yanlis("Firma telefonu alan koduyla 10 haneli ya da 444'lü bir numara olmalı; kısa ve dahili numara olmaz.")


def _eposta_ya_da_kase(alan, kase, ad):
    def madde(a, ayar, yukleme):
        if bos_mu(getattr(a, alan)):
            return _dogru() if kasedeki_eposta(getattr(a, kase)) else _yanlis(f"{ad} yazılmamış, kaşede de yok.")
        return _dogru() if eposta_gecerli(getattr(a, alan)) else _yanlis(f"{ad} geçerli biçimde değil.")
    return madde


def _ters_tarih(bas, bit, ayar):
    """Tek gün kalmış stajda başlama ve bitiş aynı gün olabilir."""
    return bas > bit or (bas == bit and ayar.staj_gunu > 1)


def madde_12(a, ayar, yukleme):
    hatalar = []
    for deger, ad in ((a.baslama, "başlama"), (a.bitis, "bitiş")):
        if bos_mu(deger):
            hatalar.append(f"Staj {ad} tarihi yazılmamış.")
        elif tarih_oku(deger) is None:
            hatalar.append(f"Staj {ad} tarihi gün, ay, yıl sırasında gerçek bir tarih olmalı (ör. 03.08.2026).")
    if not hatalar and _ters_tarih(tarih_oku(a.baslama), tarih_oku(a.bitis), ayar):
        hatalar.append("Başlama tarihi bitiş tarihinden önce olmalı.")
    return _yanlis(" ".join(hatalar)) if hatalar else _dogru()


def madde_15(a, ayar, yukleme):
    if bos_mu(a.yetkili_ad):
        return _yanlis("Yetkilinin adı soyadı yazılmamış.")
    metin = re.sub(r"\([^\W\d_][^()0-9]*\)", " ", a.yetkili_ad)  # "Kerem Deneme (Müdür)"
    parcalar = temizle(re.sub(r"\.(?=\S)", ". ", metin)).split()
    adlar = [p for p in parcalar if not re.fullmatch(r"[^\W\d_]{2,}\.", p)]
    while adlar and kucult(adlar[0]) in UNVANLAR:
        adlar.pop(0)
    for p in adlar:
        if not (p.isalpha() and len(p) >= 2 or re.fullmatch(r"[^\W\d_]\.", p)):
            return _yanlis("Yetkilinin adı yalnızca harften oluşmalı; unvan ve noktalı kısaltma olabilir.")
    if len(adlar) < 2 or adlar[-1].endswith("."):
        return _yanlis("Yetkilinin adı ve soyadı birlikte yazılmalı.")
    return _dogru()


def madde_18(a, ayar, yukleme):
    if bos_mu(a.yetkili_telefon):
        return _dogru() if kasedeki_telefon(a.yetkili_kasesi) else _yanlis("Yetkilinin telefonu yazılmamış, kaşede de yok.")
    if telefonlar(a.yetkili_telefon):
        return _dogru()
    e = re.fullmatch(r"([^0-9]*)[0-9]{2,6}([^0-9]*)", sadelestir(a.yetkili_telefon))
    dahili = e and set(re.findall(r"[a-z]+", " ".join(e.groups()))) <= {"dahili", "dah", "ic", "hat", "no"}
    if dahili and (telefonlar(a.firma_telefon) or kasedeki_telefon(a.firma_kasesi) or kasedeki_telefon(a.yetkili_kasesi)):
        return _dogru()
    if dahili:
        return _yanlis("Dahili numara, yalnızca firmanın telefonu da yazılıysa kabul edilir.")
    return _yanlis("Yetkilinin telefonu geçerli biçimde değil.")


def madde_21(a, ayar, yukleme):
    hatalar = []
    onay, baslama = tarih_oku(a.onay_tarihi), tarih_oku(a.baslama)
    if bos_mu(a.onay_tarihi):
        hatalar.append("Öğrenci onayının tarihi yazılmamış.")
    elif onay is None:
        hatalar.append("Öğrenci onayının tarihi geçerli biçimde değil.")
    elif onay > yukleme:
        hatalar.append("Onay tarihi, belgenin yüklendiği tarihten sonra.")
    if baslama and kalan_gun(yukleme, baslama, ayar) < ayar.en_az_gun_once:
        kalan = kalan_gun(yukleme, baslama, ayar) or (baslama - yukleme).days
        ne_zaman = f"başlangıçtan {kalan} gün önce" if kalan > 0 else "staj başladıktan sonra" if kalan < 0 else "stajın başladığı gün"
        hatalar.append(f"Belge {ne_zaman} yüklendi; resmî tatiller hariç en az {ayar.en_az_gun_once} gün önce yüklenmeliydi.")
    if hatalar:
        return _yanlis(" ".join(hatalar))
    return _dogru() if baslama else _emin_degil("Staj başlama tarihi okunamadığı için teslim süresi hesaplanamadı.")


def _yazan_gun(metin):
    """'Staj türü ve gün sayısı' alanındaki gün sayısı; bulunamazsa None."""
    m = kucult(metin)
    if e := re.search(r"gün sayısı\W*([0-9]+)", m) or re.search(r"([0-9]+) ?(?:iş ?)?gün(?! sayısı)", m):
        return int(e[1])
    if re.search(r"\byirmi\b(?!\W*(?:bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz)\b)", m):
        return 20
    # Tek haneliler ("Staj 1") ve yıllar gün sayısı değildir; ders kodu gün sayısından önce yazılır.
    sayilar = re.findall(r"(?<![0-9])[0-9]{2,3}(?![0-9])", m)
    return int(sayilar[-1]) if sayilar else None


def _sure_denetle(baslama, bitis, cumartesi, ayar, gunler):
    sayi = is_gunleri(baslama, bitis, cumartesi, ayar, gunler)
    hedef = ayar.staj_gunu
    if sayi == hedef:
        return Durum.DOGRU, ""
    if sayi == hedef + 1:
        return Durum.EMIN_DEGIL, f"Tarihler arasında {sayi} iş günü var, bir gün fazla; komisyon karar verir."
    return Durum.YANLIS, f"Tarihler arasında {sayi} iş günü var; {hedef} olmalı."


def madde_26(a, ayar, yukleme):
    bulgular, uyarilar = [], []
    yazan = _yazan_gun(a.tur)
    if yazan != ayar.staj_gunu:
        bulgular.append((Durum.YANLIS, f"Staj türü ve gün sayısı alanında {ayar.staj_gunu} gün yazmalı."))

    bas, bit = tarih_oku(a.baslama), tarih_oku(a.bitis)
    if not bas or not bit or _ters_tarih(bas, bit, ayar) or (bit - bas).days > 366:
        bulgular.append((Durum.YANLIS, "Staj tarihleri geçerli olmadığı için iş günü hesaplanamıyor."))
    else:
        cumartesi = evet_mi(a.cumartesi)
        gunler = a.calisma_gunleri if a.donem_ici else HAFTA_ICI
        if cumartesi is None:
            secenek = {_sure_denetle(bas, bit, c, ayar, gunler)[0] for c in (True, False)}
            bulgular.append(_sure_denetle(bas, bit, False, ayar, gunler) if len(secenek) == 1 else (
                Durum.EMIN_DEGIL, "Cumartesi çalışılıp çalışılmadığı belli olmadığı için iş günü sayısı kesin değil."))
        else:
            bulgular.append(_sure_denetle(bas, bit, cumartesi, ayar, gunler))
        if cumartesi:
            uyarilar.append("Cumartesi stajı komisyon onayına bağlıdır.")
        if not a.baslama_gerekceli and (sorun := baslama_gunu_sorunu(bas, ayar, gunler)):
            bulgular.append((Durum.YANLIS, sorun))

        donem = ayar.donemler.get(bas.year)
        if a.donem_ici:
            # Yönerge md. 6/1-c, ç
            if len(gunler) + bool(cumartesi) < 3:
                bulgular.append((Durum.YANLIS, "Dönem içi staj haftada en az üç gün olmalı."))
            if donem and donem.baslangic <= bas <= donem.bitis:
                bulgular.append((Durum.YANLIS, "Başlama tarihi yaz dönemine denk geliyor; staj dönemini yaz olarak seçin."))
            uyarilar.append("Dönem içi staj, ders ve sınav günlerine denk gelemez; ders programına komisyon bakar.")
        elif donem is None:
            bulgular.append((Durum.EMIN_DEGIL, f"{bas.year} yaz dönemi takvimi sisteme girilmemiş."))
        else:
            if bas < donem.baslangic:
                bulgular.append((Durum.YANLIS, f"Staj, bahar bütünleme sınavları bittikten sonra, en erken {donem.baslangic:%d.%m.%Y} günü başlayabilir."))
            if bit > donem.bitis:
                bulgular.append((Durum.YANLIS, f"Staj, güz yarıyılı başlamadan, en geç {donem.bitis:%d.%m.%Y} günü bitmeli.") if donem.bitis_kesin else
                                (Durum.EMIN_DEGIL, "Sonraki güz yarıyılının başlangıcı henüz belli değil; bitiş tarihine komisyon bakmalı."))
            if donem.yaz_ogretimi and bas <= donem.yaz_ogretimi[1] and bit >= donem.yaz_ogretimi[0]:
                aralik = "–".join(f"{g:%d.%m.%Y}" for g in donem.yaz_ogretimi)
                if a.yaz_ogretimi_aliyor:
                    bulgular.append((Durum.YANLIS, f"Yaz öğretimi alan öğrenci, yaz öğretimi sürerken ({aralik}) staj yapamaz."))
                elif a.yaz_ogretimi_aliyor is None:
                    uyarilar.append(f"Tarihler yaz öğretimiyle ({aralik}) çakışıyor; öğrenci yaz öğretimi alıyorsa staj yapamaz.")

    durumlar = [d for d, _ in bulgular]
    durum = next((d for d in (Durum.YANLIS, Durum.EMIN_DEGIL) if d in durumlar), Durum.DOGRU)
    return Sonuc(durum, " ".join(g for _, g in bulgular if g), uyarilar)


MADDELER = {
    1: ("Öğrenci numarası", madde_1),
    2: ("Ad soyad", madde_2),
    3: ("TC kimlik numarası", madde_3),
    4: ("E-posta ve telefon", madde_4),
    5: ("Firma adı", _dolu("firma", "Firma adı")),
    6: ("Faaliyet alanı", _dolu("faaliyet", "Faaliyet alanı")),
    7: ("Firma telefonu", madde_7),
    8: ("Firma e-postası", _eposta_ya_da_kase("firma_eposta", "firma_kasesi", "Firma e-postası")),
    11: ("Yurt dışı stajı", _e_h("yurt_disi", "Yurt dışı stajı")),
    12: ("Staj tarihleri", madde_12),
    13: ("Cumartesi", _e_h("cumartesi", "Cumartesi")),
    14: ("Ücret", _e_h("ucret", "Ücret")),
    15: ("Yetkili ad soyad", madde_15),
    16: ("Görev unvanı", _dolu("yetkili_unvan", "Yetkilinin görev unvanı")),
    17: ("Yetkili e-postası", _eposta_ya_da_kase("yetkili_eposta", "yetkili_kasesi", "Yetkilinin e-postası")),
    18: ("Yetkili telefonu", madde_18),
    21: ("Onay tarihi ve teslim", madde_21),
    26: ("Staj tarihlerinin uygunluğu", madde_26),
}


def denetle(alanlar, ayar, yukleme, maddeler=None):
    """{madde no: Sonuc} döndürür. `yukleme`, belgenin son yüklendiği gündür."""
    return {no: MADDELER[no][1](alanlar, ayar, yukleme) for no in (maddeler or MADDELER)}
