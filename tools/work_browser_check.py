"""Run the Core/Costing Chrome scenarios against the isolated local demo."""
import json
import secrets
import subprocess
from datetime import date, timedelta
from decimal import Decimal

from serve_demo_4b import ROOT, connection, demo_id, dotenv_values
from django.core import signals
from django.db import close_old_connections, transaction

from core.models import Membership, Organization, Project, User
from costing.models import Allocation, CapacityWeek, CostRate, Expense, TimeEntry
from ui_browser_check import run_browser


def check_studio_creation(org):
    # Keep the platform user's credentials, session, and new studio invisible
    # to other connections. The short-lived HTTP listener shares this transaction.
    signals.request_started.disconnect(close_old_connections)
    signals.request_finished.disconnect(close_old_connections)
    name = "Sentetik Kurulum " + secrets.token_hex(4)
    try:
        with transaction.atomic():
            password = secrets.token_urlsafe(30)
            email = "kurulum-" + secrets.token_hex(4) + "@studio.example.invalid"
            actor = User.objects.create_user(email, "Kurulum denetimi", password, is_superuser=True)
            Membership.objects.create(organization_id=org, user=actor, role="admin")
            run_browser(ROOT / "tools/work_browser_check.cjs",
                        {"provision": True, "studioName": name, "accounts": {"provisioner": [email, password]}})
            assert Organization.objects.get(name=name).membership_set.filter(user=actor, role="admin").exists()
            transaction.set_rollback(True)
    finally:
        signals.request_started.connect(close_old_connections)
        signals.request_finished.connect(close_old_connections)
    assert not User.objects.filter(email=email).exists() and not Organization.objects.filter(name=name).exists()
    print("Yetkili stüdyo kurulumu, ilk üyelik ve test işleminin geri alınması doğrulandı.")


def main():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(),current_setting('transaction_read_only')")
        if cursor.fetchone() != ("studio_demo_4b", "off"):
            raise RuntimeError("Tarayıcı testi yazılabilir studio_demo_4b gerektirir.")
    org = demo_id("org")
    roles = ("admin", "member", "project_manager", "finance", "sales", "client", "tester")
    config = dotenv_values(ROOT / ".env.demo-4b", interpolate=False)
    member = demo_id("member/member")
    week = date(2027, 1, 4)
    while (CapacityWeek.objects.filter(member_id=member, week_start=week).exists()
           or TimeEntry.objects.filter(member_id=member, work_date=week).exists()):
        week += timedelta(weeks=1)
    code = "P4B-" + secrets.token_hex(3).upper()
    fixture = {
        "org": org, "second": demo_id("4b/second"), "foreign": demo_id("4b/foreign"),
        "member": member, "manager": demo_id("member/project_manager"), "party": demo_id("party"),
        "week": week, "code": code,
        "accounts": {role: [config[role.upper()+"_EMAIL"], config[role.upper()+"_PASSWORD"]] for role in roles},
    }
    subprocess.run(["node", str(ROOT / "tools/work_browser_check.cjs")],
                   input=json.dumps(fixture, default=str), text=True, encoding="utf-8", cwd=ROOT, check=True)
    project = Project.objects.get(code=code, organization_id=org)
    employee = Membership.objects.get(user__email=f"{code.lower()}@studio.example.invalid", organization_id=org)
    assert project.state == "archived" and project.projectplatform_set.count() == 2
    assert project.task_set.get().status == "in_progress"
    entry = TimeEntry.objects.get(project=project)
    assert (entry.status, entry.minutes, entry.cost_base) == ("approved", 90, Decimal("180.00"))
    expense = Expense.objects.get(project=project)
    assert (expense.status, expense.amount_base) == ("void", Decimal("25.00"))
    assert CostRate.objects.get(member=employee).hourly_base == Decimal("64.50")
    assert Allocation.objects.get(project=project, member_id=member).planned_hours == Decimal("10")
    assert Membership.objects.get(pk=member).active
    print(f"PostgreSQL: studio_demo_4b · {code} · {week} · 90 dk / 180 TRY · 25 TRY iptal · 10/8 sa.")
    check_studio_creation(org)


if __name__ == "__main__":
    main()
