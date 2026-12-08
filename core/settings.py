"""Django settings. Every value that differs between environments comes from
environment variables; see .env.example for the full list."""

import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from csp.constants import NONE, SELF
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.validators import validate_email

from adapters.maps import tile_source
from adapters.storage import build_storages, media_source
from core.env import env_bool, env_float, env_int, env_list, env_str
from core.site_donation import read_site_donation

BASE_DIR = Path(__file__).resolve().parent.parent

# GeoDjango finds GDAL and GEOS by itself on Linux. Where it cannot (Windows,
# a conda environment) name the library files here.
if env_str("GDAL_LIBRARY_PATH"):
    GDAL_LIBRARY_PATH = env_str("GDAL_LIBRARY_PATH")
if env_str("GEOS_LIBRARY_PATH"):
    GEOS_LIBRARY_PATH = env_str("GEOS_LIBRARY_PATH")

DEBUG = env_bool("DJANGO_DEBUG", False)

SECRET_KEY = env_str("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "dev-only-insecure-key-do-not-use-in-production"  # noqa: S105
    else:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is off")

ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS", ["localhost", "127.0.0.1", "[::1]"] if DEBUG else []
)
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", [])

# Product name is not decided yet: this is the only place it lives.
SITE_NAME = env_str("SITE_NAME", "Repići")
# Absolute base URL used in emails (magic links).
SITE_URL = (env_str("SITE_URL", "http://localhost:8000") or "").rstrip("/")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "django.contrib.postgres",
    "django.contrib.sitemaps",
    "csp",
    "axes",
    "core",
    "jobs",
    "reports",
    "contacts",
    "messaging",
    "alerts",
    "flags",
    "places",
    "operations",
    "firstaid",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Outermost but one: every answer below it, error pages included, says
    # noindex unless its view opened it (core/search_engines.py).
    "core.search_engines.NoIndexMiddleware",
    # Before WhiteNoise, so static files (an SVG opened on its own) carry
    # the two policies too.
    "csp.middleware.CSPMiddleware",
    "django_permissions_policy.PermissionsPolicyMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    # Inside CommonMiddleware, so the page's length is counted after the
    # word is wrapped; outside the rest, so their pages (a 429, a 403) are
    # wrapped too (core/no_break.py).
    "core.no_break.NoBreakEmailMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    # Before any view decodes a photo; after the ones its 429 page needs and
    # after CsrfViewMiddleware, whose check runs first in process_view.
    "core.uploads.UploadRateLimitMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Last, as its documentation asks: it turns a lockout into the 429 page.
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "core.urls"
WSGI_APPLICATION = "core.wsgi.application"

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
                "core.context_processors.site",
                "core.context_processors.languages",
            ],
        },
    },
]

DATABASES = {
    "default": dj_database_url.parse(
        env_str("DATABASE_URL", "postgis://pet:pet@localhost:5432/pet"),
        engine="django.contrib.gis.db.backends.postgis",
        conn_max_age=env_int("DATABASE_CONN_MAX_AGE", 60),
        conn_health_checks=True,
    )
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# The default cache holds only rate-limit counters (core/ratelimit.py), each
# with its own explicit lifetime. The database cache needs no extra service;
# run `manage.py createcachetable` once (the entrypoint and Makefile do).
# MAX_ENTRIES is far above Django's 300, because a full database cache deletes
# a third of its live entries, and many throwaway addresses or connections
# could otherwise wipe the counter that protects one person's inbox.
# CACHE_DEFAULT_TIMEOUT is Django's default of five minutes; the BDD suite
# shortens it to show that no counter depends on it.
_cache_backend = env_str("CACHE_BACKEND", "django.core.cache.backends.db.DatabaseCache")
CACHES = {
    "default": {
        "BACKEND": _cache_backend,
        "LOCATION": env_str("CACHE_LOCATION", "app_cache"),
        "TIMEOUT": env_int("CACHE_DEFAULT_TIMEOUT", 300),
        # Only these backends cull; Redis and memcached take OPTIONS as client settings.
        "OPTIONS": (
            {"MAX_ENTRIES": env_int("CACHE_MAX_ENTRIES", 1_000_000)}
            if _cache_backend.rsplit(".", 1)[-1]
            in ("DatabaseCache", "LocMemCache", "FileBasedCache")
            else {}
        ),
    },
    # Rendered share images (reports/share_card.py), per process, keyed by
    # their ETag, so a burst of requests for one image draws it only once.
    "share_images": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "share-images",
        "TIMEOUT": 3600,
        "OPTIONS": {"MAX_ENTRIES": 64},
    },
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalisation: Croatian at the site's plain addresses, English under
# /en/ (core/urls.py, core/languages.py). Source strings are English msgids;
# locale/en holds only the English that differs from them. Each name is the
# language's name in itself, as the switch shows it.
LANGUAGE_CODE = "hr"
LANGUAGES = [("hr", "Hrvatski"), ("en", "English")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Europe/Zagreb"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = env_str("MEDIA_URL", "/media/")
MEDIA_ROOT = Path(env_str("MEDIA_ROOT", str(BASE_DIR / "media")))
# Serve MEDIA_ROOT from Django (development with the filesystem backend only).
SERVE_MEDIA = env_bool("SERVE_MEDIA", DEBUG)

# Photos sent with messages are kept apart from MEDIA_ROOT (adapters/storage.py):
# PRIVATE_MEDIA_ROOT on the filesystem, required in production, next to the
# media folder in development; S3_PRIVATE_BUCKET with S3.
STORAGES = build_storages(
    debug=DEBUG,
    media_root=MEDIA_ROOT,
    default_private_root=BASE_DIR / "private-media" if DEBUG else None,
)

# Uploads: photos above this size are written to a temp file, not kept in RAM.
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
# The first handler stops keeping a file past PHOTO_MAX_BYTES (core/uploads.py).
FILE_UPLOAD_HANDLERS = [
    "core.uploads.PhotoSizeLimitHandler",
    "django.core.files.uploadhandler.MemoryFileUploadHandler",
    "django.core.files.uploadhandler.TemporaryFileUploadHandler",
]

# Email (see adapters/email.py)
EMAIL_BACKEND = env_str(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend"
    if DEBUG
    else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = env_str("EMAIL_HOST", "localhost")
EMAIL_PORT = env_int("EMAIL_PORT", 587)
EMAIL_HOST_USER = env_str("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env_str("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_TIMEOUT = env_int("EMAIL_TIMEOUT", 15)
DEFAULT_FROM_EMAIL = env_str("DEFAULT_FROM_EMAIL", "noreply@localhost")
SERVER_EMAIL = DEFAULT_FROM_EMAIL

# The address people write to about the site: the footer, the privacy page,
# the manage page and every email that says "do not reply" show it. Required
# in production; the address itself is the owner's to choose
# (docs/NEEDS_OWNER.md).
CONTACT_EMAIL = (env_str("CONTACT_EMAIL") or "").strip()
if not CONTACT_EMAIL:
    if DEBUG:
        CONTACT_EMAIL = "kontakt@localhost"
    else:
        raise ImproperlyConfigured("CONTACT_EMAIL must be set when DJANGO_DEBUG is off")
try:
    validate_email(CONTACT_EMAIL)
except ValidationError as error:
    raise ImproperlyConfigured(f"CONTACT_EMAIL is not an email address: {CONTACT_EMAIL!r}") from (
        error
    )

# The person who runs the site (operations/): told by email when a decision
# waits in the admin and when something breaks. Required in production; may
# be the same address as CONTACT_EMAIL. With debug on and none set, no such
# email is sent.
OPERATOR_EMAIL = (env_str("OPERATOR_EMAIL") or "").strip()
if not OPERATOR_EMAIL and not DEBUG:
    raise ImproperlyConfigured("OPERATOR_EMAIL must be set when DJANGO_DEBUG is off")
if OPERATOR_EMAIL:
    try:
        validate_email(OPERATOR_EMAIL)
    except ValidationError as error:
        raise ImproperlyConfigured(
            f"OPERATOR_EMAIL is not an email address: {OPERATOR_EMAIL!r}"
        ) from error
# At most one "something waits for you" email in this window.
OPERATOR_EMAIL_INTERVAL_SECONDS = env_int("OPERATOR_EMAIL_INTERVAL_SECONDS", 900)

# Background jobs (see jobs/). When JOBS_RUN_INLINE is on, jobs run in the
# request instead of being queued; handy for tests, not for production.
JOBS_RUN_INLINE = env_bool("JOBS_RUN_INLINE", False)

# Maps (see adapters/maps.py)
MAP_TILE_URL = env_str("MAP_TILE_URL", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
MAP_TILE_ATTRIBUTION = env_str(
    "MAP_TILE_ATTRIBUTION",
    '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
)
MAP_DEFAULT_LAT = env_float("MAP_DEFAULT_LAT", 45.8150)
MAP_DEFAULT_LNG = env_float("MAP_DEFAULT_LNG", 15.9819)
MAP_DEFAULT_ZOOM = env_int("MAP_DEFAULT_ZOOM", 12)
MAP_MAX_ZOOM = env_int("MAP_MAX_ZOOM", 19)

# Security


def _production_env(name: str) -> None:
    """Refuse to start in production without ``name``: a forgotten variable
    must not quietly mean "no HTTPS redirect" or "no proxy"."""
    if not DEBUG and not (os.environ.get(name) or "").strip():
        raise ImproperlyConfigured(
            f"{name} must be set when DJANGO_DEBUG is off (see the Security part of .env.example)"
        )


for _name in (
    "DJANGO_BEHIND_TLS_PROXY",
    "DJANGO_SSL_REDIRECT",
    "DJANGO_HSTS_SECONDS",
    "NUM_PROXIES",
):
    _production_env(_name)

SECURE_PROXY_SSL_HEADER = (
    ("HTTP_X_FORWARDED_PROTO", "https") if env_bool("DJANGO_BEHIND_TLS_PROXY", False) else None
)
_secure = env_bool("DJANGO_SECURE_COOKIES", not DEBUG)
SESSION_COOKIE_SECURE = _secure
CSRF_COOKIE_SECURE = _secure
SECURE_SSL_REDIRECT = env_bool("DJANGO_SSL_REDIRECT", False)
SECURE_HSTS_SECONDS = env_int("DJANGO_HSTS_SECONDS", 0)
if SECURE_HSTS_SECONDS < 0:
    raise ImproperlyConfigured("DJANGO_HSTS_SECONDS must be 0 or more")
# Both widen HSTS beyond this host and are hard to take back, so they are
# the deployer's explicit choice.
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DJANGO_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = env_bool("DJANGO_HSTS_PRELOAD", False)
if (SECURE_HSTS_INCLUDE_SUBDOMAINS or SECURE_HSTS_PRELOAD) and not SECURE_HSTS_SECONDS:
    raise ImproperlyConfigured(
        "DJANGO_HSTS_INCLUDE_SUBDOMAINS and DJANGO_HSTS_PRELOAD need DJANGO_HSTS_SECONDS above 0"
    )
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
# Number of trusted reverse proxies in front of the app; used to read the
# client IP from X-Forwarded-For for rate limiting and the admin login
# lockout. 0 means use REMOTE_ADDR.
NUM_PROXIES = env_int("NUM_PROXIES", 0)
if NUM_PROXIES < 0:
    raise ImproperlyConfigured("NUM_PROXIES must be 0 or more")

# The players that static/js/video-embed.js may put in a report page, one
# origin per embed address built in reports/links.py.
VIDEO_PLAYER_ORIGINS = [
    "https://www.youtube-nocookie.com",
    "https://www.instagram.com",
    "https://www.tiktok.com",
    "https://www.facebook.com",
]

# Content-Security-Policy (django-csp). Nothing is allowed unless a line
# below allows it; no inline script or style, no eval. The Django admin gets
# the same policy (security.feature walks through it).
_csp_images = [
    SELF,  # photos, thumbnails, the share image, icons, Leaflet's marker
    tile_source(MAP_TILE_URL),  # map tiles
    "blob:",  # previews of photos chosen in the posting form (photo-input.js)
    "data:",  # Leaflet swaps in an empty data: image to stop a tile's download
]
if media_source(MEDIA_URL):
    _csp_images.append(media_source(MEDIA_URL))  # photos kept on another host
CONTENT_SECURITY_POLICY = {
    "DIRECTIVES": {
        "default-src": [NONE],
        "script-src": [SELF],  # static/js and vendored Leaflet
        "style-src": [SELF],  # static/css and Leaflet's stylesheet
        "img-src": _csp_images,
        "font-src": [SELF],  # Figtree in static/fonts
        "connect-src": [SELF],  # the map page fetches its GeoJSON
        "frame-src": VIDEO_PLAYER_ORIGINS,  # click-to-load players only
        "form-action": [SELF],  # forms post only to this site
        "frame-ancestors": [NONE],  # nobody may frame the site
        "base-uri": [NONE],  # no <base> can redirect relative addresses
    }
}

# Permissions-Policy (django-permissions-policy): every feature the site
# does not use is denied, for the page and for anything framed in it.
_players = ["self", *VIDEO_PLAYER_ORIGINS]
PERMISSIONS_POLICY = {
    "accelerometer": [],
    "autoplay": _players,  # a pressed player may start playing
    "bluetooth": [],
    "browsing-topics": [],
    "camera": [],
    "clipboard-read": [],
    "clipboard-write": ["self"],  # the copy buttons (copy-text.js)
    "display-capture": [],
    "encrypted-media": _players,  # protected video in a player
    "fullscreen": _players,  # a player's full-screen button
    "gamepad": [],
    "geolocation": ["self"],  # "use my location" on the forms and the filter
    "gyroscope": [],
    "hid": [],
    "identity-credentials-get": [],
    "idle-detection": [],
    "local-fonts": [],
    "magnetometer": [],
    "microphone": [],
    "midi": [],
    "otp-credentials": [],
    "payment": [],
    "picture-in-picture": _players,  # a player's small floating window
    "publickey-credentials-create": [],
    "publickey-credentials-get": [],
    "screen-wake-lock": [],
    "serial": [],
    "storage-access": [],
    "usb": [],
    "web-share": ["self"],  # the phone's share sheet (js/share.js)
    "window-management": [],
    "xr-spatial-tracking": [],
}

# Admin login lockout (django-axes, attempts kept in the database). After
# this many wrong passwords for one user name from one address, that pair
# is refused for the cool-off time, the right password included.
ADMIN_LOGIN_FAILURE_LIMIT = env_int("ADMIN_LOGIN_FAILURE_LIMIT", 5)
ADMIN_LOGIN_COOLOFF_SECONDS = env_int("ADMIN_LOGIN_COOLOFF_SECONDS", 900)
if ADMIN_LOGIN_FAILURE_LIMIT < 1 or ADMIN_LOGIN_COOLOFF_SECONDS < 1:
    raise ImproperlyConfigured(
        "ADMIN_LOGIN_FAILURE_LIMIT and ADMIN_LOGIN_COOLOFF_SECONDS must be 1 or more"
    )
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]
AXES_HANDLER = "axes.handlers.database.AxesDatabaseHandler"
AXES_FAILURE_LIMIT = ADMIN_LOGIN_FAILURE_LIMIT
AXES_COOLOFF_TIME = timedelta(seconds=ADMIN_LOGIN_COOLOFF_SECONDS)
# The pair, not the address alone (moderators behind one router would lock
# each other out) and not the name alone (anyone could lock a moderator out).
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
# The same network the rate limiter counts (NUM_PROXIES; the IPv6 /64), so
# the two agree and a neighbour's address in the same /64 gets no fresh tries.
AXES_CLIENT_IP_CALLABLE = "core.net.client_network"
AXES_RESET_ON_SUCCESS = True
AXES_LOCKOUT_TEMPLATE = "lockout.html"
AXES_ENABLE_RETRY_AFTER_HEADER = True
# Its start-up banner would be printed by every management command.
AXES_VERBOSE = False
# Store only what the lockout needs: no record of every successful sign-in
# (the access log), and the failure log stays off (axes' default). What is
# left, one row per user name, address and browser with wrong passwords, is
# deleted by the worker this many days after its last attempt
# (core.purge_old_login_attempts).
AXES_DISABLE_ACCESS_LOG = True
AXES_ENABLE_ACCESS_FAILURE_LOG = False
AXES_LOG_RETENTION_DAYS = env_int("AXES_LOG_RETENTION_DAYS", 30)

# --- Product settings -------------------------------------------------------
# Days a report stays active. Fractions are allowed (0.0003 is about 26 s), so
# a test or staging instance can exercise expiry without waiting for days.
REPORT_EXPIRY_DAYS = env_float("REPORT_EXPIRY_DAYS", 60)
if REPORT_EXPIRY_DAYS.is_integer():
    REPORT_EXPIRY_DAYS = int(REPORT_EXPIRY_DAYS)
REPORT_MAX_PHOTOS = env_int("REPORT_MAX_PHOTOS", 6)
# One more than a form takes, so a person who picks one photo too many still
# gets the form's own sentence and not a bare "Bad Request".
DATA_UPLOAD_MAX_NUMBER_FILES = REPORT_MAX_PHOTOS + 1
PHOTO_MAX_BYTES = env_int("PHOTO_MAX_BYTES", 10 * 1024 * 1024)
PHOTO_MIN_SIDE = env_int("PHOTO_MIN_SIDE", 400)
PHOTO_MAX_PIXELS = env_int("PHOTO_MAX_PIXELS", 50_000_000)
PHOTO_STORED_MAX_SIDE = env_int("PHOTO_STORED_MAX_SIDE", 2048)
PHOTO_THUMB_SIDE = env_int("PHOTO_THUMB_SIDE", 480)
# Public locations are snapped to a grid of this many metres.
PUBLIC_GRID_METERS = env_int("PUBLIC_GRID_METERS", 150)
# Pins outside this box (south, west, north, east) are rejected. Default: Croatia.
SERVICE_AREA_BBOX = tuple(
    float(v) for v in env_list("SERVICE_AREA_BBOX", ["42.3", "13.4", "46.6", "19.5"])
)
# Per client IP, set high on purpose: mobile operators and offices put many
# people behind one address. Why: docs/DECISIONS.md, "Limits per connection".
POST_RATE_LIMIT = env_int("POST_RATE_LIMIT", 20)
POST_RATE_WINDOW = env_int("POST_RATE_WINDOW", 3600)
# Every report emails its address: this protects a stranger's inbox.
POST_EMAIL_DAILY_LIMIT = env_int("POST_EMAIL_DAILY_LIMIT", 5)
# Counted before any photo is decoded (core/uploads.py).
UPLOAD_POST_RATE_LIMIT = env_int("UPLOAD_POST_RATE_LIMIT", 60)
UPLOAD_POST_RATE_WINDOW = 3600
if POST_EMAIL_DAILY_LIMIT < 1 or UPLOAD_POST_RATE_LIMIT < 1:
    raise ImproperlyConfigured(
        "POST_EMAIL_DAILY_LIMIT and UPLOAD_POST_RATE_LIMIT must be 1 or more"
    )
LINK_REQUEST_RATE_LIMIT = env_int("LINK_REQUEST_RATE_LIMIT", 20)
LINK_REQUEST_RATE_WINDOW = env_int("LINK_REQUEST_RATE_WINDOW", 3600)
OWNER_COOKIE_NAME = "owned_reports"
OWNER_COOKIE_MAX_AGE = env_int("OWNER_COOKIE_MAX_AGE_DAYS", 365) * 24 * 3600
OWNER_COOKIE_MAX_ITEMS = 30

# Messaging between posters and the people who write to them (see messaging/)
MESSAGE_MAX_LENGTH = 2000
# At most one new-message email in this window: per conversation to the
# person who wrote, per report to its poster (messaging.PosterDigest).
MESSAGE_NOTIFY_INTERVAL_SECONDS = env_int("MESSAGE_NOTIFY_INTERVAL_SECONDS", 600)
# Starting conversations from the report page, per day (fixed 24 h window).
CONTACT_START_IP_LIMIT = env_int("CONTACT_START_IP_LIMIT", 60)
CONTACT_START_EMAIL_LIMIT = env_int("CONTACT_START_EMAIL_LIMIT", 5)
# New conversations about one report from one connection a day: one network
# with invented addresses must not flood one owner (docs/DECISIONS.md).
CONTACT_START_REPORT_LIMIT = env_int("CONTACT_START_REPORT_LIMIT", 3)
CONTACT_START_WINDOW = 24 * 3600
# Messages per conversation (both sides together) per hour.
MESSAGE_RATE_LIMIT = env_int("MESSAGE_RATE_LIMIT", 30)
MESSAGE_RATE_WINDOW = 3600
CONVERSATION_COOKIE_NAME = "conversations"
CONVERSATION_COOKIE_MAX_ITEMS = 30

# Retention, run as daily jobs by the worker.
# Conversations and messages: deleted this many days after their report is
# resolved, expired or deleted.
MESSAGE_RETENTION_DAYS = env_int("MESSAGE_RETENTION_DAYS", 90)
# Poster contact record (email, phone, link token): deleted this many days
# after the report is resolved or expired. The report stays as an archive entry.
CONTACT_RETENTION_DAYS = env_int("CONTACT_RETENTION_DAYS", 90)

# "Sumnjiv oglas? Javi nam" (flags/): open flags from this many networks take
# a report off public pages until a moderator decides. 0 turns that off.
FLAGS_TO_HIDE = env_int("FLAGS_TO_HIDE", 3)
# Per network and day, over all reports (one report: once a day, always).
FLAG_IP_LIMIT = env_int("FLAG_IP_LIMIT", 20)
# Site-wide, at most this many reports an hour go off public pages by
# visitors' flags; past it flags are still kept and listed for moderators but
# hide nothing more (flags/services.py). The site's own holds do not count.
FLAG_HOLDS_PER_HOUR = env_int("FLAG_HOLDS_PER_HOUR", 10)
if FLAG_HOLDS_PER_HOUR < 1:
    raise ImproperlyConfigured(
        "FLAG_HOLDS_PER_HOUR must be 1 or more (FLAGS_TO_HIDE=0 turns hiding by flags off)"
    )
FLAG_WINDOW = 24 * 3600
FLAG_NOTE_MAX_LENGTH = 500
FLAG_RETENTION_DAYS = env_int("FLAG_RETENTION_DAYS", 90)

# Reminder emails to the poster of a lost report (reports.tasks.send_nudge),
# in seconds after posting: days 1, 3, 7 and 30. The BDD suite uses seconds.
NUDGE_DELAYS_SECONDS = [
    int(v) for v in env_list("NUDGE_DELAYS_SECONDS", ["86400", "259200", "604800", "2592000"])
]
# How long the "still looking" and "home" links in those emails keep working.
NUDGE_LINK_MAX_AGE_DAYS = env_int("NUDGE_LINK_MAX_AGE_DAYS", 60)

# Radius alerts (see alerts/): at most one alert email per subscription in
# this interval; reports that arrive meanwhile go out together in the next.
ALERT_MIN_INTERVAL_SECONDS = env_int("ALERT_MIN_INTERVAL_SECONDS", 3600)
# Sign-ups per client IP and per (normalised) address, per day.
ALERT_SIGNUP_IP_LIMIT = env_int("ALERT_SIGNUP_IP_LIMIT", 30)
ALERT_SIGNUP_EMAIL_LIMIT = env_int("ALERT_SIGNUP_EMAIL_LIMIT", 3)
ALERT_SIGNUP_WINDOW = 24 * 3600
# Subscriptions nobody confirmed are deleted after this many days.
ALERT_UNCONFIRMED_DAYS = env_int("ALERT_UNCONFIRMED_DAYS", 3)
# Emails to owners of lost reports about finds nearby (alerts/nearby.py),
# grouped by ALERT_MIN_INTERVAL_SECONDS. 2 km between the two public points:
# most lost cats are found within a few hundred metres, dogs go further, and
# the 150 m grid of both points adds up to about 200 m of error.
NEARBY_FINDS_RADIUS_M = env_int("NEARBY_FINDS_RADIUS_M", 2000)
# At most this many such emails per lost report in 24 hours; finds that come
# after it wait for the next window and go out together. A brake on someone
# posting fake finds near a known lost report to fill its owner's inbox.
NEARBY_FINDS_DAILY_LIMIT = env_int("NEARBY_FINDS_DAILY_LIMIT", 3)

# Look-alike matching: adapters/vision.py, reports/matching.py, .env.example.
MATCHING_EMBEDDER = (env_str("MATCHING_EMBEDDER", "onnx") or "onnx").lower()
VISION_MODELS_DIR = BASE_DIR / (env_str("VISION_MODELS_DIR", ".models") or ".models")
VISION_THREADS = env_int("VISION_THREADS", 2)
# Off until the owner's evaluation set reaches an agreed Recall@10.
MATCHES_VISIBLE_TO_OWNERS = env_bool("MATCHES_VISIBLE_TO_OWNERS", False)
MATCH_RADIUS_KM = env_float("MATCH_RADIUS_KM", 10)
MATCH_DAYS_BEFORE = env_int("MATCH_DAYS_BEFORE", 7)
MATCH_DAYS_AFTER = env_int("MATCH_DAYS_AFTER", 90)
MATCH_MIN_VISUAL = env_float("MATCH_MIN_VISUAL", 0.4)
MATCH_SHOWN = env_int("MATCH_SHOWN", 10)

# Fundraiser links on reports (reports/links.py). Off until the owner decides
# how such links are checked; when off the field is not offered and stored
# links are not shown. Only fundraisers on these hosts are accepted.
FUNDRAISING = env_bool("FUNDRAISING", False)
FUNDRAISER_HOSTS = env_list("FUNDRAISER_HOSTS", ["4fund.com", "gofundme.com"])

# Vets and shelters (places/): the emergency page and the page with the map.
# Off until staff have phone-checked every place and a vet has read the
# wording; when off the pages answer 404 and nothing links to them.
PLACES_VISIBLE = env_bool("PLACES_VISIBLE", False)
# A phone check (or, for a place not phoned, the reading of its sources)
# counts for this many days; after that the place's hours are shown as
# unknown, never as open (places/opening.py).
PLACES_CHECK_VALID_DAYS = env_int("PLACES_CHECK_VALID_DAYS", 60)
# The box (south, west, north, east) a vet or shelter may be in: the whole
# country, apart from SERVICE_AREA_BBOX, which is for report pins. Default:
# Croatia, a rough box that also takes in parts of the neighbours.
PLACES_AREA_BBOX = tuple(
    float(v) for v in env_list("PLACES_AREA_BBOX", ["42.3", "13.4", "46.6", "19.5"])
)
# The box's four sides, and the largest latitude and longitude in degrees
# (reports/geo.py has the same limits; importing it here would load GEOS).
_BBOX_SIDES = 4
_LATITUDE_LIMIT = 90
_LONGITUDE_LIMIT = 180


def _is_bbox(box: tuple[float, ...]) -> bool:
    """South, west, north, east on the globe, with south < north and west < east."""
    if len(box) != _BBOX_SIDES:
        return False
    south, west, north, east = box
    return (
        -_LATITUDE_LIMIT <= south < north <= _LATITUDE_LIMIT
        and -_LONGITUDE_LIMIT <= west < east <= _LONGITUDE_LIMIT
    )


if not _is_bbox(PLACES_AREA_BBOX):
    raise ImproperlyConfigured(
        "PLACES_AREA_BBOX must be south,west,north,east with south < north and west < east, "
        f"got {PLACES_AREA_BBOX}"
    )

# First aid and poisons (firstaid/, /prva-pomoc/). Off until a vet has read
# and published entries in the admin; when off the pages answer 404 and
# nothing links to them.
FIRST_AID_VISIBLE = env_bool("FIRST_AID_VISIBLE", False)

# Donations to the person who runs the site (/podrzi/, core/site_donation.py),
# not the per-report FUNDRAISING above. A payment page, an account, or both;
# with neither the support page answers 404 and nothing links to it.
_site_donation = read_site_donation(
    env_str("DONATION_URL"), env_str("DONATION_IBAN"), env_str("DONATION_RECIPIENT")
)
DONATION_URL = _site_donation.url
DONATION_IBAN = _site_donation.iban
DONATION_RECIPIENT = _site_donation.recipient
SUPPORT_PAGE_VISIBLE = _site_donation.is_offered

# The about and home pages say how many pets their owners marked home
# (reports/home_count.py), only from this many on.
HOME_COUNT_SHOWN_FROM = env_int("HOME_COUNT_SHOWN_FROM", 5)

SILENCED_SYSTEM_CHECKS = env_list("DJANGO_SILENCED_CHECKS", [])

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {"class": "logging.StreamHandler"},
        # Errors to OPERATOR_EMAIL, without private detail (operations/error_alerts.py).
        "operator": {"class": "operations.error_alerts.OperatorAlertHandler", "level": "ERROR"},
    },
    "root": {"handlers": ["console", "operator"], "level": env_str("LOG_LEVEL", "INFO")},
}
