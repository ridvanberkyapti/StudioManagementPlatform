"""Prepare and serve the isolated commercial demo on loopback."""
import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.update(DJANGO_SETTINGS_MODULE="config.settings", POSTGRES_DB="studio_demo_4c")
import django
from django.conf import settings

settings.DEBUG = False
settings.SESSION_COOKIE_NAME = "studio_4c_session"
settings.CSRF_COOKIE_NAME = "studio_4c_csrf"
django.setup()

from django.core.management import call_command
from django.db import connection, transaction
from dotenv import dotenv_values

from core.choices import Role
from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization, Party, Project, ProjectMember, User

ACCOUNTS = (*Role.values, "approver", "other_client")
CREDENTIALS = ROOT / ".env.demo-4c"


def verify_target():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(),current_setting('transaction_read_only')")
        if cursor.fetchone() != ("studio_demo_4c", "off"):
            raise RuntimeError("Yazılabilir studio_demo_4c bağlantısı gerekli.")


def prepare():
    verify_target()
    if not CREDENTIALS.exists():
        with CREDENTIALS.open("x", encoding="utf8") as output:
            for role in ACCOUNTS:
                output.write(f"{role.upper()}_EMAIL={role}@studio.example.invalid\n")
                output.write(f"{role.upper()}_PASSWORD={secrets.token_urlsafe(32)}\n")
    values = dotenv_values(CREDENTIALS, interpolate=False)
    with transaction.atomic():
        call_command("seed_demo", costing=True, contracts=True, playtest=True)
        org = Organization.objects.get(pk=demo_id("org"))
        party, _ = Party.objects.get_or_create(pk=demo_id("4c/party"), organization=org,
            defaults={"kind":"client", "name":"Örnek Bulut Yayıncılık"})
        other, _ = User.objects.get_or_create(email=values["OTHER_CLIENT_EMAIL"], defaults={"full_name":"Bulut temsilcisi"})
        rep, _ = Membership.objects.get_or_create(user=other, organization=org, defaults={"client_party":party, "role":"client"})
        p, _ = Project.objects.get_or_create(pk=demo_id("4c/other"), organization=org, defaults={
            "code":"BULUT-4C", "name":"Bulut prototipi", "kind":"client_codev", "state":"planned",
            "manager_member_id":demo_id("member/project_manager"), "client_party":party})
        ProjectMember.objects.get_or_create(project=p, member=rep, organization=org, defaults={"project_role":"client_approver"})
        second, _ = Organization.objects.get_or_create(pk=demo_id("4c/foreign"),defaults={
            "name":"Örnek Kıyı Stüdyosu", "base_currency":"EUR", "timezone":"Europe/Istanbul"})
        manager, _ = Membership.objects.get_or_create(user_id=demo_id("user/finance"),organization=second,defaults={"role":"admin"})
        foreign_party, _ = Party.objects.get_or_create(pk=demo_id("4c/foreign-party"),organization=second,
            defaults={"kind":"client","name":"Kıyı yayıncısı"})
        Project.objects.get_or_create(pk=demo_id("4c/foreign-project"),organization=second,defaults={
            "code":"KIYI-4C","name":"Kıyı prototipi","kind":"client_codev","state":"planned",
            "manager_member":manager,"client_party":foreign_party})
        for role in ACCOUNTS:
            user = User.objects.get(email=values[role.upper()+"_EMAIL"])
            password = values[role.upper()+"_PASSWORD"]
            if not user.check_password(password):
                user.set_password(password)
                user.save(update_fields=["password"])
    print("Sentetik ticari demo hazır. Giriş bilgileri .env.demo-4c içinde.")


if __name__ == "__main__":
    verify_target()
    if sys.argv[1:] == ["--prepare"]:
        prepare()
    elif not sys.argv[1:]:
        call_command("runserver", "127.0.0.1:8003", use_reloader=False, insecure_serving=True)
    else:
        raise SystemExit("serve_demo_4c.py [--prepare]")
