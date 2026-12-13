"""Install and exercise an opt-in RLS pilot on the isolated performance DB only."""
from contextlib import contextmanager
from datetime import date
import os
from pathlib import Path
import re
from secrets import token_urlsafe
import sys
from uuid import uuid4

import psycopg
from psycopg import sql

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE","config.settings")
import django
django.setup()
from django.conf import settings
from django.db import connection, transaction
from django.test import Client, override_settings
from django.urls import reverse
from common.models import Notification
from core.models import Membership, Organization, Party, Project, User
from crm.models import Opportunity
from crm.management.commands.notify_followups import deliver_due


@contextmanager
def tenant(user, selected):
    """Caller has authenticated the actor. The DB independently verifies active membership."""
    with transaction.atomic(), connection.cursor() as cur:
        cur.execute("SELECT set_config('piksel.actor',%s,true)",[str(user)])
        cur.execute("SELECT set_config('piksel.org',%s,true)",[str(selected)])
        yield


class PilotRequestContext:
    def __init__(self, response):
        self.response=response

    def __call__(self, request):
        user=request.user
        if not user.is_authenticated:
            return self.response(request)
        with tenant(user.pk,""):
            allowed=list(Membership.objects.filter(user=user,active=True).order_by("organization__name","pk")
                         .values_list("organization_id",flat=True))
            current=next((org for org in allowed if str(org)==request.session.get("studio_org")),next(iter(allowed),None))
            with tenant(user.pk,current or ""):
                return self.response(request)


def install(db,role):
    ident=sql.Identifier(role)
    with psycopg.connect(dbname=db,host="127.0.0.1",user=os.environ["PGUSER"],password=os.environ["PGPASSWORD"]) as admin:
        tables=[t for t, in admin.execute("""SELECT table_name FROM information_schema.columns
            WHERE table_schema='public' AND column_name='organization_id' ORDER BY 1""")]
        assert len(tables)==44
        existing=admin.execute("select rolcanlogin,rolsuper,rolbypassrls,rolcreaterole,rolcreatedb from pg_roles where rolname=%s",(role,)).fetchone()
        if existing is None:
            admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEROLE NOCREATEDB").format(ident))
        else: assert not any(existing)
        admin.execute("SET LOCAL ROLE studio_app")
        admin.execute("""CREATE OR REPLACE FUNCTION public.pilot_effective_org() RETURNS uuid LANGUAGE sql STABLE
            SECURITY DEFINER SET search_path=pg_catalog AS $$
            SELECT m.organization_id FROM public.memberships m JOIN public.users u ON u.id=m.user_id
            WHERE m.organization_id=nullif(current_setting('piksel.org',true),'')::uuid
              AND m.user_id=nullif(current_setting('piksel.actor',true),'')::uuid AND m.active AND u.is_active $$""")
        admin.execute("REVOKE ALL ON FUNCTION public.pilot_effective_org() FROM PUBLIC")
        admin.execute(sql.SQL("GRANT EXECUTE ON FUNCTION public.pilot_effective_org() TO {}").format(ident))
        admin.execute(sql.SQL("GRANT SELECT ON users, organizations TO {}").format(ident))
        admin.execute(sql.SQL("GRANT UPDATE(last_login) ON users TO {}").format(ident))
        admin.execute(sql.SQL("GRANT SELECT,INSERT,UPDATE,DELETE ON django_session TO {}").format(ident))
        for table in tables:
            t=sql.Identifier(table)
            # Only the pilot's known policies are replaced on its dedicated database.
            admin.execute(sql.SQL("ALTER TABLE {} ENABLE ROW LEVEL SECURITY").format(t))
            admin.execute(sql.SQL("DROP POLICY IF EXISTS piksel_tenant ON {}").format(t))
            admin.execute(sql.SQL("CREATE POLICY piksel_tenant ON {} TO {} USING (organization_id=(SELECT public.pilot_effective_org())) WITH CHECK (organization_id=(SELECT public.pilot_effective_org()))").format(t,ident))
            if table=="audit_events":
                admin.execute(sql.SQL("REVOKE UPDATE,DELETE ON {} FROM {}").format(t,ident))
                admin.execute(sql.SQL("GRANT SELECT,INSERT ON {} TO {}").format(t,ident))
            else:
                admin.execute(sql.SQL("GRANT SELECT,INSERT,UPDATE,DELETE ON {} TO {}").format(t,ident))
        admin.execute("DROP POLICY IF EXISTS piksel_own_memberships ON memberships")
        admin.execute(sql.SQL("""CREATE POLICY piksel_own_memberships ON memberships FOR SELECT TO {}
            USING (user_id=nullif(current_setting('piksel.actor',true),'')::uuid)""").format(ident))
    return len(tables)


def main():
    db=connection.settings_dict["NAME"]
    if not re.fullmatch(r"studio_load_6b_[0-9a-f]{8}",db): raise SystemExit("Yalnız yük hedefinde çalıştırın.")
    role="piksel_runtime_"+db[-8:]
    tables=install(db,role)
    password=token_urlsafe(32)
    a=Organization.objects.get(name="Yük profili")
    b,_=Organization.objects.get_or_create(name="İzolasyon örneği",defaults={"timezone":"UTC","base_currency":"TRY"})
    actor=User.objects.get(email="load0@example.invalid")
    actor.set_password(password);actor.save(update_fields=["password"])
    mb,_=Membership.objects.get_or_create(user=actor,organization=b,defaults={"role":"admin"})
    other,_=Project.objects.get_or_create(organization=b,code="PILOT",defaults={"kind":"owned_steam","state":"active","manager_member":mb,"name":"İzolasyon örneği"})
    publisher,_=Party.objects.get_or_create(organization=b,kind="publisher",name="Örnek yayıncı")
    opp=Opportunity.objects.create(organization=b,party=publisher,owner_member=mb,type="publisher_deal",
                                   title="Takip denemesi",next_followup_on=date.today())
    project=Project.objects.filter(organization=a).order_by("code").first()
    # All new Django connections assume the restricted role. No password-bearing runtime role is provisioned.
    connection.close()
    connection.settings_dict.update(USER=os.environ["PGUSER"],PASSWORD=os.environ["PGPASSWORD"])
    connection.settings_dict["OPTIONS"]={**connection.settings_dict["OPTIONS"],"options":"-c role="+role}
    with connection.cursor() as cur:
        cur.execute("SELECT current_user, has_table_privilege(current_user,'projects','TRUNCATE')")
        assert cur.fetchone()==(role,False)
    assert not Project.objects.exists()
    for org,p in ((a,project),(b,other)):
        with tenant(actor.pk,org.pk):
            assert Project.objects.filter(pk=p.pk).exists()
            assert not Project.objects.exclude(organization=org).exists()
            assert Project.objects.exclude(organization=org).update(name="Örnek")==0
            deliver_due(org.pk,date.today())
            if org==b:
                event=f"crm.followup:{opp.pk}:{date.today().isoformat()}"
                assert Notification.objects.filter(organization=b,event_key=event).count()==1
                deliver_due(org.pk,date.today())
                assert Notification.objects.filter(organization=b,event_key=event).count()==1
        assert not Project.objects.exists()
    stranger=User.objects.get(email="load11@example.invalid")
    with tenant(stranger.pk,b.pk): assert not Project.objects.exists()
    middleware=[*settings.MIDDLEWARE,"__main__.PilotRequestContext"]
    with override_settings(MIDDLEWARE=middleware,ALLOWED_HOSTS=["testserver"]):
        c=Client()
        assert c.post("/",{"username":actor.email,"password":password}).status_code==302
        for org,p,foreign in ((a,project,other),(b,other,project)):
            assert c.post(reverse("switch_org",args=[org.pk])).status_code==302
            assert c.get(reverse("project",args=[p.pk])).status_code==200
            assert c.get(reverse("project",args=[foreign.pk])).status_code==404
            assert c.get(reverse("inbox")).status_code==200
            assert c.get(reverse("export_report",args=[org.pk,"costs","csv"]),{"project":p.pk}).status_code==200
        assert not Project.objects.exists()
    print("PASS",tables,"RLS tables, two tenants, restricted runtime, login/switch, reads, report/export, inbox and scoped followup; no residual tenant")


if __name__=="__main__": main()
