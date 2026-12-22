from django.db import migrations, models
from django.utils.text import slugify


def add_festive_category(apps, schema_editor):
    """Additive only: adds the Festive Wear collection if the shop does not have one yet."""
    Category = apps.get_model("catalog", "Category")
    manager = Category.objects.using(schema_editor.connection.alias)
    if manager.filter(name__iexact="Festive Wear").exists():
        return
    slug, n = "festive-wear", 2
    while manager.filter(slug=slug).exists():
        slug = f"festive-wear-{n}"
        n += 1
    manager.create(name="Festive Wear", name_hindi="त्योहार पोशाक", slug=slug, position=40, is_active=True)


class Migration(migrations.Migration):
    dependencies = [("catalog", "0004_seed_hindi_apparel_categories")]

    operations = [
        migrations.AddField(model_name="product", name="embroidery", field=models.CharField(blank=True, help_text="e.g. Zari and gota patti work on the border", max_length=200)),
        migrations.AddField(model_name="product", name="care_instructions", field=models.CharField(blank=True, help_text="e.g. Dry clean only", max_length=300)),
        migrations.RunPython(add_festive_category, migrations.RunPython.noop),
    ]
