import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env(key, default=""):
    return os.environ.get(key, default)


def env_bool(key, default=False):
    return str(os.environ.get(key, default)).strip().lower() in ("1", "true", "yes", "on")


def env_int(key, default):
    try:
        return int(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-insecure-change-me")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = [h.strip() for h in env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,.trycloudflare.com").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in env("CSRF_TRUSTED_ORIGINS", "https://*.trycloudflare.com,https://*.onrender.com").split(",") if o.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "clinic",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

if env("DB_NAME"):
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME"),
        "USER": env("DB_USER", "postgres"),
        "PASSWORD": env("DB_PASSWORD"),
        "HOST": env("DB_HOST", "127.0.0.1"),
        "PORT": env("DB_PORT", "5432"),
    }}
else:  # quick local fallback only; row-level locking needs PostgreSQL
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

TIME_ZONE = env("TIME_ZONE", "Asia/Kolkata")
USE_TZ = True
LANGUAGE_CODE = "en-us"
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.TokenAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAdminUser"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
}

CORS_ALLOWED_ORIGINS = [o.strip() for o in env("CORS_ALLOWED_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

# ---- Celery ----
CELERY_BROKER_URL = env("REDIS_URL", "redis://127.0.0.1:6379/0")
CELERY_RESULT_BACKEND = None
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)
CELERY_TASK_EAGER_PROPAGATES = False
CELERY_TIMEZONE = TIME_ZONE
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

# ---- Agent API (Kipps API Functions -> our backend) ----
AGENT_API_KEY = env("AGENT_API_KEY")

# ---- Kipps (nothing here is assumed; all values come from your account) ----
KIPPS_BASE_URL = env("KIPPS_BASE_URL").rstrip("/")
KIPPS_API_KEY = env("KIPPS_API_KEY")
KIPPS_AUTH_PREFIX = env("KIPPS_AUTH_PREFIX")
KIPPS_WHATSAPP_AGENT_UUID = env("KIPPS_WHATSAPP_AGENT_UUID")
KIPPS_WORKFLOW_CAMPAIGN_UUID = env("KIPPS_WORKFLOW_CAMPAIGN_UUID")
KIPPS_PHONE_STYLE = env("KIPPS_PHONE_STYLE", "digits")
KIPPS_TIMEOUT_SECONDS = 15
# Kipps custom-field keys used on the contact. "Stage" is a custom field because the API spec has no stage endpoint.
KIPPS_FIELD_STAGE = env("KIPPS_FIELD_STAGE", "Stage")
KIPPS_FIELD_NEXT_APPT = env("KIPPS_FIELD_NEXT_APPT", "Next Appointment")
KIPPS_FIELD_DOCTOR = env("KIPPS_FIELD_DOCTOR", "Doctor")
KIPPS_FIELD_APPT_STATUS = env("KIPPS_FIELD_APPT_STATUS", "Appointment Status")

# ---- Business rules ----
OFFER_TTL_MINUTES = env_int("OFFER_TTL_MINUTES", 15)
WAITLIST_OFFER_FANOUT = env_int("WAITLIST_OFFER_FANOUT", 2)
REMINDER_HOURS_BEFORE = env_int("REMINDER_HOURS_BEFORE", 24)
UNCONFIRMED_ESCALATE_AFTER_HOURS = env_int("UNCONFIRMED_ESCALATE_AFTER_HOURS", 6)
MIN_BOOKING_LEAD_MINUTES = env_int("MIN_BOOKING_LEAD_MINUTES", 30)
NO_SHOW_GRACE_MINUTES = env_int("NO_SHOW_GRACE_MINUTES", 30)

TEMPLATES_WA = {
    "booking_confirmed": env("TPL_BOOKING_CONFIRMED", "clinicslot_booking_confirmed"),
    "reminder": env("TPL_REMINDER", "clinicslot_reminder"),
    "slot_offer": env("TPL_SLOT_OFFER", "clinicslot_slot_offer"),
    "cancelled": env("TPL_CANCELLED", "clinicslot_cancelled"),
    "noshow_rebook": env("TPL_NOSHOW_REBOOK", "clinicslot_noshow_rebook"),
    "staff_alert": env("TPL_ESCALATION", "clinicslot_staff_alert"),
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
