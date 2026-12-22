from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand

from catalog.models import Category, Color, Product, ProductImage, Size

DEMO_TAG = "(sample)"
STILLS = ["ch-front", "ch-left", "ch-right", "ch-rear"]


class Command(BaseCommand):
    help = "DEVELOPMENT ONLY: add clearly labelled sample products so you can see the storefront filled. Use --remove to delete them."

    def add_arguments(self, parser):
        parser.add_argument("--remove", action="store_true")

    def handle(self, *args, **options):
        if options["remove"]:
            count = 0
            for product in Product.objects.filter(name__endswith=DEMO_TAG, order_items=None):
                for image in list(product.images.all()):
                    image.delete()
                product.delete()
                count += 1
            self.stdout.write(f"Removed {count} sample product(s).")
            return
        from django.core.management import call_command

        call_command("seed_categories")
        sizes = list(Size.objects.all()[:5])
        colors = [Color.objects.get_or_create(name=n, defaults={"hex_code": h})[0] for n, h in [("Maroon", "#5b1224"), ("Gold", "#b3894a"), ("Cream", "#f1e6cf")]]
        static_dir = Path(settings.BASE_DIR) / "static" / "showroom" / "images"
        categories = list(Category.objects.all())
        for i in range(8):
            category = categories[i % len(categories)]
            product, created = Product.objects.get_or_create(
                sku=f"SAMPLE-{i + 1:03d}",
                defaults=dict(name=f"{category.name} sample {i + 1} {DEMO_TAG}", category=category, price=Decimal(1500 + i * 350),
                              original_price=Decimal(1800 + i * 400) if i % 2 == 0 else None, stock=(0 if i == 6 else 2 if i == 3 else 8),
                              description="Sample product for previewing the layout. Replace it from the shopkeeper dashboard.",
                              fabric_details="Sample fabric details", is_featured=i < 6),
            )
            if created:
                product.sizes.set(sizes[:3] if i % 2 else [])
                product.colors.set(colors[: 1 + i % 3])
                for still in (STILLS[i % 4], STILLS[(i + 1) % 4]):
                    with open(static_dir / f"{still}.webp", "rb") as handle:
                        upload = File(handle, name=f"{still}.webp")
                        upload.size = Path(static_dir / f"{still}.webp").stat().st_size
                        ProductImage.add_from_upload(product, upload)
        self.stdout.write(self.style.WARNING("Sample products added. Remove them with: python manage.py seed_demo --remove"))
