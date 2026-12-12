"""Check actual commercial UI transactions against the dedicated Phase 4C database."""
import json
import secrets
import subprocess
from decimal import Decimal
from django.db import transaction

from serve_demo_4c import ACCOUNTS, CREDENTIALS, ROOT, demo_id, dotenv_values, verify_target
from common.models import AuditEvent, File
from contracts.models import BillingItem, ChangeQuote, Contract, Decision, Deliverable, PaymentAllocation
from core.models import Membership, Project, ProjectMember


def main():
    verify_target()
    code = "T4C-" + secrets.token_hex(4).upper()
    org = demo_id("org")
    with transaction.atomic():
        project = Project.objects.create(organization_id=org, code=code, name="Ay İskelesi " + code[4:],
            kind="client_codev", state="planned", manager_member_id=demo_id("member/project_manager"),client_party_id=demo_id("party"))
        for email, role in [("approver","client_approver"),("client","client_viewer"),("member","member"),("project_manager","manager")]:
            member = Membership.objects.get(organization_id=org, user__email=email+"@studio.example.invalid")
            ProjectMember.objects.create(organization_id=org, project=project, member=member, project_role=role)
        evidence = File.objects.create(organization_id=org,project=project,owner_member_id=demo_id("member/member"),
            name="Ay İskelesi inceleme paketi",kind="document",visibility="client",external_url="https://studio.example.invalid/iskele")
    config = dotenv_values(CREDENTIALS, interpolate=False)
    fixture = {"org":org,"project":project.pk,"party":project.client_party_id,"file":evidence.pk,"code":code,
        "foreign":demo_id("4c/foreign-project"),"accounts":{
            role:[config[role.upper()+"_EMAIL"],config[role.upper()+"_PASSWORD"]] for role in ACCOUNTS}}
    subprocess.run(["node", str(ROOT/"tools/commercial_browser_check.cjs")], input=json.dumps(fixture,default=str),
                   text=True, encoding="utf8", cwd=ROOT, check=True)
    contract = Contract.objects.get(project=project)
    assert list(contract.contractversion_set.order_by("version_no").values_list("status",flat=True)) == ["superseded","accepted"]
    delivery = Deliverable.objects.get(project=project)
    assert not delivery.client_visible and (delivery.current_submission_no,delivery.status)==(2,"accepted")
    assert list(Decision.objects.filter(deliverable=delivery).order_by("submission_no").values_list("choice",flat=True))==["revision_required","accept"]
    quote = ChangeQuote.objects.get(change_request__project=project)
    assert (quote.status,quote.total_original,quote.effort_minutes,quote.delivery_effect_days)==("approved",200,180,3)
    bill = BillingItem.objects.get(project=project)
    ledger = PaymentAllocation.objects.filter(billing_item=bill)
    paid = sum(ledger.filter(status="active").values_list("allocated_original",flat=True),Decimal(0))
    assert (bill.net_original,bill.tax_original,bill.gross_original,paid,bill.gross_original-paid)==(200,40,240,100,140)
    reversal = ledger.get(status="reversed")
    assert reversal.allocated_original==40 and reversal.reversed_at and reversal.reversed_by_id and reversal.reversal_reason
    assert AuditEvent.objects.filter(entity_id=reversal.pk,action="contracts.reverse_allocation").exists()
    print(f"PostgreSQL {code}: iki sürüm, iki gönderim, onaylı teklif 200 EUR / 180 dk / 3 gün; brüt 240, tahsil 100, açık 140 EUR.")


if __name__ == "__main__":
    main()
