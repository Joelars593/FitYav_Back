
#!/bin/sh
set -e

echo "Esperando a PostgreSQL..."

python -c "
import os, time, psycopg

url = os.environ.get('DATABASE_URL', '')

if url.startswith(('postgres://', 'postgresql://')):
    for i in range(30):
        try:
            with psycopg.connect(url):
                print('PostgreSQL conectado correctamente')
                break
        except Exception:
            time.sleep(1)
    else:
        raise RuntimeError('PostgreSQL no respondio a tiempo')
"

echo "Ejecutando migraciones..."
python manage.py migrate --noinput

echo "Recopilando archivos estaticos..."
python manage.py collectstatic --noinput

echo "Iniciando servidor Django..."
exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:${PORT:-8000} \
    --workers 1 \
    --timeout 120
