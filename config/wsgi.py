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

app = application  # Vercel looks for `app`
