"""PyMuPDF aynı anda birden çok iş parçacığında kullanılamaz; bütün PDF işleri bu kilitle sırayla yapılır."""
from functools import wraps
from threading import RLock

KILIT = RLock()


def sirayla(islev):
    @wraps(islev)
    def ic(*args, **kwargs):
        with KILIT:
            return islev(*args, **kwargs)
    return ic
