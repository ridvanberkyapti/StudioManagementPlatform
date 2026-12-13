"""Compare source/restore without exposing values, then roll back a workflow on the copy."""
import hashlib
import os
from pathlib import Path
import re
import sys
from time import perf_counter

import psycopg
from psycopg import sql

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE","config.settings")
import django
django.setup()
from django.conf import settings
from django.db import connection, transaction, IntegrityError
from common.models import AuditEvent
from core.models import User, Membership, Organization, Project
from costing.services import save_time, submit_time, set_rate, decide
from costing.models import TimeEntry
from datetime import date
from decimal import Decimal
from uuid import uuid4


def inventory(db):
    cfg=settings.DATABASES["default"]
    with psycopg.connect(dbname=db,user=cfg["USER"],password=cfg["PASSWORD"],host=cfg["HOST"],port=cfg["PORT"]) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        tables=conn.execute("SELECT tablename,tableowner FROM pg_tables WHERE schemaname='public' ORDER BY 1").fetchall()
        data={}
        for name,_ in tables:
            query=sql.SQL("SELECT count(*), md5(coalesce(string_agg(h,'' ORDER BY h),'')) FROM (SELECT md5(to_jsonb(t)::text) h FROM {} t) d")
            data[name]=conn.execute(query.format(sql.Identifier(name))).fetchone()
        catalog={}
        for typ,q in {
            "tables":"select relname,pg_get_userbyid(relowner),relacl::text from pg_class where relnamespace='public'::regnamespace and relkind in ('r','S')",
            "columns":"select attrelid::regclass::text,attname,format_type(atttypid,atttypmod),attnotnull,attgenerated from pg_attribute where attrelid in (select oid from pg_class where relnamespace='public'::regnamespace and relkind='r') and attnum>0 and not attisdropped",
            "constraints":"select conrelid::regclass::text,conname,pg_get_constraintdef(oid) from pg_constraint where connamespace='public'::regnamespace",
            "triggers":"select tgrelid::regclass::text,tgname,tgenabled,pg_get_triggerdef(oid) from pg_trigger where not tgisinternal and tgrelid in(select oid from pg_class where relnamespace='public'::regnamespace)",
            "routines":"select oid::regprocedure::text,pg_get_functiondef(oid),pg_get_userbyid(proowner),proacl::text from pg_proc where pronamespace='public'::regnamespace and prokind in ('p','f')",
            "indexes":"select indexname,indexdef from pg_indexes where schemaname='public'",
            "extensions":"select extname,extversion,pg_get_userbyid(extowner) from pg_extension",
            "sequences":"select sequencename,last_value from pg_sequences where schemaname='public'",
        }.items():
            rows=conn.execute(q).fetchall()
            if typ=="constraints":
                # pg_dump can render varchar[]::text[] as an array of individually cast literals.
                literal=r"'(?:[^']|'')*'::character varying"
                def canonical(definition):
                    # pg_restore flattens this associative AND in the response rating check.
                    definition=definition.replace("((rating_value >= 1) AND (rating_value <= 5)) AND ",
                                                  "(rating_value >= 1) AND (rating_value <= 5) AND ")
                    definition=re.sub(r"\(ARRAY\[("+literal+r"(?:, "+literal+r")*)\]\)::text\[\]",r"ARRAY[\1]",definition)
                    return re.sub(r"\(("+literal+r")\)::text",r"\1",definition)
                rows=[(table,name,canonical(definition)) for table,name,definition in rows]
            catalog[typ]=sorted(rows)
        return data,catalog


def check():
    target=settings.DATABASES["default"]["NAME"]
    if not re.fullmatch(r"studio_recovery_6b_[0-9a-f]{8}",target):
        raise SystemExit("Ayrı kurtarma veritabanı gerekli.")
    source,sc=inventory("studio_management")
    copy,cc=inventory(target)
    assert source==copy and len(source)==57,"Veri veya tablo sayısı farklı."
    for key in sc: assert sc[key]==cc[key],key
    print("restored tables",len(copy),"migrations",copy["django_migrations"][0],
          "sha256",hashlib.sha256(repr(sorted(copy.items())).encode()).hexdigest())
    print("definitions",{k:len(v) for k,v in cc.items()})
    with transaction.atomic():
        org=Organization.objects.create(name="Kurtarma örneği",timezone="UTC",base_currency="TRY")
        user=User.objects.create_user(f"{uuid4()}@example.invalid","Örnek")
        actor=Membership.objects.create(organization=org,user=user,role="admin")
        project=Project.objects.create(organization=org,code="DRILL",name="Örnek",state="active",kind="owned_steam",manager_member=actor)
        day=date(2026,12,7)
        set_rate(user,org.pk,actor.pk,day,None,Decimal(120))
        entry=save_time(user,org.pk,project.pk,day,30)
        submit_time(user,org.pk,project.pk,entry)
        decide(user,org.pk,entry,"time.approve","restore-approve")
        assert TimeEntry.objects.get(pk=entry).cost_base==60
        try:
            with transaction.atomic(): TimeEntry.objects.filter(pk=entry).update(minutes=31)
        except IntegrityError: pass
        else: raise AssertionError("Onaylı maliyet koruması")
        assert AuditEvent.objects.filter(organization=org,action="time.approve").exists()
        transaction.set_rollback(True)
    assert inventory(target)[0]==source
    print("OK: ORM, procedure, protected record, audit, rollback")


if __name__=="__main__":
    start=perf_counter()
    check()
    print("verification seconds",round(perf_counter()-start,2))
