from hmac import compare_digest
from secrets import token_urlsafe
from time import time
from urllib.parse import urlsplit

from authlib.integrations.base_client import OAuthError
from authlib.integrations.django_client import OAuth
from joserfc.errors import JoseError
from requests.exceptions import RequestException

from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_GET, require_POST

from .models import GoogleIdentity, SocialAccount

ISSUER = "https://accounts.google.com"


def configured():
    endpoint = urlsplit(settings.GOOGLE_CALLBACK_URL)
    local = endpoint.scheme == "http" and endpoint.hostname in {"localhost", "127.0.0.1"}
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET and
                (local or endpoint.scheme == "https") and endpoint.hostname and
                endpoint.path == "/giris/google/donus/" and not
                (endpoint.username or endpoint.password or endpoint.query or endpoint.fragment))


def google_client():
    return OAuth().register(
        "google", client_id=settings.GOOGLE_CLIENT_ID, client_secret=settings.GOOGLE_CLIENT_SECRET,
        server_metadata_url=ISSUER + "/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email", "code_challenge_method": "S256", "default_timeout": 10},
    )


def denied():
    return HttpResponseForbidden("Google doğrulaması tamamlanamadı. Piksel hesabınızla giriş yapabilirsiniz.")


@sensitive_post_parameters("password")
@never_cache
@require_POST
def start(request):
    if not configured():
        raise Http404
    linking = request.POST.get("mode") == "link"
    if linking != request.user.is_authenticated:
        return denied()
    if linking and not (request.user.is_active and request.user.check_password(request.POST.get("password", ""))):
        return denied()
    state = token_urlsafe(32)
    request.session["google_flow"] = {"state": state, "actor": str(request.user.pk) if linking else None,
                                      "expires": time() + 300}
    try:
        return google_client().authorize_redirect(request, settings.GOOGLE_CALLBACK_URL, state=state,
                                                  nonce=token_urlsafe(32), prompt="select_account")
    except (OAuthError, RequestException):
        return denied()


@never_cache
@require_GET
@sensitive_variables()
def callback(request):
    if not configured():
        raise Http404
    flow = request.session.pop("google_flow", {})
    state = request.GET.get("state", "")
    actor = str(request.user.pk) if request.user.is_authenticated else None
    if (not state.isascii() or not state or not compare_digest(flow.get("state", ""), state)
            or flow.get("expires", 0) < time() or flow.get("actor") != actor):
        return denied()
    try:
        token = google_client().authorize_access_token(request)
        claims = token.get("userinfo") or {}
        sub = claims.get("sub")
        email = claims.get("email")
        if (not token.get("id_token") or claims.get("iss") != ISSUER or claims.get("email_verified") is not True
                or claims.get("aud") not in (settings.GOOGLE_CLIENT_ID, [settings.GOOGLE_CLIENT_ID])
                or not isinstance(sub, str) or not 0 < len(sub) <= 255 or not isinstance(email, str) or not email):
            return denied()
        with transaction.atomic():
            if actor:
                user = get_user_model().objects.select_for_update().get(pk=actor, is_active=True)
                if user.email.casefold() != email.casefold():
                    return denied()
                identity, _ = GoogleIdentity.objects.get_or_create(user=user, defaults={"subject": sub})
                if identity.subject != sub:
                    return denied()
                sa, _ = SocialAccount.objects.get_or_create(
                    user=user, provider="google",
                    defaults={"provider_uid": sub, "provider_email": email},
                )
                if sa.provider_uid != sub:
                    return denied()
                return redirect("settings")
            user = get_user_model().objects.select_for_update(of=("self",)).get(googleidentity__subject=sub, is_active=True)
            if user.email.casefold() != email.casefold():
                return denied()
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect("dashboard")
    except (OAuthError, JoseError, RequestException, IntegrityError, get_user_model().DoesNotExist, ValueError):
        return denied()
