from django.core.exceptions import PermissionDenied
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from integrations.drive import drive_configured, drive_connection_for
from integrations.models import AccountConfirmation

from core.choices import Role
from core.management_services import OrganizationSettings
from core.models import Membership
from core.services import StudioDirectory
from core.templatetags.studio import state_label
from core.work_forms import MemberForm, StudioForm
from core.work_queries import search
from core.workspace import ListFilter, choice, choices, form_data, link, listing, posted, screen, show


ROLE_SCOPE = {
    "admin": "Stüdyo ve ekip yönetimi",
    "finance": "Tarifeler, giderler ve mali raporlar",
    "project_manager": "Sorumlu olduğu projelerde görev, onay ve planlama",
    "member": "Atandığı projeler, kendi görev ve süreleri",
    "sales": "Proje özetleri ve satış takibi",
    "client": "Firmayla paylaşılan proje kayıtları",
    "tester": "Kendi test davetleri ve yanıtları",
}


@screen("studio",("admin",))
def studio(request):
    org=request.studio.organization
    actions=[link("Ayarları düzenle","studio_edit"),link("Üyeler","members")]
    if request.user.is_superuser:
        actions.append(link("Stüdyo oluştur","studio_create"))
    drive_conn = drive_connection_for(org.pk)
    return render(request, "core/studio.html", {
        **request.workspace,
        "page_title": org.name,
        "actions": actions,
        "facts": [
            ("Temel para birimi", org.base_currency),
            ("Saat dilimi", org.timezone),
            ("Stüdyo vurgu rengi", org.get_theme_preset_display()),
            ("Etkin üyeler", Membership.objects.filter(organization=org, active=True, user__is_active=True).count()),
            ("Para birimi durumu", "Mali kayıtlar nedeniyle kilitli" if org.currency_locked_at else "Düzenlenebilir"),
        ],
        "drive_conn": drive_conn,
        "drive_ready": drive_configured(),
        "drive_callback_path": "/studyo/drive/donus/",
    })


@screen("studio",("admin",),write=True)
def studio_form(request,create=False):
    org=request.studio.organization
    if create and not request.user.is_superuser:
        raise PermissionDenied
    form=StudioForm(form_data(request),initial={} if create else dict(
        name=org.name,timezone=org.timezone,base_currency=org.base_currency,theme_preset=org.theme_preset))
    if org.currency_locked_at and not create:
        form.fields["base_currency"].disabled=True
        form.fields["base_currency"].help_text="İlk mali kayıttan sonra temel para birimi kilitlenir."
    def save(key,values):
        pk=OrganizationSettings(request.user,org.pk).save(key,create=create,**values)
        if create:
            request.session["studio_org"]=str(pk)
        return reverse("studio")
    return posted(request,"Stüdyo oluştur" if create else "Stüdyo ayarları",form,save,reverse("studio"))


@screen("members",("admin",))
def members(request):
    rows=Membership.objects.filter(organization_id=request.studio.organization_id).select_related("user","client_party").annotate(
        pending_invite=Exists(AccountConfirmation.objects.filter(member_id=OuterRef("pk"), purpose="activate")))
    filters=ListFilter(request,{"q":search("Ad veya e-posta"),"role":choice("Rol",choices(Role),required=False),
        "state":choice("Üyelik",[("active","Etkin"),("inactive","Pasif")],required=False)},
        [("user__full_name","Ad soyad"),("role","Rol")])
    v=filters.values
    if v.get("q"):
        rows=rows.filter(Q(user__full_name__icontains=v["q"])|Q(user__email__icontains=v["q"]))
    if v.get("role"):
        rows=rows.filter(role=v["role"])
    if v.get("state"):
        active = Q(active=True, user__is_active=True)
        rows = rows.filter(active if v["state"] == "active" else ~active)
    return listing(request,"Üyeler",rows,filters,v.get("sort") or "user__full_name",
        ["Ad soyad","E-posta","Organizasyon rolü","Üyelik","Müşteri firması","Rolün işlem kapsamı"],
        lambda m:[link(m.user.full_name,"member_edit",m.pk),m.user.email,state_label(m.role),
                  "Davet bekliyor" if m.active and m.pending_invite else ("Etkin" if m.active and m.user.is_active else "Pasif"),m.client_party.name if m.client_party else None,
                  ROLE_SCOPE[m.role] if m.active and m.user.is_active else "Erişim kapalı"],
        actions=[link("Üye ekle","member_create")])


@screen("members",("admin",),write=True)
def member_form(request,pk=None):
    org=request.studio.organization_id
    target=get_object_or_404(Membership.objects.select_related("user"),organization_id=org,pk=pk) if pk else None
    initial={"role":target.role,"active":target.active,"client_party_id":target.client_party_id} if target else {}
    form=MemberForm(form_data(request),org,edit=bool(pk),initial=initial)
    def save(key,values):
        service=StudioDirectory(request.user,org)
        if target:
            service.change_membership(pk,key,**values)
        else:
            service.enroll(key,**values)
        return reverse("members")
    actions = [link("Daveti yenile","reinvite",pk)] if target and target.active and not target.user.is_active and AccountConfirmation.objects.filter(member=target, purpose="activate").exists() else []
    return posted(request,target.user.full_name if target else "Üye ekle",form,save,reverse("members"),actions=actions,
        confirm="Üyelik yetkileri güncellensin mi?" if target else None,
        trail=[link("Üyeler","members")],description=None if target else "Yeni kullanıcı parolasını e-postasındaki davetle belirler. Mevcut hesaba yalnız stüdyo üyeliği eklenir.")
