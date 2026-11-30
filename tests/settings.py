"""Test settings: environment defaults for the test run, then the real settings.

Tests run against a real Postgres with PostGIS and pgvector (DATABASE_URL).
"""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret-key")
os.environ.setdefault("DATABASE_URL", "postgis://pet:pet@localhost:5432/pet")
os.environ.setdefault("CACHE_BACKEND", "django.core.cache.backends.locmem.LocMemCache")
os.environ.setdefault("JOBS_RUN_INLINE", "1")
os.environ.setdefault("DJANGO_SECURE_COOKIES", "0")
os.environ.setdefault("SITE_URL", "http://testserver")
os.environ.setdefault("STORAGE_BACKEND", "filesystem")

from core.settings import *  # noqa: E402,F403
from core.settings import STORAGES  # noqa: E402

STORAGES["staticfiles"] = {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# WhiteNoise warns when STATIC_ROOT does not exist (collectstatic not run).
MIDDLEWARE = [m for m in MIDDLEWARE if "whitenoise" not in m]  # noqa: F405
