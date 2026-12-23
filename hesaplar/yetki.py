from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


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
