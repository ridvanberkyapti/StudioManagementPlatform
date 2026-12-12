"""Commercial workspace acceptance tests against real PostgreSQL."""
from io import StringIO
from uuid import uuid4

from django.core.management import call_command
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from common.models import AuditEvent, IdempotencyRecord, Notification
from contracts.models import (BillingItem, ChangeQuote, ChangeRequest, Contract, ContractVersion, Decision,
                             Deliverable, DeliverableSubmission, Payment, PaymentAllocation)
from contracts.services import CommercialProject
from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization, Party, Project, ProjectMember, User
from releases.models import Build


class CommercialScreenTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        assert connection.settings_dict["NAME"] == "test_studio_management"
        call_command("seed_demo", contracts=True, playtest=True, stdout=StringIO())
        cls.org = demo_id("org")
        cls.project = Project.objects.get(pk=demo_id("project"))
        cls.contract = Contract.objects.get(title="Piksel Bahçesi prototipi")
        cls.version = ContractVersion.objects.get(contract=cls.contract,status="accepted")
        cls.delivered = Deliverable.objects.get(title="Oynanabilir prototip")
        cls.bill = BillingItem.objects.get()
        cls.pay = Payment.objects.get()
        cls.fx = dict(currency="EUR",fx_rate="40.20",fx_date="2026-11-02",fx_source="Örnek kur")
        party = Party.objects.create(organization_id=cls.org,name="Başka müşteri",kind="client")
        user = User.objects.create_user("ikinci@example.invalid","İkinci temsilci")
        Membership.objects.create(organization_id=cls.org,role="client",user=user,client_party=party)
        foreign = Organization.objects.create(name="İkinci stüdyo",base_currency="TRY",timezone="UTC")
        mgr = Membership.objects.create(organization=foreign,user_id=demo_id("user/admin"),role="admin")
        other_party = Party.objects.create(organization=foreign,name="Kıyı",kind="client")
        foreign_project = Project.objects.create(organization=foreign,manager_member=mgr,client_party=other_party,
            code="KIYI",name="Kıyı prototipi",kind="client_codev",state="planned")
        cls.foreign_contract = Contract.objects.create(project=foreign_project,organization=foreign,
            client_party=other_party,title="Kıyı sözleşmesi")

    def login(self,role):
        email = "ikinci@example.invalid" if role=="other" else role+"@studio.example.invalid"
        self.client.force_login(User.objects.get(email=email))
        session = self.client.session
        session["studio_org"] = str(self.org)
        session.save()

    def get(self,name,*args,**params):
        return self.client.get(reverse(name,args=args),params)

    def send(self,name,*args,key=None,**values):
        return self.client.post(reverse(name,args=args),{"workspace_id":self.org,"request_id":key or uuid4(),**values})

    def saved(self,response):
        self.assertEqual(response.status_code,302,
            response.context["form"].errors if response.status_code==200 else response.status_code)
        return response.url.rstrip("/").split("/")[-1]

    def rejected(self,response):
        self.assertContains(response,"İşlem kaydedilemedi")
        self.assertTrue(response.context["form"].errors)

    def test_contract_versions_and_lifecycle(self):
        self.login("admin")
        c = self.saved(self.send("contract_create",title="Ses paketi",project_id=self.project.pk))
        self.rejected(self.send("contract_status",c,status="closed"))
        self.saved(self.send("contract_edit",c,title="Ses üretimi"))
        self.saved(self.send("contract_status",c,status="active"))
        terms = dict(scope_text="Ses kapsamı",net_original="321.23",tax_original="20",**self.fx)
        first = self.saved(self.send("version_create",c,**terms))
        key = uuid4()
        for _ in range(2):
            self.saved(self.send("version_send",first,key=key))
        self.assertEqual(AuditEvent.objects.filter(request_id=key).count(),1)
        self.assertEqual(self.send("version_edit",first,**terms).status_code,403)
        second = self.saved(self.send("version_create",c,**terms))
        self.saved(self.send("version_send",second))
        self.assertEqual(ContractVersion.objects.get(pk=first).status,"superseded")
        self.login("approver")
        self.saved(self.send("trade_decision","version",second,choice="reject"))
        self.assertTrue(Decision.objects.filter(contract_version_id=second,choice="reject").exists())
        self.login("admin")
        third = self.saved(self.send("version_create",c,**terms))
        self.saved(self.send("version_send",third))
        self.login("approver")
        self.saved(self.send("trade_decision","version",third,choice="accept"))
        self.login("admin")
        self.assertEqual(self.send("version_edit",third,**terms).status_code,403)
        close_key = uuid4()
        for _ in range(2):
            self.saved(self.send("contract_status",c,key=close_key,status="closed"))
        self.assertEqual(AuditEvent.objects.filter(request_id=close_key).count(),1)
        self.assertEqual(self.send("contract_edit",c,title="Değişiklik").status_code,403)
        self.assertEqual(Contract.objects.get(pk=c).title,"Ses üretimi")
        cancelled = self.saved(self.send("contract_create",title="Ek paket",project_id=self.project.pk))
        self.rejected(self.send("contract_status",cancelled,status="cancelled"))
        self.saved(self.send("contract_status",cancelled,status="cancelled",reason="Proje kapsamı daraldı"))
        self.assertEqual(Contract.objects.get(pk=cancelled).status,"cancelled")

    def test_evidence_decisions_and_notification_revocation(self):
        self.login("admin")
        d = self.saved(self.send("delivery_create",self.contract.pk,title="Menü",acceptance_criteria="Açılır"))
        self.saved(self.send("delivery_edit",d,title="Menü",acceptance_criteria="Yeni oyun açılır"))
        self.saved(self.send("delivery_status",d,status="in_progress"))
        self.rejected(self.send("delivery_submit",d))
        build = Build.objects.filter(project=self.project,client_visible=True).first()
        wrong_project = Project.objects.create(organization_id=self.org,manager_member_id=self.project.manager_member_id,
            kind="client_codev",state="planned",code="FARKLI",name="Başka proje",client_party=self.project.client_party)
        other_cmd = CommercialProject(User.objects.get(pk=demo_id("user/admin")),self.org,wrong_project.pk)
        oc = other_cmd.create_contract("oc","Başka proje")["id"]
        od = other_cmd.new_delivery("od",oc,"Menü","Ölçüt")["id"]
        other_cmd.delivery_status("os",od,"in_progress")
        self.rejected(self.send("delivery_submit",od,build_id=build.pk))
        self.assertFalse(DeliverableSubmission.objects.filter(deliverable_id=od).exists())
        self.saved(self.send("delivery_share",d,client_visible="on"))
        with self.captureOnCommitCallbacks(execute=True):
            self.saved(self.send("delivery_submit",d,build_id=build.pk))
        event = AuditEvent.objects.get(action="contracts.submit",entity_id=DeliverableSubmission.objects.get(deliverable_id=d).pk)
        n = Notification.objects.get(event_key=str(event.pk),recipient_member__user__email="approver@studio.example.invalid")
        self.login("client")
        self.assertEqual(self.send("trade_decision","delivery",d,choice="accept",submission_no=1).status_code,403)
        self.login("approver")
        self.assertContains(self.client.get(n.target_path,HTTP_ACCEPT="text/html"),"İlgili kaydı aç")
        self.saved(self.send("trade_decision","delivery",d,choice="revision_required",submission_no=1))
        self.login("admin")
        self.saved(self.send("delivery_submit",d,build_id=build.pk,file_id=demo_id("commercial-evidence")))
        self.login("approver")
        self.rejected(self.send("trade_decision","delivery",d,choice="reject",submission_no=1))
        self.saved(self.send("trade_decision","delivery",d,choice="reject",submission_no=2))
        self.assertEqual(Decision.objects.filter(deliverable_id=d).count(),2)
        self.assertEqual(DeliverableSubmission.objects.filter(deliverable_id=d).count(),2)
        sub = DeliverableSubmission.objects.get(deliverable_id=d,submission_no=2)
        url = reverse("delivery_evidence",args=[d,sub.pk,"file"])
        self.assertEqual(self.client.get(url).status_code,302)
        self.login("admin")
        self.saved(self.send("delivery_share",d))
        self.login("approver")
        for path in (url,n.target_path,reverse("delivery",args=[d])):
            self.assertEqual(self.client.get(path,HTTP_ACCEPT="text/html").status_code,404)
        self.assertEqual(self.client.post(reverse("notification_read",args=[self.org,n.pk]),
            {"workspace_id":self.org},HTTP_ACCEPT="text/html").status_code,404)
        n.refresh_from_db()
        self.assertIsNone(n.read_at)

    def test_request_quote_items_and_customer_scope(self):
        self.login("client")
        data = dict(title="Müzik",description="Tema müziği",classification="extra")
        self.assertEqual(self.send("request_create",self.contract.pk,**data).status_code,403)
        self.login("approver")
        req = self.saved(self.send("request_create",self.contract.pk,**data))
        self.login("admin")
        self.saved(self.send("change_status",req,status="reviewing"))
        q = self.saved(self.send("quote_create",req,delivery_effect_days=2,**self.fx))
        values = dict(description="Kayıt",quantity="1.25",unit_price="80",effort_minutes=90)
        self.saved(self.send("item_create",q,**values))
        row = ChangeQuote.objects.get(pk=q)
        self.assertEqual((row.total_original,row.effort_minutes,row.delivery_effect_days),(100,90,2))
        self.saved(self.send("quote_send",q))
        self.assertEqual(self.send("item_create",q,**values).status_code,403)
        self.login("other")
        for route, pk in (("trade_quote",q),("change",req),("trade_contract",self.contract.pk),("delivery",self.delivered.pk)):
            self.assertEqual(self.get(route,pk).status_code,404)
        self.login("approver")
        self.saved(self.send("trade_decision","quote",q,choice="reject"))
        row.refresh_from_db()
        self.assertEqual(row.status,"rejected")
        self.assertEqual(ChangeRequest.objects.get(pk=req).status,"rejected")
        self.login("admin")
        self.assertEqual(self.send("quote_create",req,delivery_effect_days=1,**self.fx).status_code,403)
        approved = ChangeQuote.objects.get(status="approved")
        self.assertEqual(self.get("quote_create",approved.change_request_id).status_code,403)
        self.saved(self.send("change_status",approved.change_request_id,status="completed"))
        self.assertEqual(ChangeRequest.objects.get(pk=approved.change_request_id).status,"completed")
        other = self.saved(self.send("request_create",self.contract.pk,**data))
        self.rejected(self.send("change_status",other,status="cancelled"))
        self.saved(self.send("change_status",other,status="cancelled",reason="Kapsam güncellendi"))
        self.assertEqual(ChangeRequest.objects.get(pk=other).status,"cancelled")

    def test_billing_allocation_and_failed_commands_are_atomic(self):
        self.login("finance")
        d = self.delivered
        bill_data = dict(description="İkinci alacak",source="v:"+str(self.version.pk),net_original=200,tax_original=40,**self.fx)
        self.rejected(self.send("bill_create",d.pk,**{**bill_data,"net_original":1001}))
        bill = self.saved(self.send("bill_create",d.pk,**bill_data))
        self.saved(self.send("bill_status",bill,status="ready"))
        self.saved(self.send("bill_status",bill,status="recorded"))
        self.assertEqual(BillingItem.objects.get(pk=bill).gross_original,240)
        pay = self.saved(self.send("payment_create",client_party_id=self.project.client_party_id,paid_on=self.fx["fx_date"],
            amount_original=100,**self.fx))
        key = uuid4()
        self.rejected(self.send("allocation_create",pay,bill,key=key,amount=101))
        self.assertFalse(IdempotencyRecord.objects.filter(request_id=key).exists())
        self.assertFalse(AuditEvent.objects.filter(request_id=key).exists())
        for _ in range(2):
            self.saved(self.send("allocation_create",pay,bill,key=key,amount=100))
        self.assertEqual(AuditEvent.objects.filter(request_id=key).count(),1)
        self.assertContains(self.get("bill",bill),"140,00 EUR")
        self.rejected(self.send("payment_void",pay,reason="Düzeltme"))
        a = PaymentAllocation.objects.get(payment_id=pay)
        self.rejected(self.send("allocation_reverse",a.pk,reason=""))
        self.saved(self.send("allocation_reverse",a.pk,reason="Yanlış kalem"))
        a.refresh_from_db()
        self.assertEqual(a.status,"reversed")
        self.assertTrue(a.reversed_at and a.reversed_by_id)
        self.saved(self.send("payment_void",pay,reason="Düzeltme"))
        self.assertEqual(Payment.objects.get(pk=pay).status,"void")

    def test_reports_exports_and_finance_grants(self):
        self.login("finance")
        self.saved(self.send("payment_create",client_party_id=self.project.client_party_id,paid_on=self.fx["fx_date"],
            amount_original=55,**{**self.fx,"currency":"USD"}))
        self.assertContains(self.get("trade_report",self.project.pk,currency="USD"),"55,00 USD")
        self.assertNotContains(self.get("trade_report",self.project.pk,currency="EUR"),"USD")
        for fmt in ("csv","pdf"):
            url = reverse("export_report",args=[self.org,"receivables",fmt])
            params = {"project":self.project.pk,"currency":"EUR"}
            self.login("finance")
            result = self.client.get(url,params)
            self.assertEqual(result.status_code,200)
            if fmt=="csv":
                self.assertIn(b"140.00",result.content)
                self.assertNotIn(b"USD",result.content)
            else:
                self.assertTrue(result.content.startswith(b"%PDF"))
            for role in ("member","sales","client","tester","project_manager"):
                self.login(role)
                self.assertEqual(self.client.get(url,params).status_code,403,role)
        ProjectMember.objects.filter(project=self.project,member_id=demo_id("member/project_manager")).update(finance_access=True)
        self.login("project_manager")
        result = self.get("trade_report",self.project.pk)
        self.assertContains(result,"140,00 EUR")
        self.assertNotContains(result,"USD")
        self.assertNotContains(result,"Firma genelinde")
        self.assertEqual(self.get("payments").status_code,403)

    def test_isolation_csrf_archives_and_sensitive_fields(self):
        self.login("admin")
        self.assertEqual(self.get("trade_contract",self.foreign_contract.pk).status_code,404)
        self.rejected(self.send("contract_create",title="Hatalı",project_id=self.foreign_contract.project_id))
        self.assertFalse(Contract.objects.filter(title="Hatalı").exists())
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(User.objects.get(pk=demo_id("user/admin")))
        self.assertEqual(csrf.post(reverse("contract_create"),{"project_id":self.project.pk,"title":"CSRF"}).status_code,403)
        self.assertFalse(Contract.objects.filter(title="CSRF").exists())
        for role in ("sales","project_manager"):
            self.login(role)
            result = self.get("trade_version",self.version.pk)
            self.assertNotContains(result,"EUR")
            self.assertNotIn("Baz toplam",dict(result.context["facts"]))
        self.login("client")
        self.assertEqual(self.get("bills").status_code,403)
        for name,args in (("portal",()),("trade_version",(self.version.pk,)),("delivery",(self.delivered.pk,))):
            response = self.get(name,*args)
            for token in (self.project.code,"Baz toplam","Maliyet tarifesi","Sentetik kur"):
                self.assertNotContains(response,token)
        self.login("admin")
        for state in ("active", "completed", "archived"):
            Project.objects.filter(pk=self.project.pk).update(state=state)
        self.assertContains(self.get("trade_contract",self.contract.pk),self.contract.title)
        self.assertEqual(self.send("contract_edit",self.contract.pk,title="Geçersiz").status_code,403)
        self.contract.refresh_from_db()
        self.assertNotEqual(self.contract.title,"Geçersiz")

    def test_query_counts_with_additional_rows(self):
        self.login("admin")
        q = ChangeQuote.objects.get(status="approved")
        paths = {"trade_contracts":(),"trade_contract":(self.contract.pk,),"deliveries":(),"delivery":(self.delivered.pk,),
                 "changes":(),"change":(q.change_request_id,),"trade_quotes":(),"trade_quote":(q.pk,),
                 "bills":(),"bill":(self.bill.pk,),"payments":(),"payment":(self.pay.pk,),"trade_report":(self.project.pk,)}
        def measure():
            counts = {}
            for name,args in paths.items():
                with CaptureQueriesContext(connection) as queries:
                    self.assertEqual(self.get(name,*args).status_code,200)
                counts[name] = len(queries)
            return counts
        before = measure()
        cmd = CommercialProject(User.objects.get(pk=demo_id("user/admin")),self.org,self.project.pk)
        for i in range(12):
            c = cmd.create_contract(f"c{i}",f"Ölçüm {i}")["id"]
            cmd.new_version(f"v{i}",self.contract.pk,"Ölçüm",1,0,**self.fx)
            cmd.new_delivery(f"d{i}",c,"Paket","Kriter")
            r = cmd.new_request(f"r{i}",self.contract.pk,"Talep","Ölçüm","extra")["id"]
            cmd.request_status(f"s{i}",r,"reviewing")
            offer = cmd.new_quote(f"q{i}",r,**self.fx)["id"]
            cmd.quote_item(f"i{i}",offer,"Kalem",1,1,1)
            pay = cmd.post_payment(f"p{i}",self.fx["fx_date"],amount_original=1,**self.fx)["id"]
            cmd.allocate(f"a{i}",pay,self.bill.pk,1)
            cmd.new_bill(f"b{i}",self.delivered.pk,"Kalem",1,0,**self.fx,contract_version_id=self.version.pk)
        self.assertEqual(before,measure())
        page = self.get("trade_contracts",page_size=2,page=2)
        self.assertEqual(len(page.context["rows"]),2)
        self.assertFalse(self.get("trade_contracts",page_size=101).context["rows"])
        print("4C · başlangıç / +12 örnek SQL sayıları:",before)
