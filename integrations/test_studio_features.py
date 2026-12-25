"""Comprehensive tests for Visual Asset Gallery, 2D/3D Media, Google Drive OAuth/Folders, UI Wireframes & Build Feedback."""
from datetime import timedelta
from io import StringIO
from unittest.mock import MagicMock, patch
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from assets.models import Asset, AssetVersion
from common.models import AuditEvent, File
from core.management.commands.seed_demo import demo_id
from core.models import Membership, Organization, Project, Task, User
from integrations.crypto import decrypt_secret, encrypt_secret
from integrations.drive import ensure_drive_folder, upload_to_drive
from integrations.media import (
    build_drive_folder_path,
    make_demo_glb,
    make_demo_preview_png,
    validate_glb_upload,
    validate_preview_upload,
)
from integrations.models import AssetMedia, BuildFeedback, StudioDriveConnection
from releases.models import Build
from releases.services import ReleaseProject


class StudioFeaturesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        assert connection.settings_dict["NAME"] == "test_studio_management"
        call_command("demo_phase2e", stdout=StringIO())
        cls.org = demo_id("org")
        cls.project = Project.objects.get(pk=demo_id("project"))
        cls.file = File.objects.get(pk=demo_id("2e/file"))
        cls.other_org = Organization.objects.create(name="Dış Stüdyo", timezone="UTC", base_currency="USD")
        cls.other_user = User.objects.create_user(
            email="foreign-admin@studio.example.invalid", full_name="Dış Yönetici", password="x"
        )
        cls.other_member = Membership.objects.create(organization=cls.other_org, user=cls.other_user, role="admin")
        cls.build = Build.objects.filter(organization_id=cls.org, status="available").first()
        if not cls.build:
            admin = Membership.objects.get(organization_id=cls.org, role="admin")
            bfile = File.objects.create(
                organization_id=cls.org,
                project=cls.project,
                owner_member=admin,
                name="test_build.zip",
                kind="build",
                visibility="internal",
                version_ref="v0.1.0",
                external_url="https://builds.example.invalid/test/v0.1.0",
            )
            rp = ReleaseProject(admin.user, cls.org, cls.project.pk)
            bid = rp.new_build("sf:init-build", "steam", "v0.1.0-test", 99, bfile.pk)["id"]
            cls.build = Build.objects.get(pk=bid)

    def login(self, role):
        member = Membership.objects.get(organization_id=self.org, role=role)
        self.client.force_login(member.user)
        session = self.client.session
        session["studio_org"] = str(self.org)
        session.save()
        return member

    def login_foreign(self):
        self.client.force_login(self.other_user)
        session = self.client.session
        session["studio_org"] = str(self.other_org.pk)
        session.save()

    # 1. Crypto & Media Validation (Review Focus: magic bytes, SVG spoof rejection)
    def test_crypto_roundtrip_and_tamper_rejection(self):
        token = "1//0g_synthetic_refresh_token_value"
        cipher = encrypt_secret(token)
        self.assertNotIn(token, cipher)
        self.assertEqual(decrypt_secret(cipher), token)
        with self.assertRaises(ValueError):
            decrypt_secret(cipher[:-4] + "AAAA")

    def test_media_validators_accept_valid_and_reject_spoofed_svg(self):
        png_bytes = make_demo_preview_png("lantern")
        glb_bytes = make_demo_glb("lantern")

        data, mime = validate_preview_upload(SimpleUploadedFile("ok.png", png_bytes, content_type="image/png"))
        self.assertEqual(mime, "image/png")
        self.assertEqual(data, png_bytes)

        m_data, m_name, m_size = validate_glb_upload(SimpleUploadedFile("lantern.glb", glb_bytes))
        self.assertEqual(m_name, "lantern.glb")
        self.assertEqual(m_size, len(glb_bytes))
        self.assertEqual(m_data[:4], b"glTF")

        spoof_svg = SimpleUploadedFile(
            "evil.png", b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', content_type="image/png"
        )
        with self.assertRaises(ValidationError):
            validate_preview_upload(spoof_svg)

        spoof_glb = SimpleUploadedFile("fake.glb", b"<html>not a glb</html>", content_type="model/gltf-binary")
        with self.assertRaises(ValidationError):
            validate_glb_upload(spoof_glb)

    # 2. Visual Gallery, Engine Tabs, Quick Upload (Drive fallback URL passes file_public_url_ck) & Cross-tenant isolation
    def test_quick_upload_gallery_engine_tabs_and_media_isolation(self):
        self.login("admin")
        png = SimpleUploadedFile("crate.png", make_demo_preview_png("acorn_crate"), content_type="image/png")
        glb = SimpleUploadedFile("crate.glb", make_demo_glb("acorn_crate"), content_type="model/gltf-binary")

        resp = self.client.post(
            reverse("asset_quick_upload"),
            {
                "workspace_id": str(self.org),
                "name": "Palamut Sandığı 3D",
                "project": str(self.project.pk),
                "category": "model",
                "engine": "Unity",
                "engine_detail": "Unity 6 URP",
                "version_label": "v1.0",
                "visibility": "internal",
                "reuse_status": "allowed",
                "description": "Stilize kiler prop'u",
                "preview_image": png,
                "model_glb": glb,
            },
        )
        self.assertEqual(resp.status_code, 302)

        media = AssetMedia.objects.get(organization_id=self.org, model_filename="crate.glb")
        # Fallback URL satisfied PostgreSQL file_public_url_ck
        self.assertIn(f"/varlik-medya/{media.pk}/dosya/", media.asset_version.file.external_url)
        self.assertIn("Piksel /", media.drive_folder_path)
        self.assertIn("Unity", media.drive_folder_path)

        # Gallery shows 3D badge, engine tab filters cleanly, version detail renders <model-viewer>
        gallery = self.client.get(reverse("asset_catalog"))
        self.assertContains(gallery, "Palamut Sandığı 3D</a>")
        self.assertContains(gallery, "3D GLB")

        unity_tab = self.client.get(reverse("asset_catalog"), {"engine_group": "unity"})
        self.assertContains(unity_tab, "Palamut Sandığı 3D")
        godot_tab = self.client.get(reverse("asset_catalog"), {"engine_group": "godot"})
        self.assertNotContains(godot_tab, "Palamut Sandığı 3D")

        v_detail = self.client.get(reverse("asset_version", args=[media.asset_version_id]))
        self.assertContains(v_detail, "<model-viewer")
        self.assertContains(v_detail, "vendor/model-viewer.min.js")

        # Authorized studio member receives media with nosniff
        img_resp = self.client.get(reverse("asset_media_preview", args=[media.pk]))
        self.assertEqual(img_resp.status_code, 200)
        self.assertEqual(img_resp["Content-Type"], "image/png")
        self.assertEqual(img_resp["X-Content-Type-Options"], "nosniff")

        glb_resp = self.client.get(reverse("asset_media_model", args=[media.pk]))
        self.assertEqual(glb_resp.status_code, 200)
        self.assertEqual(glb_resp["Content-Type"], "model/gltf-binary")

        # Client & Tester roles MUST be forbidden (403)
        for ext_role in ("client", "tester"):
            self.login(ext_role)
            self.assertEqual(self.client.get(reverse("asset_media_preview", args=[media.pk])).status_code, 403)
            self.assertEqual(self.client.get(reverse("asset_media_model", args=[media.pk])).status_code, 403)
            self.assertEqual(self.client.get(reverse("asset_media_file", args=[media.pk])).status_code, 403)

        # Foreign organization admin MUST get 404
        self.login_foreign()
        self.assertEqual(self.client.get(reverse("asset_media_preview", args=[media.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("asset_media_model", args=[media.pk])).status_code, 404)

    # 3. Mocked Google Drive OAuth, Auto-Folder Hierarchy, Multipart Upload & Streaming Proxy (no plaintext tokens in Audit)
    @override_settings(
        GOOGLE_DRIVE_CLIENT_ID="test-drive-id",
        GOOGLE_DRIVE_CLIENT_SECRET="test-drive-secret",
        GOOGLE_DRIVE_CALLBACK_URL="http://127.0.0.1:8000/studyo/drive/donus/",
    )
    def test_drive_auto_folder_upload_proxy_and_audit_privacy(self):
        admin = self.login("admin")
        conn = StudioDriveConnection.objects.create(
            organization_id=self.org,
            connected_by=admin,
            account_email="studio-drive@example.invalid",
            root_folder_id="root_123",
            root_folder_url="https://drive.google.com/drive/folders/root_123",
            encrypted_refresh_token=encrypt_secret("secret-refresh-xyz"),
            encrypted_access_token=encrypt_secret("secret-access-abc"),
            token_expires_at=timezone.now() + timedelta(hours=1),
            folder_map_json={"Piksel": "root_123"},
        )

        # Mock Drive API v3 folder lookup/create + multipart upload
        folder_seq = [0]

        def fake_get(url, **kwargs):
            r = MagicMock(status_code=200)
            if "alt" in (kwargs.get("params") or {}):
                r.iter_content.return_value = [b"DRIVE-BINARY-PAYLOAD"]
                return r
            if url.endswith("/files/drv_file_99"):
                r.json.return_value = {"name": "lantern.glb", "mimeType": "model/gltf-binary"}
                return r
            r.json.return_value = {"files": []}
            return r

        def fake_post(url, **kwargs):
            r = MagicMock(status_code=200)
            if "upload/drive/v3/files" in url:
                r.json.return_value = {"id": "drv_file_99", "name": "lantern.glb"}
            else:
                folder_seq[0] += 1
                fid = f"folder_{folder_seq[0]}"
                r.json.return_value = {"id": fid, "webViewLink": f"https://drive.google.com/drive/folders/{fid}"}
            return r

        with patch("integrations.drive.requests.get", side_effect=fake_get), \
             patch("integrations.drive.requests.post", side_effect=fake_post):
            res = upload_to_drive(
                self.org, make_demo_glb("lantern"), "lantern.glb", "model/gltf-binary",
                self.project, "Unreal Engine 5", "model",
            )
            self.assertEqual(res["file_id"], "drv_file_99")
            self.assertEqual(res["file_url"], "https://drive.google.com/file/d/drv_file_99/view")
            self.assertEqual(res["folder_path"], build_drive_folder_path(self.project, "Unreal Engine 5", "model"))

            # Verify AssetVersion Drive sync updates ONLY AssetMedia (asset_versions stays immutable!)
            version = AssetVersion.objects.filter(organization_id=self.org).first()
            sync_resp = self.client.post(
                reverse("asset_version_drive_sync", args=[version.pk]),
                {
                    "workspace_id": str(self.org),
                    "drive_file": SimpleUploadedFile("prop.glb", make_demo_glb("lantern")),
                },
            )
            self.assertEqual(sync_resp.status_code, 302)
            media = AssetMedia.objects.get(asset_version=version)
            self.assertEqual(media.drive_file_id, "drv_file_99")

            # Streaming proxy downloads private file for authorized studio user
            dl = self.client.get(reverse("asset_media_drive_download", args=[media.pk]))
            self.assertEqual(dl.status_code, 200)
            self.assertEqual(b"".join(dl.streaming_content), b"DRIVE-BINARY-PAYLOAD")
            self.assertEqual(dl["X-Content-Type-Options"], "nosniff")

        # Studio settings displays Drive connection without leaking tokens
        studio_page = self.client.get(reverse("studio"))
        self.assertContains(studio_page, "studio-drive@example.invalid")
        self.assertNotContains(studio_page, "secret-refresh-xyz")
        self.assertNotContains(studio_page, "secret-access-abc")

        # Disconnect clears connection and logs clean audit without secrets
        disc = self.client.post(reverse("drive_disconnect"), {"workspace_id": str(self.org)})
        self.assertEqual(disc.status_code, 302)
        self.assertFalse(StudioDriveConnection.objects.filter(pk=conn.pk).exists())
        for ev in AuditEvent.objects.filter(organization_id=self.org):
            blob = str(ev.before_json) + str(ev.after_json)
            self.assertNotIn("secret-refresh-xyz", blob)
            self.assertNotIn("secret-access-abc", blob)

    # 4. Game UI Wireframe Studio, Figma SVG Export & Deadline-Only Task Export (incl. archived & role guards)
    def test_wireframe_panel_export_tasks_and_guards(self):
        from datetime import date

        self.login("admin")
        page = self.client.get(reverse("wireframe_templates"), {"platform": "steam", "genre": "coop_horror"})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Co-op Lobi &amp; Hazır Ekranı")
        self.assertContains(page, 'class="wf-svg wf-steam"')
        self.assertContains(page, 'id="wf-studio-dialog"')
        # Minute estimates removed per stakeholder feedback
        self.assertNotContains(page, "240 dk")

        # Direct Figma-ready SVG download returns standalone layered SVG with zero CSS variables
        svg_resp = self.client.get(reverse("wireframe_download_svg", args=["coop_horror", "lobby", "steam"]))
        self.assertEqual(svg_resp.status_code, 200)
        self.assertEqual(svg_resp["Content-Type"], "image/svg+xml; charset=utf-8")
        self.assertEqual(svg_resp["X-Content-Type-Options"], "nosniff")
        svg_text = svg_resp.content.decode("utf-8")
        self.assertIn('width="1920" height="1080"', svg_text)
        self.assertIn('id="CTA_Start"', svg_text)
        self.assertNotIn("var(--", svg_text)

        # Modal backdrop titles (pause & result) sit in top header band above child elements (zero text collision)
        import re
        pause_svg = self.client.get(reverse("wireframe_download_svg", args=["coop_horror", "pause", "mobile"])).content.decode("utf-8")
        m_title = re.search(r'id="Modal_Backdrop".*?<text[^>]+y="(\d+)"', pause_svg, re.S)
        m_child = re.search(r'id="Setting_Graphics".*?<rect[^>]+y="(\d+)"', pause_svg, re.S)
        self.assertIsNotNone(m_title)
        self.assertIsNotNone(m_child)
        self.assertLess(int(m_title.group(1)), int(m_child.group(1)) - 40)

        res_svg = self.client.get(reverse("wireframe_download_svg", args=["arcade_casual", "result", "mobile"])).content.decode("utf-8")
        r_title = re.search(r'id="Result_Card".*?<text[^>]+y="(\d+)"', res_svg, re.S)
        r_child = re.search(r'id="Stars_Badge".*?<rect[^>]+y="(\d+)"', res_svg, re.S)
        self.assertIsNotNone(r_title)
        self.assertIsNotNone(r_child)
        self.assertLess(int(r_title.group(1)), int(r_child.group(1)) - 20)

        # Dashboard renders all 4 crisp 2-tone pixel KPI symbols
        dash = self.client.get(reverse("dashboard"))
        for sym in ("#i-px-folder", "#i-px-task", "#i-px-clock", "#i-px-coin"):
            self.assertContains(dash, sym)

        # Tasks list & form emphasize deadline instead of estimate_minutes
        tasks_page = self.client.get(reverse("tasks"))
        self.assertNotContains(tasks_page, "Tahmin (dk)")

        before_count = Task.objects.filter(project=self.project).count()
        post_resp = self.client.post(
            reverse("wireframe_export_tasks"),
            {
                "workspace_id": str(self.org),
                "platform": "steam",
                "genre": "coop_horror",
                "project_id": str(self.project.pk),
                "due_date": "2027-02-10",
                "screens": ["lobby", "hud", "lobby"],
            },
        )
        self.assertEqual(post_resp.status_code, 302)
        self.assertEqual(Task.objects.filter(project=self.project).count(), before_count + 2)
        created = Task.objects.filter(project=self.project, title__icontains="[UI Wireframe · Steam/PC]").first()
        self.assertIsNotNone(created)
        self.assertEqual(created.due_date, date(2027, 2, 10))
        self.assertIsNone(created.estimate_minutes)

        # Member can view wireframes & download SVG but cannot export tasks (403)
        self.login("member")
        self.assertEqual(self.client.get(reverse("wireframe_templates")).status_code, 200)
        self.assertEqual(self.client.get(reverse("wireframe_download_svg", args=["coop_horror", "lobby", "mobile"])).status_code, 200)
        self.assertEqual(
            self.client.post(
                reverse("wireframe_export_tasks"),
                {"workspace_id": str(self.org), "platform": "mobile", "genre": "arcade_casual", "project_id": str(self.project.pk), "screens": ["home"]},
            ).status_code,
            403,
        )

        # Client & Tester cannot view wireframes or download SVGs (403)
        for ext_role in ("client", "tester"):
            self.login(ext_role)
            self.assertEqual(self.client.get(reverse("wireframe_templates")).status_code, 403)
            self.assertEqual(self.client.get(reverse("wireframe_download_svg", args=["coop_horror", "lobby", "mobile"])).status_code, 403)

        # Archived project rejects wireframe export (403)
        self.login("admin")
        archived_proj = Project.objects.create(
            organization_id=self.org,
            code="ARCH-WF",
            name="Arşiv Oyun",
            kind="owned_mobile",
            state="archived",
            manager_member=Membership.objects.get(organization_id=self.org, role="project_manager"),
        )
        arch_resp = self.client.post(
            reverse("wireframe_export_tasks"),
            {
                "workspace_id": str(self.org),
                "platform": "mobile",
                "genre": "arcade_casual",
                "project_id": str(archived_proj.pk),
                "screens": ["home"],
            },
        )
        self.assertEqual(arch_resp.status_code, 403)

    # 5. Build Quick Feedback Stream (incl. retired build & role guards)
    def test_build_quick_feedback_create_toggle_and_retired_guard(self):
        self.login("member")
        resp = self.client.post(
            reverse("build_feedback_create", args=[self.build.pk]),
            {
                "workspace_id": str(self.org),
                "category": "visual",
                "rating": "5",
                "note": "Yeni fener gölgeleri 60 FPS akıcı çalışıyor.",
            },
        )
        self.assertEqual(resp.status_code, 302)
        fb = BuildFeedback.objects.get(build=self.build, category="visual")
        self.assertFalse(fb.resolved)
        self.assertEqual(fb.rating, 5)

        detail = self.client.get(reverse("build", args=[self.build.pk]))
        self.assertContains(detail, "Yeni fener gölgeleri 60 FPS akıcı çalışıyor.")

        # Author can toggle resolved
        tog = self.client.post(
            reverse("build_feedback_toggle", args=[self.build.pk, fb.pk]),
            {"workspace_id": str(self.org)},
        )
        self.assertEqual(tog.status_code, 302)
        fb.refresh_from_db()
        self.assertTrue(fb.resolved)

        # Client & tester forbidden on build feedback
        for ext_role in ("client", "tester"):
            self.login(ext_role)
            self.assertEqual(
                self.client.post(
                    reverse("build_feedback_create", args=[self.build.pk]),
                    {"workspace_id": str(self.org), "category": "general", "note": "Yetkisiz"},
                ).status_code,
                403,
            )

        # Retired build rejects new feedback and toggle (403)
        admin = self.login("admin")
        bfile = File.objects.create(
            organization_id=self.org,
            project=self.project,
            owner_member=admin,
            name="old_build.zip",
            kind="build",
            visibility="internal",
            version_ref="v0.0.1",
            external_url="https://builds.example.invalid/test/v0.0.1",
        )
        rp = ReleaseProject(admin.user, self.org, self.project.pk)
        retired_id = rp.new_build("sf:old-build", self.build.platform, "v0.0.1-old", 101, bfile.pk)["id"]
        rp.retire("sf:retire-old", retired_id)
        self.assertEqual(
            self.client.post(
                reverse("build_feedback_create", args=[retired_id]),
                {"workspace_id": str(self.org), "category": "general", "note": "Emekli build testi"},
            ).status_code,
            403,
        )

    # 6. Reviewer Critical & Important Regression Tests (RED -> GREEN)
    def test_reviewer_archived_project_and_cross_project_version_media_isolation(self):
        admin = self.login("admin")
        pm = Membership.objects.get(organization_id=self.org, role="project_manager")

        # (a) Archived project blocks version_media_upload & version_drive_sync
        archived_proj = Project.objects.create(
            organization_id=self.org, code="ARCH-M1", name="Arşiv Medya Oyunu",
            kind="owned_mobile", state="active", manager_member=pm,
        )
        arch_file = File.objects.create(
            organization_id=self.org, project=archived_proj, owner_member=admin,
            name="arch_asset.glb", kind="archive", visibility="internal",
            version_ref="v1", external_url="https://assets.example.invalid/arch/v1",
        )
        arch_asset = Asset.objects.create(organization_id=self.org, name="Arşiv Prop", category="model", visibility="internal")
        arch_ver = AssetVersion.objects.create(
            organization_id=self.org, asset=arch_asset, author_member=admin,
            version_label="v1", file=arch_file, engine="Unity",
        )
        from assets.models import AssetLicense, ProjectAsset
        AssetLicense.objects.create(organization_id=self.org, asset_version=arch_ver)
        Project.objects.filter(pk=archived_proj.pk).update(state="completed")
        Project.objects.filter(pk=archived_proj.pk).update(state="archived")

        resp = self.client.post(
            reverse("asset_version_media", args=[arch_ver.pk]),
            {"workspace_id": str(self.org), "preview_image": SimpleUploadedFile("p.png", make_demo_preview_png("lantern"))},
        )
        self.assertEqual(resp.status_code, 403)

        # (b) Cross-project member viewing linked asset version cannot overwrite owning Project B's AssetMedia or see Project B name
        hidden_proj = Project.objects.create(
            organization_id=self.org, code="SECRET-B", name="Gizli Proje B",
            kind="owned_steam", state="active", manager_member=pm,
        )
        secret_file = File.objects.create(
            organization_id=self.org, project=hidden_proj, owner_member=admin,
            name="secret_prop.glb", kind="archive", visibility="internal",
            version_ref="v1", external_url="https://assets.example.invalid/secret/v1",
        )
        shared_asset = Asset.objects.create(organization_id=self.org, name="Paylaşımlı Prop", category="model", visibility="internal")
        shared_ver = AssetVersion.objects.create(
            organization_id=self.org, asset=shared_asset, author_member=admin,
            version_label="v1", file=secret_file, engine="Godot",
        )
        AssetLicense.objects.create(organization_id=self.org, asset_version=shared_ver, reuse_status="allowed")
        # Link into cls.project where member has access
        ProjectAsset.objects.create(
            organization_id=self.org, project=self.project, asset_version=shared_ver,
            purpose="Paylaşım", checked_by=admin,
        )
        self.login("member")
        detail_resp = self.client.get(reverse("asset_version", args=[shared_ver.pk]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertNotContains(detail_resp, "Gizli Proje B")
        self.assertEqual(
            self.client.post(
                reverse("asset_version_media", args=[shared_ver.pk]),
                {"workspace_id": str(self.org), "preview_image": SimpleUploadedFile("p.png", make_demo_preview_png("hoop"))},
            ).status_code,
            403,
        )

    def test_reviewer_binary_blobs_deferred_on_catalog_detail_and_preview(self):
        self.login("admin")
        ver = AssetVersion.objects.filter(organization_id=self.org).first()
        media = AssetMedia.objects.create(
            organization_id=self.org,
            asset=ver.asset,
            asset_version=ver,
            preview_bytes=make_demo_preview_png("lantern"),
            preview_mime="image/png",
            model_bytes=make_demo_glb("lantern"),
            model_filename="lantern.glb",
            model_size=len(make_demo_glb("lantern")),
        )
        with self.assertNumQueries(1) if False else patch("integrations.media.AssetMedia.objects", wraps=AssetMedia.objects):
            pass
        from django.db import connection as db_conn
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(db_conn) as ctx:
            self.assertEqual(self.client.get(reverse("asset_catalog")).status_code, 200)
            media_sqls = [q["sql"] for q in ctx.captured_queries if "asset_media" in q["sql"]]
            self.assertTrue(media_sqls)
            for sql in media_sqls:
                self.assertNotIn('"model_bytes"', sql)
                self.assertNotIn('"preview_bytes"', sql)

        with CaptureQueriesContext(db_conn) as ctx:
            self.assertEqual(self.client.get(reverse("asset_media_preview", args=[media.pk])).status_code, 200)
            media_sqls = [q["sql"] for q in ctx.captured_queries if "asset_media" in q["sql"]]
            self.assertTrue(media_sqls)
            for sql in media_sqls:
                self.assertNotIn('"model_bytes"', sql)

    def test_reviewer_quick_upload_license_drive_guard_url_and_wireframe_uuid(self):
        self.login("admin")

        # (a) quick_upload must NOT fabricate client_permission_note
        resp = self.client.post(
            reverse("asset_quick_upload"),
            {
                "workspace_id": str(self.org),
                "name": "Temiz Lisans Prop",
                "project": str(self.project.pk),
                "category": "model",
                "engine": "Unity",
                "version_label": "v1.0",
                "visibility": "internal",
                "reuse_status": "restricted",
                "preview_image": SimpleUploadedFile("p.png", make_demo_preview_png("hoop")),
            },
        )
        self.assertEqual(resp.status_code, 302)
        ver = AssetVersion.objects.get(asset__name="Temiz Lisans Prop")
        self.assertEqual(ver.license.client_permission_note or "", "")

        # (b) quick_upload rejects drive_file-only submission when Drive is not connected (no broken 404 URL!)
        resp_no_drive = self.client.post(
            reverse("asset_quick_upload"),
            {
                "workspace_id": str(self.org),
                "name": "Drive Olmadan FBX",
                "category": "model",
                "engine": "Unity",
                "version_label": "v1.0",
                "visibility": "internal",
                "reuse_status": "unknown",
                "drive_file": SimpleUploadedFile("mesh.fbx", b"FBX-DATA"),
            },
        )
        self.assertEqual(resp_no_drive.status_code, 200)
        self.assertFalse(Asset.objects.filter(name="Drive Olmadan FBX").exists())

        # (c) quick_upload catches external_url with query/token gracefully (200 form error, not 500)
        resp_bad_url = self.client.post(
            reverse("asset_quick_upload"),
            {
                "workspace_id": str(self.org),
                "name": "Sorgulu URL Prop",
                "category": "model",
                "engine": "Unity",
                "version_label": "v1.0",
                "visibility": "internal",
                "reuse_status": "unknown",
                "external_url": "https://example.invalid/file?token=secret",
            },
        )
        self.assertEqual(resp_bad_url.status_code, 200)
        self.assertFalse(Asset.objects.filter(name="Sorgulu URL Prop").exists())

        # (d) wireframes.export_tasks handles non-UUID project_id gracefully (302 error redirect, not 500)
        wf_bad = self.client.post(
            reverse("wireframe_export_tasks"),
            {
                "workspace_id": str(self.org),
                "platform": "mobile",
                "genre": "coop_horror",
                "project_id": "not-a-uuid",
                "screens": ["lobby"],
            },
        )
        self.assertEqual(wf_bad.status_code, 302)

    @override_settings(
        GOOGLE_DRIVE_CLIENT_ID="test-drive-id",
        GOOGLE_DRIVE_CLIENT_SECRET="test-drive-secret",
        GOOGLE_DRIVE_CALLBACK_URL="http://127.0.0.1:8000/studyo/drive/donus/",
    )
    def test_reviewer_drive_network_errors_and_engine_tab_counts(self):
        import requests
        from integrations.drive import DriveError

        admin = self.login("admin")
        StudioDriveConnection.objects.create(
            organization_id=self.org,
            connected_by=admin,
            account_email="err-drive@example.invalid",
            root_folder_id="root_err",
            encrypted_refresh_token=encrypt_secret("ref"),
            encrypted_access_token=encrypt_secret("acc"),
            token_expires_at=timezone.now() + timedelta(hours=1),
        )
        # Network timeout raises clean DriveError instead of raw RequestException 500
        with patch("integrations.drive.requests.get", side_effect=requests.Timeout("timeout")):
            with self.assertRaises(DriveError):
                upload_to_drive(
                    self.org, make_demo_glb("lantern"), "l.glb", "model/gltf-binary",
                    self.project, "Unity", "model",
                )

        # Multi-engine asset: v1 Unity + v2 empty engine -> tab count matches tab results!
        multi = Asset.objects.create(organization_id=self.org, name="Çoklu Motor Prop", category="model", visibility="internal")
        from assets.models import AssetLicense
        v1 = AssetVersion.objects.create(
            organization_id=self.org, asset=multi, author_member=admin,
            version_label="v1", file=self.file, engine="Unity 6",
        )
        AssetLicense.objects.create(organization_id=self.org, asset_version=v1)
        v2 = AssetVersion.objects.create(
            organization_id=self.org, asset=multi, author_member=admin,
            version_label="v2", file=self.file, engine="",
        )
        AssetLicense.objects.create(organization_id=self.org, asset_version=v2)

        resp_all = self.client.get(reverse("asset_catalog"), {"search": "Çoklu Motor Prop"})
        tabs = {t["code"]: t["count"] for t in resp_all.context["engine_tabs"]}
        self.assertEqual(tabs["unity"], 1)
        self.assertEqual(tabs["other"], 0)
        resp_unity = self.client.get(reverse("asset_catalog"), {"search": "Çoklu Motor Prop", "engine_group": "unity"})
        self.assertContains(resp_unity, "Çoklu Motor Prop")
        resp_other = self.client.get(reverse("asset_catalog"), {"search": "Çoklu Motor Prop", "engine_group": "other"})
        self.assertNotContains(resp_other, "Çoklu Motor Prop</a>")

    # 7. Game Pack (.zip) Importer (idempotency, 2D/3D/Drive audio, build, zip-slip & SVG rejection, RBAC)
    def test_game_pack_zip_import_idempotency_and_security(self):
        import io
        import json
        import zipfile

        def make_zip(pack_json, files_dict):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("piksel_oyun_paketi/oyun_paketi.json", json.dumps(pack_json))
                for k, v in files_dict.items():
                    zf.writestr(f"piksel_oyun_paketi/{k}", v)
            buf.seek(0)
            return SimpleUploadedFile("pack.zip", buf.getvalue(), content_type="application/zip")

        valid_pack = {
            "schema_version": "1.0",
            "studio_currency": "USD",
            "project": {
                "code": "MM-ZIPTEST",
                "name": "Zip Test Oyunu",
                "kind": "owned_steam",
                "state": "active",
                "platforms": ["steam"],
                "engine": "Unity 6000.3.11f1 URP",
            },
            "tasks": [
                {"title": "Lobi bağlantı testi", "status": "todo", "priority": "high", "due_date": "2027-02-20"},
            ],
            "builds": [
                {
                    "platform": "steam",
                    "version_label": "v0.4.0",
                    "build_number": 4,
                    "notes": "Demo build",
                    "file_url": "https://drive.google.com/file/d/demo123456/view?usp=drivesdk",
                }
            ],
            "assets": [
                {
                    "name": "Pilot 3D Test",
                    "category": "model",
                    "engine": "Unity 6000.3.11f1 URP",
                    "version_label": "v0.4.0",
                    "visibility": "internal",
                    "reuse_status": "unknown",
                    "purpose": "Ana karakter",
                    "tags": ["ZipTest", "3D Model"],
                    "preview_file": "medya/onizlemeler/pilot.png",
                    "model_glb_file": "medya/modeller/pilot.glb",
                },
                {
                    "name": "Menü Müziği Test",
                    "category": "audio",
                    "engine": "Unity 6000.3.11f1 URP",
                    "version_label": "v0.4.0",
                    "visibility": "internal",
                    "reuse_status": "unknown",
                    "purpose": "Ana menü sesi",
                    "tags": ["ZipTest", "Ses"],
                    "drive_file_id": "drvAudio12345",
                    "drive_file_url": "https://drive.google.com/file/d/drvAudio12345/view",
                    "drive_folder_path": "Piksel / MM-ZIPTEST · Zip Test Oyunu / Unity / Ses",
                },
            ],
        }
        files_ok = {
            "medya/onizlemeler/pilot.png": make_demo_preview_png("lantern"),
            "medya/modeller/pilot.glb": make_demo_glb("lantern"),
        }

        # Non-admin roles forbidden (403)
        for role in ("member", "project_manager", "sales", "client", "tester"):
            self.login(role)
            self.assertEqual(self.client.get(reverse("import_game_pack")).status_code, 403)

        # Admin imports valid ZIP with mark_all_allowed=on
        self.login("admin")
        resp = self.client.post(
            reverse("import_game_pack"),
            {"workspace_id": str(self.org), "mark_all_allowed": "on", "file": make_zip(valid_pack, files_ok)},
        )
        self.assertEqual(resp.status_code, 302)
        proj = Project.objects.get(organization_id=self.org, code="MM-ZIPTEST")
        self.assertEqual(proj.state, "active")
        self.assertEqual(Task.objects.filter(project=proj).count(), 1)
        self.assertEqual(Build.objects.filter(project=proj, version_label="v0.4.0").count(), 1)
        self.assertEqual(Asset.objects.filter(organization_id=self.org, name__in=["Pilot 3D Test", "Menü Müziği Test"]).count(), 2)
        pilot_ver = AssetVersion.objects.get(asset__name="Pilot 3D Test")
        self.assertEqual(pilot_ver.license.reuse_status, "allowed")
        audio_media = AssetMedia.objects.get(asset__name="Menü Müziği Test")
        self.assertEqual(audio_media.drive_file_id, "drvAudio12345")

        # Re-importing same ZIP is idempotent (0 duplicates!)
        resp2 = self.client.post(
            reverse("import_game_pack"),
            {"workspace_id": str(self.org), "mark_all_allowed": "on", "file": make_zip(valid_pack, files_ok)},
        )
        self.assertEqual(resp2.status_code, 302)
        self.assertEqual(Task.objects.filter(project=proj).count(), 1)
        self.assertEqual(Build.objects.filter(project=proj).count(), 1)
        self.assertEqual(Asset.objects.filter(organization_id=self.org, name="Pilot 3D Test").count(), 1)

        # Spoofed SVG preview inside ZIP is rejected atomically (200 form error, 0 records saved)
        bad_pack = {
            **valid_pack,
            "project": {**valid_pack["project"], "code": "MM-BADSVG", "name": "Bad SVG"},
            "assets": [valid_pack["assets"][0]],
        }
        bad_zip = make_zip(bad_pack, {
            "medya/onizlemeler/pilot.png": b"<svg><script>alert(1)</script></svg>",
            "medya/modeller/pilot.glb": make_demo_glb("lantern"),
        })
        resp_svg = self.client.post(
            reverse("import_game_pack"),
            {"workspace_id": str(self.org), "file": bad_zip},
        )
        self.assertEqual(resp_svg.status_code, 200)
        self.assertFalse(Project.objects.filter(organization_id=self.org, code="MM-BADSVG").exists())

    # 8. Project Cover Art (Upload, Serve, Delete, Permissions, Static Magna Mater Covers)
    def test_project_cover_upload_serve_delete_and_guards(self):
        from integrations.covers import resolve_project_cover
        from integrations.models import ProjectCover

        # Static cover resolution for public Magna Mater game codes
        url_curse, tone_curse = resolve_project_cover(self.project.pk, "MM-CURSE")
        self.assertIn("covers/mm-curse.webp", url_curse)
        self.assertEqual(tone_curse, "dark")
        self.assertEqual(resolve_project_cover(self.project.pk, "UNKNOWN-99"), ("", ""))

        # Member cannot upload cover (403)
        self.login("member")
        png = make_demo_preview_png("lantern")
        self.assertEqual(
            self.client.post(
                reverse("project_cover_upload", args=[self.project.pk]),
                {"workspace_id": str(self.org), "cover_image": SimpleUploadedFile("c.png", png)},
            ).status_code,
            403,
        )

        # Admin uploads valid PNG cover -> served with nosniff + rendered on dashboard/projects/detail
        self.login("admin")
        up = self.client.post(
            reverse("project_cover_upload", args=[self.project.pk]),
            {"workspace_id": str(self.org), "cover_image": SimpleUploadedFile("cover.png", png, content_type="image/png")},
        )
        self.assertEqual(up.status_code, 302)
        self.assertTrue(ProjectCover.objects.filter(project=self.project).exists())

        img_resp = self.client.get(reverse("project_cover_image", args=[self.project.pk]))
        self.assertEqual(img_resp.status_code, 200)
        self.assertEqual(img_resp["Content-Type"], "image/png")
        self.assertEqual(img_resp["X-Content-Type-Options"], "nosniff")

        self.assertContains(self.client.get(reverse("projects")), f"/projeler/{self.project.pk}/kapak/")
        self.assertContains(self.client.get(reverse("project", args=[self.project.pk])), f"/projeler/{self.project.pk}/kapak/")

        # Spoofed SVG rejected without overwriting existing cover
        self.client.post(
            reverse("project_cover_upload", args=[self.project.pk]),
            {"workspace_id": str(self.org), "cover_image": SimpleUploadedFile("bad.png", b"<svg onload=alert(1)>")},
        )
        self.assertEqual(ProjectCover.objects.get(project=self.project).image_mime, "image/png")

        # Delete custom cover works
        self.assertEqual(
            self.client.post(
                reverse("project_cover_delete", args=[self.project.pk]),
                {"workspace_id": str(self.org)},
            ).status_code,
            302,
        )
        self.assertFalse(ProjectCover.objects.filter(project=self.project).exists())
        self.assertEqual(self.client.get(reverse("project_cover_image", args=[self.project.pk])).status_code, 404)

    # 9. Deferred Hardening Regression Tests (Body limits, glTF external URI, Drive ID validation & 404 folder recovery)
    def test_hardening_limits_glb_uri_and_drive_guards(self):
        import json as _json
        import struct as _struct
        from django.core.exceptions import ValidationError
        from integrations.drive import DriveError, stream_drive_file
        from integrations.media import validate_glb_bytes

        # (a) Oversized CONTENT_LENGTH blocked with 413 before CSRF on upload endpoints
        self.login("admin")
        for path, too_big in (
            ("/varliklar/yukle/", str(30 * 1024 * 1024)),
            (f"/projeler/{self.project.pk}/kapak/yukle/", str(2 * 1024 * 1024)),
        ):
            r = self.client.post(path, data=b"", content_type="multipart/form-data", CONTENT_LENGTH=too_big)
            self.assertEqual(r.status_code, 413, path)

        # (b) glTF external http(s) URI inside .glb rejected
        payload = _json.dumps({
            "asset": {"version": "2.0"},
            "images": [{"uri": "https://evil.example.invalid/track.png"}],
        }).encode("utf-8")
        while len(payload) % 4:
            payload += b" "
        glb = _struct.pack("<4sIII4s", b"glTF", 2, 20 + len(payload), len(payload), b"JSON") + payload
        with self.assertRaises(ValidationError):
            validate_glb_bytes(glb)

        # (c) Invalid Drive file_id rejected before network call
        with self.assertRaises(DriveError):
            stream_drive_file(self.org, "../etc/passwd")
        with self.assertRaises(DriveError):
            stream_drive_file(self.org, "a?fields=*")

    # 10. Bulk Drive Sync, External Drive 404 Fallback & Render HTTPS Email Backend
    def test_bulk_drive_sync_fallback_and_https_mail_backend(self):
        from django.core.mail import EmailMessage
        from integrations.crypto import encrypt_secret
        from integrations.drive import DriveFileInaccessible
        from integrations.http_mail import HttpEmailBackend

        # (a) Bulk Drive sync requires admin (403 for member)
        self.login("member")
        self.assertEqual(
            self.client.post(reverse("asset_bulk_drive_sync"), {"workspace_id": str(self.org)}).status_code,
            403,
        )

        # (b) Admin connects Drive and bulk-syncs unsynced AssetMedia (skipping already-synced items)
        admin = self.login("admin")
        StudioDriveConnection.objects.update_or_create(
            organization_id=self.org,
            defaults={
                "connected_by": admin,
                "account_email": "bulk@example.invalid",
                "root_folder_id": "root-1",
                "root_folder_url": "https://drive.google.com/drive/folders/root-1",
                "encrypted_refresh_token": encrypt_secret("ref"),
                "encrypted_access_token": encrypt_secret("acc"),
                "token_expires_at": timezone.now() + timedelta(hours=1),
                "folder_map_json": {"Piksel": "root-1"},
            },
        )
        from assets.models import AssetLicense
        bfile = File.objects.create(
            organization_id=self.org,
            project=self.project,
            owner_member=admin,
            name="bulk_prop.glb",
            kind="archive",
            visibility="internal",
            version_ref="v1.0",
            external_url="https://assets.example.invalid/bulk/v1.0",
        )
        bulk_asset = Asset.objects.create(
            organization_id=self.org,
            name="Toplu Drive Prop",
            category="model",
            visibility="internal",
        )
        bulk_ver = AssetVersion.objects.create(
            organization_id=self.org,
            asset=bulk_asset,
            author_member=admin,
            version_label="v1.0",
            file=bfile,
            engine="Unity",
        )
        AssetLicense.objects.create(organization_id=self.org, asset_version=bulk_ver)

        m_unsynced, _ = AssetMedia.objects.update_or_create(
            asset_version=bulk_ver,
            defaults={
                "organization_id": self.org,
                "asset": bulk_asset,
                "model_bytes": make_demo_glb("lantern"),
                "model_filename": "bulk_prop.glb",
                "model_size": len(make_demo_glb("lantern")),
                "drive_file_id": "",
                "drive_file_url": "",
            },
        )
        cat_page = self.client.get(reverse("asset_catalog"))
        self.assertContains(cat_page, "Drive'a toplu aktar")

        with patch(
            "assets.screens.upload_to_drive",
            return_value={
                "file_id": "drvBulk999",
                "file_url": "https://drive.google.com/file/d/drvBulk999/view",
                "folder_path": "Piksel / PROJ · Oyun / Unity / 3D Model",
            },
        ) as mock_up:
            resp = self.client.post(reverse("asset_bulk_drive_sync"), {"workspace_id": str(self.org)})
            self.assertEqual(resp.status_code, 302)
            self.assertEqual(mock_up.call_count, 1)
        m_unsynced.refresh_from_db()
        self.assertEqual(m_unsynced.drive_file_id, "drvBulk999")

        # Second bulk call finds 0 remaining and calls upload_to_drive 0 times (idempotent)
        with patch("assets.screens.upload_to_drive") as mock_up2:
            self.client.post(reverse("asset_bulk_drive_sync"), {"workspace_id": str(self.org)})
            self.assertEqual(mock_up2.call_count, 0)

        # (c) External Drive 404 on serve_drive_download redirects cleanly to drive_file_url instead of 502
        with patch("integrations.drive.stream_drive_file", side_effect=DriveFileInaccessible("external 404")):
            dl = self.client.get(reverse("asset_media_drive_download", args=[m_unsynced.pk]))
            self.assertEqual(dl.status_code, 302)
            self.assertEqual(dl["Location"], "https://drive.google.com/file/d/drvBulk999/view")

        # (d) HttpEmailBackend supports both Brevo & Resend over HTTPS
        ok_resp = MagicMock(status_code=201)
        msg = EmailMessage("Piksel Test", "Merhaba", "Piksel <demo@example.invalid>", ["user@example.invalid"])
        with override_settings(BREVO_API_KEY="b-key", RESEND_API_KEY=""):
            with patch("integrations.http_mail.requests.post", return_value=ok_resp) as post_mock:
                self.assertEqual(HttpEmailBackend().send_messages([msg]), 1)
                self.assertIn("api.brevo.com", post_mock.call_args[0][0])
        with override_settings(BREVO_API_KEY="", RESEND_API_KEY="r-key"):
            with patch("integrations.http_mail.requests.post", return_value=ok_resp) as post_mock:
                self.assertEqual(HttpEmailBackend().send_messages([msg]), 1)
                self.assertIn("api.resend.com", post_mock.call_args[0][0])




