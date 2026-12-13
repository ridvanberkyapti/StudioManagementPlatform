"""Prepare and verify a uniquely identifiable workflow in the isolated local demo."""
import json
import subprocess
from uuid import uuid4
from zoneinfo import ZoneInfo

from serve_demo_4c import ROOT, CREDENTIALS, demo_id, dotenv_values, verify_target
from django.utils import timezone
from common.models import AuditEvent, File, Notification
from core.models import Membership, Project
from crm.management.commands.notify_followups import deliver_due
from crm.services import PublisherCRM


def main():
    verify_target()
    key = uuid4().hex[:8]
    project = Project.objects.select_related("organization").get(pk=demo_id("project"))
    org = project.organization
    sales = Membership.objects.select_related("user").get(pk=demo_id("member/sales"))
    today = timezone.localdate(timezone=ZoneInfo(org.timezone))
    opportunity = PublisherCRM(sales.user,org.pk).create(key,title="Takip "+key,party_id=project.client_party_id,
                              type="codev_sale",owner_member_id=sales.pk,project_id=project.pk,next_followup_on=today)
    deliver_due(org.pk,today)
    notice = Notification.objects.get(recipient_member=sales,event_key__startswith="crm.followup:"+opportunity)
    config = dotenv_values(CREDENTIALS,interpolate=False)
    params = dict(key=key,org=str(org.pk),project=str(project.pk),opportunity=opportunity,notice=str(notice.pk),
                  accounts={r:[config[r.upper()+"_EMAIL"],config[r.upper()+"_PASSWORD"]] for r in ("admin","sales","tester")})
    subprocess.run(["node",str(ROOT/"tools/common_browser_check.cjs")],input=json.dumps(params),
                   text=True,encoding="utf8",check=True)
    notice.refresh_from_db()
    file = File.objects.get(organization=org,name="Ses planı "+key)
    assert notice.read_at and file.archived_at and AuditEvent.objects.filter(entity_id=file.pk,action__in=["files.create","files.archive"]).count()==2
    print(f"Chrome 3/3 · {key} · bildirim okundu, dosya arşivlendi, iki audit olayı doğrulandı.")


if __name__=="__main__":
    main()
