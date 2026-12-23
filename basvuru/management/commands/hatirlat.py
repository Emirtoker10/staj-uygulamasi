from django.core.management.base import BaseCommand

from basvuru.bildirim import sigorta_hatirlat


class Command(BaseCommand):
    help = "Stajına en çok 3 gün kalan öğrencilere e-Devlet sigorta kontrolünü hatırlatır. Her gün çalıştırılabilir."

    def handle(self, *args, **secenekler):
        sayi = sigorta_hatirlat()
        if sayi or secenekler["verbosity"] > 1:
            self.stdout.write(f"{sayi} hatırlatma hazırlandı.")
