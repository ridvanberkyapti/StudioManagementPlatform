"""Drive Chrome through the local 4D demo and check its committed outcomes."""
from datetime import timedelta
import json
import subprocess
from uuid import uuid4

from serve_demo_4c import CREDENTIALS, ROOT, demo_id, dotenv_values, verify_target
from django.utils import timezone
from core.models import Contact
from qa.models import Bug, Response, TestParticipant, TestSession
from releases.models import Build, Release, ReleaseCheck


def main():
    verify_target()
    config=dotenv_values(CREDENTIALS,interpolate=False)
    project=demo_id("project")
    tester=demo_id("member/tester")
    code="QA-"+uuid4().hex[:8]
    now=timezone.now()
    f={"code":code,"project":project,"foreign":demo_id("4c/foreign-project"),
       "other":TestParticipant.objects.filter(tester_member__user__email="tester2@studio.example.invalid").first().pk,
       "contact":Contact.objects.get(organization_id=demo_id("org"),linked_user_id=demo_id("user/tester")).pk,
       "number":Build.objects.filter(project_id=project,platform="web").order_by("-build_number").first().build_number+1,
       "opens":(now-timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"),"closes":(now+timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
       "accounts":{r:[config[r.upper()+"_EMAIL"],config[r.upper()+"_PASSWORD"]] for r in ("admin","tester")}}
    subprocess.run(["node",str(ROOT/"tools/qa_browser_check.cjs")],input=json.dumps(f,default=str),text=True,encoding="utf8",check=True)
    b=Build.objects.get(project_id=project,version_label=code)
    release=Release.objects.get(candidate_build=b,name=code)
    assert release.state=="preparing" and ReleaseCheck.objects.get(release=release).state=="done"
    assert Bug.objects.filter(build=b,severity="critical",status="open").exists()
    s=TestSession.objects.get(build=b,name=code)
    p=TestParticipant.objects.get(session=s,tester_member_id=tester)
    assert s.status=="closed" and p.status=="completed" and p.consent_at and p.played_minutes==15
    assert Response.objects.get(participant=p).rating_value==4
    print(f"{code} · PostgreSQL: preparing, açık kritik hata, tamamlanmış katılım, 4/5 puan, kapalı oturum.")


if __name__=="__main__":
    main()
