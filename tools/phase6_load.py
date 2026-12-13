"""Measure real loopback HTTP requests and PostgreSQL plans on an isolated dataset."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from math import ceil
import os
from pathlib import Path
import re
import sys
from threading import Barrier
from time import perf_counter
import tracemalloc

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django
django.setup()
from django.conf import settings
from django.db import connection, connections, transaction
from django.test import Client
from django.urls import reverse
from requests import Session

from core.models import Membership, Organization, Project, ProjectMember, Task, User
from costing.models import TimeEntry


@transaction.atomic
def seed():
    org = Organization.objects.create(name="Yük profili", base_currency="TRY", timezone="UTC")
    users = User.objects.bulk_create([User(email=f"load{i}@example.invalid", password="!", full_name=f"Örnek {i}")
                                      for i in range(100)])
    members = Membership.objects.bulk_create([Membership(organization=org, user=u, role="admin" if i<10 else "member")
                                               for i,u in enumerate(users)])
    projects = Project.objects.bulk_create([Project(organization=org, manager_member=members[i%10], kind="owned_steam",
                   state="active", name=f"Proje {i}", code=f"LOAD-{i:03}") for i in range(100)])
    ProjectMember.objects.bulk_create([ProjectMember(organization=org,project=p,member=m,project_role="member")
                                       for p,m in zip(projects,members)])
    Task.objects.bulk_create([Task(organization=org,project=projects[i%100],title=f"Görev {i}",status="todo",
                                   owner_member=members[i%100],priority="normal") for i in range(5000)],batch_size=500)
    for day in range(200):
        TimeEntry.objects.bulk_create([TimeEntry(organization=org,project=p,member=m,minutes=60,
                    work_date=date(2025,1,1)+timedelta(days=day)) for p,m in zip(projects,members)])


def plans(org, projects, member):
    params = dict(org=org.pk,projects=projects,project=projects[0],actor=member.pk,admin=True,manager=None,
                  self=None,customer=None,today=date(2026,12,13),week=date(2026,12,7))
    with connection.cursor() as cur:
        for path in sorted(ROOT.glob("*/sql/*.sql")):
            query=path.read_text(encoding="utf-8").strip().rstrip(";")
            cur.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "+query,params)
            result=cur.fetchone()[0][0]
            plan=result["Plan"]
            def indexes(node):
                if "Index Name" in node:
                    yield node["Index Name"]
                for child in node.get("Plans",[]): yield from indexes(child)
            print(path.name, result["Execution Time"],plan["Actual Rows"],plan["Shared Hit Blocks"],
                  plan["Shared Read Blocks"],",".join(sorted(set(indexes(plan)))),flush=True)


def measure(org, project, actors):
    origin="http://127.0.0.1:8016"
    sessions=[]
    for actor in actors:
        client=Client()
        client.force_login(actor.user)
        state=client.session
        state["studio_org"]=str(org.pk)
        state.save()
        session=Session()
        session.trust_env=False
        session.cookies.set(settings.SESSION_COOKIE_NAME,client.cookies[settings.SESSION_COOKIE_NAME].value)
        sessions.append(session)
    endpoints=[reverse("projects"),reverse("project",args=[project]),reverse("tasks")]
    for endpoint in endpoints:
        # The server must use this dataset. A stale demo instance would invalidate the result.
        r=sessions[0].get(origin+endpoint,timeout=15)
        assert r.status_code==200 and "Yük profili" in r.text,endpoint
    gate=Barrier(len(sessions))
    def worker(pair):
        n,s=pair
        result=[]
        gate.wait(15)
        for i in range(12):
            idx=(i+n)%len(endpoints)
            start=perf_counter()
            r=s.get(origin+endpoints[idx],timeout=20)
            result.append((idx,(perf_counter()-start)*1000))
            assert r.status_code==200 and "Yük profili" in r.text
        return result
    with ThreadPoolExecutor(max_workers=len(sessions)) as pool:
        rows=sum(pool.map(worker,enumerate(sessions)),[])
    for i in [0,1,2,None]:
        a=sorted(t for idx,t in rows if idx==i or i is None)
        print("HTTP",i,len(a),"p50/p95/max ms",*(round(v,1) for v in (a[(len(a)-1)//2],a[ceil(len(a)*.95)-1],a[-1])))
    client=Client(HTTP_HOST="localhost")
    client.force_login(actors[0].user)
    state=client.session
    state["studio_org"]=str(org.pk)
    state.save()
    for url,params in [(reverse("team"),{}),(reverse("export_report",args=[org.pk,"capacity","xlsx"]),{"week":"2026-12-07"}),
                       (reverse("task_create",args=[project]),{})]:
        tracemalloc.start()
        start=perf_counter()
        r=client.get(url,params)
        elapsed=perf_counter()-start
        _,peak=tracemalloc.get_traced_memory()
        tracemalloc.stop()
        assert r.status_code==200,(url,r.status_code)
        print("single",url.split("/")[1],round(elapsed*1000,1),"ms",len(r.content),"bytes","peak KiB",round(peak/1024))


def measure_contention(org,project):
    from costing.services import save_time
    actor=Membership.objects.select_related("user").get(organization=org,user__email="load0@example.invalid")
    gate=Barrier(10)
    def writer(n):
        elapsed=[]
        try:
            connection.ensure_connection()
            gate.wait(15)
            for i in range(5):
                started=perf_counter()
                with transaction.atomic():
                    save_time(actor.user,org.pk,project,date(2026,12,1),10)
                    transaction.set_rollback(True)
                elapsed.append((perf_counter()-started)*1000)
            return elapsed
        finally:
            connections.close_all()
    count=TimeEntry.objects.filter(organization=org).count()
    with ThreadPoolExecutor(max_workers=10) as pool:
        samples=sorted(sum(pool.map(writer,range(10)),[]))
    assert TimeEntry.objects.filter(organization=org).count()==count
    print("50 conflicting writes including rollback ms p50/p95/max",
          *(round(samples[i],1) for i in (24,47,49)))
    with connection.cursor() as cur:
        for name,q,params in [
            ("work day","SELECT sum(minutes) FROM time_entries WHERE member_id=%s AND work_date=%s",[actor.pk,date(2025,2,1)]),
            ("project tasks","SELECT id FROM tasks WHERE project_id=%s",[project]),
        ]:
            cur.execute("EXPLAIN (ANALYZE,BUFFERS) "+q,params)
            print(name,*[row[0].strip() for row in cur if "Index" in row[0] or "Buffers:" in row[0]])


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("action",choices=["seed","measure","locks"])
    action=args.parse_args().action
    with connection.cursor() as cur:
        cur.execute("SELECT current_database()")
        if not re.fullmatch(r"studio_load_6b_[a-f0-9]{8}",cur.fetchone()[0]):
            raise SystemExit("Ayrılmış yük veritabanı gerekli.")
    if action=="seed":
        if Organization.objects.exists(): raise SystemExit("Yeni ve boş yük hedefi gerekli.")
        seed()
        with connection.cursor() as cur: cur.execute("ANALYZE")
    else:
        org=Organization.objects.get(name="Yük profili")
        projects=list(Project.objects.filter(organization=org).order_by("code").values_list("pk",flat=True))
        actors=list(Membership.objects.filter(organization=org,role="admin").select_related("user"))
        print("volumes",len(projects),Membership.objects.filter(organization=org).count(),
              Task.objects.filter(organization=org).count(),TimeEntry.objects.filter(organization=org).count())
        if action=="locks":
            measure_contention(org,projects[0])
        else:
            plans(org,projects,actors[0])
            measure(org,projects[0],actors)
