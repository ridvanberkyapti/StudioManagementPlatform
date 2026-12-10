"""Exercise real Django/Chrome in one rolled-back test database transaction.

Run against an already migrated test_studio_management. NODE_PATH must resolve Playwright.
The single-threaded WSGI server uses the same connection as the uncommitted fixtures.
"""
import json
import os
import secrets
import subprocess
import sys
import time
from io import StringIO
from pathlib import Path
from wsgiref.simple_server import WSGIRequestHandler, make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if __name__ == "__main__":
    os.environ.update(DJANGO_SETTINGS_MODULE="config.settings", POSTGRES_DB="test_studio_management")

import django

django.setup()

from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core import signals
from django.core.handlers.wsgi import WSGIHandler
from django.core.management import call_command
from django.db import close_old_connections, connection, transaction
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext

from common.models import Notification
from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization
from core.views import dashboard


class QuietHandler(WSGIRequestHandler):
    def setup(self):
        self.request.settimeout(2)
        super().setup()

    def log_message(self, format, *args):
        pass


def run_browser(script, fixture):
    with make_server("127.0.0.1", 0, StaticFilesHandler(WSGIHandler()), handler_class=QuietHandler) as server:
        server.timeout = 0.2
        process = subprocess.Popen(["node", str(script)],
                                   stdin=subprocess.PIPE, encoding="utf-8", cwd=ROOT)
        try:
            json.dump({**fixture, "url": f"http://127.0.0.1:{server.server_port}"}, process.stdin)
            process.stdin.close()
            deadline = time.monotonic() + 210
            while process.poll() is None and time.monotonic() < deadline:
                server.handle_request()
            if process.poll() != 0:
                raise RuntimeError("Tarayıcı doğrulaması tamamlanamadı.")
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait()


def run():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database()")
        if cursor.fetchone()[0] != "test_studio_management":
            raise RuntimeError("Tarayıcı testi yalnızca ayrı test veritabanında çalışır.")
    # Django normally recycles connections at HTTP boundaries. Keep our outer fixture
    # transaction open across requests in this dedicated, single-threaded process.
    signals.request_started.disconnect(close_old_connections)
    signals.request_finished.disconnect(close_old_connections)
    with transaction.atomic():
        call_command("seed_demo", costing=True, playtest=True, stdout=StringIO())
        call_command("demo_phase2e", stdout=StringIO())
        org = Organization.objects.get(pk=demo_id("org"))
        second = Organization.objects.create(name="İkinci Test Stüdyosu", base_currency="EUR", timezone="UTC")
        accounts = {}
        queries = {}
        for role in ("admin", "finance", "project_manager", "member", "sales", "client", "tester"):
            member = Membership.objects.select_related("user").get(pk=demo_id("member/" + role))
            password = secrets.token_urlsafe(30)
            member.user.set_password(password)
            member.user.save(update_fields=["password"])
            accounts[role] = [member.user.email, password]
            if role == "admin":
                Membership.objects.create(organization=second, user=member.user, role="tester")
                for i in range(14):
                    Notification.objects.create(organization=org, recipient_member=member,
                                                event_key=f"ui-review-{i}", message=f"Örnek bildirim {i+1}",
                                                target_path="/panel/")
            request = RequestFactory().get("/panel/")
            request.user = member.user
            request.session = {"studio_org": str(org.pk)}
            with CaptureQueriesContext(connection) as captured:
                response = dashboard(request)
            assert response.status_code == 200
            queries[role] = len(captured)
        print("Dashboard sorguları:", queries, flush=True)
        run_browser(ROOT / "tools/ui_browser_check.cjs", {"accounts": accounts, "org": str(org.pk), "second": str(second.pk)})
        transaction.set_rollback(True)


if __name__ == "__main__":
    run()
