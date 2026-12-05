"""File storage adapter.

This is the only module that knows which storage vendor holds uploaded files.
Two backends are supported, selected with STORAGE_BACKEND:

* ``filesystem`` (default): files under MEDIA_ROOT, for local development.
* ``s3``: any S3-compatible API (Cloudflare R2, MinIO, Scaleway, Hetzner, AWS)
  through django-storages. No boto3 calls exist anywhere else in the code.

There are two stores. ``default`` holds the public report photos, which
anyone may fetch by address. ``private`` holds the photos sent with
messages, which only the conversation's own view may read
(messaging.views.message_photo): on the filesystem a folder outside
MEDIA_ROOT (PRIVATE_MEDIA_ROOT), on S3 a bucket of its own
(S3_PRIVATE_BUCKET). Nothing that serves MEDIA_ROOT or the public bucket
can reach them, however its address is written.

Application code only uses ``django.core.files.storage.default_storage`` (via
FileField), ``private_storage`` and the helpers below, so swapping vendors is
a configuration change.
"""

import contextlib
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage, storages

from core.env import env_bool, env_str

STATIC_BACKEND = "whitenoise.storage.CompressedManifestStaticFilesStorage"


def private_folder(raw: str | None, *, media_root: Path, default: Path | None) -> Path:
    """The folder for private files on the filesystem: PRIVATE_MEDIA_ROOT, or
    ``default`` (development only) when it is unset or empty.

    Refuses to start without one, and when it is MEDIA_ROOT or inside it:
    everything under MEDIA_ROOT may be served to anyone."""
    if raw:
        folder = Path(raw)
    elif default is not None:
        folder = default
    else:
        raise ImproperlyConfigured(
            "PRIVATE_MEDIA_ROOT must be set with STORAGE_BACKEND=filesystem and "
            "DJANGO_DEBUG=0: the folder for message photos, outside MEDIA_ROOT"
        )
    private, media = folder.resolve(), media_root.resolve()
    if private == media or media in private.parents:
        raise ImproperlyConfigured(
            f"PRIVATE_MEDIA_ROOT ({private}) must not be MEDIA_ROOT ({media}) or inside it: "
            "files there can be served to anyone"
        )
    return folder


def build_storages(*, debug: bool, media_root: Path, default_private_root: Path | None) -> dict:
    """Return the Django STORAGES setting built from the environment.

    ``default_private_root`` is the private folder to use when
    PRIVATE_MEDIA_ROOT is not set; None makes the variable required."""
    backend = (env_str("STORAGE_BACKEND", "filesystem") or "filesystem").lower()
    static = {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage" if debug else STATIC_BACKEND
        )
    }
    if backend == "filesystem":
        private = private_folder(
            env_str("PRIVATE_MEDIA_ROOT"), media_root=media_root, default=default_private_root
        )
        return {
            "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
            "private": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                # No base_url: these files have no public address.
                "OPTIONS": {"location": str(private), "base_url": None},
            },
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
        private_bucket = env_str("S3_PRIVATE_BUCKET")
        if not private_bucket:
            raise ImproperlyConfigured(
                "STORAGE_BACKEND=s3 requires S3_PRIVATE_BUCKET: a bucket nobody can read "
                "from outside, for the photos sent with messages"
            )
        if private_bucket == bucket:
            raise ImproperlyConfigured("S3_PRIVATE_BUCKET must not be the same bucket as S3_BUCKET")
        private_options = {
            **options,
            "bucket_name": private_bucket,
            # Never a public domain; any address the library makes is signed.
            "custom_domain": None,
            "querystring_auth": True,
            "object_parameters": {"CacheControl": "private, no-store"},
        }
        return {
            "default": {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": options},
            "private": {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": private_options},
            "staticfiles": static,
        }
    raise ImproperlyConfigured(f"Unknown STORAGE_BACKEND {backend!r}")


def media_source(media_url: str) -> str | None:
    """The host that serves photos, as a Content-Security-Policy source, or
    None when the site serves them itself. Read from the same variables as
    ``build_storages``; the settings module calls both while loading."""
    backend = (env_str("STORAGE_BACKEND", "filesystem") or "filesystem").lower()
    if backend == "s3":
        protocol = (env_str("S3_URL_PROTOCOL", "https:") or "https:").rstrip(":")
        domain = env_str("S3_PUBLIC_DOMAIN")
        if domain:
            return f"{protocol}://{domain.split('/', 1)[0]}"
        endpoint = urlsplit(env_str("S3_ENDPOINT_URL") or "")
        if not endpoint.netloc:
            raise ImproperlyConfigured(
                "STORAGE_BACKEND=s3 needs S3_PUBLIC_DOMAIN or S3_ENDPOINT_URL: the "
                "Content-Security-Policy must name the host that serves photos"
            )
        host = endpoint.netloc
        if env_str("S3_ADDRESSING_STYLE", "path") == "virtual":
            host = f"{env_str('S3_BUCKET')}.{host}"
        return f"{endpoint.scheme}://{host}"
    parts = urlsplit(media_url)
    return f"{parts.scheme}://{parts.netloc}" if parts.netloc else None


def save_bytes(path: str, data: bytes) -> str:
    """Store bytes at (roughly) ``path`` and return the final storage name."""
    return default_storage.save(path, ContentFile(data))


def copy_to_new_name(name: str, path: str) -> str:
    """Store a copy of the stored file ``name`` at (roughly) ``path`` and
    return the copy's final name. The original stays."""
    with default_storage.open(name, "rb") as stored:
        return default_storage.save(path, ContentFile(stored.read()))


def delete_quietly(name: str | None) -> None:
    """Delete a stored file, ignoring files that are already gone."""
    if not name:
        return
    with contextlib.suppress(FileNotFoundError):
        default_storage.delete(name)


def private_storage():
    """The storage for private files (message photos). A callable, so a
    FileField can name it as its ``storage`` without reading the settings
    at import time."""
    return storages["private"]


def save_private_bytes(path: str, data: bytes) -> str:
    """Store private bytes at (roughly) ``path`` and return the final name."""
    return private_storage().save(path, ContentFile(data))


def delete_private_quietly(name: str | None) -> None:
    """Delete a private file, ignoring files that are already gone."""
    if not name:
        return
    with contextlib.suppress(FileNotFoundError):
        private_storage().delete(name)
