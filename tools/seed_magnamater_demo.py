"""Seed realistic Magna Mater Studio clone data exclusively into studio_demo_4c."""
import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CLOUD_MODE = ("--cloud" in sys.argv[1:]) or (os.getenv("PIKSEL_ALLOW_CLOUD_SEED", "").lower() in {"1", "true", "yes"})
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
if not CLOUD_MODE:
    os.environ["POSTGRES_DB"] = "studio_demo_4c"

import django
from django.conf import settings

settings.NOTICE_EMAIL_ENABLED = False
django.setup()
settings.NOTICE_EMAIL_ENABLED = False
settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

from django.core.management import call_command
from django.db import connection, transaction
from django.utils import timezone
from dotenv import dotenv_values

from assets.services import AssetLibrary
from common.models import File, Notification
from common.services import notification_target
from contracts.services import CommercialProject, CustomerPayments
from core.choices import Platform, Priority, ProjectKind, ProjectRole, ProjectState, Role, TaskStatus, ThemePreset
from core.management.commands.seed_demo import demo_id
from core.models import Contact, Membership, Organization, Party, Project, ProjectMember, ProjectPlatform, Task, User
from core.services import ProjectWorkflow
from costing.services import decide as cost_decide, save_expense, save_time, set_allocation, set_capacity, set_rate, submit_time
from crm.services import PublisherCRM
from integrations.media import build_drive_folder_path, make_demo_glb, make_demo_preview_png
from integrations.models import AssetMedia, BuildFeedback
from qa.services import PlaytestProject
from releases.services import WorkflowError

CREDENTIALS = ROOT / ".env.demo-4c"
ACCOUNTS = (*Role.values, "approver", "other_client")


def verify_target():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_setting('transaction_read_only')")
        db_name, read_only = cursor.fetchone()
        if read_only != "off":
            raise RuntimeError("Yazılabilir veritabanı bağlantısı gerekli.")
        if not CLOUD_MODE and db_name != "studio_demo_4c":
            raise RuntimeError("Yerel modda bu script yalnızca studio_demo_4c veritabanında çalışır.")
        return db_name


def rid(tag):
    return f"mm-demo:{tag}"


def main():
    db_name = verify_target()
    if Organization.objects.exists():
        if CLOUD_MODE and Organization.objects.filter(name="Magna Mater Studio").exists():
            print("Magna Mater Studio demo verileri zaten yüklü; atlanıyor.")
            return
        raise RuntimeError(f"{db_name} boş değil. Önce veritabanını temizleyip migrate edin.")
    if CLOUD_MODE:
        default_pw = os.getenv("DEMO_DEFAULT_PASSWORD", "")
        if not default_pw:
            raise RuntimeError("Bulut seed için DEMO_DEFAULT_PASSWORD ortam değişkeni tanımlanmalıdır.")
        values = {}
        for key in ACCOUNTS:
            values[f"{key.upper()}_EMAIL"] = f"{key}@studio.example.invalid"
            values[f"{key.upper()}_PASSWORD"] = os.getenv(f"DEMO_{key.upper()}_PASSWORD") or default_pw
    else:
        if not CREDENTIALS.exists():
            raise RuntimeError(".env.demo-4c bulunamadı.")
        values = dotenv_values(CREDENTIALS, interpolate=False)
    today = timezone.localdate()
    this_monday = today - timedelta(days=today.weekday())
    prev_monday = this_monday - timedelta(days=7)
    rate_start = date(2026, 10, 1)
    now = timezone.now()

    display_names = {
        "admin": "Nihat Baran Menteş",
        "project_manager": "Emirhan Ünal",
        "member": "Egehan Doğan",
        "sales": "Nurevşan Doğan",
        "finance": "Selin Karahan",
        "client": "Derya Aksoy",
        "approver": "Kerem Yılmaz",
        "tester": "Caner Demir",
        "other_client": "Mert Özkan",
    }

    with transaction.atomic():
        # --- Organizations ---
        org = Organization.objects.create(
            id=demo_id("org"),
            name="Magna Mater Studio",
            base_currency="USD",
            timezone="Europe/Istanbul",
            theme_preset=ThemePreset.PIKSEL,
        )
        second_org = Organization.objects.create(
            id=demo_id("4c/foreign"),
            name="Kıyı Oyun Stüdyosu",
            base_currency="EUR",
            timezone="Europe/Istanbul",
            theme_preset=ThemePreset.PIKSEL,
        )

        # --- Parties & Contacts (Magna Mater Studio) ---
        p_kuzey = Party.objects.create(
            organization=org, name="Kuzey Işıkları Games", kind="client",
            website="https://kuzeyisiklari.example.invalid", tax_ref="TR-4401289012",
        )
        p_vortex = Party.objects.create(
            organization=org, name="Vortex Interactive", kind="client",
            website="https://vortex.example.invalid", tax_ref="TR-8812034410",
        )
        p_nordic = Party.objects.create(
            organization=org, name="Nordic Forge Publishing", kind="publisher",
            website="https://nordicforge.example.invalid",
        )
        p_pixelwave = Party.objects.create(
            organization=org, name="PixelWave Mobile Publishers", kind="publisher",
            website="https://pixelwave.example.invalid",
        )
        p_gda = Party.objects.create(
            organization=org, name="Game Design Academia", kind="studio",
            website="https://gamedesignacademia.com",
        )
        p_audio = Party.objects.create(
            organization=org, name="Anatolia Audio Lab", kind="supplier",
            website="https://anatoliaaudio.example.invalid",
        )

        c_kuzey = Contact.objects.create(
            organization=org, party=p_kuzey, name="Kerem Yılmaz",
            email="approver@studio.example.invalid", phone="+905551002030",
        )
        c_nordic = Contact.objects.create(
            organization=org, party=p_nordic, name="Freja Lindholm",
            email="freja@nordicforge.example.invalid", phone="+46700001122",
        )
        c_pixelwave = Contact.objects.create(
            organization=org, party=p_pixelwave, name="Daniel Carter",
            email="daniel@pixelwave.example.invalid", phone="+447700900111",
        )
        c_gda = Contact.objects.create(
            organization=org, party=p_gda, name="GDA Akademi Ekibi",
            email="info@gamedesignacademia.com",
        )
        Contact.objects.create(
            organization=org, party=p_audio, name="Burak Şen",
            email="burak@anatoliaaudio.example.invalid",
        )

        # --- Users & Memberships ---
        users = {}
        members = {}
        for key in ACCOUNTS:
            email = values[f"{key.upper()}_EMAIL"]
            password = values[f"{key.upper()}_PASSWORD"]
            user = User.objects.create_user(email=email, full_name=display_names[key], password=password)
            users[key] = user

        for role in Role.values:
            members[role] = Membership.objects.create(
                organization=org,
                user=users[role],
                role=role,
                client_party=p_kuzey if role == "client" else None,
            )
        members["approver"] = Membership.objects.create(
            organization=org, user=users["approver"], role="client", client_party=p_kuzey
        )
        members["other_client"] = Membership.objects.create(
            organization=org, user=users["other_client"], role="client", client_party=p_vortex
        )
        tester2_user = User.objects.create_user(
            email="tester2@studio.example.invalid", full_name="Elif Şahin", password=None
        )
        members["tester2"] = Membership.objects.create(organization=org, user=tester2_user, role="tester")

        # Link client/tester contacts to user accounts
        c_kuzey.linked_user = users["approver"]
        c_kuzey.save(update_fields=["linked_user", "updated_at"])
        c_tester1 = Contact.objects.create(
            organization=org, party=p_kuzey, linked_user=users["tester"],
            name="Caner Demir", email=users["tester"].email,
        )
        c_tester2 = Contact.objects.create(
            organization=org, party=p_kuzey, linked_user=tester2_user,
            name="Elif Şahin", email=tester2_user.email,
        )

        admin = members["admin"]
        pm = members["project_manager"]
        dev = members["member"]
        sales = members["sales"]
        finance = members["finance"]
        approver = members["approver"]
        viewer = members["client"]
        other_client = members["other_client"]

        wf = ProjectWorkflow(admin.user, org.pk)

        def make_project(code, name, kind, state, platforms, *, client_party=None, budget=None, rem=None,
                         start_offset=-60, target_offset=90, finance_pm=False):
            pid = wf.create_project(
                rid(f"proj:{code}"),
                code=code, name=name, kind=kind, manager_id=pm.pk,
                client_party_id=client_party.pk if client_party else None,
                start_date=today + timedelta(days=start_offset) if start_offset is not None else None,
                target_date=today + timedelta(days=target_offset) if target_offset is not None else None,
                budget_base=Decimal(str(budget)) if budget is not None else None,
                remaining_estimate_base=Decimal(str(rem)) if rem is not None else None,
                platforms=platforms,
            )
            proj = Project.objects.get(pk=pid)
            ProjectMember.objects.create(
                organization=org, project=proj, member=pm, project_role="manager", finance_access=finance_pm
            )
            ProjectMember.objects.create(organization=org, project=proj, member=dev, project_role="member")
            if state == "planned":
                wf.transition(proj.pk, "planned", rid(f"state:{code}:planned"))
            elif state == "active":
                wf.transition(proj.pk, "planned", rid(f"state:{code}:planned"))
                wf.transition(proj.pk, "active", rid(f"state:{code}:active"))
            elif state == "paused":
                wf.transition(proj.pk, "planned", rid(f"state:{code}:planned"))
                wf.transition(proj.pk, "active", rid(f"state:{code}:active"))
                wf.transition(proj.pk, "paused", rid(f"state:{code}:paused"))
            proj.refresh_from_db()
            return proj

        # --- 9 Magna Mater Studio Projects (USD Base Currency) ---
        curselink = make_project(
            "MM-CURSE", "CURSELINK", ProjectKind.CLIENT_CODEV, ProjectState.ACTIVE,
            [Platform.STEAM], client_party=p_kuzey, budget=28000, rem=8500,
            start_offset=-75, target_offset=65, finance_pm=True,
        )
        nutrevolt = make_project(
            "MM-NUTR", "Nut Revolt: Pantry Panic", ProjectKind.OWNED_MOBILE, ProjectState.ACTIVE,
            [Platform.ANDROID, Platform.IOS], budget=18500, rem=5200,
            start_offset=-60, target_offset=45, finance_pm=True,
        )
        uppercart = make_project(
            "MM-UPPR", "Uppercart", ProjectKind.OWNED_STEAM, ProjectState.ACTIVE,
            [Platform.STEAM], budget=15000, rem=9800, start_offset=-30, target_offset=120,
        )
        fullcourt = make_project(
            "MM-FULL", "FULLCOURT", ProjectKind.OWNED_MOBILE, ProjectState.ACTIVE,
            [Platform.ANDROID, Platform.IOS], budget=12000, rem=4500, start_offset=-45, target_offset=50,
        )
        gridrush = make_project(
            "MM-GRID", "Grid Rush", ProjectKind.OWNED_MOBILE, ProjectState.PLANNED,
            [Platform.ANDROID, Platform.IOS], budget=9500, start_offset=10, target_offset=150,
        )
        gool = make_project(
            "MM-GOOL", "GOOL", ProjectKind.OWNED_MOBILE, ProjectState.PLANNED,
            [Platform.ANDROID, Platform.IOS], budget=7500, start_offset=15, target_offset=120,
        )
        crystal = make_project(
            "MM-CRYS", "Crystal Front", ProjectKind.OWNED_MOBILE, ProjectState.IDEA,
            [Platform.ANDROID], start_offset=None, target_offset=None,
        )
        weapon = make_project(
            "MM-WEAP", "Weapon Kick", ProjectKind.OWNED_MOBILE, ProjectState.PAUSED,
            [Platform.ANDROID, Platform.IOS], budget=6000, start_offset=-40, target_offset=90,
        )
        pickcup = make_project(
            "MM-PICK", "Pick the Cup — Co-Dev Edition", ProjectKind.CLIENT_CODEV, ProjectState.PLANNED,
            [Platform.ANDROID, Platform.IOS], client_party=p_vortex, budget=11000,
            start_offset=5, target_offset=100,
        )

        # Client project assignments
        ProjectMember.objects.create(organization=org, project=curselink, member=approver, project_role="client_approver")
        ProjectMember.objects.create(organization=org, project=curselink, member=viewer, project_role="client_viewer")
        ProjectMember.objects.create(organization=org, project=pickcup, member=other_client, project_role="client_approver")

        # --- Tasks across projects ---
        t_curse_done = wf.save_task(
            curselink.pk, rid("t:c1"), title="Co-op lobi ve bağlantı kopma düzeltmesi",
            owner_member_id=dev.pk, status=TaskStatus.DONE, priority=Priority.HIGH, estimate_minutes=480,
            due_date=today - timedelta(days=5),
        )
        t_curse_prog = wf.save_task(
            curselink.pk, rid("t:c2"), title="Fener ışığı ağ senkronizasyonu (PvP)",
            owner_member_id=dev.pk, status=TaskStatus.IN_PROGRESS, priority=Priority.URGENT, estimate_minutes=360,
            due_date=today + timedelta(days=2),
        )
        wf.save_task(
            curselink.pk, rid("t:c3"), title="Steam mağaza fragman revizyonu",
            owner_member_id=pm.pk, status=TaskStatus.BLOCKED, priority=Priority.HIGH,
            blocked_reason="Yayıncıdan nihai yaş sınırı etiketi bekleniyor.",
            due_date=today - timedelta(days=1),
        )
        wf.save_task(
            curselink.pk, rid("t:c4"), title="Türkçe / İngilizce korku arayüz lokalizasyonu",
            owner_member_id=dev.pk, status=TaskStatus.TODO, priority=Priority.NORMAL, estimate_minutes=240,
            due_date=today + timedelta(days=10),
        )
        t_nutr = wf.save_task(
            nutrevolt.pk, rid("t:n1"), title="Sezon 1 karakter ekonomisi ve LiveOps dengeleme",
            owner_member_id=dev.pk, status=TaskStatus.IN_PROGRESS, priority=Priority.HIGH, estimate_minutes=420,
            due_date=today + timedelta(days=4),
        )
        t_uppr = wf.save_task(
            uppercart.pk, rid("t:u1"), title="Oynanabilir dikey kesit (Vertical Slice) sahnesi",
            owner_member_id=dev.pk, status=TaskStatus.IN_PROGRESS, priority=Priority.NORMAL, estimate_minutes=600,
            due_date=today + timedelta(days=14),
        )
        wf.save_task(
            fullcourt.pk, rid("t:f1"), title="Kariyer kontrat masası diyalog ağacı",
            owner_member_id=pm.pk, status=TaskStatus.TODO, priority=Priority.NORMAL, estimate_minutes=300,
            due_date=today + timedelta(days=7),
        )
        wf.save_task(
            gridrush.pk, rid("t:g1"), title="İstanbul Boğaz rotası drift fiziği prototipi",
            owner_member_id=dev.pk, status=TaskStatus.TODO, priority=Priority.LOW, estimate_minutes=480,
        )

        # --- Costing: Rates, Time Entries (triggers costing_approve_time), Expenses, Capacity ---
        set_rate(finance.user, org.pk, dev.pk, rate_start, None, Decimal("24.00"))
        set_rate(finance.user, org.pk, pm.pk, rate_start, None, Decimal("30.00"))

        def add_approved_time(project, member_obj, work_date, minutes, task_id, note, req_tag):
            eid = save_time(member_obj.user, org.pk, project.pk, work_date, minutes, task_id=task_id, note=note)
            submit_time(member_obj.user, org.pk, project.pk, eid)
            cost_decide(admin.user, org.pk, eid, "time.approve", rid(req_tag))

        add_approved_time(curselink, dev, prev_monday, 480, t_curse_done, "Co-op ağ katmanı geliştirme", "ta:c1")
        add_approved_time(curselink, dev, prev_monday + timedelta(days=1), 420, t_curse_prog, "Korku haritası ışık optimizasyonu", "ta:c2")
        add_approved_time(curselink, pm, prev_monday + timedelta(days=2), 300, None, "Yayıncı sprint inceleme toplantıları", "ta:c3")
        add_approved_time(nutrevolt, dev, prev_monday + timedelta(days=3), 360, t_nutr, "LiveOps ödül döngüsü uygulaması", "ta:n1")
        add_approved_time(uppercart, dev, prev_monday + timedelta(days=4), 240, t_uppr, "Çekirdek mekanik prototipleme", "ta:u1")

        # 1 submitted entry awaiting approval, 1 draft
        pending_t = save_time(dev.user, org.pk, curselink.pk, this_monday, 180, task_id=t_curse_prog, note="Fener shader hata analizi")
        submit_time(dev.user, org.pk, curselink.pk, pending_t)
        save_time(dev.user, org.pk, fullcourt.pk, this_monday, 120, note="Basketbol AI taslak notları")

        # External expenses (EUR / USD / TRY converted cleanly to USD base currency)
        e1 = save_expense(
            finance.user, org.pk, curselink.pk, expense_type="license", incurred_on=prev_monday,
            description="FMOD Ses Motoru Ticari Lisansı", currency="EUR",
            amount_original=Decimal("450.00"), fx_rate=Decimal("1.080000"), fx_date=prev_monday,
            fx_source="ECB / TCMB Gösterge (Klon)", document_ref="CLONE-INV-2026-014",
        )
        cost_decide(finance.user, org.pk, e1, "expense.approve", rid("exp:1"))

        e2 = save_expense(
            finance.user, org.pk, curselink.pk, expense_type="external_service", incurred_on=prev_monday + timedelta(days=2),
            description="Steam Fragman ve Ses Tasarımı Dış Hizmeti", currency="USD",
            amount_original=Decimal("900.00"), fx_rate=Decimal("1.000000"), fx_date=prev_monday,
            fx_source="Baz para birimi (USD)", document_ref="CLONE-INV-2026-019",
        )
        cost_decide(finance.user, org.pk, e2, "expense.approve", rid("exp:2"))

        e3 = save_expense(
            finance.user, org.pk, nutrevolt.pk, expense_type="equipment", incurred_on=this_monday,
            description="Mobil test cihazı (orta segment Android)", currency="TRY",
            amount_original=Decimal("14500.00"), fx_rate=Decimal("0.028500"), fx_date=this_monday,
            fx_source="TCMB Gösterge (Klon)", document_ref="CLONE-INV-2026-022",
        )
        cost_decide(finance.user, org.pk, e3, "expense.approve", rid("exp:3"))

        # 1 draft expense awaiting finance approval
        save_expense(
            finance.user, org.pk, uppercart.pk, expense_type="license", incurred_on=this_monday,
            description="3D araç ses kütüphanesi (taslak)", currency="USD",
            amount_original=Decimal("220.00"), fx_rate=Decimal("1.000000"), fx_date=this_monday,
            fx_source="Baz para birimi (USD)",
        )

        # Weekly capacity & allocations (current week — triggers dashboard chart!)
        set_capacity(admin.user, org.pk, dev.pk, this_monday, Decimal("35.00"))
        set_capacity(admin.user, org.pk, pm.pk, this_monday, Decimal("40.00"))
        set_allocation(admin.user, org.pk, dev.pk, curselink.pk, this_monday, Decimal("22.00"))
        set_allocation(admin.user, org.pk, dev.pk, nutrevolt.pk, this_monday, Decimal("18.00"),
                       reason="Steam demo haftası nedeniyle geçici kapasite aşımı onaylandı.")
        set_allocation(admin.user, org.pk, pm.pk, curselink.pk, this_monday, Decimal("20.00"))
        set_allocation(admin.user, org.pk, pm.pk, uppercart.pk, this_monday, Decimal("12.00"))

        # --- Builds, Releases, Playtest & QA ---
        qa_curse = PlaytestProject(admin.user, org.pk, curselink.pk)
        f_build_81 = File.objects.create(
            organization=org, project=curselink, owner_member=admin,
            name="CURSELINK_Steam_v0.8.1.zip", kind="build", visibility="client", version_ref="v0.8.1",
            external_url="https://builds.example.invalid/curselink/v0.8.1",
        )
        f_build_82 = File.objects.create(
            organization=org, project=curselink, owner_member=admin,
            name="CURSELINK_Steam_v0.8.2.zip", kind="build", visibility="client", version_ref="v0.8.2",
            external_url="https://builds.example.invalid/curselink/v0.8.2",
        )
        b_81 = qa_curse.new_build(rid("b:81"), "steam", "v0.8.1", 81, f_build_81.pk, notes="İlk co-op denemesi", client_visible=True, commit_ref="a1b2c3d")["id"]
        b_82 = qa_curse.new_build(rid("b:82"), "steam", "v0.8.2", 82, f_build_82.pk, notes="Korku haritası & lobi düzeltmeleri", client_visible=True, commit_ref="e4f5a6b")["id"]

        rel_curse = qa_curse.new_release(rid("rel:curse"), "steam", "CURSELINK Steam Demo v0.8", candidate_id=b_81, target_date=today + timedelta(days=14))["id"]
        chk_tech = qa_curse.add_check(rid("chk:c1"), rel_curse, "60 FPS performans smoke testi", "technical", required=True, owner_id=dev.pk)["id"]
        qa_curse.add_check(rid("chk:c2"), rel_curse, "Steam Cloud kayıt doğrulaması", "technical", required=True, owner_id=dev.pk)
        qa_curse.add_check(rid("chk:c3"), rel_curse, "İngilizce / Türkçe alt yazı kontrolü", "language", required=False, owner_id=pm.pk)
        qa_curse.check_state(rid("chks:81"), chk_tech, "done", build_id=b_81)
        qa_curse.candidate(rid("cand:82"), rel_curse, b_82)
        qa_curse.check_state(rid("chks:82"), chk_tech, "done", build_id=b_82)

        sess_curse = qa_curse.new_session(
            rid("sess:c"), b_82, "CURSELINK Kapalı Korku Playtesti #2",
            "Çok oyunculu lobi akışını ve atmosfer gerilimini test et.",
            "En az 15 dakika co-op maç oynayıp karşılaştığınız hataları bildirin.",
            now - timedelta(hours=2), now + timedelta(days=7),
        )["id"]
        q1 = qa_curse.question(rid("q:c1"), sess_curse, 1, "Korku atmosferi ve ses tasarımı yeterli mi?", "rating")["id"]
        q2 = qa_curse.question(rid("q:c2"), sess_curse, 2, "En çok hangi aşamada takıldınız?", "text")["id"]
        part1 = qa_curse.invite(rid("inv:c1"), sess_curse, c_tester1.pk, members["tester"].pk)["id"]
        part2 = qa_curse.invite(rid("inv:c2"), sess_curse, c_tester2.pk, members["tester2"].pk)["id"]
        qa_curse.session_status(rid("ss:c"), sess_curse, "open")

        t1_curse = PlaytestProject(users["tester"], org.pk, curselink.pk)
        t1_curse.start(rid("st:c1"), part1, consent=True)
        t1_curse.answer(rid("an:c1r"), part1, q1, rating=5)
        t1_curse.answer(rid("an:c1t"), part1, q2, text="Hastane koridorunda jeneratör bulmacası biraz belirsiz.")
        t1_curse.participation(rid("pt:c1"), part1, "completed", device_text="PC / RTX 3060 / Steam", played_minutes=28, overall_comment="Atmosfer harika, co-op gerilimi çok güçlü.")

        t2_curse = PlaytestProject(tester2_user, org.pk, curselink.pk)
        t2_curse.start(rid("st:c2"), part2, consent=True)
        t2_curse.answer(rid("an:c2r"), part2, q1, rating=4)
        t2_curse.participation(rid("pt:c2"), part2, "started", device_text="PC / RX 6600 / Steam", played_minutes=14)
        t2_curse.new_bug(
            rid("bug:c_major"), b_82, "Pause menüsü 1280x720 ekranda taşıyor",
            "Küçük çözünürlükte çıkış butonu ekran dışına taşıyor.",
            "Çözünürlüğü 1280x720 yap ve ESC tuşuna bas.", "Tüm butonlar sığmalı.", "Çıkış butonu kesiliyor.",
            "major", participant_id=part2,
        )

        # 1 closed critical bug (historical) + 1 OPEN critical bug (blocks release gate!)
        bug_closed = qa_curse.new_bug(
            rid("bug:c_closed"), b_82, "Lobi kurarken istemci çöküyor",
            "Boş oda adı girildiğinde null reference.", "Oda adını boş bırakıp Oluştur'a bas.",
            "Doğrulama uyarısı çıkmalı.", "Oyun kapandı.", "critical",
        )["id"]
        for st in ("triaged", "in_progress", "resolved", "verified", "closed"):
            qa_curse.change_bug(
                rid(f"bugc:{st}"), bug_closed, status=st,
                fixed_build_id=b_82 if st == "resolved" else None,
                verified_build_id=b_82 if st == "verified" else None,
            )
        qa_curse.new_bug(
            rid("bug:c_open_crit"), b_82, "Yeniden bağlanmada fener ışığı kayboluyor",
            "Ağ kopması sonrası geri dönen oyuncunun feneri diğer oyuncularda görünmüyor.",
            "Maçta bağlantıyı kesip tekrar katıl.", "Fener ışığı senkron kalmalı.", "Işık sönük görünüyor.",
            "critical",
        )

        # Verify release gate genuinely blocks CURSELINK right now
        try:
            qa_curse.release_state(rid("rel:block_check"), rel_curse, "ready")
            raise AssertionError("CURSELINK yayınının açık kritik hata ve eksik kontrol nedeniyle engellenmesi gerekirdi.")
        except WorkflowError:
            pass

        # Nut Revolt: READY release (passes all gates via sp_mark_release_ready!)
        qa_nutr = PlaytestProject(admin.user, org.pk, nutrevolt.pk)
        f_nutr_12 = File.objects.create(
            organization=org, project=nutrevolt, owner_member=admin,
            name="NutRevolt_Android_v1.2.0.apk", kind="build", visibility="internal", version_ref="v1.2.0-demo",
            external_url="https://builds.example.invalid/nutrevolt/v1.2.0",
        )
        b_nutr = qa_nutr.new_build(rid("b:n12"), "android", "v1.2.0-demo", 12, f_nutr_12.pk, notes="Playable demo paketi")["id"]
        rel_nutr = qa_nutr.new_release(rid("rel:nutr"), "android", "Nut Revolt Android Demo v1.2", candidate_id=b_nutr, target_date=today + timedelta(days=5))["id"]
        chk_n1 = qa_nutr.add_check(rid("chk:n1"), rel_nutr, "Cihaz performansı ve FPS kontrolü", "technical", required=True, owner_id=dev.pk)["id"]
        chk_n2 = qa_nutr.add_check(rid("chk:n2"), rel_nutr, "Google Play mağaza ikon ve ekran görüntüleri", "platform", required=True, owner_id=pm.pk)["id"]
        qa_nutr.check_state(rid("chks:n1"), chk_n1, "done", build_id=b_nutr)
        qa_nutr.check_state(rid("chks:n2"), chk_n2, "done", build_id=b_nutr)
        qa_nutr.release_state(rid("rel:nutr_ready"), rel_nutr, "ready")

        sess_nutr = qa_nutr.new_session(
            rid("sess:n"), b_nutr, "Nut Revolt Casual İlk 5 Dakika Testi",
            "Öğretici akışın anlaşılırlığını ve skor döngüsünü ölç.",
            "Oyunu ilk 5 dakika oynayıp puanlayın.",
            now - timedelta(hours=1), now + timedelta(days=10),
        )["id"]
        qn1 = qa_nutr.question(rid("q:n1"), sess_nutr, 1, "İlk bölüm eğlenceli ve anlaşılır mı?", "rating")["id"]
        pn1 = qa_nutr.invite(rid("inv:n1"), sess_nutr, c_tester1.pk, members["tester"].pk)["id"]
        qa_nutr.session_status(rid("ss:n"), sess_nutr, "open")
        t1_nutr = PlaytestProject(users["tester"], org.pk, nutrevolt.pk)
        t1_nutr.start(rid("st:n1"), pn1, consent=True)
        t1_nutr.answer(rid("an:n1"), pn1, qn1, rating=5)
        t1_nutr.participation(rid("pt:n1"), pn1, "completed", device_text="Android / Pixel 7", played_minutes=12, overall_comment="Kısa seanslar çok akıcı!")

        # Additional builds for Uppercart & FULLCOURT
        qa_uppr = PlaytestProject(admin.user, org.pk, uppercart.pk)
        f_uppr = File.objects.create(
            organization=org, project=uppercart, owner_member=admin,
            name="Uppercart_Steam_v0.3.0.zip", kind="build", visibility="internal", version_ref="v0.3.0-proto",
            external_url="https://builds.example.invalid/uppercart/v0.3.0",
        )
        qa_uppr.new_build(rid("b:u03"), "steam", "v0.3.0-proto", 3, f_uppr.pk, notes="Erken Steam prototipi")

        qa_full = PlaytestProject(admin.user, org.pk, fullcourt.pk)
        f_full = File.objects.create(
            organization=org, project=fullcourt, owner_member=admin,
            name="FULLCOURT_Android_v0.9.4.apk", kind="build", visibility="internal", version_ref="v0.9.4-demo",
            external_url="https://builds.example.invalid/fullcourt/v0.9.4",
        )
        qa_full.new_build(rid("b:f09"), "android", "v0.9.4-demo", 9, f_full.pk, notes="Kariyer modu demo build")

        # --- Build Quick Feedback Stream (CURSELINK v0.8.2) ---
        BuildFeedback.objects.create(
            organization=org,
            build_id=b_82,
            author_member=pm,
            category="visual",
            rating=5,
            note="Korku feneri (lantern) gölgeleri ve sis geçişleri harika oturmuş; sadece koridor sonunda ışık yoğunluğu %15 azaltılabilir.",
            resolved=False,
        )
        BuildFeedback.objects.create(
            organization=org,
            build_id=b_82,
            author_member=dev,
            category="ui",
            rating=4,
            note="720p çözünürlükte pause menüsündeki 'Ayrıl' butonu için wireframe şablonuna göre responsive grid uygulandı, test onayı bekliyor.",
            resolved=False,
        )
        BuildFeedback.objects.create(
            organization=org,
            build_id=b_82,
            author_member=admin,
            category="gameplay",
            rating=5,
            note="4 oyunculu co-op lobi geçiş süresi 1.2 saniyeye indi; Steam Demo için hazır.",
            resolved=True,
        )

        # --- Commercial / Contracts / Deliverables / Billing / Payments ---
        comm_admin = CommercialProject(admin.user, org.pk, curselink.pk)
        comm_fin = CommercialProject(finance.user, org.pk, curselink.pk)
        comm_client = CommercialProject(approver.user, org.pk, curselink.pk)
        fx_eur = dict(currency="USD", fx_rate=Decimal("1.000000"), fx_date=prev_monday, fx_source="Baz para birimi (USD)")

        contract = comm_admin.create_contract(rid("ctr:curse"), "CURSELINK Co-Dev & Publishing Sözleşmesi")["id"]
        comm_admin.contract_status(rid("ctr:active"), contract, "active")
        v1 = comm_admin.new_version(
            rid("cv:1"), contract,
            "PC/Steam co-op prototip, ilk korku haritası ve Steam mağaza sayfası hazırlığı (Taslak 1).",
            Decimal("16000.00"), Decimal("3200.00"), exclusions_text="Konsol portu kapsam dışıdır.", **fx_eur,
        )["id"]
        comm_admin.send_version(rid("cv:send1"), v1)
        v2 = comm_admin.new_version(
            rid("cv:2"), contract,
            "PC/Steam co-op + PvP dikey kesit, 2 oynanabilir harita, Steam sayfası, demo yayını ve launch pazarlama planı.",
            Decimal("18000.00"), Decimal("3600.00"), exclusions_text="Konsol portu ve fiziksel dağıtım kapsam dışıdır.", **fx_eur,
        )["id"]
        comm_admin.send_version(rid("cv:send2"), v2)
        comm_client.decide(rid("dec:cv2"), "contract_version", v2, "accept", comment="Kapsam ve teslim takvimi uygundur.")

        f_d1 = File.objects.create(
            organization=org, project=curselink, owner_member=admin,
            name="CURSELINK_VerticalSlice_KabulPaketi.pdf", kind="document", visibility="client",
            version_ref="rev-1", external_url="https://docs.example.invalid/curselink/vertical-slice",
        )
        d1 = comm_admin.new_delivery(
            rid("dlv:1"), contract, "Vertical Slice & Co-op Prototip",
            "4 oyunculu lobi çalışır, temel korku döngüsü oynanabilir.",
            description="İlk kilometre taşı teslimatı.", due_date=today - timedelta(days=10), client_visible=True,
        )["id"]
        comm_admin.delivery_status(rid("dlvs:1"), d1, "in_progress")
        comm_admin.submit(rid("sub:1"), d1, file_id=f_d1.pk, note="Vertical slice teslim edildi.")
        comm_client.decide(rid("dec:d1"), "deliverable", d1, "accept", submission_no=1, comment="Oynanış akıcı, kabul edildi.")

        d2 = comm_admin.new_delivery(
            rid("dlv:2"), contract, "PC Steam Build v0.8.2 (Korku Haritası)",
            "İkinci korku haritası ekli ve playtest'e hazır Steam build.",
            description="Müşteri onayı bekleyen aktif teslimat.", due_date=today + timedelta(days=4), client_visible=True,
        )["id"]
        comm_admin.delivery_status(rid("dlvs:2"), d2, "in_progress")
        comm_admin.submit(rid("sub:2"), d2, build_id=b_82, note="v0.8.2 Steam build yüklendi, kararınızı bekliyoruz.")

        d3 = comm_admin.new_delivery(
            rid("dlv:3"), contract, "Lansman & Steam Marketing Paketi",
            "Key art, Steam kapsül görselleri, creator outreach listesi.",
            description="İç hazırlık sürüyor.", due_date=today + timedelta(days=25), client_visible=False,
        )["id"]
        comm_admin.delivery_status(rid("dlvs:3"), d3, "in_progress")

        # Change requests & quote
        cr1 = comm_client.new_request(
            rid("cr:1"), contract, "Ekstra PvP Harita: Terk Edilmiş Hastane",
            "Demo sonrası PvP rekabeti için ikinci kompakt harita eklensin.", "extra", deliverable_id=d1,
        )["id"]
        comm_admin.request_status(rid("crs:1"), cr1, "reviewing")
        q_cr1 = comm_admin.new_quote(rid("qt:1"), cr1, delivery_effect_days=14, **fx_eur)["id"]
        comm_admin.quote_item(rid("qi:1"), q_cr1, "Seviye tasarımı ve 3D modüler oda yerleşimi", Decimal("1.00"), Decimal("2200.00"), 1200)
        comm_admin.quote_item(rid("qi:2"), q_cr1, "Aydınlatma, korku ses tetikleyicileri ve test", Decimal("1.00"), Decimal("1300.00"), 720)
        comm_admin.send_quote(rid("qts:1"), q_cr1)
        comm_client.decide(rid("dec:q1"), "change_quote", q_cr1, "accept", comment="Ek harita bütçesi onaylandı.")

        cr2 = comm_client.new_request(
            rid("cr:2"), contract, "Yakınlık Sesli Sohbet Sistemi",
            "Oyuncular birbirine yaklaştıkça mesafe bazlı sesli sohbet açılsın.", "extra",
        )["id"]
        comm_admin.request_status(rid("crs:2"), cr2, "reviewing")

        # Billing items & payment (allocated via sp_allocate_payment!)
        b1 = comm_fin.new_bill(
            rid("bill:1"), d1, "M1 — Vertical Slice & Co-op Prototip Hak Edişi",
            Decimal("6000.00"), Decimal("1200.00"), contract_version_id=v2,
            external_ref="CLONE-AR-2026-001", due_date=today + timedelta(days=10), **fx_eur,
        )["id"]
        comm_fin.billing_status(rid("bills:1r"), b1, "ready")
        comm_fin.billing_status(rid("bills:1c"), b1, "recorded")

        comm_fin.new_bill(
            rid("bill:2"), d1, "Ek İş — Terk Edilmiş Hastane PvP Haritası",
            Decimal("3500.00"), Decimal("700.00"), change_quote_id=q_cr1,
            external_ref="CLONE-AR-2026-002", due_date=today + timedelta(days=30), **fx_eur,
        )

        cust_pay = CustomerPayments(finance.user, org.pk, p_kuzey.pk)
        pay1 = cust_pay.post_payment(
            rid("pay:1"), paid_on=prev_monday + timedelta(days=3), amount_original=Decimal("4000.00"),
            external_ref="CLONE-BNK-2026-881", **fx_eur,
        )["id"]
        # Partial allocation via sp_allocate_payment (leaves 1500 EUR unallocated & 4700 EUR open!)
        comm_fin.allocate(rid("alloc:1"), pay1, b1, Decimal("2500.00"))

        # --- Asset Library, Visual 2D/3D Props & Licensing ---
        lib = AssetLibrary(admin.user, org.pk)
        tag_ids = {}
        for tname in ("PC / Steam", "Mobile Casual", "Horror", "Prop", "3D Model", "UI / UX"):
            tag_ids[tname] = lib.create_tag(tname, rid(f"tag:{tname}"))

        def seed_asset(tag_key, name, category, desc, file_name, ext_url, vref, engine, vlabel,
                       tags, status, owner_party, project, purpose, exc_reason="", perm_note="",
                       prop_kind="", model_filename=""):
            aid = lib.create_asset(rid(f"asset:{tag_key}"), name=name, category=category, description=desc)
            for tn in tags:
                lib.tag(aid, tag_ids[tn], rid(f"atag:{tag_key}:{tn}"))
            fo = File.objects.create(
                organization=org, project=project, owner_member=admin, name=file_name,
                kind="archive", visibility="internal", version_ref=vref, external_url=ext_url,
            )
            vid = lib.add_version(aid, rid(f"av:{tag_key}"), version_label=vlabel, file_id=fo.pk, engine=engine)
            if status != "unknown":
                lib.review_license(
                    vid, rid(f"lic:{tag_key}"), owner_party_id=owner_party.pk if owner_party else None,
                    reuse_status=status, restrictions_text="Klon lisans metadata kaydı.",
                    client_permission_note=perm_note,
                )
            lib.link(project.pk, vid, rid(f"alink:{tag_key}"), purpose=purpose, exception_reason=exc_reason)
            if prop_kind:
                glb_data = make_demo_glb(prop_kind)
                png_data = make_demo_preview_png(prop_kind)
                AssetMedia.objects.create(
                    organization=org,
                    asset_id=aid,
                    asset_version_id=vid,
                    preview_bytes=png_data,
                    preview_mime="image/png",
                    model_bytes=glb_data,
                    model_filename=model_filename or f"{prop_kind}.glb",
                    model_size=len(glb_data),
                    drive_folder_path=build_drive_folder_path(project, engine, category),
                )

        seed_asset(
            "curse_lantern", "CURSELINK Korku Feneri (3D Prop)", "model",
            "Co-op korku haritası için düşük poligonlu demir gövdeli ve kehribar ışıklı el feneri prop modeli.",
            "curselink_lantern_v1.glb",
            "https://assets.example.invalid/curselink/lantern-v1", "rev-1.0", "Unreal Engine 5.4", "v1.0",
            ["PC / Steam", "Horror", "3D Model", "Prop"], "allowed", p_gda, curselink,
            "Oyuncu ana el feneri ve ortam ışığı prop'u", perm_note="Özgün stüdyo 3D varlığı.",
            prop_kind="lantern", model_filename="curselink_lantern.glb",
        )
        seed_asset(
            "nut_crate", "Nut Revolt Meşe Palamudu Sandığı", "model",
            "Kiler bölümleri için stilize ahşap erzak sandığı ve altın palamut ödül prop modeli.",
            "nutrevolt_acorn_crate_v1_2.glb",
            "https://assets.example.invalid/nutrevolt/acorn-crate-v1.2", "rev-1.2", "Unity 6 URP", "v1.2",
            ["Mobile Casual", "3D Model", "Prop"], "allowed", p_gda, nutrevolt,
            "Seviye ödül sandığı ve kiler dekoru", perm_note="Özgün stüdyo IP'si.",
            prop_kind="acorn_crate", model_filename="nutrevolt_acorn_crate.glb",
        )
        seed_asset(
            "court_hoop", "FULLCOURT Basketbol Potası & Top Seti", "model",
            "Kariyer ve sokak sahaları için cam panyalı, turuncu çemberli düşük poligonlu pota modülü.",
            "fullcourt_hoop_v0_9.glb",
            "https://assets.example.invalid/fullcourt/hoop-v0.9", "rev-0.9", "Unity 6 Mobile", "v0.9",
            ["Mobile Casual", "3D Model", "Prop"], "unknown", None, fullcourt,
            "Ana maç sahası pota prop'u", exc_reason="Üçüncü parti PBR doku lisansı doğrulaması sürüyor.",
            prop_kind="hoop", model_filename="fullcourt_hoop.glb",
        )
        seed_asset(
            "ist_streetlamp", "Grid Rush İstanbul Çift Fenerli Sokak Lambası", "model",
            "Boğaz ve gece yarışı rotaları için modüler taş kaideli, çift lambalı çevre prop modeli.",
            "gridrush_streetlamp_v0_8.glb",
            "https://assets.example.invalid/gridrush/streetlamp-v0.8", "rev-0.8", "Godot 4.3", "v0.8",
            ["Mobile Casual", "3D Model", "Prop"], "restricted", p_audio, gridrush,
            "İstanbul gece yarışı pist kenarı aydınlatma prop'u",
            exc_reason="Ticari yayın öncesi alt lisans güncellemesi planlandı.",
            prop_kind="streetlamp", model_filename="gridrush_streetlamp.glb",
        )

        # --- Publisher CRM ---
        crm = PublisherCRM(sales.user, org.pk)

        opp_won = crm.create(
            rid("opp:curse"), party_id=p_kuzey.pk, project_id=curselink.pk, contact_id=c_kuzey.pk,
            owner_member_id=sales.pk, type="codev_sale", title="CURSELINK Co-Dev & Publishing Anlaşması",
            estimated_value_original=Decimal("18000.00"), currency="EUR",
        )
        for st in ("contacted", "materials_sent", "meeting", "proposal", "won"):
            crm.transition(opp_won, st, rid(f"opps:curse:{st}"))
        crm.convert(opp_won, rid("oppc:curse"), project_id=curselink.pk)

        opp_nutr = crm.create(
            rid("opp:nutr"), party_id=p_pixelwave.pk, project_id=nutrevolt.pk, contact_id=c_pixelwave.pk,
            owner_member_id=sales.pk, type="publisher_deal", title="Nut Revolt: Pantry Panic — Global Mobil Publishing",
            next_followup_on=today, estimated_value_original=Decimal("45000.00"), currency="USD",
        )
        for st in ("contacted", "materials_sent", "meeting", "proposal"):
            crm.transition(opp_nutr, st, rid(f"opps:nutr:{st}"))
        crm.activity(
            opp_nutr, rid("act:nutr"), channel="meeting", contact_id=c_pixelwave.pk,
            summary="LiveOps ekonomisi ve sezonluk karakter planı sunuldu.",
            next_action="Revize minimum garanti teklifini takip et.", followup_on=today,
        )
        deck_nutr = File.objects.create(
            organization=org, project=nutrevolt, owner_member=admin,
            name="NutRevolt_PitchDeck_v2.pdf", kind="document", visibility="client",
            version_ref="deck-v2", external_url="https://docs.example.invalid/nutrevolt/pitch-v2",
        )
        crm.material(opp_nutr, rid("mat:nutr"), file_id=deck_nutr.pk, note="Global publishing sunumu gönderildi.")

        opp_uppr = crm.create(
            rid("opp:uppr"), party_id=p_nordic.pk, project_id=uppercart.pk, contact_id=c_nordic.pk,
            owner_member_id=sales.pk, type="publisher_deal", title="Uppercart — PC / Steam Publishing & Marketing",
            next_followup_on=today - timedelta(days=2), estimated_value_original=Decimal("60000.00"), currency="EUR",
        )
        for st in ("contacted", "materials_sent", "meeting"):
            crm.transition(opp_uppr, st, rid(f"opps:uppr:{st}"))
        crm.activity(
            opp_uppr, rid("act:uppr"), channel="call", contact_id=c_nordic.pk,
            summary="Wishlist ve Steam Next Fest stratejisi konuşuldu.",
            next_action="Oynanabilir demo tarihini paylaş.", followup_on=today - timedelta(days=2),
        )

        opp_full = crm.create(
            rid("opp:full"), party_id=p_pixelwave.pk, project_id=fullcourt.pk, contact_id=c_pixelwave.pk,
            owner_member_id=sales.pk, type="publisher_deal", title="FULLCOURT — Spor RPG Yayıncı Görüşmesi",
            next_followup_on=today + timedelta(days=1), estimated_value_original=Decimal("25000.00"), currency="USD",
        )
        for st in ("contacted", "materials_sent"):
            crm.transition(opp_full, st, rid(f"opps:full:{st}"))

        opp_grid = crm.create(
            rid("opp:grid"), party_id=p_nordic.pk, project_id=gridrush.pk, contact_id=c_nordic.pk,
            owner_member_id=sales.pk, type="publisher_deal", title="Grid Rush — Co-Marketing İş Birliği",
            next_followup_on=today + timedelta(days=4), estimated_value_original=Decimal("15000.00"), currency="EUR",
        )
        crm.transition(opp_grid, "contacted", rid("opps:grid:contacted"))

        # Unassigned identified opportunity
        crm.create(
            rid("opp:cmatch"), party_id=p_gda.pk, contact_id=c_gda.pk,
            type="publisher_deal", title="Cursed Match — Mobil Yayın Fırsatı",
            estimated_value_original=Decimal("12000.00"), currency="USD",
        )

        # Ensure admin has a welcome inbox notification
        Notification.objects.get_or_create(
            organization=org, recipient_member=admin, event_key="mm.welcome",
            defaults={
                "message": "Magna Mater Studio demo verileri yüklendi. CURSELINK projesinden başlayabilirsiniz.",
                **notification_target(org.pk),
            },
        )

        # --- Second Studio (Multi-tenant & Per-Studio Theme Separation Demo) ---
        admin2 = Membership.objects.create(organization=second_org, user=users["admin"], role="admin")
        Membership.objects.create(organization=second_org, user=users["finance"], role="admin")
        Party.objects.create(organization=second_org, name="Kıyı Yayıncılık", kind="client")
        wf2 = ProjectWorkflow(admin2.user, second_org.pk)
        kproj_id = wf2.create_project(
            rid("kiyi:p1"), code="KIYI-01", name="Fener Adası",
            kind=ProjectKind.OWNED_STEAM, manager_id=admin2.pk, platforms=[Platform.STEAM],
        )
        wf2.transition(kproj_id, "planned", rid("kiyi:p1:planned"))

    # Trigger CRM follow-up notifications for today/overdue items
    call_command("notify_followups", expected_database=db_name)
    print("Magna Mater Studio klon demo verileri başarıyla yüklendi.")


if __name__ == "__main__":
    main()
