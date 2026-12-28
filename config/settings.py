"""Django settings. All configuration comes from environment variables / .env."""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=True)
DATA_DIR = BASE_DIR / "data"


def env(name: str, default: str = "") -> str:
    return os.getenv(name, "").strip() or default


DEBUG = env("DJANGO_DEBUG", "true").lower() == "true"
SECRET_KEY = env("DJANGO_SECRET_KEY", "local-demo-only-not-secret" if DEBUG else "")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY when DJANGO_DEBUG=false.")
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]

LLM_PROVIDER = env("LLM_PROVIDER", "mock").lower()
LLM_MODEL = env("LLM_MODEL", "gemini-3.8-flash")
GOOGLE_API_KEY = env("GOOGLE_API_KEY")
if LLM_PROVIDER not in {"mock", "gemini"}:
    raise ImproperlyConfigured("LLM_PROVIDER must be 'mock' or 'gemini'.")

EMBEDDING_BACKEND = env("EMBEDDING_BACKEND", "local").lower()
if EMBEDDING_BACKEND not in {"local", "hash", "gemini"}:
    raise ImproperlyConfigured("EMBEDDING_BACKEND must be 'local', 'gemini' or 'hash'.")
GEMINI_EMBEDDING_MODEL = env("GEMINI_EMBEDDING_MODEL", "models/gemini-embedding-001")
EMBEDDING_MODEL = env("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
RAG_MAX_DISTANCE = float(env("RAG_MAX_DISTANCE", {"local": "0.75", "gemini": "0.8", "hash": "0.9"}[EMBEDDING_BACKEND]))
RAG_TOP_K = int(env("RAG_TOP_K", "4"))
CHROMA_DIR = Path(env("CHROMA_DIR", str(DATA_DIR / "chroma")))
CHECKPOINT_DB = env("CHECKPOINT_DB", str(DATA_DIR / "checkpoints.sqlite"))
API_TOKEN = env("OPSPILOT_API_TOKEN")
DEMO_DAILY_LIMIT = int(env("DEMO_DAILY_LIMIT", "0"))  # LLM investigations per 24h; 0 = no limit

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "rest_framework", "drf_spectacular",
    "core", "conversations", "tickets", "agent", "knowledge_base",
]
MIDDLEWARE = [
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
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "static/"
TIME_ZONE = "Asia/Kolkata"
USE_TZ = True

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["core.permissions.LocalTokenPermission"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "core.api.exception_handler",
    "UNAUTHENTICATED_USER": None,
}
SPECTACULAR_SETTINGS = {"TITLE": "OpsPilot API", "VERSION": "1.0.0", "SERVE_INCLUDE_SCHEMA": False}
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"httpx": {"level": "WARNING"}},
}
