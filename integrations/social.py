from hmac import compare_digest
from secrets import token_urlsafe
from time import time
from urllib.parse import urlsplit

from authlib.integrations.base_client import OAuthError
from authlib.integrations.django_client import OAuth
from requests.exceptions import RequestException

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_GET, require_POST

from .models import GoogleIdentity, SocialAccount

PROVIDERS = {
    "github": {
        "label": "GitHub",
        "client_id_setting": "GITHUB_CLIENT_ID",
        "client_secret_setting": "GITHUB_CLIENT_SECRET",
        "callback_setting": "GITHUB_CALLBACK_URL",
        "callback_path": "/giris/github/donus/",
        "authorize_url": "https://github.com/login/oauth/authorize",
        "access_token_url": "https://github.com/login/oauth/access_token",
        "api_base_url": "https://api.github.com/",
        "scope": "read:user user:email",
    },
    "discord": {
        "label": "Discord",
        "client_id_setting": "DISCORD_CLIENT_ID",
        "client_secret_setting": "DISCORD_CLIENT_SECRET",
        "callback_setting": "DISCORD_CALLBACK_URL",
        "callback_path": "/giris/discord/donus/",
        "authorize_url": "https://discord.com/api/oauth2/authorize",
        "access_token_url": "https://discord.com/api/oauth2/token",
        "api_base_url": "https://discord.com/api/v10/",
        "scope": "identify email",
    },
}


def provider_configured(provider):
    spec = PROVIDERS.get(provider)
    if not spec:
        return False
    client_id = getattr(settings, spec["client_id_setting"], "")
    client_secret = getattr(settings, spec["client_secret_setting"], "")
    callback_url = getattr(settings, spec["callback_setting"], "")
    endpoint = urlsplit(callback_url)
    local = endpoint.scheme == "http" and endpoint.hostname in {"localhost", "127.0.0.1"}
    return bool(
        client_id and client_secret
        and (local or endpoint.scheme == "https") and endpoint.hostname
        and endpoint.path == spec["callback_path"]
        and not (endpoint.username or endpoint.password or endpoint.query or endpoint.fragment)
    )


def oauth_client(provider):
    spec = PROVIDERS[provider]
    return OAuth().register(
        provider,
        client_id=getattr(settings, spec["client_id_setting"]),
        client_secret=getattr(settings, spec["client_secret_setting"]),
        authorize_url=spec["authorize_url"],
        access_token_url=spec["access_token_url"],
        api_base_url=spec["api_base_url"],
        client_kwargs={"scope": spec["scope"], "code_challenge_method": "S256", "default_timeout": 10},
    )


def _denied(provider):
    label = PROVIDERS.get(provider, {}).get("label", "Sosyal hesap")
    return HttpResponseForbidden(f"{label} doğrulaması tamamlanamadı. Piksel hesabınızla giriş yapabilirsiniz.")


def _fetch_profile(provider, client, token):
    if provider == "github":
        user_resp = client.get("user", token=token)
        user_resp.raise_for_status()
        data = user_resp.json()
        uid = data.get("id")
        uid_str = str(uid) if uid is not None else ""
        emails_resp = client.get("user/emails", token=token)
        emails_resp.raise_for_status()
        emails = emails_resp.json()
        verified = [e for e in emails if isinstance(e, dict) and e.get("verified") is True and e.get("email")]
        primary = next((e["email"] for e in verified if e.get("primary") is True), None)
        email = primary or (verified[0]["email"] if verified else None)
        extra = {"login": data.get("login", "")}
        return uid_str, email, extra
    if provider == "discord":
        resp = client.get("users/@me", token=token)
        resp.raise_for_status()
        data = resp.json()
        if data.get("verified") is not True:
            return "", None, {}
        uid = data.get("id")
        uid_str = str(uid) if isinstance(uid, (str, int)) and str(uid) else ""
        email = data.get("email")
        extra = {"username": data.get("username", "")}
        return uid_str, email, extra
    return "", None, {}


@sensitive_post_parameters("password")
@never_cache
@require_POST
def start(request, provider):
    if provider not in PROVIDERS or not provider_configured(provider):
        raise Http404
    linking = request.POST.get("mode") == "link"
    if linking != request.user.is_authenticated:
        return _denied(provider)
    if linking and not (request.user.is_active and request.user.check_password(request.POST.get("password", ""))):
        return _denied(provider)
    state = token_urlsafe(32)
    request.session[f"{provider}_flow"] = {
        "state": state,
        "actor": str(request.user.pk) if linking else None,
        "expires": time() + 300,
    }
    callback_url = getattr(settings, PROVIDERS[provider]["callback_setting"])
    try:
        return oauth_client(provider).authorize_redirect(request, callback_url, state=state)
    except (OAuthError, RequestException):
        return _denied(provider)


@never_cache
@require_GET
@sensitive_variables()
def callback(request, provider):
    if provider not in PROVIDERS or not provider_configured(provider):
        raise Http404
    flow = request.session.pop(f"{provider}_flow", {})
    state = request.GET.get("state", "")
    actor = str(request.user.pk) if request.user.is_authenticated else None
    if (
        not state.isascii() or not state
        or not compare_digest(flow.get("state", ""), state)
        or flow.get("expires", 0) < time()
        or flow.get("actor") != actor
    ):
        return _denied(provider)
    try:
        client = oauth_client(provider)
        token = client.authorize_access_token(request)
        uid, email, extra = _fetch_profile(provider, client, token)
        if not uid or len(uid) > 255 or not isinstance(email, str) or not email:
            return _denied(provider)
        with transaction.atomic():
            if actor:
                user = get_user_model().objects.select_for_update().get(pk=actor, is_active=True)
                if user.email.casefold() != email.casefold():
                    return _denied(provider)
                sa, created = SocialAccount.objects.get_or_create(
                    user=user,
                    provider=provider,
                    defaults={"provider_uid": uid, "provider_email": email, "extra_data_json": extra},
                )
                if not created and sa.provider_uid != uid:
                    return _denied(provider)
                messages.success(request, f"{PROVIDERS[provider]['label']} hesabı bağlandı.")
                return redirect("settings")
            sa = (
                SocialAccount.objects.select_related("user")
                .select_for_update(of=("user",))
                .filter(provider=provider, provider_uid=uid, user__is_active=True)
                .first()
            )
            if not sa or sa.user.email.casefold() != email.casefold():
                return _denied(provider)
            login(request, sa.user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect("dashboard")
    except (OAuthError, RequestException, IntegrityError, get_user_model().DoesNotExist, ValueError):
        return _denied(provider)


@login_required(login_url="home")
@require_POST
def unlink(request):
    provider = request.POST.get("provider", "")
    if provider not in ("google", "github", "discord"):
        raise Http404
    with transaction.atomic():
        user = get_user_model().objects.select_for_update().get(pk=request.user.pk, is_active=True)
        has_target = SocialAccount.objects.filter(user=user, provider=provider).exists() or (
            provider == "google" and GoogleIdentity.objects.filter(user=user).exists()
        )
        if not has_target:
            messages.error(request, "Kaldırılacak bağlı hesap bulunamadı.")
            return redirect("settings")
        other_social = SocialAccount.objects.filter(user=user).exclude(provider=provider).exists()
        if not other_social and provider != "google" and GoogleIdentity.objects.filter(user=user).exists():
            other_social = True
        if not user.has_usable_password() and not other_social:
            messages.error(request, "Son giriş yönteminizi kaldıramazsınız. Önce parola belirleyin veya başka bir hesap bağlayın.")
            return redirect("settings")
        SocialAccount.objects.filter(user=user, provider=provider).delete()
        if provider == "google":
            GoogleIdentity.objects.filter(user=user).delete()
    messages.success(request, "Sosyal hesap bağlantısı kaldırıldı.")
    return redirect("settings")
