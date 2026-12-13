from datetime import date, timedelta
from io import StringIO

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.utils import timezone

from common.models import AuditEvent, File, IdempotencyRecord
from contracts.models import BillingItem, Contract, Payment
from core.management.commands.seed_demo import demo_id
from core.models import Contact, Membership, Organization, Party, Project
from crm.models import Opportunity, OpportunityMaterial
from crm.reports import pipeline
from crm.services import PublisherCRM


class CRMTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo",stdout=StringIO())
        cls.org = Organization.objects.get(pk=demo_id("org"))
        cls.project = Project.objects.get(pk=demo_id("project"))
        cls.party = cls.project.client_party
        cls.sales = Membership.objects.get(organization=cls.org,role="sales")
        cls.api = PublisherCRM(cls.sales.user,cls.org.pk)
        cls.opp = cls.api.create("new",party_id=cls.party.pk,type="codev_sale",title="Fırsat",
                                 contact_id=Contact.objects.get(pk=demo_id("contact")).pk)
        cls.today = date(2026,12,7)

    def win(self, opp):
        self.api.edit(opp,"assign-"+str(opp),owner_member_id=self.sales.pk)
        for stage in ("contacted","materials_sent","meeting","proposal","won"):
            self.api.transition(opp,stage,opp+stage)

    def invalid(self,sql,params,expected):
        with self.assertRaises(IntegrityError) as exc, transaction.atomic(), connection.cursor() as c:
            c.execute(sql,params)
            c.execute("SET CONSTRAINTS ALL IMMEDIATE")
        self.assertEqual(exc.exception.__cause__.sqlstate,expected)

    def test_state_machine_history_owner_and_lost(self):
        sql = "UPDATE opportunities SET stage=%s,lost_reason=%s WHERE id=%s"
        self.invalid(sql,["won","",self.opp],"23514")
        self.api.edit(self.opp,"assign",owner_member_id=self.sales.pk)
        self.api.transition(self.opp,"contacted","contact")
        self.api.transition(self.opp,"paused","pause")
        self.assertFalse(self.api.followups("no_action").exists())
        self.invalid(sql,["proposal","",self.opp],"23514")
        self.api.transition(self.opp,"resume","resume")
        self.assertEqual(Opportunity.objects.get(pk=self.opp).stage,"contacted")
        self.invalid(sql,["lost"," \t ",self.opp],"23514")
        self.api.transition(self.opp,"lost","lost",reason="Takvim uyuşmadı")
        self.invalid(sql,["identified","",self.opp],"23514")
        self.assertEqual(AuditEvent.objects.get(request_id="lost").after_json["lost_reason"],"Takvim uyuşmadı")
        self.assertEqual(AuditEvent.objects.get(request_id="assign").before_json["owner_member_id"],None)

    def test_conversion_existing_new_replay_atomicity(self):
        finance = [m.objects.count() for m in (Contract,BillingItem,Payment,Party)]
        with self.assertRaises(ValidationError):
            self.api.convert(self.opp,"early",project_id=self.project.pk)
        self.assertFalse(IdempotencyRecord.objects.filter(request_id="early").exists())
        self.win(self.opp)
        self.assertEqual(self.api.convert(self.opp,"existing",project_id=self.project.pk),str(self.project.pk))
        self.invalid("UPDATE opportunities SET converted_project_id=NULL WHERE id=%s",[self.opp],"23514")
        self.invalid("UPDATE opportunities SET stage='lost',lost_reason='test' WHERE id=%s",[self.opp],"23514")
        other = self.api.create("second",party_id=self.party.pk,type="codev_sale",title="Yeni oyun")
        self.win(other)
        opts = dict(code="S2",name="Yeni proje",manager_id=self.project.manager_member_id)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.api.convert(other,"fail",**dict(opts,code=self.project.code))
        self.assertFalse(IdempotencyRecord.objects.filter(request_id="fail").exists())
        self.assertIsNone(Opportunity.objects.get(pk=other).converted_project_id)
        pid = self.api.convert(other,"convert",**opts)
        self.assertEqual(pid,self.api.convert(other,"convert",**opts))
        self.assertEqual(pid,self.api.convert(other,"repeat"))
        with self.assertRaises(ValidationError):
            self.api.convert(other,"different",project_id=self.project.pk)
        self.assertEqual(Project.objects.get(pk=pid).client_party_id,self.party.pk)
        self.assertEqual([m.objects.count() for m in (Contract,BillingItem,Payment,Party)],finance)
        self.assertEqual(AuditEvent.objects.filter(entity_id=other,action="crm.convert").count(),1)

    def test_followups_currency_and_activity_scope(self):
        alt = self.api.create("second",party_id=self.party.pk,type="publisher_deal",title="Bağımsız",
                              next_followup_on=self.today,estimated_value_original=500,currency="USD")
        self.api.edit(self.opp,"estimate",estimated_value_original=1000,currency="TRY")
        now = timezone.now()
        self.api.activity(self.opp,"call",channel="call",summary="İlk görüşme",next_action="Teklif",
                          occurred_at=now,followup_on=self.today-timedelta(days=1))
        self.api.activity(self.opp,"old",channel="call",summary="Geç girilmiş",occurred_at=now-timedelta(days=1))
        self.assertEqual(len(self.api.history(alt)["activities"]),0)
        self.assertEqual(self.api.followups("today",today=self.today).count(),1)
        self.assertEqual(self.api.followups("overdue",today=self.today).count(),1)
        self.assertEqual(self.api.followups("unassigned",today=self.today).count(),2)
        self.assertEqual(self.api.followups("no_action",today=self.today).count(),1)
        totals = pipeline(self.sales.user,self.org.pk,today=self.today)
        self.assertEqual({r["currency"]:r["estimated_value"] for r in totals},{"TRY":1000,"USD":500})
        self.assertEqual([r["stage_total"] for r in totals],[2,2])
        self.api.transition(alt,"paused","pause")
        self.assertEqual(self.api.followups(today=self.today).count(),1)

    def test_contact_requires_owner_in_service_and_postgres(self):
        with self.assertRaises(ValidationError):
            self.api.transition(self.opp, "contacted", "no-owner")
        self.invalid("UPDATE opportunities SET stage='contacted' WHERE id=%s", [self.opp], "23514")
        self.api.transition(self.opp, "paused", "pause-new")
        self.api.transition(self.opp, "resume", "resume-new")
        self.api.edit(self.opp, "assign-sales", owner_member_id=self.sales.pk)
        self.api.transition(self.opp, "contacted", "first-contact")
        self.api.transition(self.opp, "paused", "pause-contact")
        with self.assertRaises(ValidationError):
            self.api.edit(self.opp, "remove-owner", owner_member_id=None)
        self.invalid("UPDATE opportunities SET owner_member_id=NULL WHERE id=%s", [self.opp], "23514")
        self.invalid("UPDATE memberships SET active=false WHERE id=%s", [self.sales.pk], "23514")
        self.invalid("UPDATE users SET is_active=false WHERE id=%s", [self.sales.user_id], "23514")
        admin = Membership.objects.get(organization=self.org,role="admin")
        self.api.edit(self.opp,"transfer",owner_member_id=admin.pk)
        self.api.transition(self.opp,"resume","resume-contact")
        self.api.transition(self.opp,"lost","close",reason="Örnek")
        self.invalid("UPDATE opportunities SET owner_member_id=NULL WHERE id=%s", [self.opp], "23514")
        with self.assertRaises(ValidationError):
            self.api.edit(self.opp,"historic",owner_member_id=self.sales.pk)
        self.assertEqual(Opportunity.objects.get(pk=self.opp).owner_member_id,admin.pk)

    def test_loss_before_contact_and_foreign_owner(self):
        other = Organization.objects.create(name="Diğer", timezone="UTC", base_currency="TRY")
        foreign = Membership.objects.create(organization=other,user=self.sales.user,role="sales")
        self.invalid("UPDATE opportunities SET owner_member_id=%s WHERE id=%s", [foreign.pk,self.opp], "23514")
        self.api.transition(self.opp,"lost","lost-early",reason="İlk temas öncesi")
        self.assertIsNone(Opportunity.objects.get(pk=self.opp).owner_member_id)

    def test_contact_and_access(self):
        other = Party.objects.create(organization=self.org,kind="publisher",name="Diğer")
        contact = Contact.objects.create(organization=self.org,party=other,name="İsimsiz")
        self.assertFalse(contact.email)
        self.invalid("UPDATE opportunities SET contact_id=%s WHERE id=%s",[contact.pk,self.opp],"23503")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.api.activity(self.opp,"bad",channel="call",summary="X",contact_id=contact.pk)
        for role in ("client","tester","member"):
            user = Membership.objects.get(organization=self.org,role=role).user
            with self.assertRaises(PermissionDenied):
                PublisherCRM(user,self.org.pk).history(self.opp)
            with self.assertRaises(PermissionDenied):
                pipeline(user,self.org.pk)
        finance = Membership.objects.get(organization=self.org,role="finance").user
        self.assertEqual(len(PublisherCRM(finance,self.org.pk).history(self.opp)["activities"]),0)
        manager_api = PublisherCRM(self.project.manager_member.user,self.org.pk)
        self.assertFalse(manager_api.opportunities().exists())
        managed = self.api.create("managed",party_id=self.party.pk,project_id=self.project.pk,type="codev_sale",title="Oyun")
        self.assertNotIn("estimated_value_original",manager_api.opportunities().get(pk=managed))
        with self.assertRaises(PermissionDenied):
            manager_api.edit(managed,"forbidden",title="X")
        org2 = Organization.objects.create(name="Yalıtılmış",timezone="UTC",base_currency="TRY")
        foreign = Party.objects.create(organization=org2,kind="studio",name="Diğer")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.api.create("cross",party_id=foreign.pk,type="codev_sale",title="Test")

    def test_all_stage_pairs_at_database_boundary(self):
        self.api.edit(self.opp,"assign-pairs",owner_member_id=self.sales.pk)
        flow = ["identified","contacted","materials_sent","meeting","proposal","won"]
        for source in [*flow,"paused","lost"]:
            allowed = {source}
            if source in flow[:-1]:
                allowed.update((flow[flow.index(source)+1],"paused","lost"))
            if source == "paused":
                allowed.update(("contacted","lost"))
            for dest in [*flow,"paused","lost"]:
                with self.subTest(source=source,dest=dest), transaction.atomic():
                    try:
                        for stage in (flow[1:flow.index(source)+1] if source in flow else
                                      (["contacted","paused"] if source=="paused" else ["lost"])):
                            Opportunity.objects.filter(pk=self.opp).update(stage=stage,lost_reason="Gerekçe")
                        sql = "UPDATE opportunities SET stage=%s,lost_reason='Gerekçe' WHERE id=%s"
                        if dest in allowed:
                            with connection.cursor() as c:
                                c.execute(sql,[dest,self.opp])
                        else:
                            self.invalid(sql,[dest,self.opp],"23514")
                    finally:
                        transaction.set_rollback(True)

    def test_conversion_rolls_back_project_if_link_fails(self):
        self.win(self.opp)
        with connection.cursor() as cur:
            cur.execute("""CREATE TRIGGER test_refuse_link AFTER UPDATE OF converted_project_id ON opportunities
                FOR EACH ROW EXECUTE FUNCTION crm_history_guard()""")
        with self.assertRaises(IntegrityError):
            self.api.convert(self.opp,"interrupted",code="ROLL",name="Geri alınır",manager_id=self.project.manager_member_id)
        self.assertFalse(Project.objects.filter(organization=self.org,code="ROLL").exists())
        self.assertFalse(IdempotencyRecord.objects.filter(request_id="interrupted").exists())
        self.assertFalse(AuditEvent.objects.filter(request_id="interrupted").exists())
        self.assertIsNone(Opportunity.objects.get(pk=self.opp).converted_project_id)

    def test_party_and_contact_commands(self):
        party = self.api.create_party("party",name="Sentetik",kind="publisher")
        self.assertEqual(party,self.api.create_party("party",name="Sentetik",kind="publisher"))
        first = self.api.create_contact("c1",party_id=party,name="Aynı ad")
        second = self.api.create_contact("c2",party_id=party,name="Aynı ad")
        self.assertNotEqual(first,second)
        self.assertIsNone(Contact.objects.get(pk=first).email)

    def test_synthetic_demo_and_evidence_snapshots(self):
        before = [m.objects.count() for m in (Contract,Payment,BillingItem)]
        out = StringIO()
        call_command("demo_phase2e",stdout=out)
        count = Opportunity.objects.count()
        call_command("demo_phase2e",stdout=out)
        self.assertEqual(count,Opportunity.objects.count())
        self.assertEqual(before,[m.objects.count() for m in (Contract,Payment,BillingItem)])
        self.assertIn("AQ-05 sürüm=2, risk=1",out.getvalue())
        mat = OpportunityMaterial.objects.get()
        self.assertEqual(mat.evidence_snapshot["build"]["number"],202)
        File.objects.filter(pk=mat.file_id).update(version_ref="rev-3")
        self.assertEqual(OpportunityMaterial.objects.get(pk=mat.pk).evidence_snapshot["file"]["version_ref"],"rev-1")
        self.invalid("UPDATE opportunity_materials SET note='X' WHERE id=%s",[mat.pk],"23514")
        for opp in (self.opp, Opportunity.objects.get(project__code="DEMO-2E").id):
            self.invalid("""INSERT INTO opportunity_materials SELECT (jsonb_populate_record(NULL::opportunity_materials,
                to_jsonb(m)||jsonb_build_object('id',gen_random_uuid(),'opportunity_id',%s::uuid))).*
                FROM opportunity_materials m WHERE id=%s""",[opp,mat.pk],"23514")
        with self.assertRaises(PermissionDenied):
            self.api.material(mat.opportunity_id,"hidden",build_id=mat.build_id)
        self.assertNotIn("url",str(self.api.history(mat.opportunity_id)["materials"]))
        self.invalid("""INSERT INTO opportunity_materials SELECT (jsonb_populate_record(NULL::opportunity_materials,
            to_jsonb(m)||jsonb_build_object('id',gen_random_uuid(),'build_id',NULL,'file_id',NULL))).*
            FROM opportunity_materials m WHERE id=%s""",[mat.pk],"23514")
        publisher = Opportunity.objects.get(pk=mat.opportunity_id)
        self.win(str(publisher.pk))
        with self.assertRaises(Party.DoesNotExist):
            self.api.convert(publisher.pk,"newpub",code="NEW",name="Yeni",manager_id=self.project.manager_member_id)
        self.assertEqual(publisher.party.kind,"publisher")
