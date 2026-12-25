import re
from django.http import HttpResponse

from .exchange import MAX_BYTES

MAX_GAME_PACK_BYTES = 46 * 1024 * 1024
MAX_QUICK_UPLOAD_BYTES = 26 * 1024 * 1024
MAX_VERSION_MEDIA_BYTES = 5 * 1024 * 1024
MAX_VERSION_DRIVE_BYTES = 21 * 1024 * 1024
MAX_COVER_UPLOAD_BYTES = 1 * 1024 * 1024

_VERSION_MEDIA_RE = re.compile(r"^/varlik-surumleri/[0-9a-f-]+/medya/$")
_VERSION_DRIVE_RE = re.compile(r"^/varlik-surumleri/[0-9a-f-]+/drive-aktar/$")
_PROJECT_COVER_RE = re.compile(r"^/projeler/[0-9a-f-]+/kapak/yukle/$")


def _body_limit_for(path: str) -> tuple[int, str] | None:
    if path == "/veri-aktar/oyun-paketi/":
        return MAX_GAME_PACK_BYTES, "Oyun paketi (.zip) için üst sınır 45 MB."
    if path == "/firmalar/aktar/" or path.startswith("/veri-aktar/"):
        return MAX_BYTES + 16384, "Dosya için üst sınır 512 KiB."
    if path == "/varliklar/yukle/":
        return MAX_QUICK_UPLOAD_BYTES, "Hızlı varlık yükleme isteği için üst sınır 25 MB."
    if _VERSION_MEDIA_RE.match(path):
        return MAX_VERSION_MEDIA_BYTES, "Varlık medya yüklemesi için üst sınır 5 MB."
    if _VERSION_DRIVE_RE.match(path):
        return MAX_VERSION_DRIVE_BYTES, "Google Drive dosya yüklemesi için üst sınır 20 MB."
    if _PROJECT_COVER_RE.match(path):
        return MAX_COVER_UPLOAD_BYTES, "Proje kapak görseli için üst sınır 512 KB."
    return None


class ImportBodyLimit:
    """Reject oversized multipart requests before CSRF reads request.POST."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "POST":
            limit = _body_limit_for(request.path_info)
            if limit is not None:
                max_bytes, error_msg = limit
                try:
                    size = int(request.META.get("CONTENT_LENGTH") or 0)
                except ValueError:
                    size = -1
                if not 0 <= size <= max_bytes:
                    return HttpResponse(error_msg, status=413)
        return self.get_response(request)
