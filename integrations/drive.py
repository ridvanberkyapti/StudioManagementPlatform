"""Per-studio Google Drive OAuth 2.0 (drive.file) integration and automatic game folder engine."""
import json
import re
from datetime import timedelta
from hmac import compare_digest
from secrets import token_urlsafe
from time import time
from urllib.parse import urlsplit
from uuid import uuid4

import requests
from authlib.integrations.base_client import OAuthError
from authlib.integrations.django_client import OAuth
from joserfc.errors import JoseError
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_GET

from common.models import AuditEvent
from core.access import require_membership
from core.workspace import screen
from integrations.crypto import decrypt_secret, encrypt_secret
from integrations.media import build_drive_folder_segments
from integrations.models import StudioDriveConnection

ISSUER = "https://accounts.google.com"
TOKEN_URL = "https://oauth2.googleapis.com/token"
DRIVE_FILES_URL = "https://www.googleapis.com/drive/v3/files"
DRIVE_UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files"
DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.file openid email"
FOLDER_MIME = "application/vnd.google-apps.folder"
HTTP_TIMEOUT = 15
DRIVE_FILE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,128}$")


class DriveError(RuntimeError):
    """User-safe Google Drive integration failure."""


class DriveNotConnected(DriveError):
    """Studio has not connected a Google Drive account yet."""


class DriveFileInaccessible(DriveError):
    """Drive file exists externally outside this OAuth client's drive.file scope (HTTP 404)."""


def drive_configured() -> bool:
    endpoint = urlsplit(settings.GOOGLE_DRIVE_CALLBACK_URL)
    local = endpoint.scheme == "http" and endpoint.hostname in {"localhost", "127.0.0.1"}
    return bool(
        settings.GOOGLE_DRIVE_CLIENT_ID
        and settings.GOOGLE_DRIVE_CLIENT_SECRET
        and (local or endpoint.scheme == "https")
        and endpoint.hostname
        and endpoint.path == "/studyo/drive/donus/"
        and not (endpoint.username or endpoint.password or endpoint.query or endpoint.fragment)
    )


def drive_oauth_client():
    return OAuth().register(
        "google_drive",
        client_id=settings.GOOGLE_DRIVE_CLIENT_ID,
        client_secret=settings.GOOGLE_DRIVE_CLIENT_SECRET,
        server_metadata_url=ISSUER + "/.well-known/openid-configuration",
        client_kwargs={"scope": DRIVE_SCOPE, "code_challenge_method": "S256", "default_timeout": HTTP_TIMEOUT},
    )


def drive_connection_for(organization_id) -> StudioDriveConnection | None:
    return StudioDriveConnection.objects.filter(organization_id=organization_id).select_related("connected_by__user").first()


def _escape_drive_query(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'")


@sensitive_variables("access_token", "headers")
def _find_or_create_folder(access_token: str, name: str, parent_id: str | None = None) -> tuple[str, str]:
    headers = {"Authorization": f"Bearer {access_token}"}
    q_parts = [
        f"name = '{_escape_drive_query(name)}'",
        f"mimeType = '{FOLDER_MIME}'",
        "trashed = false",
    ]
    if parent_id:
        q_parts.append(f"'{_escape_drive_query(parent_id)}' in parents")
    try:
        resp = requests.get(
            DRIVE_FILES_URL,
            headers=headers,
            params={"q": " and ".join(q_parts), "fields": "files(id,name,webViewLink)", "pageSize": 1},
            timeout=HTTP_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise DriveError("Google Drive servisine ulaşılamadı. Lütfen tekrar deneyin.") from exc
    if resp.status_code >= 400:
        raise DriveError("Google Drive klasörü sorgulanamadı. Bağlantıyı Stüdyo Ayarları'ndan yenileyin.")
    try:
        files = resp.json().get("files") or []
    except ValueError as exc:
        raise DriveError("Google Drive klasör yanıtı okunamadı.") from exc
    if files:
        fid = files[0].get("id")
        if not fid:
            raise DriveError("Google Drive klasör kimliği okunamadı.")
        return fid, files[0].get("webViewLink") or f"https://drive.google.com/drive/folders/{fid}"

    meta = {"name": name, "mimeType": FOLDER_MIME}
    if parent_id:
        meta["parents"] = [parent_id]
    try:
        create = requests.post(
            DRIVE_FILES_URL,
            headers={**headers, "Content-Type": "application/json"},
            params={"fields": "id,webViewLink"},
            json=meta,
            timeout=HTTP_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise DriveError("Google Drive klasörü oluşturulurken bağlantı hatası oluştu.") from exc
    if create.status_code >= 400:
        raise DriveError("Google Drive üzerinde otomatik klasör oluşturulamadı.")
    try:
        body = create.json()
        fid = body["id"]
    except (ValueError, KeyError, TypeError) as exc:
        raise DriveError("Google Drive klasör oluşturma yanıtı geçersiz.") from exc
    return fid, body.get("webViewLink") or f"https://drive.google.com/drive/folders/{fid}"


@sensitive_variables()
def get_valid_access_token(conn: StudioDriveConnection) -> str:
    now = timezone.now()
    try:
        if conn.encrypted_access_token and conn.token_expires_at and conn.token_expires_at > now + timedelta(seconds=60):
            return decrypt_secret(conn.encrypted_access_token)
        if not conn.encrypted_refresh_token:
            raise DriveError("Google Drive yenileme belirteci eksik. Stüdyo Ayarları'ndan yeniden bağlayın.")
        refresh_token = decrypt_secret(conn.encrypted_refresh_token)
    except ValueError as exc:
        raise DriveError(str(exc)) from exc

    try:
        resp = requests.post(
            TOKEN_URL,
            data={
                "client_id": settings.GOOGLE_DRIVE_CLIENT_ID,
                "client_secret": settings.GOOGLE_DRIVE_CLIENT_SECRET,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
            timeout=HTTP_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise DriveError("Google Drive oturumu yenilenirken bağlantı hatası oluştu.") from exc
    if resp.status_code >= 400:
        raise DriveError("Google Drive oturumu yenilenemedi. Stüdyo Ayarları'ndan yeniden bağlayın.")
    try:
        payload = resp.json()
        access_token = payload.get("access_token")
        expires_in = int(payload.get("expires_in") or 3500)
    except (ValueError, TypeError) as exc:
        raise DriveError("Google Drive belirteç yanıtı okunamadı.") from exc
    if not access_token:
        raise DriveError("Google Drive erişim belirteci alınamadı.")
    conn.encrypted_access_token = encrypt_secret(access_token)
    conn.token_expires_at = now + timedelta(seconds=max(60, expires_in - 60))
    conn.save(update_fields=["encrypted_access_token", "token_expires_at", "updated_at"])
    return access_token


@sensitive_variables("access_token")
def ensure_drive_folder(conn: StudioDriveConnection, project, engine: str, category: str) -> tuple[str, str]:
    """Ensure Piksel / <Project> / <Engine> / <Category> exists on Drive and cache IDs in folder_map_json."""
    access_token = get_valid_access_token(conn)
    project_part, engine_part, category_part = build_drive_folder_segments(project, engine, category)
    full_path = f"Piksel / {project_part} / {engine_part} / {category_part}"
    folder_map = dict(conn.folder_map_json or {})

    if not conn.root_folder_id:
        root_id, root_url = _find_or_create_folder(access_token, "Piksel")
        conn.root_folder_id = root_id
        conn.root_folder_url = root_url
    else:
        root_id = conn.root_folder_id

    if folder_map.get(full_path):
        return folder_map[full_path], full_path

    p_key = f"Piksel / {project_part}"
    p_id = folder_map.get(p_key)
    if not p_id:
        p_id, _ = _find_or_create_folder(access_token, project_part, root_id)
        folder_map[p_key] = p_id

    e_key = f"{p_key} / {engine_part}"
    e_id = folder_map.get(e_key)
    if not e_id:
        e_id, _ = _find_or_create_folder(access_token, engine_part, p_id)
        folder_map[e_key] = e_id

    c_id, _ = _find_or_create_folder(access_token, category_part, e_id)
    folder_map[full_path] = c_id

    conn.folder_map_json = folder_map
    conn.save(update_fields=["root_folder_id", "root_folder_url", "folder_map_json", "updated_at"])
    return c_id, full_path


@sensitive_variables()
def upload_to_drive(org_id, file_bytes: bytes, filename: str, mime: str, project, engine: str, category: str) -> dict:
    """Upload a private asset file into Piksel/<Project>/<Engine>/<Category> on the studio's Drive."""
    conn = drive_connection_for(org_id)
    if not conn:
        raise DriveNotConnected("Stüdyo Google Drive hesabı bağlı değil.")
    folder_id, folder_path = ensure_drive_folder(conn, project, engine, category)
    access_token = get_valid_access_token(conn)

    def _post_upload(target_folder_id: str) -> requests.Response:
        boundary = f"piksel_{uuid4().hex}"
        metadata = json.dumps({"name": filename, "parents": [target_folder_id]}, ensure_ascii=False).encode("utf-8")
        body = (
            f"--{boundary}\r\n"
            f"Content-Type: application/json; charset=UTF-8\r\n\r\n"
        ).encode("utf-8") + metadata + (
            f"\r\n--{boundary}\r\n"
            f"Content-Type: {mime or 'application/octet-stream'}\r\n\r\n"
        ).encode("utf-8") + file_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
        return requests.post(
            DRIVE_UPLOAD_URL,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": f"multipart/related; boundary={boundary}",
            },
            params={"uploadType": "multipart", "fields": "id,name,webViewLink"},
            data=body,
            timeout=60,
        )

    try:
        resp = _post_upload(folder_id)
        if resp.status_code == 404:
            # Cached folder may have been deleted manually in Drive — reset cache & recreate once.
            fmap = dict(conn.folder_map_json or {})
            project_part, engine_part, _ = build_drive_folder_segments(project, engine, category)
            p_key = f"Piksel / {project_part}"
            for stale_key in (folder_path, f"{p_key} / {engine_part}", p_key):
                fmap.pop(stale_key, None)
            conn.folder_map_json = fmap
            conn.root_folder_id = ""
            conn.save(update_fields=["root_folder_id", "folder_map_json", "updated_at"])
            folder_id, folder_path = ensure_drive_folder(conn, project, engine, category)
            resp = _post_upload(folder_id)
    except requests.RequestException as exc:
        raise DriveError("Google Drive dosya yüklemesi sırasında bağlantı hatası oluştu.") from exc
    if resp.status_code >= 400:
        raise DriveError("Dosya Google Drive'a yüklenemedi. Drive kotasını ve bağlantıyı kontrol edin.")
    try:
        payload = resp.json()
        file_id = payload["id"]
    except (ValueError, KeyError, TypeError) as exc:
        raise DriveError("Google Drive yükleme yanıtı okunamadı.") from exc
    # Clean token-free Drive view URL that passes PostgreSQL file_public_url_ck
    clean_url = f"https://drive.google.com/file/d/{file_id}/view"
    return {
        "file_id": file_id,
        "file_url": clean_url,
        "folder_path": folder_path,
    }


@sensitive_variables()
def stream_drive_file(org_id, file_id: str) -> tuple[requests.Response, str, str]:
    """Fetch metadata and open a streaming response for an authorized studio member."""
    if not file_id or not DRIVE_FILE_ID_RE.match(str(file_id)):
        raise DriveError("Geçersiz Google Drive dosya kimliği.")
    conn = drive_connection_for(org_id)
    if not conn:
        raise DriveNotConnected("Stüdyo Google Drive bağlantısı kapalı.")
    access_token = get_valid_access_token(conn)
    headers = {"Authorization": f"Bearer {access_token}"}

    filename, mime = "varlik.bin", "application/octet-stream"
    try:
        meta_resp = requests.get(
            f"{DRIVE_FILES_URL}/{file_id}",
            headers=headers,
            params={"fields": "name,mimeType"},
            timeout=HTTP_TIMEOUT,
        )
        if meta_resp.status_code == 200:
            meta = meta_resp.json()
            filename = meta.get("name") or filename
            mime = meta.get("mimeType") or mime
    except (requests.RequestException, ValueError):
        pass

    try:
        media_resp = requests.get(
            f"{DRIVE_FILES_URL}/{file_id}",
            headers=headers,
            params={"alt": "media"},
            stream=True,
            timeout=60,
        )
    except requests.RequestException as exc:
        raise DriveError("Google Drive dosyasina erisilemedi.") from exc
    if media_resp.status_code == 404:
        media_resp.close()
        raise DriveFileInaccessible("Dosya bu Drive bağlantısı kapsamında doğrudan akıtılamadı.")
    if media_resp.status_code >= 400:
        media_resp.close()
        raise DriveError("Dosya Google Drive'dan indirilemedi.")
    return media_resp, filename, mime


@never_cache
@screen("studio", ("admin",), write=True)
def start(request):
    if request.method != "POST":
        return redirect("studio")
    if not drive_configured():
        raise Http404
    state = token_urlsafe(32)
    request.session["google_drive_flow"] = {
        "state": state,
        "org_id": str(request.studio.organization_id),
        "member_id": str(request.studio.pk),
        "expires": time() + 300,
    }
    try:
        return drive_oauth_client().authorize_redirect(
            request,
            settings.GOOGLE_DRIVE_CALLBACK_URL,
            state=state,
            access_type="offline",
            prompt="consent select_account",
        )
    except (OAuthError, requests.RequestException):
        messages.error(request, "Google Drive bağlantısı başlatılamadı. OAuth ayarlarını kontrol edin.")
        return redirect("studio")


@login_required(login_url="home")
@never_cache
@require_GET
@sensitive_variables()
def callback(request):
    if not drive_configured():
        raise Http404
    flow = request.session.pop("google_drive_flow", {})
    state = request.GET.get("state", "")
    if (
        not state.isascii()
        or not state
        or not compare_digest(flow.get("state", ""), state)
        or flow.get("expires", 0) < time()
        or not flow.get("org_id")
    ):
        raise PermissionDenied("Google Drive yetkilendirme durumu geçersiz veya süresi dolmuş.")

    member = require_membership(request.user, flow["org_id"], roles=["admin"])
    if flow.get("member_id") != str(member.pk):
        raise PermissionDenied("Google Drive yetkilendirme oturumu mevcut yöneticiyle eşleşmiyor.")
    try:
        token = drive_oauth_client().authorize_access_token(request)
        access_token = token.get("access_token") or ""
        refresh_token = token.get("refresh_token") or ""
        expires_in = int(token.get("expires_in") or 3500)
        userinfo = token.get("userinfo") or {}
        account_email = userinfo.get("email") or request.user.email
        if not access_token:
            raise DriveError("Erişim belirteci alınamadı.")

        root_id, root_url = _find_or_create_folder(access_token, "Piksel")
        with transaction.atomic():
            existing = StudioDriveConnection.objects.filter(organization_id=member.organization_id).first()
            same_account = bool(existing and existing.account_email.casefold() == account_email.casefold())
            enc_refresh = (
                encrypt_secret(refresh_token)
                if refresh_token
                else (existing.encrypted_refresh_token if same_account else "")
            )
            conn, _ = StudioDriveConnection.objects.update_or_create(
                organization_id=member.organization_id,
                defaults={
                    "connected_by": member,
                    "account_email": account_email,
                    "root_folder_id": root_id,
                    "root_folder_url": root_url,
                    "encrypted_refresh_token": enc_refresh,
                    "encrypted_access_token": encrypt_secret(access_token),
                    "token_expires_at": timezone.now() + timedelta(seconds=max(60, expires_in - 60)),
                    "folder_map_json": {"Piksel": root_id},
                },
            )
            AuditEvent.objects.create(
                organization_id=member.organization_id,
                actor_member=member,
                action="drive.connect",
                entity_type="studio_drive_connections",
                entity_id=conn.pk,
                after_json={"account_email": account_email, "root_folder_id": root_id},
                request_id=f"drive-connect:{uuid4().hex}",
            )
        messages.success(request, f"Google Drive bağlandı ({account_email}). Otomatik 'Piksel' kök klasörü hazır.")
        return redirect("studio")
    except DriveError as exc:
        messages.error(request, f"Google Drive bağlantısı tamamlanamadı: {exc}")
        return redirect("studio")
    except (OAuthError, JoseError, requests.RequestException, ValueError, TypeError):
        messages.error(request, "Google Drive doğrulaması tamamlanamadı. Lütfen OAuth ayarlarını kontrol edip tekrar deneyin.")
        return redirect("studio")


@screen("studio", ("admin",), write=True)
def disconnect(request):
    if request.method != "POST":
        return redirect("studio")
    with transaction.atomic():
        conn = StudioDriveConnection.objects.filter(organization_id=request.studio.organization_id).first()
        if conn:
            conn_id = conn.pk
            email = conn.account_email
            conn.delete()
            AuditEvent.objects.create(
                organization_id=request.studio.organization_id,
                actor_member=request.studio,
                action="drive.disconnect",
                entity_type="studio_drive_connections",
                entity_id=conn_id,
                before_json={"account_email": email},
                after_json={"connected": False},
                request_id=f"drive-disconnect:{uuid4().hex}",
            )
            messages.success(request, "Google Drive bağlantısı kaldırıldı. Mevcut önizlemeler korunur.")
    return redirect("studio")
