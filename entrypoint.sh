#!/bin/sh
set -e

python -c "
import os, time, psycopg
url = os.environ.get('DATABASE_URL', '')
if url.startswith(('postgres://', 'postgresql://')):
    for i in range(30):
        try:
            with psycopg.connect(url):
                break
        except Exception:
            time.sleep(1)
    else:
        raise RuntimeError('PostgreSQL no respondio a tiempo')
"

python manage.py makemigrations api --noinput
python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py seed_fityav

exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --timeout 60