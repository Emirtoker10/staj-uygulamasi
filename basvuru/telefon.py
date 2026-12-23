"""Numaranın kullanımdaki bir numara aralığında olup olmadığına bakar (Google'ın numara planı verisi).

Hattın açık ya da o kişiye ait olduğu buradan anlaşılamaz; bunun için aramak ya da SMS göndermek gerekir.
"""
import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberType

from denetim.motor import telefonlar

CEP = (PhoneNumberType.MOBILE, PhoneNumberType.FIXED_LINE_OR_MOBILE)


def _gercek_mi(no, bolge="TR"):
    try:
        n = phonenumbers.parse(no, bolge)
    except NumberParseException:
        return None
    son = str(n.national_number)[-7:]
    uydurma = len(set(son)) == 1 or son in "01234567890" or son in "09876543210"
    return n if phonenumbers.is_valid_number(n) and not uydurma else None


def yurt_disi_telefonu_mu(metin):
    """Ülke koduyla yazılmış, başka bir ülkeye ait geçerli numara."""
    n = _gercek_mi(metin, None) if metin.strip().startswith("+") else None
    return bool(n) and n.country_code != 90


def telefon_sorunu(metin, cep=False):
    """Sorunu, numara gerçek olabilecek gibiyse None döndürür."""
    numaralar = telefonlar(metin)
    if not numaralar:
        return "Alan koduyla tam numara yazın; dahili numara tek başına yetmez."
    for no in numaralar:
        n = _gercek_mi(no)
        if n is None:
            return f"{no} gerçek bir telefon numarası değil; alan kodunu ve rakamları kontrol edin."
        if cep and phonenumbers.number_type(n) not in CEP:
            return "Bir cep telefonu numarası yazın."
    return None
