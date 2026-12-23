"""Django settings. All secrets come from environment variables (or a local .env file)."""
import os
import sys
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env(path):
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env(BASE_DIR / ".env")


def env_bool(name, default=False):
    return os.environ.get(name, str(int(default))).strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


ON_VERCEL = any(os.environ.get(k) for k in ("VERCEL", "VERCEL_ENV", "VERCEL_URL", "VERCEL_REGION"))
ON_RENDER = bool(os.environ.get("RENDER"))
DEBUG = env_bool("DJANGO_DEBUG", not (ON_VERCEL or ON_RENDER))  # local run = debug on (plain http); Vercel = off
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "insecure-development-key-do-not-use-in-production"
    else:
        # No key is stored in the code and none is required in the environment.
        # Derive one from private deployment identifiers when available (stable across
        # restarts); otherwise use a random key for this process.
        import hashlib
        import secrets as _secrets
        _seed = "".join(os.environ.get(k, "") for k in ("VERCEL_PROJECT_ID", "VERCEL_ORG_ID", "VERCEL_DEPLOYMENT_ID"))
        SECRET_KEY = (hashlib.sha256(("rjp-" + _seed).encode()).hexdigest() * 2
                      if _seed else _secrets.token_urlsafe(64))

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
BEHIND_PROXY = env_bool("DJANGO_BEHIND_PROXY", ON_VERCEL or ON_RENDER)  # Vercel terminates HTTPS and sets X-Forwarded-Proto
if ON_VERCEL:
    ALLOWED_HOSTS += [".vercel.app"]
    CSRF_TRUSTED_ORIGINS += ["https://*.vercel.app"]
_render_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")  # set by Render itself
if _render_host:
    ALLOWED_HOSTS += [_render_host]
    CSRF_TRUSTED_ORIGINS += [f"https://{_render_host}"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    "core",
    "catalog",
    "cart",
    "accounts",
    "orders",
    "payments",
    "dashboard",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.SecurityHeadersMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.shop",
                "cart.context_processors.cart",
                "accounts.context_processors.wishlist",
                "dashboard.context.nav_badges",
            ],
        },
    },
]

_database_url = os.environ.get("DATABASE_URL", "").strip()  # an empty value means "use SQLite"
if _database_url:
    DATABASES = {"default": dj_database_url.parse(_database_url, conn_max_age=60)}
elif ON_VERCEL:
    # Temporary demo database (Vercel's disk is read-only except /tmp, and /tmp is wiped often).
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": "/tmp/db.sqlite3"}}
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:profile"
LOGOUT_REDIRECT_URL = "core:home"

LANGUAGE_CODE = "en-in"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = Path(os.environ.get("DJANGO_MEDIA_ROOT", BASE_DIR / "media"))
_static_backend = "django.contrib.staticfiles.storage.StaticFilesStorage"
if not DEBUG:
    # Vercel: no manifest, so a missing/ignored staticfiles/ folder can never cause a 500 error.
    _static_backend = ("whitenoise.storage.CompressedStaticFilesStorage" if ON_VERCEL
                       else "whitenoise.storage.CompressedManifestStaticFilesStorage")
STORAGES = {
    # with a real database, photos live in it (the host's disk is wiped on every restart)
    "default": {"BACKEND": "core.storage.DatabaseStorage" if _database_url
                else "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": _static_backend},
}
WHITENOISE_USE_FINDERS = ON_VERCEL  # fall back to the source static/ folder if staticfiles/ is missing

WHITENOISE_MAX_AGE = 60 * 60 * 24 * 7  # browser cache for unhashed files such as the scroll frames

# Uploads: reject oversized request bodies early (images are further validated in catalog/images.py).
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FILES = 120  # a 360° view can be up to 72 photos plus product photos

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# Security
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin-allow-popups"  # Razorpay checkout opens a popup
if BEHIND_PROXY:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# The built-in dev server only speaks plain HTTP, so never force HTTPS under `runserver`,
# even if DJANGO_DEBUG=0 is left over in the shell or in .env.
RUNSERVER = sys.argv[1:2] == ["runserver"] and not ON_VERCEL
if not DEBUG and not RUNSERVER:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = False  # enable only after confirming HTTPS works on all subdomains

# Razorpay: card data never touches this server; Razorpay Checkout handles it.
RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "")
RAZORPAY_WEBHOOK_SECRET = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "")
RAZORPAY_ENABLED = bool(RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
TEST_RUNNER = "config.test_runner.TempMediaRunner"
