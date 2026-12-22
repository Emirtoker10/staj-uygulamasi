from django.contrib.auth.models import AbstractUser


class Kullanici(AbstractUser):
    """Uygulamanın kullanıcısı. Rol ve bölüm Adım 5'te eklenecek.

    Django'da kullanıcı modelini sonradan değiştirmek zor olduğu için
    ilk migration'dan önce kendi modelimiz tanımlandı.
    """

    class Meta:
        verbose_name = "kullanıcı"
        verbose_name_plural = "kullanıcılar"
