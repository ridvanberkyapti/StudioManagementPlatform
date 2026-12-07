"""Synthetic identities exercise the same commands as authenticated portal callers."""
from datetime import timedelta
from django.utils import timezone

from common.models import File
from common.services import execute_once
from contracts.demo import seed_contracts
from contracts.services import CommercialProject
from core.models import Contact, Membership, User
from qa.services import PlaytestProject
from releases.services import WorkflowError


def seed_playtest(org, actors, project):
    admin = actors["admin"]
    def populate():
        commerce = seed_contracts(org, actors, project)
        staff = PlaytestProject(admin.user, org.pk, project.pk)
        builds = []
        for n in (1,2):
            file = File.objects.create(organization=org,project=project,owner_member=admin,
                name=f"Prototip {n}",kind="build",visibility="client",external_url=f"https://studio.example.invalid/build/{n}")
            builds.append(staff.new_build(f"build-{n}","web",f"1.0.{n}",n,file.pk,client_visible=True)["id"])
        first, candidate = builds
        release = staff.new_release("release","web","Web prototipi",first)["id"]
        technical = staff.add_check("tech",release,"Açılış testi","technical")["id"]
        staff.add_check("optional",release,"Dil incelemesi","language",required=False)
        staff.check_state("check-first",technical,"done",first)
        staff.candidate("candidate",release,candidate)
        staff.check_state("check-next",technical,"done",candidate)
        now = timezone.now()
        session = staff.new_session("playtest",candidate,"Web denemesi","İlk bölüm","Sahneyi tamamlayın",
                                    now-timedelta(hours=2),now+timedelta(days=2))["id"]
        rating = staff.question("rating",session,1,"Kontroller anlaşılır mı?","rating")["id"]
        prompt = staff.question("prompt",session,2,"Nerede zorlandınız?","text")["id"]
        tester2 = User.objects.create_user("tester2@studio.example.invalid","Sentetik Testçi B")
        second = Membership.objects.create(organization=org,user=tester2,role="tester")
        people = []
        for n,member in enumerate((actors["tester"],second),1):
            contact = Contact.objects.create(organization=org,party=project.client_party,linked_user=member.user,name=f"Sentetik katılımcı {n}")
            people.append((PlaytestProject(member.user,org.pk,project.pk),
                           staff.invite(f"invite-{n}",session,contact.pk,member.pk)["id"]))
        staff.session_status("open",session,"open")
        for n,(tester,p) in enumerate(people,1):
            tester.start("start",p,consent=True)
            tester.answer("score",p,rating,rating=5 if n==1 else 3)
            if n==1:
                tester.answer("comment",p,prompt,text="Menü düğmesi küçük.")
            tester.participation("details",p,"completed" if n==1 else "started",device_text="Web / klavye",played_minutes=10)
        tester,p = people[1]
        major = tester.new_bug("major",candidate,"Menü taşıyor","Dar pencere","Menüyü aç","Metin sığar","Taşıyor","major",
                               participant_id=p)["id"]
        critical = staff.new_bug("critical",candidate,"Kayıt açılamıyor","Yükleme hatası","Kaydı aç","Sahne açılır","Duruyor","critical")["id"]
        try:
            staff.release_state("ready",release,"ready")
        except WorkflowError as exc:
            if "critical" not in str(exc):
                raise
        else:
            raise AssertionError("Kritik hata yayını engellemeliydi.")
        for state in ("triaged","in_progress","resolved","verified","closed"):
            staff.change_bug(state,critical,status=state,fixed_build_id=candidate if state=="resolved" else None,
                             verified_build_id=candidate if state=="verified" else None)
        staff.release_state("ready",release,"ready")
        staff.new_bug("late",candidate,"Kapanış hatası","Kayıp","Çıkış yap","Kayıt korunur","Kayıp","critical")
        office = CommercialProject(admin.user,org.pk,project.pk)
        delivery = office.new_delivery("build-delivery",commerce["contract"],"Web paketi","Oyun açılır",client_visible=True)["id"]
        office.delivery_status("start-build",delivery,"in_progress")
        office.submit("submit-build",delivery,build_id=candidate)
        return {"release":release,"session":session,"candidate":candidate,"first":first,"delivery":delivery,"major":major}
    return execute_once(actor=admin,action="demo.playtest",request_id="demo-2d",payload={"version":1},operation=populate)
