from datetime import date
from decimal import Decimal
from io import StringIO
from uuid import uuid4

from django.core.management import call_command
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from common.models import AuditEvent
from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization, Project, ProjectMember, Task, User
from costing.models import Allocation, CapacityWeek, CostRate, Expense, TimeEntry


class WorkflowScreenTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo",costing=True,contracts=True,playtest=True,stdout=StringIO())
        cls.org=demo_id("org")
        cls.project=demo_id("project")
        cls.manager=demo_id("member/project_manager")
        cls.member=demo_id("member/member")
        cls.foreign=Organization.objects.create(name="Başka stüdyo",base_currency="EUR",timezone="UTC")
        other=Membership.objects.create(user_id=demo_id("user/sales"),organization=cls.foreign,role="admin")
        cls.other_project=Project.objects.create(organization=cls.foreign,manager_member=other,code="OTHER",name="Yabancı proje",kind="owned_mobile",state="idea")

    def login(self,role):
        self.client.force_login(User.objects.get(pk=demo_id("user/"+role)))
        session=self.client.session
        session["studio_org"]=str(self.org)
        session.save()

    def send(self,route,*args,key=None,**fields):
        return self.client.post(reverse(route,args=args),{"workspace_id":self.org,"request_id":key or uuid4(),**fields})

    def ok(self,response):
        self.assertEqual(response.status_code,302, response.context["form"].errors if response.status_code==200 and response.context else response.status_code)

    def test_directory_and_settings(self):
        self.login("admin")
        data=dict(full_name="Örnek kişi",email="uye@example.invalid",role="client")
        self.assertContains(self.send("member_create",**data),"firma seçin")
        self.ok(self.send("member_create",client_party_id=demo_id("party"),**data))
        m=Membership.objects.get(user__email=data["email"])
        self.assertFalse(m.user.has_usable_password())
        self.assertContains(self.send("member_create",client_party_id=demo_id("party"),**data),"zaten stüdyoya bağlı")
        self.ok(self.send("member_edit",m.pk,role="member",active="on"))
        m.refresh_from_db()
        self.assertEqual((m.active,m.role,m.client_party_id),(True,"member",None))
        self.ok(self.send("member_edit",m.pk,role="member"))
        self.assertFalse(Membership.objects.get(pk=m.pk).active)
        self.assertContains(self.send("member_edit",demo_id("member/admin"),role="member"),"başka bir etkin yönetici")
        self.assertEqual(self.client.get(reverse("member_edit",args=[self.other_project.manager_member_id])).status_code,404)
        org=Organization.objects.get(pk=self.org)
        self.assertIsNotNone(org.currency_locked_at)
        self.ok(self.send("studio_edit",name="Yeni stüdyo adı",base_currency="EUR",timezone="Europe/Istanbul"))
        org.refresh_from_db()
        self.assertEqual((org.base_currency,org.name),("TRY","Yeni stüdyo adı"))
        self.assertEqual(self.client.get(reverse("studio_create")).status_code,403)
        self.login("member")
        self.assertEqual(self.client.get(reverse("members")).status_code,403)

    def test_project_team_task_lifecycle(self):
        self.login("admin")
        data=dict(code="EKRAN",name="Yeni oyun",kind="client_codev",manager_id=self.manager,platforms=["web"])
        self.assertContains(self.send("project_create",**data),"firma seçin")
        data["client_party_id"]=demo_id("party")
        self.ok(self.send("project_create",**data))
        p=Project.objects.get(code="EKRAN")
        self.assertIsNone(p.budget_base)
        self.assertContains(self.send("project_create",**data),"proje kodu")
        self.ok(self.send("team_add",p.pk,member_id=self.member,project_role="member"))
        self.assertContains(self.send("team_add",p.pk,member_id=self.member,project_role="member"),"zaten")
        self.ok(self.send("platforms",p.pk,platforms=["web","steam"]))
        self.assertEqual(p.projectplatform_set.count(),2)
        task=dict(title="Çizim",status="blocked",priority="high",owner_member_id=self.member)
        self.assertContains(self.send("task_create",p.pk,**task),"açıklama girin")
        task["blocked_reason"]="Malzeme bekleniyor"
        self.ok(self.send("task_create",p.pk,**task))
        t=Task.objects.get(project=p,title="Çizim")
        self.assertEqual(t.status,"blocked")
        self.assertContains(self.client.get(reverse("tasks"),{"project":p.pk,"status":"blocked"}),"Çizim")
        self.assertContains(self.client.get(reverse("projects"),{"q":"EKRAN","platform":"steam"}),"Yeni oyun")
        self.assertEqual(self.client.get(reverse("project",args=[self.other_project.pk])).status_code,404)
        self.assertContains(self.send("project_state",p.pk,state="archived"),"kaydedilemedi")
        for state in ("planned","active","paused","active","completed"):
            self.ok(self.send("project_state",p.pk,state=state))
        self.assertContains(self.send("project_state",p.pk,state="active"),"gerekçe")
        self.ok(self.send("project_state",p.pk,state="active",reason="Ek teslim"))
        self.ok(self.send("project_state",p.pk,state="completed"))
        self.ok(self.send("project_state",p.pk,state="archived"))
        self.assertNotContains(self.client.get(reverse("project",args=[p.pk])),"Projeyi düzenle")
        self.assertEqual(self.send("task_edit",t.pk,**task).status_code,403)
        self.assertEqual(self.send("platforms",p.pk,platforms=["android"]).status_code,403)
        self.assertTrue(AuditEvent.objects.filter(entity_id=p.pk,action="core.project_state").exists())

    def test_task_scope_and_revocation(self):
        self.login("project_manager")
        data=dict(title="Kapsam",status="todo",priority="normal",owner_member_id=demo_id("member/tester"))
        self.assertContains(self.send("task_create",self.project,**data),"kaydedilemedi")
        data["owner_member_id"]=self.member
        from contracts.models import Deliverable
        foreign_del=Deliverable.objects.first()
        sibling=Project.objects.exclude(pk=foreign_del.project_id).get(code="DEMO-COST")
        self.assertContains(self.send("task_create",sibling.pk,deliverable_id=foreign_del.pk,**data),"kaydedilemedi")
        self.assertFalse(Task.objects.filter(title="Kapsam").exists())
        self.login("member")
        t=Task.objects.get(pk=demo_id("task"))
        self.ok(self.send("task_edit",t.pk,status="done",title="Değişmesin"))
        t.refresh_from_db()
        self.assertEqual((t.title,t.status),("Örnek görev","done"))
        Membership.objects.filter(pk=self.member).update(active=False)
        self.assertEqual(self.send("task_edit",t.pk,status="todo").status_code,403)

    def test_time_decision_replay_and_visibility(self):
        self.login("member")
        key=uuid4()
        vals=dict(work_date="2027-01-04",minutes=80,note="Kayıt kontrolü")
        self.ok(self.send("time_create",self.project,key=key,**vals))
        self.ok(self.send("time_create",self.project,key=key,**vals))
        t=TimeEntry.objects.get(note="Kayıt kontrolü")
        self.assertContains(self.send("time_create",self.project,work_date="2027-01-04",minutes=1400),"kaydedilemedi")
        self.assertNotContains(self.client.get(reverse("time",args=[t.pk])),"rate_snapshot")
        self.assertEqual(self.client.get(reverse("rates")).status_code,403)
        self.ok(self.send("time_action",t.pk,"submit"))
        self.login("finance")
        self.assertEqual(self.send("time_action",t.pk,"approve").status_code,403)
        self.login("project_manager")
        self.ok(self.send("time_action",t.pk,"return",reason="Süreyi kontrol et"))
        self.login("member")
        self.ok(self.send("time_edit",t.pk,**{**vals,"minutes":90}))
        self.ok(self.send("time_action",t.pk,"submit"))
        self.login("project_manager")
        existing=TimeEntry.objects.get(work_date="2026-11-01",status="submitted")
        self.assertContains(self.send("time_action",existing.pk,"approve"),"geçerli tarife yok")
        existing.refresh_from_db()
        self.assertEqual(existing.status,"submitted")
        key=uuid4()
        self.ok(self.send("time_action",t.pk,"approve",key=key))
        self.ok(self.send("time_action",t.pk,"approve",key=key))
        self.assertEqual(AuditEvent.objects.filter(action="time.approve",entity_id=t.pk).count(),1)
        self.ok(self.send("time_action",t.pk,"correct",corrected_minutes=60,reason="Ölçüm düzeltmesi"))
        t.refresh_from_db()
        self.assertEqual((t.minutes,t.cost_base),(60,Decimal("120.00")))
        self.login("admin")
        self.assertContains(self.client.get(reverse("time",args=[t.pk])),"Ölçüm düzeltmesi")
        self.login("member")
        self.assertEqual(self.send("time_edit",t.pk,**vals).status_code,403)
        self.assertNotContains(self.client.get(reverse("times")),"Saatlik maliyet")

    def test_rate_expense_and_exports(self):
        self.login("finance")
        vals=dict(member_id=demo_id("member/sales"),hourly_base="64.50",valid_from="2027-01-01")
        self.ok(self.send("rate_create",**vals))
        self.assertContains(self.send("rate_create",**vals),"çakışıyor")
        self.assertEqual(CostRate.objects.filter(member_id=vals["member_id"]).count(),1)
        exp=dict(expense_type="license",description="Lisans denemesi",incurred_on="2027-01-04",
                 currency="USD",amount_original="12.50",fx_rate="2.000000",fx_date="2027-01-04",fx_source="Sentetik")
        self.assertContains(self.send("expense_create",self.project,**{**exp,"expense_type":"labor"}),"kaydedilemedi")
        self.ok(self.send("expense_create",self.project,**exp))
        e=Expense.objects.get(description=exp["description"])
        self.ok(self.send("expense_edit",e.pk,**{**exp,"document_ref":"Örnek 7"}))
        self.ok(self.send("expense_action",e.pk,"approve"))
        e.refresh_from_db()
        self.assertEqual((e.status,e.amount_base),("approved",Decimal("25.00")))
        self.assertContains(self.client.get(reverse("cost_report",args=[self.project])),"25,00 TRY")
        for fmt in ("csv","pdf"):
            res=self.client.get(reverse("export_report",args=[self.org,"costs",fmt]),{"project":self.project})
            self.assertIn(b"25.00" if fmt=="csv" else b"%PDF",res.content)
        self.assertContains(self.send("expense_action",e.pk,"void"),"kaydedilemedi")
        self.ok(self.send("expense_action",e.pk,"void",reason="Yinelenen belge"))
        self.assertEqual(Expense.objects.get(pk=e.pk).status,"void")
        self.assertEqual(self.send("expense_edit",e.pk,**exp).status_code,403)
        self.login("member")
        self.assertEqual(self.client.get(reverse("export_report",args=[self.org,"costs","csv"]),{"project":self.project}).status_code,403)

    def test_weekly_planning_and_overage(self):
        self.login("admin")
        monday="2027-01-04"
        self.assertContains(self.send("capacity_edit",member_id=self.member,week_start="2027-01-05",hours=6),"pazartesi")
        for h in (7,8):
            self.ok(self.send("capacity_edit",member_id=self.member,week_start=monday,hours=h))
        self.assertEqual(CapacityWeek.objects.filter(member_id=self.member,week_start=monday).count(),1)
        self.login("project_manager")
        vals=dict(member_id=self.member,week_start=monday,hours=10)
        self.assertContains(self.send("allocation_edit",self.project,**vals),"kaydedilemedi")
        self.ok(self.send("allocation_edit",self.project,reason="Teslim haftası",**vals))
        self.ok(self.send("allocation_edit",self.project,reason="Teslim haftası",**vals))
        self.assertEqual(Allocation.objects.filter(week_start=monday,member_id=self.member,project_id=self.project).count(),1)
        self.login("member")
        response=self.client.get(reverse("team"),{"week":monday})
        self.assertContains(response,"Kapasite aşıldı")
        self.assertEqual(response.context["rows"][0][1:5],[8,10,0,2])
        self.assertEqual(self.client.get(reverse("capacity_edit")).status_code,403)
        self.assertTrue(all(row[0]=="Demo Member" for row in response.context["rows"]))

    def test_paging_and_csrf(self):
        self.login("admin")
        def count():
            with CaptureQueriesContext(connection) as log:
                response=self.client.get(reverse("projects"),{"page_size":10})
                self.assertEqual(response.status_code,200)
            return len(log)
        small=count()
        Project.objects.bulk_create([Project(organization_id=self.org,manager_member_id=self.manager,code=f"LOAD{i}",name=f"Oyun {i}",kind="owned_mobile",state="idea") for i in range(32)])
        self.assertEqual(small,count())
        response=self.client.get(reverse("projects"),{"page_size":10,"page":2})
        self.assertEqual(len(response.context["rows"]),10)
        self.assertContains(self.client.get(reverse("projects"),{"page_size":999}),"100")
        http=Client(enforce_csrf_checks=True)
        http.force_login(User.objects.get(pk=demo_id("user/admin")))
        self.assertEqual(http.post(reverse("project_create"),{}).status_code,403)
        self.assertEqual(self.client.post(reverse("project_create"),{"workspace_id":self.foreign.pk}).status_code,403)
        self.assertContains(self.client.get(reverse("dashboard")),reverse("tasks")+"?queue=open")

    def test_provisioning_and_current_project_permissions(self):
        self.login("admin")
        # This identity and the new studio exist only inside the rolled-back test.
        admin = User.objects.get(pk=demo_id("user/admin"))
        admin.is_superuser = True
        admin.save(update_fields=["is_superuser"])
        self.ok(self.send("studio_create", name="Yeni sentetik stüdyo", base_currency="EUR", timezone="UTC"))
        new = Organization.objects.get(name="Yeni sentetik stüdyo")
        self.assertTrue(Membership.objects.filter(organization=new, user=admin, active=True, role="admin").exists())
        self.assertContains(self.client.get(reverse("studio")), "Yeni sentetik stüdyo")
        self.assertEqual(self.client.get(reverse("project",args=[self.project])).status_code,404)
        self.login("project_manager")
        self.assertEqual(self.client.get(reverse("dashboard")).context["missing"], 1)
        self.assertEqual(len(self.client.get(reverse("times"),{"rate":"missing"}).context["rows"]), 1)
        rate = reverse("project_rates", args=[self.project,self.member])
        budget = reverse("cost_report", args=[self.project])
        for address in (rate,budget):
            self.assertEqual(self.client.get(address).status_code,404)
        project_role = ProjectMember.objects.get(project_id=self.project, member_id=self.manager)
        self.login("admin")
        params = dict(member_id=self.manager, project_role="manager", finance_access="on")
        self.ok(self.send("team_edit",self.project,project_role.pk,**params))
        self.login("project_manager")
        self.assertContains(self.client.get(rate),"Saatlik maliyet")
        self.assertContains(self.client.get(budget),"Onaylı işçilik")
        self.assertEqual(self.client.get(reverse("team_edit",args=[self.project,project_role.pk])).status_code,403)
        self.login("member")
        other_task = Task.objects.create(organization_id=self.org, project_id=self.project, owner_member_id=self.manager,
                                         title="Yöneticiye özel", status="todo", priority="normal")
        self.assertNotContains(self.client.get(reverse("time_create",args=[self.project])), other_task.title)
        self.assertContains(self.send("time_create",self.project,work_date="2027-01-04",minutes=10,task_id=other_task.pk),
                            "kaydedilemedi")
        self.assertFalse(TimeEntry.objects.filter(task=other_task).exists())

    def test_query_counts_across_screen_sizes(self):
        self.login("admin")
        week = date(2026, 11, 2)
        routes = {
            "studio": (), "members": (), "projects": (), "project": (self.project,),
            "project_team": (self.project,), "tasks": (), "task": (demo_id("task"),),
            "times": (), "reviews": (), "rates": (), "expenses": (), "cost_report": (self.project,),
            "team": (), "allocations": (), "project_create": (), "task_create": (self.project,),
            "rate_create": (), "expense_create": (self.project,), "capacity_edit": (),
        }
        def measure():
            totals = {}
            for route, args in routes.items():
                with CaptureQueriesContext(connection) as log:
                    response = self.client.get(reverse(route,args=args), {"week":week})
                    self.assertEqual(response.status_code, 200, route)
                totals[route] = len(log)
            return totals
        before = measure()
        for index in range(12):
            user = User.objects.create_user(f"performans-{index}@example.invalid", f"Örnek {index}")
            employee = Membership.objects.create(organization_id=self.org,user=user,role="member")
            scoped = dict(organization_id=self.org,member=employee)
            project = Project.objects.create(organization_id=self.org,manager_member_id=self.manager,code=f"OLC-{index}",
                                             name=f"Ölçüm {index}",kind="owned_mobile",state="idea")
            ProjectMember.objects.create(**scoped,project=project,project_role="member")
            ProjectMember.objects.create(**scoped,project_id=self.project,project_role="member")
            task = Task.objects.create(project=project,organization_id=self.org,owner_member=employee,
                                       title="Ölçüm",status="todo",priority="normal")
            entry = TimeEntry.objects.create(**scoped,project=project,task=task,minutes=10,work_date=week)
            TimeEntry.objects.filter(pk=entry.pk).update(status="submitted")
            CostRate.objects.create(**scoped,valid_from=week,hourly_base=20)
            CapacityWeek.objects.create(**scoped,week_start=week,available_hours=8)
            Allocation.objects.create(**scoped,project=project,week_start=week,planned_hours=2)
            Expense.objects.create(project=project,organization_id=self.org,description="Sentetik",incurred_on=week,
                                   expense_type="license",currency="TRY",amount_original=5,fx_rate=1,fx_date=week,fx_source="Ölçüm")
        after = measure()
        self.assertEqual(before, after)
        print("4B · temel ekranların SQL sayıları (başlangıç / +12 örnek):", after)
