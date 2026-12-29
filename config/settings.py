"""Configuracion de Django para De Taza en Taza (local + Vercel)."""
import os
import secrets
import sys
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _csv_env(name: str, default: str = "") -> list[str]:
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


IS_VERCEL = os.environ.get("VERCEL") == "1" or bool(os.environ.get("VERCEL_ENV"))
IS_TESTING = "test" in sys.argv
IS_COLLECTSTATIC = "collectstatic" in sys.argv
DEBUG = os.environ.get("DJANGO_DEBUG", "False" if IS_VERCEL else "True").lower() in {
    "1",
    "true",
    "yes",
}

_RAW_SECRET_KEY = (
    os.environ.get("SECRET_KEY") or os.environ.get("DJANGO_SECRET_KEY", "")
).strip()
HAS_CONFIGURED_SECRET_KEY = bool(_RAW_SECRET_KEY)

if _RAW_SECRET_KEY:
    SECRET_KEY = _RAW_SECRET_KEY
elif DEBUG or IS_TESTING or IS_COLLECTSTATIC:
    SECRET_KEY = "django-insecure-local-dev-only-detazaentaza-change-in-production"
else:
    # Clave efimera por instancia para que la landing publica arranque 200 OK antes de configurar env vars
    SECRET_KEY = secrets.token_urlsafe(50)

ALLOWED_HOSTS = _csv_env("ALLOWED_HOSTS", "127.0.0.1,localhost")
for host in (".detazaentaza.cl", ".vercel.app", "127.0.0.1", "localhost"):
    if host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(host)

CSRF_TRUSTED_ORIGINS = _csv_env(
    "CSRF_TRUSTED_ORIGINS",
    "https://*.vercel.app,http://127.0.0.1:8000,http://localhost:8000",
)
for origin in ("https://detazaentaza.cl", "https://*.detazaentaza.cl"):
    if origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(origin)

CLOUDINARY_URL = os.environ.get("CLOUDINARY_URL", "").strip()
USE_CLOUDINARY = bool(CLOUDINARY_URL) and not IS_TESTING

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "landing.apps.LandingConfig",
]

if USE_CLOUDINARY:
    INSTALLED_APPS += ["cloudinary_storage", "cloudinary"]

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
        "DIRS": [BASE_DIR / "templates"],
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

DATABASE_URL = (
    os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL", "")
).strip()
HAS_CONFIGURED_DATABASE = bool(DATABASE_URL)

if DATABASE_URL and not IS_TESTING:
    DATABASES = {
        "default": dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=600,
            conn_health_checks=True,
            ssl_require=DATABASE_URL.startswith(("postgres://", "postgresql://"))
            and "localhost" not in DATABASE_URL
            and "127.0.0.1" not in DATABASE_URL,
        )
    }
else:
    sqlite_path = Path("/tmp/detazaentaza.sqlite3") if IS_VERCEL else (BASE_DIR / "db.sqlite3")
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": sqlite_path,
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
    {"NAME": "landing.limites.SinEspacios"},
]

LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = Path("/tmp/media") if IS_VERCEL else (BASE_DIR / "media")

if USE_CLOUDINARY:
    import cloudinary

    cloudinary.config(cloudinary_url=CLOUDINARY_URL, secure=True)
    DEFAULT_FILE_BACKEND = "cloudinary_storage.storage.MediaCloudinaryStorage"
    CLOUDINARY_STORAGE = {"SECURE": True}
else:
    DEFAULT_FILE_BACKEND = "django.core.files.storage.FileSystemStorage"

STATICFILES_BACKEND = (
    "django.contrib.staticfiles.storage.StaticFilesStorage"
    if (DEBUG or IS_TESTING)
    else "whitenoise.storage.CompressedManifestStaticFilesStorage"
)

STORAGES = {
    "default": {"BACKEND": DEFAULT_FILE_BACKEND},
    "staticfiles": {"BACKEND": STATICFILES_BACKEND},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Correo (Gmail con "contraseña de aplicación"). Sin estas variables no se envía nada.
EMAIL_HOST = os.environ.get("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "").strip()
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "").replace(" ", "")
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = f"De Taza en Taza <{EMAIL_HOST_USER}>"
CORREO_ACTIVO = bool(EMAIL_HOST_USER and EMAIL_HOST_PASSWORD)
# Clave para la tarea diaria que envía la encuesta de café (Vercel Cron).
CRON_SECRET = os.environ.get("CRON_SECRET", "").strip()
SITE_URL = os.environ.get("SITE_URL", "https://www.detazaentaza.cl").rstrip("/")

# Formulario vencido: volver a cargarlo en vez de mostrar la pantalla amarilla.
CSRF_FAILURE_VIEW = "landing.views.formulario_vencido"

LOGIN_URL = "landing:panel_login"
LOGIN_REDIRECT_URL = "landing:panel_dashboard"
LOGOUT_REDIRECT_URL = "landing:home"

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SESSION_COOKIE_HTTPONLY = True
if not DEBUG and not IS_TESTING:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = False
