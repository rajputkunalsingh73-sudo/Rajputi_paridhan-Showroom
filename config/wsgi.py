import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
application = get_wsgi_application()

# Demo mode on Vercel without DATABASE_URL: build the temporary database on start-up.
if os.environ.get("VERCEL") and not os.environ.get("DATABASE_URL", "").strip():
    from django.core.management import call_command
    try:
        call_command("migrate", interactive=False, verbosity=0)
        call_command("seed_categories", verbosity=0)
    except Exception as exc:  # never block the site from starting
        print("startup setup skipped:", exc)

# Shopkeeper login from Vercel's Environment Variables (no password is ever stored in the code).
_user = os.environ.get("SHOPKEEPER_USERNAME", "").strip()
_password = os.environ.get("SHOPKEEPER_PASSWORD", "")
if (os.environ.get("VERCEL") or os.environ.get("RENDER")) and _user and len(_password) >= 10:
    from django.core.management import call_command
    try:
        call_command("migrate", interactive=False, verbosity=0)  # a new database needs its tables first
        from catalog.models import Category
        if not Category.objects.exists():
            call_command("seed_categories", verbosity=0)
        from django.contrib.auth import get_user_model
        account, _ = get_user_model().objects.get_or_create(username=_user)
        if not (account.check_password(_password) and account.is_staff and account.is_active):
            account.set_password(_password)
            account.is_staff = account.is_active = True
            account.save()
    except Exception as exc:  # never block the site from starting
        print("shopkeeper setup skipped:", exc)

app = application  # Vercel looks for `app`
