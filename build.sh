#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt

python -c "
import os, psycopg
url = os.getenv('DATABASE_URL', '').strip()
if url:
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute('CREATE EXTENSION IF NOT EXISTS btree_gist;')
    print('btree_gist verified.')
"

python manage.py collectstatic --noinput
python manage.py migrate --noinput

if [ "${PIKSEL_AUTO_SEED_DEMO:-false}" = "true" ]; then
    python tools/seed_magnamater_demo.py --cloud
fi
