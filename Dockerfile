# App image: Django + gunicorn. GDAL/GEOS/PROJ are needed by django.contrib.gis.
# HEIC photos are decoded by pillow-heif, whose manylinux wheels (amd64 and
# arm64) bundle libheif, libde265 and x265, so no system package is needed for
# it. On a platform without a wheel, add libheif-dev to the apt line below.
# The matching models (about 460 MB) are not baked in: mount a volume at
# /app/.models and run `python manage.py download_models` once.
# NEVER BUILT OR RUN YET (no Docker on the development machine).
FROM python:3.13-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends gdal-bin gettext \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

ARG REQUIREMENTS=requirements.txt
COPY requirements.txt requirements-dev.txt ./
RUN pip install -r ${REQUIREMENTS}

COPY . .

# Compile translations and collect static files at build time. A throwaway
# secret and "no proxy, no HTTPS" are enough here (the settings refuse to
# load without them); the real values come from the environment at runtime.
RUN export DJANGO_SECRET_KEY=build-only DJANGO_BEHIND_TLS_PROXY=0 DJANGO_SSL_REDIRECT=0 \
        DJANGO_HSTS_SECONDS=0 NUM_PROXIES=0 CONTACT_EMAIL=build-only@example.invalid \
        OPERATOR_EMAIL=build-only@example.invalid \
    && python manage.py compilemessages -l hr -l en --ignore=.venv \
    && python manage.py collectstatic --noinput

RUN useradd --create-home --uid 10001 app \
    && mkdir -p /app/media /app/.models && chown -R app /app/media /app/.models
USER app

EXPOSE 8000
ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["gunicorn", "core.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60"]
