from django.db import migrations
from django.utils.text import slugify


CATEGORIES = [
    ("Suit", "सूट", 10),
    ("Saree", "साड़ी", 20),
    ("Odhni", "ओढ़नी", 30),
]


def seed_apparel_categories(apps, schema_editor):
    Category = apps.get_model("catalog", "Category")
    database = schema_editor.connection.alias
    manager = Category.objects.using(database)

    for name, name_hindi, position in CATEGORIES:
        category = manager.filter(name=name).first()
        if category:
            if not category.name_hindi:
                category.name_hindi = name_hindi
                category.save(using=database, update_fields=["name_hindi"])
            continue

        base_slug = slugify(name)[:110] or "category"
        slug = base_slug
        suffix = 2
        while manager.filter(slug=slug).exists():
            slug = f"{base_slug}-{suffix}"
            suffix += 1

        manager.create(
            name=name,
            name_hindi=name_hindi,
            slug=slug,
            position=position,
            is_active=True,
        )


def noop_reverse(apps, schema_editor):
    # Keep categories intact if this migration is reversed; staff may already use them.
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0003_product_spin_count_product360frame"),
    ]

    operations = [
        migrations.RunPython(seed_apparel_categories, noop_reverse),
    ]
