"""File storage adapter.

This is the only module that knows which storage vendor holds uploaded files.
Two backends are supported, selected with STORAGE_BACKEND:

* ``filesystem`` (default): files under MEDIA_ROOT, for local development.
* ``s3``: any S3-compatible API (Cloudflare R2, MinIO, Scaleway, Hetzner, AWS)
  through django-storages. No boto3 calls exist anywhere else in the code.

Application code only uses ``django.core.files.storage.default_storage`` (via
FileField) and the two helpers below, so swapping vendors is a configuration
change.
"""

import contextlib

from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

from core.env import env_bool, env_str

STATIC_BACKEND = "whitenoise.storage.CompressedManifestStaticFilesStorage"


def build_storages(*, debug: bool) -> dict:
    """Return the Django STORAGES setting built from the environment."""
    backend = (env_str("STORAGE_BACKEND", "filesystem") or "filesystem").lower()
    static = {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage" if debug else STATIC_BACKEND
        )
    }
    if backend == "filesystem":
        return {
            "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
            "staticfiles": static,
        }
    if backend == "s3":
        bucket = env_str("S3_BUCKET")
        if not bucket:
            raise ImproperlyConfigured("STORAGE_BACKEND=s3 requires S3_BUCKET")
        options = {
            "bucket_name": bucket,
            "endpoint_url": env_str("S3_ENDPOINT_URL") or None,
            "region_name": env_str("S3_REGION", "auto"),
            "access_key": env_str("S3_ACCESS_KEY_ID"),
            "secret_key": env_str("S3_SECRET_ACCESS_KEY"),
            # Public photos are served from a public bucket or custom domain
            # (for R2: an r2.dev or custom domain). Without one, presigned URLs.
            "custom_domain": env_str("S3_PUBLIC_DOMAIN") or None,
            "querystring_auth": env_bool("S3_QUERYSTRING_AUTH", False),
            "file_overwrite": False,
            "default_acl": None,
            "signature_version": "s3v4",
            "addressing_style": env_str("S3_ADDRESSING_STYLE", "path"),
            "url_protocol": env_str("S3_URL_PROTOCOL", "https:"),
            "object_parameters": {"CacheControl": "public, max-age=31536000, immutable"},
        }
        return {
            "default": {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": options},
            "staticfiles": static,
        }
    raise ImproperlyConfigured(f"Unknown STORAGE_BACKEND {backend!r}")


def save_bytes(path: str, data: bytes) -> str:
    """Store bytes at (roughly) ``path`` and return the final storage name."""
    return default_storage.save(path, ContentFile(data))


def delete_quietly(name: str | None) -> None:
    """Delete a stored file, ignoring files that are already gone."""
    if not name:
        return
    with contextlib.suppress(FileNotFoundError):
        default_storage.delete(name)
