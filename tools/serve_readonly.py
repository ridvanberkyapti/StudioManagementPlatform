"""Loopback-only review of the current workspace, including normal password authentication."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
os.environ["PGOPTIONS"] = "-c default_transaction_read_only=on"

import django
from django.conf import settings

settings.SESSION_ENGINE = "django.contrib.sessions.backends.cache"
settings.SESSION_COOKIE_NAME = "studio_review_session"
settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
django.setup()

from django.contrib.auth.signals import user_logged_in
from django.core.management import call_command
from django.db import connection

if __name__ == "__main__":
    user_logged_in.disconnect(dispatch_uid="update_last_login")
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_setting('transaction_read_only')")
        if cursor.fetchone() != ("studio_management", "on"):
            raise RuntimeError("Kalıcı inceleme veritabanı salt okunur olmalıdır.")
    connection.close()
    call_command("runserver", "127.0.0.1:8001", use_reloader=False, insecure_serving=True)
