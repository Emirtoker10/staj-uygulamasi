from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from hesaplar.models import Bolum, Kullanici

Rol = Kullanici.Rol


class Command(BaseCommand):
    help = "Her rolden uydurma kullanıcı ekler (yalnızca geliştirmede)."

    def handle(self, *args, **secenekler):
        if not (settings.DEBUG or settings.DEMO):
            raise CommandError("Örnek veri canlı ortamda yüklenmez.")
        bolum = Bolum.objects.get(ogrenci_no_kodu="13709")
        self.ekle("yonetici", "Yönetici", "Örnek", rol=Rol.YONETICI)
        self.ekle("komisyon", "Kerem", "Komisyon", rol=Rol.KOMISYON, bolum=bolum)
        danisman = self.ekle("danisman", "Derya", "Danışman", rol=Rol.DANISMAN, bolum=bolum)
        for no, ad, soyad, d in [("202313709901", "Deniz", "Örnek", danisman),
                                 ("202313709902", "Ege", "Çağlı", danisman),
                                 ("202413709903", "Lina", "Örnek", None)]:
            self.ekle(no, ad, soyad, ogrenci_no=no, bolum=bolum, danisman=d,
                      email=f"{no}@{settings.OGRENCI_EPOSTA_ALANI}")
        self.stdout.write("Örnek kullanıcılar (giriş kodu sunucunun terminalinde görünür):")
        for k in Kullanici.objects.order_by("pk"):
            self.stdout.write(f"  {k.get_rol_display():22} {k.email}")

    def ekle(self, username, ad, soyad, **alanlar):
        k, yeni = Kullanici.objects.get_or_create(username=username, defaults={
            "first_name": ad, "last_name": soyad, "email": f"{username}@example.com", **alanlar})
        if yeni:
            k.set_unusable_password()
            k.save()
        return k
