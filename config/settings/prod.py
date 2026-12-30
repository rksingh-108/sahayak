"""Production settings: PostgreSQL from DATABASE_URL, WhiteNoise static files, HTTPS cookies."""
import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False

if not os.environ.get("SECRET_KEY"):
    raise ImproperlyConfigured("SECRET_KEY environment variable is required in production.")

if not os.environ.get("DATABASE_URL"):
    raise ImproperlyConfigured("DATABASE_URL environment variable is required in production.")

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "")  # noqa: F405
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("ALLOWED_HOSTS environment variable is required in production.")

# Trust https://<host> for CSRF (Render gives an onrender.com host) plus any extra origins.
CSRF_TRUSTED_ORIGINS = sorted(
    {f"https://{host}" for host in ALLOWED_HOSTS if host not in ("localhost", "127.0.0.1")}
    | set(env_list("CSRF_TRUSTED_ORIGINS", ""))  # noqa: F405
)

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# If SMTP is not configured, drop emails quietly instead of erroring on user actions.
if not EMAIL_HOST:  # noqa: F405
    EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"
