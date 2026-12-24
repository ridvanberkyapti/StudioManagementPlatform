#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt

python -c "
import os, psycopg
url = os.getenv('DATABASE_URL', '').strip()
auto_seed = os.getenv('PIKSEL_AUTO_SEED_DEMO', 'false').lower() == 'true'
if url:
    with psycopg.connect(url, autocommit=True) as conn:
        if auto_seed:
            try:
                row = conn.execute(\"SELECT base_currency FROM organizations WHERE name = 'Magna Mater Studio' LIMIT 1;\").fetchone()
            except Exception:
                row = None
            if row and row[0] == 'TRY':
                print('Upgrading legacy TRY demo schema to USD + 2D/3D props (one-time)...')
                conn.execute('DROP SCHEMA public CASCADE; CREATE SCHEMA public;')
        conn.execute('CREATE EXTENSION IF NOT EXISTS btree_gist;')
    print('btree_gist verified.')
"

python manage.py collectstatic --noinput
python manage.py migrate --noinput

if [ "${PIKSEL_AUTO_SEED_DEMO:-false}" = "true" ]; then
    python tools/seed_magnamater_demo.py --cloud
fi
