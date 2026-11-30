#!/bin/sh
set -e
# Run migrations on start when asked (the app service does; the worker does not).
if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
    python manage.py migrate --noinput
    python manage.py createcachetable
fi
exec "$@"
