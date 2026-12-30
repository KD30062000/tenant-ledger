import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY") or secrets.token_urlsafe(48)
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
ROOT_URLCONF = "ledger.urls"
INSTALLED_APPS = ["ledger"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
TIME_ZONE = "UTC"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        # Acquire the SQLite write lock before checking for retries.
        "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 10},
        # Concurrent tests need separate connections to the same database.
        "TEST": {"NAME": BASE_DIR / "test.sqlite3"},
    }
}
