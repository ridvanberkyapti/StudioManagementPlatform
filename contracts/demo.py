from datetime import date

from common.models import File
from common.services import execute_once
from core.management.commands.seed_demo import demo_id
from core.models import Membership, ProjectMember, User
from contracts.services import CommercialProject


def seed_contracts(org, actors, project):
    admin = actors["admin"]
    def populate():
        user = User.objects.create_user("approver@studio.example.invalid", "Demo Müşteri Onaycısı", password=None)
        member = Membership.objects.create(organization=org, user=user, role="client", client_party=project.client_party)
        ProjectMember.objects.create(organization=org, project=project, member=member, project_role="client_approver")
        file = File.objects.create(id=demo_id("commercial-evidence"), organization=org, owner_member=admin,
                                   name="Sentetik kabul paketi", kind="document", visibility="client",
                                   external_url="https://studio.example.invalid/teslimat")
        office = CommercialProject(admin.user, org.pk, project.pk)
        client = CommercialProject(user, org.pk, project.pk)
        day = date(2026, 11, 2)
        fx = dict(currency="EUR", fx_rate="40.200000", fx_date=day, fx_source="Sentetik kur")
        contract = office.create_contract("demo-contract", "Piksel Bahçesi prototipi")["id"]
        office.contract_status("demo-active", contract, "active")
        for n in (1, 2):
            version = office.new_version(f"demo-version-{n}", contract, f"Prototip kapsamı {n}", "1000", "200", **fx)["id"]
            office.send_version(f"demo-send-{n}", version)
        client.decide("demo-contract-accept", "contract_version", version, "accept")
        delivery = office.new_delivery("demo-delivery", contract, "Oynanabilir prototip", "Açılış sahnesi çalışır.",
                                       client_visible=True)["id"]
        office.delivery_status("demo-start", delivery, "in_progress")
        office.submit("demo-submit", delivery, file.pk)
        client.decide("demo-accept", "deliverable", delivery, "accept", 1)
        req = client.new_request("demo-request", contract, "Ek sahne", "İkinci bir sahne", "extra", delivery)["id"]
        office.request_status("demo-review", req, "reviewing")
        quote = office.new_quote("demo-quote", req, **fx)["id"]
        office.quote_item("demo-item-1", quote, "Sahne", "2", "75", 120)
        office.quote_item("demo-item-2", quote, "Ses", "1", "50", 60)
        office.send_quote("demo-send-quote", quote)
        client.decide("demo-quote-accept", "change_quote", quote, "accept")
        bill = office.new_bill("demo-bill", delivery, "Ek sahne alacağı", "200", "40", **fx, change_quote_id=quote)["id"]
        office.billing_status("demo-ready", bill, "ready")
        office.billing_status("demo-recorded", bill, "recorded")
        payment = office.post_payment("demo-pay", day, amount_original="100", **fx)["id"]
        office.allocate("demo-allocation", payment, bill, "100")
        return {"contract": contract, "delivery": delivery, "quote": quote, "bill": bill, "payment": payment}

    return execute_once(actor=admin, action="demo.contracts", request_id="demo-2c",
                        payload={"version": 1}, operation=populate)
