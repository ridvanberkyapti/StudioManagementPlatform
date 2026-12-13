"""Check committed Chrome outcomes on the isolated demo."""
import json
import subprocess
from uuid import uuid4
from zoneinfo import ZoneInfo

from serve_demo_4c import CREDENTIALS, ROOT, demo_id, dotenv_values, verify_target
from django.db import transaction
from django.utils import timezone
from assets.models import AssetVersion, ProjectAsset
from common.models import File
from contracts.models import Contract, BillingItem, Payment
from core.models import Party, Project
from crm.models import Opportunity, OpportunityMaterial


def main():
    verify_target()
    project = Project.objects.select_related("organization").get(pk=demo_id("project"))
    key = uuid4().hex[:7]
    org = project.organization
    with transaction.atomic():
        files = {}
        for slug,title,visibility in [("asset","Kıyı sesleri","internal"),("license","Lisans belgesi","internal"),
                                      ("deck","Yayıncı sunumu","client")]:
            file, _ = File.objects.get_or_create(pk=demo_id("4e/"+slug), organization=org, defaults={
                "project":project,"name":title,"kind":"document","visibility":visibility,
                "owner_member_id":demo_id("member/admin"),"version_ref":"rev-1",
                "external_url":"https://studio.example.invalid/4e/"+slug})
            files[slug] = file.pk
    secret = dotenv_values(CREDENTIALS,interpolate=False)
    params = dict(key=key, project=project.pk, manager=project.manager_member_id, owner=project.client_party_id, sales=demo_id("member/sales"),
                  foreign=demo_id("4c/foreign-party"), today=timezone.localdate(timezone=ZoneInfo(org.timezone)),
                  files=files,accounts={role:[secret[role.upper()+"_EMAIL"],secret[role.upper()+"_PASSWORD"]]
                                        for role in ("admin","sales","client","tester")})
    before = [model.objects.filter(organization=org).count() for model in (Party,Contract,BillingItem,Payment)]
    subprocess.run(["node",str(ROOT/"tools/library_browser_check.cjs")],input=json.dumps(params,default=str),
                   text=True,encoding="utf8",check=True)
    versions = AssetVersion.objects.filter(organization=org,asset__name="Kıyı sesleri "+key)
    assert versions.count()==2
    usage = ProjectAsset.objects.get(project=project,asset_version__in=versions)
    assert usage.asset_version.version_label=="1.0" and usage.status_at_check=="restricted"
    assert usage.asset_version.license.reuse_status=="allowed" and usage.exception_reason
    opp = Opportunity.objects.get(organization=org,title="Kıyı ortaklığı "+key)
    assert opp.stage=="won" and opp.project==project and opp.converted_project_id!=project.pk
    assert Project.objects.filter(organization=org,code="KIYI-"+key,client_party=opp.party).count()==1
    assert OpportunityMaterial.objects.get(opportunity=opp).evidence_snapshot["file"]["version_ref"]=="rev-1"
    after = [model.objects.filter(organization=org).count() for model in (Party,Contract,BillingItem,Payment)]
    assert after==[before[0]+1,*before[1:]]
    print(f"Chrome 3/3 · {key} · iki sürüm, ilk sürümde tek kullanım, tek dönüşüm, mali kayıtlarda artış yok.")


if __name__=="__main__":
    main()
