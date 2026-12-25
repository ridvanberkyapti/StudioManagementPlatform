"""Asset media validation, pure-Python procedural 2D/3D prop generators, and authorized streaming."""
import json
import math
import re
import struct
import zlib
from pathlib import Path

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_GET

from assets.services import AssetLibrary, READERS
from core.models import Membership
from integrations.models import AssetMedia

MAX_PREVIEW_BYTES = 512 * 1024        # 512 KiB
MAX_MODEL_BYTES = 4 * 1024 * 1024     # 4 MiB
MAX_DRIVE_SOURCE_BYTES = 20 * 1024 * 1024  # 20 MiB

ALLOWED_DRIVE_EXTENSIONS = {
    ".glb", ".gltf", ".fbx", ".obj", ".blend", ".unitypackage", ".uasset",
    ".png", ".jpg", ".jpeg", ".webp", ".wav", ".ogg", ".mp3", ".zip", ".pdf",
}

CATEGORY_FOLDER_LABELS = {
    "image": "2D Görsel",
    "model": "3D Model",
    "animation": "Animasyon",
    "audio": "Ses",
    "code": "Kod & Shader",
    "other": "Diğer",
}

ENGINE_GROUPS = (
    ("all", "Tüm motorlar"),
    ("unity", "Unity"),
    ("unreal", "Unreal Engine"),
    ("godot", "Godot"),
    ("other", "Diğer"),
)


def engine_group_for(engine: str) -> str:
    text = (engine or "").strip().lower()
    if "unity" in text:
        return "unity"
    if "unreal" in text or "ue4" in text or "ue5" in text:
        return "unreal"
    if "godot" in text:
        return "godot"
    return "other"


def normalize_engine_label(engine: str) -> str:
    text = (engine or "").strip()
    if not text:
        return "Diğer"
    grp = engine_group_for(text)
    if grp == "unity":
        return "Unity"
    if grp == "unreal":
        return "Unreal Engine"
    if grp == "godot":
        return "Godot"
    return _clean_segment(text, "Diğer")


def _clean_segment(value: str, fallback: str) -> str:
    cleaned = re.sub(r"[\\/\r\n\t\x00-\x1f]+", " ", (value or "").strip())
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" .")
    return cleaned[:96] or fallback


def sanitize_filename(name: str, fallback: str = "varlik.bin") -> str:
    base = Path(name or fallback).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned[:120] or fallback


def build_drive_folder_path(project, engine: str, category: str) -> str:
    project_part = _clean_segment(f"{project.code} · {project.name}", "Genel Stüdyo") if project else "Genel Stüdyo"
    engine_part = normalize_engine_label(engine)
    category_part = CATEGORY_FOLDER_LABELS.get(category, "Diğer")
    return f"Piksel / {project_part} / {engine_part} / {category_part}"


def build_drive_folder_segments(project, engine: str, category: str) -> tuple[str, str, str]:
    project_part = _clean_segment(f"{project.code} · {project.name}", "Genel Stüdyo") if project else "Genel Stüdyo"
    engine_part = normalize_engine_label(engine)
    category_part = CATEGORY_FOLDER_LABELS.get(category, "Diğer")
    return project_part, engine_part, category_part


def fallback_media_file_url(media_id) -> str:
    origin = (getattr(settings, "ACCOUNT_PUBLIC_ORIGIN", "") or "http://127.0.0.1:8000").rstrip("/")
    path = reverse("asset_media_file", args=[media_id])
    return f"{origin}{path}"


def _read_limited(uploaded, max_bytes: int, label: str) -> bytes:
    size = getattr(uploaded, "size", None)
    if size is not None and size > max_bytes:
        limit_str = f"{max_bytes // (1024 * 1024)} MB" if max_bytes >= 1024 * 1024 else f"{max_bytes // 1024} KB"
        raise ValidationError(f"{label} boyutu en fazla {limit_str} olabilir.")
    if hasattr(uploaded, "seek"):
        uploaded.seek(0)
    data = uploaded.read(max_bytes + 1)
    if not data:
        raise ValidationError(f"{label} boş olamaz.")
    if len(data) > max_bytes:
        limit_str = f"{max_bytes // (1024 * 1024)} MB" if max_bytes >= 1024 * 1024 else f"{max_bytes // 1024} KB"
        raise ValidationError(f"{label} boyutu en fazla {limit_str} olabilir.")
    return data


def detect_raster_mime(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return ""


def validate_preview_upload(uploaded) -> tuple[bytes, str]:
    """Validate 2D preview image via magic bytes only (PNG/JPEG/WebP, <= 512 KiB, strictly no SVG)."""
    data = _read_limited(uploaded, MAX_PREVIEW_BYTES, "2D önizleme görseli")
    lower_head = data[:256].lstrip().lower()
    if lower_head.startswith((b"<svg", b"<?xml", b"<!doctype", b"<html", b"<script")):
        raise ValidationError("Güvenlik nedeniyle SVG veya HTML dosyaları 2D önizleme olarak yüklenemez. PNG, JPG veya WebP kullanın.")
    mime = detect_raster_mime(data)
    if not mime:
        raise ValidationError("Geçersiz görsel dosyası. Yalnızca gerçek PNG, JPG veya WebP görselleri kabul edilir.")
    return data, mime


def validate_glb_bytes(data: bytes) -> None:
    if len(data) < 20:
        raise ValidationError("Geçersiz 3D model dosyası (.glb başlığı eksik).")
    magic, version, total_length = struct.unpack("<4sII", data[:12])
    if magic != b"glTF" or version != 2:
        raise ValidationError("Geçersiz 3D model biçimi. Yalnızca ikili glTF 2.0 (.glb) dosyaları desteklenir.")
    if total_length < 20 or total_length > len(data):
        raise ValidationError("Bozuk veya eksik .glb dosyası.")
    chunk_len, chunk_type = struct.unpack("<I4s", data[12:20])
    if chunk_type != b"JSON" or 20 + chunk_len > total_length or 20 + chunk_len > len(data):
        raise ValidationError("Geçersiz glTF JSON bloğu.")
    try:
        header = json.loads(data[20:20 + chunk_len].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationError("Bozuk glTF 2.0 JSON meta verisi.") from exc
    if not isinstance(header, dict) or not isinstance(header.get("asset"), dict):
        raise ValidationError("glTF 2.0 'asset' tanımı eksik.")
    for section in ("buffers", "images"):
        for item in header.get(section) or ():
            if isinstance(item, dict):
                uri = str(item.get("uri") or "").strip().lower()
                if uri.startswith(("http://", "https://", "//")):
                    raise ValidationError("Güvenlik nedeniyle harici http(s) bağlantısı içeren .glb dosyaları desteklenmez.")


def validate_glb_upload(uploaded) -> tuple[bytes, str, int]:
    """Validate binary glTF 2.0 (.glb) model upload (<= 4 MiB)."""
    data = _read_limited(uploaded, MAX_MODEL_BYTES, "3D model (.glb)")
    validate_glb_bytes(data)
    filename = sanitize_filename(getattr(uploaded, "name", "model.glb"), "model.glb")
    if not filename.lower().endswith(".glb"):
        filename = f"{Path(filename).stem}.glb"
    return data, filename, len(data)


def validate_drive_source_upload(uploaded) -> tuple[bytes, str, str]:
    """Validate optional Drive source package upload (<= 20 MiB, allowlisted extensions)."""
    raw_name = getattr(uploaded, "name", "")
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_DRIVE_EXTENSIONS:
        raise ValidationError(
            "Desteklenmeyen kaynak dosya uzantısı. İzinli biçimler: .glb, .gltf, .fbx, .obj, .blend, "
            ".unitypackage, .uasset, .png, .jpg, .webp, .wav, .ogg, .mp3, .zip, .pdf."
        )
    data = _read_limited(uploaded, MAX_DRIVE_SOURCE_BYTES, "Drive kaynak dosyası")
    if ext in {".png", ".jpg", ".jpeg", ".webp"}:
        mime = detect_raster_mime(data)
        if not mime:
            raise ValidationError("Kaynak görsel dosyası geçerli bir PNG/JPG/WebP değil.")
    elif ext == ".glb":
        validate_glb_bytes(data)
        mime = "model/gltf-binary"
    else:
        mime = {
            ".gltf": "model/gltf+json",
            ".fbx": "application/octet-stream",
            ".obj": "text/plain",
            ".blend": "application/octet-stream",
            ".unitypackage": "application/gzip",
            ".uasset": "application/octet-stream",
            ".wav": "audio/wav",
            ".ogg": "audio/ogg",
            ".mp3": "audio/mpeg",
            ".zip": "application/zip",
            ".pdf": "application/pdf",
        }.get(ext, "application/octet-stream")
    return data, sanitize_filename(raw_name, f"varlik{ext}"), mime


# ---------------------------------------------------------------------------
# Pure-Python Procedural glTF 2.0 (.glb) Low-Poly Game Prop Generator
# ---------------------------------------------------------------------------

def _box_mesh(cx, cy, cz, sx, sy, sz):
    """Return (positions, normals, indices) for an axis-aligned box centered at (cx, cy, cz)."""
    hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
    faces = [
        # +Z front
        ((0, 0, 1), [(cx - hx, cy - hy, cz + hz), (cx + hx, cy - hy, cz + hz),
                     (cx + hx, cy + hy, cz + hz), (cx - hx, cy + hy, cz + hz)]),
        # -Z back
        ((0, 0, -1), [(cx + hx, cy - hy, cz - hz), (cx - hx, cy - hy, cz - hz),
                      (cx - hx, cy + hy, cz - hz), (cx + hx, cy + hy, cz - hz)]),
        # +X right
        ((1, 0, 0), [(cx + hx, cy - hy, cz + hz), (cx + hx, cy - hy, cz - hz),
                     (cx + hx, cy + hy, cz - hz), (cx + hx, cy + hy, cz + hz)]),
        # -X left
        ((-1, 0, 0), [(cx - hx, cy - hy, cz - hz), (cx - hx, cy - hy, cz + hz),
                      (cx - hx, cy + hy, cz + hz), (cx - hx, cy + hy, cz - hz)]),
        # +Y top
        ((0, 1, 0), [(cx - hx, cy + hy, cz + hz), (cx + hx, cy + hy, cz + hz),
                     (cx + hx, cy + hy, cz - hz), (cx - hx, cy + hy, cz - hz)]),
        # -Y bottom
        ((0, -1, 0), [(cx - hx, cy - hy, cz - hz), (cx + hx, cy - hy, cz - hz),
                      (cx + hx, cy - hy, cz + hz), (cx - hx, cy - hy, cz + hz)]),
    ]
    positions, normals, indices = [], [], []
    base = 0
    for n, verts in faces:
        for v in verts:
            positions.append(v)
            normals.append(n)
        indices.extend([base, base + 1, base + 2, base, base + 2, base + 3])
        base += 4
    return positions, normals, indices


def _assemble_glb(parts: list[tuple[list[tuple], dict]]) -> bytes:
    """Build a valid glTF 2.0 binary (.glb) from grouped boxes with PBR materials."""
    bin_chunks = bytearray()
    buffer_views = []
    accessors = []
    materials = []
    primitives = []

    def append_bytes(raw: bytes, target: int | None = None) -> int:
        while len(bin_chunks) % 4 != 0:
            bin_chunks.append(0)
        offset = len(bin_chunks)
        bin_chunks.extend(raw)
        bv = {"buffer": 0, "byteOffset": offset, "byteLength": len(raw)}
        if target is not None:
            bv["target"] = target
        idx = len(buffer_views)
        buffer_views.append(bv)
        return idx

    for boxes, mat in parts:
        all_pos, all_nrm, all_idx = [], [], []
        for box in boxes:
            p, n, ix = _box_mesh(*box)
            vbase = len(all_pos)
            all_pos.extend(p)
            all_nrm.extend(n)
            all_idx.extend(i + vbase for i in ix)

        pos_bytes = b"".join(struct.pack("<3f", *v) for v in all_pos)
        nrm_bytes = b"".join(struct.pack("<3f", *v) for v in all_nrm)
        idx_bytes = b"".join(struct.pack("<H", i) for i in all_idx)

        pos_bv = append_bytes(pos_bytes, 34962)
        nrm_bv = append_bytes(nrm_bytes, 34962)
        idx_bv = append_bytes(idx_bytes, 34963)

        mins = [min(v[i] for v in all_pos) for i in range(3)]
        maxs = [max(v[i] for v in all_pos) for i in range(3)]

        pos_acc = len(accessors)
        accessors.append({
            "bufferView": pos_bv, "componentType": 5126, "count": len(all_pos),
            "type": "VEC3", "min": mins, "max": maxs,
        })
        nrm_acc = len(accessors)
        accessors.append({
            "bufferView": nrm_bv, "componentType": 5126, "count": len(all_nrm), "type": "VEC3",
        })
        idx_acc = len(accessors)
        accessors.append({
            "bufferView": idx_bv, "componentType": 5123, "count": len(all_idx), "type": "SCALAR",
        })

        mat_idx = len(materials)
        materials.append(mat)
        primitives.append({
            "attributes": {"POSITION": pos_acc, "NORMAL": nrm_acc},
            "indices": idx_acc,
            "material": mat_idx,
        })

    while len(bin_chunks) % 4 != 0:
        bin_chunks.append(0)

    gltf = {
        "asset": {"version": "2.0", "generator": "Piksel Procedural Prop Engine"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "PropRoot"}],
        "meshes": [{"name": "PropMesh", "primitives": primitives}],
        "materials": materials,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_chunks)}],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_length = 12 + 8 + len(json_bytes) + 8 + len(bin_chunks)
    header = struct.pack("<4sII", b"glTF", 2, total_length)
    json_chunk = struct.pack("<I4s", len(json_bytes), b"JSON") + json_bytes
    bin_chunk = struct.pack("<I4s", len(bin_chunks), b"BIN\x00") + bytes(bin_chunks)
    return header + json_chunk + bin_chunk


def _mat(name: str, rgba: tuple, metallic: float = 0.15, roughness: float = 0.65, emissive=None) -> dict:
    m = {
        "name": name,
        "pbrMetallicRoughness": {
            "baseColorFactor": list(rgba),
            "metallicFactor": metallic,
            "roughnessFactor": roughness,
        },
    }
    if emissive:
        m["emissiveFactor"] = list(emissive)
    return m


def make_demo_glb(kind: str) -> bytes:
    """Generate a recognizable low-poly 3D game prop (.glb) for demo seeding."""
    if kind == "lantern":
        # CURSELINK horror iron lantern with glowing amber glass core
        iron = _mat("DarkIron", (0.14, 0.15, 0.18, 1.0), metallic=0.82, roughness=0.38)
        glass = _mat("AmberGlow", (0.98, 0.66, 0.16, 1.0), metallic=0.05, roughness=0.22, emissive=(0.85, 0.44, 0.08))
        brass = _mat("AgedBrass", (0.72, 0.56, 0.28, 1.0), metallic=0.78, roughness=0.32)
        parts = [
            ([
                (0, 0.06, 0, 0.72, 0.12, 0.72),     # base plate
                (0, 0.16, 0, 0.58, 0.08, 0.58),     # inner rim
                (0, 0.94, 0, 0.66, 0.10, 0.66),     # roof base
                (0, 1.06, 0, 0.44, 0.14, 0.44),     # roof mid
                (0, 1.18, 0, 0.22, 0.10, 0.22),     # chimney
                (-0.24, 0.55, -0.24, 0.07, 0.72, 0.07),
                (0.24, 0.55, -0.24, 0.07, 0.72, 0.07),
                (-0.24, 0.55, 0.24, 0.07, 0.72, 0.07),
                (0.24, 0.55, 0.24, 0.07, 0.72, 0.07),
            ], iron),
            ([
                (0, 0.55, 0, 0.40, 0.66, 0.40),     # glowing glass chamber
            ], glass),
            ([
                (0, 1.32, 0, 0.36, 0.06, 0.06),     # handle top
                (-0.16, 1.24, 0, 0.05, 0.18, 0.05),
                (0.16, 1.24, 0, 0.05, 0.18, 0.05),
            ], brass),
        ]
        return _assemble_glb(parts)

    if kind == "acorn_crate":
        # Nut Revolt wooden pantry supply crate + oversized stylized golden acorn
        wood = _mat("WarmWood", (0.62, 0.40, 0.22, 1.0), metallic=0.05, roughness=0.78)
        trim = _mat("CrateTrim", (0.42, 0.26, 0.13, 1.0), metallic=0.08, roughness=0.72)
        acorn = _mat("GoldenAcorn", (0.92, 0.64, 0.16, 1.0), metallic=0.32, roughness=0.35)
        cap = _mat("AcornCap", (0.34, 0.21, 0.11, 1.0), metallic=0.05, roughness=0.82)
        emerald = _mat("LeafAccent", (0.12, 0.68, 0.44, 1.0), metallic=0.05, roughness=0.55)
        parts = [
            ([(0, 0.40, 0, 0.90, 0.80, 0.90)], wood),
            ([
                (0, 0.06, 0, 0.98, 0.12, 0.98),
                (0, 0.76, 0, 0.98, 0.12, 0.98),
                (-0.44, 0.40, -0.44, 0.12, 0.82, 0.12),
                (0.44, 0.40, -0.44, 0.12, 0.82, 0.12),
                (-0.44, 0.40, 0.44, 0.12, 0.82, 0.12),
                (0.44, 0.40, 0.44, 0.12, 0.82, 0.12),
            ], trim),
            ([(0, 1.02, 0, 0.42, 0.40, 0.42), (0, 0.86, 0, 0.28, 0.14, 0.28)], acorn),
            ([(0, 1.24, 0, 0.50, 0.16, 0.50), (0, 1.38, 0, 0.08, 0.16, 0.08)], cap),
            ([(0.16, 1.38, 0, 0.22, 0.05, 0.12)], emerald),
        ]
        return _assemble_glb(parts)

    if kind == "hoop":
        # FULLCOURT stylized basketball stanchion, backboard, orange rim & ball
        steel = _mat("CourtSteel", (0.16, 0.18, 0.22, 1.0), metallic=0.72, roughness=0.35)
        board = _mat("Backboard", (0.94, 0.95, 0.97, 1.0), metallic=0.10, roughness=0.22)
        rim = _mat("RimOrange", (0.96, 0.42, 0.12, 1.0), metallic=0.35, roughness=0.35)
        net = _mat("NetWhite", (0.88, 0.89, 0.92, 1.0), metallic=0.0, roughness=0.85)
        parts = [
            ([
                (0, 0.08, -0.35, 0.72, 0.16, 0.65),  # weighted base
                (0, 0.88, -0.45, 0.14, 1.55, 0.14),  # vertical pole
                (0, 1.55, -0.25, 0.12, 0.12, 0.44),  # extension arm
            ], steel),
            ([
                (0, 1.62, -0.02, 1.08, 0.72, 0.06),  # backboard
            ], board),
            ([
                (0, 1.46, 0.02, 0.36, 0.26, 0.03),   # shooter square accent
                (0, 1.36, 0.36, 0.46, 0.05, 0.05),   # front rim
                (0, 1.36, 0.06, 0.46, 0.05, 0.05),   # back rim
                (-0.21, 1.36, 0.21, 0.05, 0.05, 0.34),
                (0.21, 1.36, 0.21, 0.05, 0.05, 0.34),
                (0.32, 0.26, 0.18, 0.26, 0.26, 0.26), # stylized low-poly ball on floor
            ], rim),
            ([
                (0, 1.18, 0.21, 0.32, 0.30, 0.26),   # net cone block
            ], net),
        ]
        return _assemble_glb(parts)

    # Default: "streetlamp" — Grid Rush Istanbul twin-lantern street module
    iron = _mat("CastIron", (0.15, 0.17, 0.20, 1.0), metallic=0.78, roughness=0.38)
    stone = _mat("BosphorusStone", (0.68, 0.66, 0.62, 1.0), metallic=0.04, roughness=0.86)
    glow = _mat("WarmStreetLight", (0.99, 0.82, 0.38, 1.0), metallic=0.0, roughness=0.2, emissive=(0.9, 0.66, 0.2))
    sky = _mat("SignBlue", (0.22, 0.68, 0.92, 1.0), metallic=0.1, roughness=0.4)
    parts = [
        ([(0, 0.07, 0, 1.25, 0.14, 0.70)], stone),
        ([
            (0, 0.24, 0, 0.34, 0.22, 0.34),
            (0, 0.95, 0, 0.12, 1.32, 0.12),
            (0, 1.58, 0, 0.92, 0.07, 0.07),
            (-0.42, 1.72, 0, 0.24, 0.06, 0.24),
            (0.42, 1.72, 0, 0.24, 0.06, 0.24),
        ], iron),
        ([
            (-0.42, 1.56, 0, 0.18, 0.24, 0.18),
            (0.42, 1.56, 0, 0.18, 0.24, 0.18),
        ], glow),
        ([(0, 1.06, 0.08, 0.38, 0.16, 0.04)], sky),
    ]
    return _assemble_glb(parts)


# ---------------------------------------------------------------------------
# Pure-Python Procedural 2D PNG Thumbnail Generator (Zero Pillow Dependency)
# ---------------------------------------------------------------------------

def _encode_png(width: int, height: int, rgba_rows: list[bytes]) -> bytes:
    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    raw = b"".join(b"\x00" + row for row in rgba_rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, level=6))
        + chunk(b"IEND", b"")
    )


def make_demo_preview_png(kind: str, width: int = 320, height: int = 210) -> bytes:
    """Render a crisp studio-styled 2D prop thumbnail PNG in pure Python."""
    palettes = {
        "lantern": ((19, 21, 28), (33, 37, 48), (245, 158, 11), (56, 62, 76), (16, 185, 129)),
        "acorn_crate": ((24, 23, 21), (42, 36, 30), (245, 158, 11), (156, 102, 58), (16, 185, 129)),
        "hoop": ((18, 22, 30), (30, 38, 52), (249, 115, 22), (236, 239, 244), (56, 189, 248)),
        "streetlamp": ((17, 20, 27), (29, 36, 48), (251, 191, 36), (56, 189, 248), (16, 185, 129)),
    }
    bg_top, bg_bot, accent, primary, secondary = palettes.get(kind, palettes["lantern"])

    buf = bytearray(width * height * 4)
    for y in range(height):
        t = y / max(1, height - 1)
        r = int(bg_top[0] + (bg_bot[0] - bg_top[0]) * t)
        g = int(bg_top[1] + (bg_bot[1] - bg_top[1]) * t)
        b = int(bg_top[2] + (bg_bot[2] - bg_top[2]) * t)
        row_off = y * width * 4
        for x in range(width):
            # subtle isometric grid floor in lower third
            if y > int(height * 0.68) and ((x + y) % 24 == 0 or (x - y) % 24 == 0):
                px_r, px_g, px_b = min(255, r + 14), min(255, g + 14), min(255, b + 16)
            else:
                px_r, px_g, px_b = r, g, b
            off = row_off + x * 4
            buf[off:off + 4] = bytes((px_r, px_g, px_b, 255))

    def fill_rect(x0, y0, x1, y1, col, alpha=255):
        x0, x1 = max(0, int(x0)), min(width, int(x1))
        y0, y1 = max(0, int(y0)), min(height, int(y1))
        cr, cg, cb = col
        a = alpha / 255.0
        for yy in range(y0, y1):
            base = yy * width * 4
            for xx in range(x0, x1):
                o = base + xx * 4
                if alpha >= 255:
                    buf[o], buf[o + 1], buf[o + 2], buf[o + 3] = cr, cg, cb, 255
                else:
                    buf[o] = int(buf[o] * (1 - a) + cr * a)
                    buf[o + 1] = int(buf[o + 1] * (1 - a) + cg * a)
                    buf[o + 2] = int(buf[o + 2] * (1 - a) + cb * a)

    def fill_circle(cx, cy, radius, col, alpha=255):
        r2 = radius * radius
        x0, x1 = max(0, int(cx - radius)), min(width, int(cx + radius + 1))
        y0, y1 = max(0, int(cy - radius)), min(height, int(cy + radius + 1))
        cr, cg, cb = col
        for yy in range(y0, y1):
            dy2 = (yy - cy) ** 2
            base = yy * width * 4
            for xx in range(x0, x1):
                d2 = (xx - cx) ** 2 + dy2
                if d2 <= r2:
                    falloff = 1.0 - (math.sqrt(d2) / max(1.0, radius))
                    a = (alpha / 255.0) * (0.35 + 0.65 * falloff) if alpha < 255 else 1.0
                    o = base + xx * 4
                    buf[o] = int(buf[o] * (1 - a) + cr * a)
                    buf[o + 1] = int(buf[o + 1] * (1 - a) + cg * a)
                    buf[o + 2] = int(buf[o + 2] * (1 - a) + cb * a)

    cx, cy = width // 2, height // 2 + 6
    # Soft studio glow behind silhouette
    fill_circle(cx, cy - 8, 76, accent, alpha=58)
    # Ground shadow
    fill_rect(cx - 56, cy + 54, cx + 56, cy + 62, (8, 9, 12), alpha=150)

    if kind == "lantern":
        fill_rect(cx - 28, cy - 32, cx + 28, cy + 32, accent, alpha=230)
        fill_rect(cx - 18, cy - 22, cx + 18, cy + 20, (255, 224, 130), alpha=240)
        fill_rect(cx - 38, cy + 32, cx + 38, cy + 48, primary)
        fill_rect(cx - 34, cy - 44, cx + 34, cy - 32, primary)
        fill_rect(cx - 22, cy - 58, cx + 22, cy - 44, primary)
        fill_rect(cx - 10, cy - 72, cx + 10, cy - 58, (184, 144, 72))
        fill_rect(cx - 32, cy - 32, cx - 24, cy + 32, primary)
        fill_rect(cx + 24, cy - 32, cx + 32, cy + 32, primary)
    elif kind == "acorn_crate":
        fill_rect(cx - 48, cy - 10, cx + 48, cy + 50, primary)
        fill_rect(cx - 54, cy - 14, cx + 54, cy - 4, (108, 66, 33))
        fill_rect(cx - 54, cy + 42, cx + 54, cy + 52, (108, 66, 33))
        fill_rect(cx - 52, cy - 10, cx - 42, cy + 50, (108, 66, 33))
        fill_rect(cx + 42, cy - 10, cx + 52, cy + 50, (108, 66, 33))
        fill_circle(cx, cy - 30, 22, accent)
        fill_rect(cx - 26, cy - 54, cx + 26, cy - 40, (92, 56, 28))
        fill_rect(cx - 4, cy - 66, cx + 4, cy - 54, (92, 56, 28))
        fill_rect(cx + 6, cy - 64, cx + 24, cy - 56, secondary)
    elif kind == "hoop":
        fill_rect(cx - 42, cy + 42, cx + 20, cy + 54, (45, 52, 66))
        fill_rect(cx - 32, cy - 48, cx - 20, cy + 44, (58, 66, 84))
        fill_rect(cx - 20, cy - 44, cx + 6, cy - 34, (58, 66, 84))
        fill_rect(cx - 6, cy - 68, cx + 58, cy - 18, primary)
        fill_rect(cx + 12, cy - 48, cx + 40, cy - 26, accent)
        fill_rect(cx + 16, cy - 44, cx + 36, cy - 30, primary)
        fill_rect(cx + 8, cy - 22, cx + 50, cy - 15, accent)
        fill_rect(cx + 15, cy - 15, cx + 43, cy + 6, (215, 220, 230), alpha=190)
        fill_circle(cx + 36, cy + 36, 15, accent)
    else:  # streetlamp
        fill_rect(cx - 64, cy + 42, cx + 64, cy + 54, (140, 136, 128))
        fill_rect(cx - 6, cy - 44, cx + 6, cy + 44, (52, 58, 70))
        fill_rect(cx - 52, cy - 48, cx + 52, cy - 40, (52, 58, 70))
        fill_rect(cx - 54, cy - 40, cx - 34, cy - 18, accent)
        fill_rect(cx + 34, cy - 40, cx + 54, cy - 18, accent)
        fill_circle(cx - 44, cy - 28, 22, accent, alpha=70)
        fill_circle(cx + 44, cy - 28, 22, accent, alpha=70)
        fill_rect(cx - 22, cy - 12, cx + 22, cy + 2, primary)

    # Top-left minimal "3D GLB" corner indicator bar (colored dots)
    fill_rect(14, 14, 22, 22, (16, 185, 129))
    fill_rect(26, 14, 34, 22, (56, 189, 248))
    fill_rect(38, 14, 46, 22, (245, 158, 11))

    rows = [bytes(buf[y * width * 4:(y + 1) * width * 4]) for y in range(height)]
    return _encode_png(width, height, rows)


# ---------------------------------------------------------------------------
# Authorized Media Serving & Private Google Drive Streaming Proxy
# ---------------------------------------------------------------------------

def resolve_active_membership_light(request) -> Membership | None:
    """Fast membership resolver for media endpoints without full shell/sidebar/notification queries."""
    if not request.user.is_authenticated:
        return None
    base = Membership.objects.filter(user=request.user, active=True).select_related("organization")
    selected = request.session.get("studio_org")
    if selected:
        chosen = base.filter(organization_id=selected).first()
        if chosen:
            return chosen
    return base.order_by("organization__name", "id").first()


def _scoped_media(request, pk, *, defer: tuple[str, ...] = ()) -> AssetMedia:
    member = resolve_active_membership_light(request)
    if not member or member.role not in READERS:
        raise PermissionDenied
    qs = AssetMedia.objects.select_related("asset", "asset_version")
    if defer:
        qs = qs.defer(*defer)
    media = get_object_or_404(qs, pk=pk, organization_id=member.organization_id)
    if member.role != "admin":
        lib = AssetLibrary(request.user, member.organization_id)
        allowed_versions = lib._versions(member)
        if media.asset_version_id:
            if not allowed_versions.filter(pk=media.asset_version_id).exists():
                raise Http404
        elif not allowed_versions.filter(asset_id=media.asset_id).exists():
            raise Http404
    request.studio = member
    return media


def _security_headers(response, *, filename: str = "", attachment: bool = False):
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, max-age=300"
    if filename:
        disposition = "attachment" if attachment else "inline"
        response["Content-Disposition"] = f'{disposition}; filename="{sanitize_filename(filename)}"'
    return response


@require_GET
def serve_preview(request, pk):
    media = _scoped_media(request, pk, defer=("model_bytes",))
    if not media.preview_bytes or not media.preview_mime:
        raise Http404
    resp = HttpResponse(bytes(media.preview_bytes), content_type=media.preview_mime)
    return _security_headers(resp)


@require_GET
def serve_model(request, pk):
    media = _scoped_media(request, pk, defer=("preview_bytes",))
    if not media.model_bytes:
        raise Http404
    resp = HttpResponse(bytes(media.model_bytes), content_type="model/gltf-binary")
    return _security_headers(resp, filename=media.model_filename or "model.glb", attachment=False)


@require_GET
def serve_file(request, pk):
    """Authorized fallback download endpoint referenced by File.external_url when Drive is not connected."""
    media = _scoped_media(request, pk, defer=("preview_bytes", "model_bytes"))
    if media.model_size > 0:
        data = AssetMedia.objects.filter(pk=media.pk).values_list("model_bytes", flat=True).first()
        if data:
            resp = HttpResponse(bytes(data), content_type="model/gltf-binary")
            return _security_headers(resp, filename=media.model_filename or "model.glb", attachment=True)
    if media.preview_mime:
        data = AssetMedia.objects.filter(pk=media.pk).values_list("preview_bytes", flat=True).first()
        if data:
            ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}.get(media.preview_mime, ".bin")
            resp = HttpResponse(bytes(data), content_type=media.preview_mime)
            return _security_headers(resp, filename=f"{sanitize_filename(media.asset.name, 'varlik')}{ext}", attachment=True)
    if media.drive_file_id:
        return serve_drive_download(request, pk)
    raise Http404


@require_GET
def serve_drive_download(request, pk):
    """Stream private Google Drive file through Django; fall back cleanly to Drive view URL on external 404."""
    from integrations.drive import DriveError, DriveFileInaccessible, stream_drive_file

    media = _scoped_media(request, pk, defer=("preview_bytes", "model_bytes"))
    if not media.drive_file_id:
        raise Http404
    try:
        upstream, filename, mime = stream_drive_file(request.studio.organization_id, media.drive_file_id)
    except DriveFileInaccessible:
        if media.drive_file_url and media.drive_file_url.startswith("https://drive.google.com/"):
            return redirect(media.drive_file_url)
        return HttpResponse("Dosya Google Drive'da açılamadı.", status=404, content_type="text/plain; charset=utf-8")
    except DriveError as exc:
        return HttpResponse(str(exc), status=502, content_type="text/plain; charset=utf-8")

    def chunks():
        try:
            for block in upstream.iter_content(chunk_size=65536):
                if block:
                    yield block
        finally:
            upstream.close()

    resp = StreamingHttpResponse(chunks(), content_type=mime or "application/octet-stream")
    return _security_headers(resp, filename=filename or media.model_filename or "varlik.bin", attachment=True)
