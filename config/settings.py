import os
from pathlib import Path
from urllib.parse import urlparse

from django.core.exceptions import ImproperlyConfigured
import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "Falta DJANGO_SECRET_KEY. Defínala en .env; no la incluya en el código."
    )

DEBUG = os.getenv("DJANGO_DEBUG", "true").strip().lower() in {"1", "true", "yes"}
DJANGO_HTTPS_ENABLED = (
    os.getenv("DJANGO_HTTPS_ENABLED", "false").strip().lower()
    in {"1", "true", "yes", "on"}
)
if not DEBUG and not DJANGO_HTTPS_ENABLED:
    raise ImproperlyConfigured(
        "DJANGO_HTTPS_ENABLED debe estar habilitado cuando DJANGO_DEBUG=False."
    )

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1],testserver"
    ).split(",")
    if host.strip()
]

# Render publica el nombre de host del servicio en esta variable.
RENDER_EXTERNAL_HOSTNAME = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)
    CSRF_TRUSTED_ORIGINS = [f"https://{RENDER_EXTERNAL_HOSTNAME}"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.messages",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "consultas.apps.ConsultasConfig",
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
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Con DATABASE_URL (Render/PostgreSQL) se usa esa base; sin ella, SQLite local.
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if DATABASE_URL:
    DATABASES = {
        "default": dj_database_url.parse(DATABASE_URL, conn_max_age=600),
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

LANGUAGE_CODE = "es-co"
TIME_ZONE = "America/Bogota"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_FAILURE_VIEW = "consultas.views.csrf_failure"

AUTH0_DOMAIN = os.getenv("AUTH0_DOMAIN", "").strip()
AUTH0_CLIENT_ID = os.getenv("AUTH0_CLIENT_ID", "").strip()
AUTH0_CLIENT_SECRET = os.getenv("AUTH0_CLIENT_SECRET", "")

ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "").strip()
ENCRYPTION_OLD_KEYS = tuple(
    clave.strip()
    for clave in os.getenv("ENCRYPTION_OLD_KEYS", "").split(",")
    if clave.strip()
)
if DJANGO_HTTPS_ENABLED:
    # Detrás del proxy de Render el servidor recibe HTTP; sin esta cabecera
    # Django redirigiría en bucle y construiría URL http en vez de https.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = DJANGO_HTTPS_ENABLED
SECURE_HSTS_SECONDS = 31536000 if DJANGO_HTTPS_ENABLED else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
SESSION_COOKIE_SECURE = DJANGO_HTTPS_ENABLED
CSRF_COOKIE_SECURE = DJANGO_HTTPS_ENABLED

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
GEMINI_TIMEOUT_SECONDS = int(os.getenv("GEMINI_TIMEOUT_SECONDS", "30"))
# Minutos que se conserva una conversación sin actividad (por defecto 90 días).
CONVERSATION_TTL_MINUTES = int(os.getenv("CONVERSATION_TTL_MINUTES", "129600"))

PAYU_ENV = os.getenv("PAYU_ENV", "sandbox").strip().lower()
PAYU_MERCHANT_ID = os.getenv("PAYU_MERCHANT_ID", "").strip()
PAYU_ACCOUNT_ID = os.getenv("PAYU_ACCOUNT_ID", "").strip()
PAYU_API_KEY = os.getenv("PAYU_API_KEY", "").strip()
PAYU_CONFIRMATION_SECRET = (
    os.getenv("PAYU_CONFIRMATION_SECRET", "").strip() or PAYU_API_KEY
)
PAYU_RESPONSE_URL = os.getenv("PAYU_RESPONSE_URL", "").strip()
PAYU_CONFIRMATION_URL = os.getenv("PAYU_CONFIRMATION_URL", "").strip()
PAYU_PRODUCTION_URL = os.getenv("PAYU_PRODUCTION_URL", "").strip()

if PAYU_ENV not in {"sandbox", "production"}:
    raise ImproperlyConfigured("PAYU_ENV debe ser sandbox o production.")

# Pasarela de pago SIMULADA (solo desarrollo): no cobra dinero real.
PAYMENT_SIMULATOR_ENABLED = (
    os.getenv("PAYMENT_SIMULATOR_ENABLED", "false").strip().lower()
    in {"1", "true", "yes", "on"}
)
# Permite el simulador fuera de DEBUG solo para una demostración publicada
# (por ejemplo en Render). Debe activarse de forma explícita y aparte.
PAYMENT_SIMULATOR_ALLOW_IN_PRODUCTION = (
    os.getenv("PAYMENT_SIMULATOR_ALLOW_IN_PRODUCTION", "false").strip().lower()
    in {"1", "true", "yes", "on"}
)
if (
    PAYMENT_SIMULATOR_ENABLED
    and not DEBUG
    and not PAYMENT_SIMULATOR_ALLOW_IN_PRODUCTION
):
    raise ImproperlyConfigured(
        "PAYMENT_SIMULATOR_ENABLED solo puede usarse con DJANGO_DEBUG=True "
        "o con PAYMENT_SIMULATOR_ALLOW_IN_PRODUCTION=true (demostración)."
    )

if PAYU_ENV == "production":
    url_produccion = urlparse(PAYU_PRODUCTION_URL)
    if (
        not PAYU_PRODUCTION_URL
        or url_produccion.scheme != "https"
        or not url_produccion.netloc
    ):
        raise ImproperlyConfigured(
            "PAYU_PRODUCTION_URL debe ser una URL HTTPS explícita y verificada."
        )
