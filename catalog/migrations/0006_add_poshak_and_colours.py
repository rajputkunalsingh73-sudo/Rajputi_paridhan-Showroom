from django.db import migrations

CATEGORIES = [("Poshak", "पोशाक", "poshak", 0), ("Dulhan Poshak", "दुल्हन पोशाक", "dulhan-poshak", 1), ("Cotton Jod", "कॉटन जोड़", "cotton-jod", 3)]
SIZES = ["XS", "S", "M", "L", "XL", "XXL", "Free size"]
COLOURS = {"Red": "#b3121f", "Maroon": "#6b0f1a", "Pink": "#d6447a", "Rani Pink": "#c2185b", "Orange": "#e2711d", "Yellow": "#e9b825", "Green": "#1f7a4a", "Blue": "#1f4e9c", "Purple": "#5b2a86", "Black": "#161616", "White": "#ffffff", "Golden": "#b8912f"}


def add(apps, schema_editor):
    Category, Size, Color = (apps.get_model("catalog", m) for m in ("Category", "Size", "Color"))
    for name, hindi, slug, position in CATEGORIES:
        if not Category.objects.filter(name=name).exists() and not Category.objects.filter(slug=slug).exists():
            Category.objects.create(name=name, name_hindi=hindi, slug=slug, position=position)
    for position, name in enumerate(SIZES):
        Size.objects.get_or_create(name=name, defaults={"position": position})
    for name, code in COLOURS.items():
        Color.objects.get_or_create(name=name, defaults={"hex_code": code})


class Migration(migrations.Migration):
    dependencies = [("catalog", "0005_embroidery_care_festive")]
    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
