from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from core.choices import Role
from core.models import Membership
from core.workspace import screen, workspace_form, link
from .accounts import consume, request_profile, resend


@sensitive_post_parameters("password")
@screen("settings", Role.values, write=True)
def profile(request):
    fields = {"name": forms.CharField(label="Ad soyad", max_length=255),
              "email": forms.EmailField(label="E-posta adresi"),
              "password": forms.CharField(label="Mevcut parola", strip=False, widget=forms.PasswordInput)}
    def save(key, values):
        request_profile(request.user, request.studio, **values, key=key)
        if values["email"].casefold() != request.user.email.casefold():
            messages.info(request, "Yeni adresinizdeki doğrulama bağlantısını bu oturumda açın.")
        return reverse("settings")
    return workspace_form(request, "Profilimi düzenle", fields, save, link("Ayarlar", "settings"),
        initial={"name": request.user.full_name, "email": request.user.email},
        description="Adres değişikliği doğrulandığında Google hesabınızı yeniden bağlayabilirsiniz.")


@screen("members", ("admin",), write=True)
def reinvite(request, pk):
    member = get_object_or_404(Membership, organization_id=request.studio.organization_id, pk=pk, active=True,
                               accountconfirmation__purpose="activate", user__is_active=False)
    def save(key, values):
        resend(request.user, request.studio.organization_id, member.pk, key)
        return reverse("members")
    return workspace_form(request, "Etkinleştirme davetini yenile", {}, save, link("Üyeler", "members"),
        confirm="Önceki bağlantı geçersiz kılınarak yeni davet gönderilsin mi?")


@never_cache
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def confirm(request, purpose):
    context = {"activation": purpose == "activate"}
    if request.method == "POST":
        try:
            consume(request.POST.get("token", ""), purpose, request.user, request.POST)
        except PermissionDenied:
            return render(request, "common/confirm_account.html", {**context, "invalid": True}, status=403)
        except (IntegrityError, ValidationError) as exc:
            context["error"] = " ".join(exc.messages) if isinstance(exc, ValidationError) else "Bu adres kullanılamıyor."
            context["token"] = request.POST.get("token", "")
        else:
            if purpose == "activate":
                return render(request, "common/confirm_account.html", {"done": True})
            messages.success(request, "Yeni e-posta adresiniz doğrulandı.")
            return redirect("settings")
    return render(request, "common/confirm_account.html", context)
