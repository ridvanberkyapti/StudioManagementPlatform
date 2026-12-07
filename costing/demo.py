from datetime import date, timedelta
from decimal import Decimal

from common.services import execute_once
from core.choices import Role
from core.models import Project, ProjectMember
from costing.services import decide, save_expense, save_time, set_allocation, set_capacity, set_rate, submit_time

DEMO_WEEK = date(2026, 11, 2)


def seed_costing(org, actors, core_project):
    admin = actors[Role.ADMIN]
    member = actors[Role.MEMBER]
    manager = actors[Role.PROJECT_MANAGER]
    week = DEMO_WEEK

    def populate():
        project = Project.objects.create(
            organization=org, code="DEMO-COST", name="Sentetik maliyet örneği", state="active",
            kind="owned_steam", manager_member=manager, budget_base=1000, remaining_estimate_base=210,
        )
        ProjectMember.objects.create(organization=org, project=project, member=member, project_role="member")
        set_rate(admin.user, org.pk, member.pk, week, None, Decimal("120.00"))
        for sequence, minutes in enumerate((90, 30), 1):
            entry = save_time(member.user, org.pk, project.pk, week, minutes)
            submit_time(member.user, org.pk, project.pk, entry)
            decide(admin.user, org.pk, entry, "time.approve", f"demo-approval-{sequence}")
        pending = save_time(member.user, org.pk, project.pk, week-timedelta(days=1), 20)
        submit_time(member.user, org.pk, project.pk, pending)
        for sequence, amount in enumerate((10, 5), 1):
            expense = save_expense(admin.user, org.pk, project.pk, expense_type="license", incurred_on=week,
                                   description="Sentetik lisans", currency="EUR", amount_original=amount,
                                   fx_rate=Decimal("4.000000"), fx_date=week, fx_source="sentetik")
            decide(admin.user, org.pk, expense, "expense.approve", f"demo-expense-{sequence}")
        set_capacity(admin.user, org.pk, member.pk, week, 30)
        set_allocation(admin.user, org.pk, member.pk, project.pk, week, 20)
        set_allocation(manager.user, org.pk, member.pk, core_project.pk, week, 15,
                       reason="Sentetik teslim haftasında yönetici onayı")
        return {"project": str(project.pk)}

    return execute_once(actor=admin, action="demo.costing", request_id="demo-2b",
                        payload={"version": 1}, operation=populate)
