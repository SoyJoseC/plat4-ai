#!/bin/sh
set -eu

# Management commands can use the same image without starting the web server.
if [ "$#" -gt 0 ]; then
  exec "$@"
fi

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  python manage.py migrate --noinput
fi

if [ -n "${GUNICORN_WORKERS:-}" ]; then
  workers="$GUNICORN_WORKERS"
elif [ -n "${DATABASE_URL:-}" ]; then
  workers=2
else
  # One writer process avoids needless SQLite lock contention in the
  # self-contained mode. Threads still allow concurrent request handling.
  workers=1
fi

exec gunicorn finance_tracker.wsgi:application \
  --bind "0.0.0.0:${PORT:-8080}" \
  --workers "$workers" \
  --threads "${GUNICORN_THREADS:-4}" \
  --timeout "${GUNICORN_TIMEOUT:-60}" \
  --access-logfile - \
  --error-logfile -
