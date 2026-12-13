"""Run the targeted Chrome check against the isolated load server."""
from pathlib import Path
import json
import re
import subprocess
from tempfile import TemporaryDirectory
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.test.testcases import LiveServerThread

from phase6_load import Client, Membership, Project, ROOT, connection, reverse, settings
from assets.services import AssetLibrary
from common.models import File
from crm.services import PublisherCRM


def main():
    if not re.fullmatch(r"studio_load_6b_[0-9a-f]{8}",connection.settings_dict["NAME"]):
        raise SystemExit("Ayrılmış sentetik hedef gerekli.")
    member=Membership.objects.get(user__email="load0@example.invalid",organization__name="Yük profili")
    project=Project.objects.filter(organization=member.organization,state="active").order_by("code").first()
    lib=AssetLibrary(member.user,member.organization_id)
    asset=lib.create_asset("browser.asset",name="Denetim",category="model")
    file,_=File.objects.get_or_create(organization=member.organization,name="Denetim örneği",defaults={
        "owner_member":member,"project":project,"kind":"model","visibility":"internal",
        "version_ref":"v1","external_url":"https://example.invalid/model"})
    for label in ("Birinci","İkinci"):
        lib.add_version(asset,"browser."+label,version_label=label,file_id=file.pk)
    party=PublisherCRM(member.user,member.organization_id).create_party("browser.party",name="Denetim örneği",kind="studio")
    c=Client()
    c.force_login(member.user)
    session=c.session
    session["studio_org"]=str(member.organization_id)
    session.save()
    server=LiveServerThread("127.0.0.1",StaticFilesHandler)
    server.start()
    try:
        if not server.is_ready.wait(10) or server.error:
            raise RuntimeError("Yerel doğrulama sunucusu başlatılamadı.")
        with TemporaryDirectory(prefix="piksel-chrome-") as profile:
            data=dict(profile=profile,port=server.port,state=reverse("project_state",args=[project.pk]),
                      asset=reverse("asset",args=[asset]),party=reverse("party",args=[party]),cookie=settings.SESSION_COOKIE_NAME,
                      value=c.cookies[settings.SESSION_COOKIE_NAME].value)
            subprocess.run(["node",str(ROOT/"tools/phase6_browser.cjs")],input=json.dumps(data),
                           text=True,check=True,timeout=60)
    finally:
        server.terminate()
    project.refresh_from_db()
    assert project.state=="active"


if __name__=="__main__": main()
