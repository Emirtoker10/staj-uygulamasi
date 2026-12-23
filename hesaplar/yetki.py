from functools import wraps

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def demo_mu(istek):
    """Şablonlara, sayfanın demo ortamında olup olmadığını söyler."""
    return {"demo": settings.DEMO}


def rol_gerekli(*roller):
    """Giriş yapmamış kullanıcıyı girişe yollar, rolü uymayana 403 verir."""
    def sar(gorunum):
        @login_required
        @wraps(gorunum)
        def ic(istek, *args, **kwargs):
            if istek.user.rol not in roller:
                raise PermissionDenied
            return gorunum(istek, *args, **kwargs)
        return ic
    return sar
