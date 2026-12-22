from django.core.management.base import BaseCommand

from catalog.models import Category, Color, Size
from core.models import ShopProfile

CATEGORIES = [
    ("Rajputi Poshak", "राजपूती पोशाक"), ("Dulhan Poshak", "दुल्हन पोशाक"), ("Cotton Suit", "कॉटन सूट"),
    ("Cotton Jod", "कॉटन जोड़"), ("Odhni", "ओढ़नी"), ("Sarees", "साड़ियाँ"),
    ("Dress Materials", "ड्रेस मटेरियल"), ("Traditional Fabrics", "पारंपरिक कपड़े"),
    ("Festive Wear", "त्योहार पोशाक"),
]
SIZES = ["XS", "S", "M", "L", "XL", "XXL", "Free size"]


class Command(BaseCommand):
    help = "Create the starter categories (Rajputi Poshak, Dulhan Poshak, Cotton Suit, Cotton Jod, Odhni and more), common sizes and the shop settings row. Safe to run repeatedly. Creates no products."

    def handle(self, *args, **options):
        for position, (name, hindi) in enumerate(CATEGORIES):
            Category.objects.get_or_create(name=name, defaults={"position": position, "name_hindi": hindi})
        for position, name in enumerate(SIZES):
            Size.objects.get_or_create(name=name, defaults={"position": position})
        ShopProfile.load()
        self.stdout.write(self.style.SUCCESS("Starter categories, sizes and shop settings are ready."))
