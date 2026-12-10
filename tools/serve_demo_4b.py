"""Prepare or serve the writable, loopback-only Phase 4B demo."""
import os
from pathlib import Path
import secrets
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.update(DJANGO_SETTINGS_MODULE="config.settings",POSTGRES_DB="studio_demo_4b")
import django
from django.conf import settings

settings.SESSION_COOKIE_NAME="studio_4b_session"
settings.CSRF_COOKIE_NAME="studio_4b_csrf"
django.setup()

from django.core.management import call_command
from django.db import connection,transaction
from dotenv import dotenv_values
from core.management.commands.seed_demo import demo_id
from core.models import Membership,Organization,Project,User
from core.choices import Role


def prepare():
    credentials=ROOT/".env.demo-4b"
    if not credentials.exists():
        with credentials.open("x",encoding="utf8") as out:
            for role in Role.values:
                out.write(f"{role.upper()}_EMAIL={role}@studio.example.invalid\n")
                out.write(f"{role.upper()}_PASSWORD={secrets.token_urlsafe(30)}\n")
    values=dotenv_values(credentials,interpolate=False)
    with transaction.atomic():
        call_command("seed_demo",costing=True,playtest=True)
        for role in Role.values:
            user=User.objects.get(pk=demo_id("user/"+role),email=values[role.upper()+"_EMAIL"])
            password=values[role.upper()+"_PASSWORD"]
            if not user.check_password(password):
                user.set_password(password)
                user.save(update_fields=["password"])
        second,_=Organization.objects.get_or_create(pk=demo_id("4b/second"),defaults={
            "name":"Zümrüt Test Stüdyosu","base_currency":"EUR","timezone":"Europe/Istanbul"})
        other,_=Membership.objects.get_or_create(organization=second,user_id=demo_id("user/finance"),defaults={"role":"admin"})
        Membership.objects.get_or_create(organization=second,user_id=demo_id("user/admin"),defaults={"role":"tester"})
        Project.objects.get_or_create(pk=demo_id("4b/foreign"),organization=second,defaults={
            "code":"IZOLE-4B","name":"İkinci stüdyo projesi","kind":"owned_mobile","state":"idea","manager_member":other})
    print("Yedi sentetik rol hazır. Yerel giriş bilgileri .env.demo-4b dosyasında.")


if __name__=="__main__":
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(),current_setting('transaction_read_only')")
        if cursor.fetchone()!=("studio_demo_4b","off"):
            raise RuntimeError("İzole yazılabilir demo hedefi doğrulanamadı.")
    if sys.argv[1:]==["--prepare"]:
        prepare()
    elif not sys.argv[1:]:
        call_command("runserver","127.0.0.1:8002",use_reloader=False,insecure_serving=True)
    else:
        raise SystemExit("Kullanım: serve_demo_4b.py [--prepare]")
