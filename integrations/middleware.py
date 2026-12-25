from django.http import HttpResponse

from .exchange import MAX_BYTES

MAX_GAME_PACK_BYTES = 46 * 1024 * 1024


class ImportBodyLimit:
    """Reject oversized multipart requests before CSRF reads request.POST."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "POST":
            if request.path_info == "/veri-aktar/oyun-paketi/":
                try:
                    size = int(request.META.get("CONTENT_LENGTH") or 0)
                except ValueError:
                    size = -1
                if not 0 <= size <= MAX_GAME_PACK_BYTES:
                    return HttpResponse("Oyun paketi (.zip) için üst sınır 45 MB.", status=413)
            elif request.path_info == "/firmalar/aktar/" or request.path_info.startswith("/veri-aktar/"):
                try:
                    size = int(request.META.get("CONTENT_LENGTH") or 0)
                except ValueError:
                    size = -1
                if not 0 <= size <= MAX_BYTES + 16384:
                    return HttpResponse("Dosya için üst sınır 512 KiB.", status=413)
        return self.get_response(request)
