from zoneinfo import available_timezones

from django import forms
from django.db.models import Q

from contracts.models import ChangeRequest, Deliverable
from core.choices import Platform, Priority, ProjectKind, ProjectRole, Role, TaskStatus, ThemePreset
from core.models import Membership, Party
from core.workspace import CommandForm, choice, choices, day, money, options


def active_members(org):
    return Membership.objects.filter(organization_id=org, active=True, user__is_active=True)


def customers(org):
    return options(Party.objects.filter(organization_id=org, kind="client",active=True), "name")


def team(project):
    return active_members(project.organization_id).filter(
        Q(pk=project.manager_member_id) | Q(projectmember__project=project,projectmember__project_role__in=("member","manager"))
    ).distinct()


class StudioForm(CommandForm):
    name = forms.CharField(label="Organizasyon adı",max_length=255)
    base_currency = forms.RegexField(r"^[A-Z]{3}$",label="Temel para birimi",max_length=3,help_text="Üç harfli kod, ör. TRY.")
    timezone = forms.ChoiceField(label="Saat dilimi",choices=[(tz,tz) for tz in sorted(available_timezones())])
    theme_preset = choice("Stüdyo özel tema paketi", ThemePreset.choices, required=False)


class MemberForm(CommandForm):
    email = forms.EmailField(label="E-posta")
    full_name = forms.CharField(label="Ad soyad",max_length=255)
    role = choice("Organizasyon rolü",choices(Role))
    active = forms.BooleanField(label="Etkin üyelik",required=False,initial=True)

    def __init__(self, data, org, edit=False, **kwargs):
        super().__init__(data,**kwargs)
        self.fields["client_party_id"] = choice("Müşteri firması",customers(org),required=False)
        if edit:
            del self.fields["email"],self.fields["full_name"]
        else:
            del self.fields["active"]

    def clean(self):
        data=super().clean()
        if data.get("role")=="client" and not data.get("client_party_id"):
            self.add_error("client_party_id","Müşteri üyeliği için firma seçin.")
        elif data.get("role")!="client" and data.get("client_party_id"):
            self.add_error("client_party_id","Firma yalnız müşteri üyeliğinde seçilir.")
        data["client_party_id"]=data.get("client_party_id") or None
        return data


class PlatformForm(CommandForm):
    platforms = forms.MultipleChoiceField(label="Platformlar",choices=choices(Platform),required=False,
                                          widget=forms.CheckboxSelectMultiple)


class ProjectForm(PlatformForm):
    code = forms.CharField(label="Proje kodu",max_length=64)
    name = forms.CharField(label="Proje adı",max_length=255)
    kind = choice("Proje türü",choices(ProjectKind))
    start_date = day("Başlangıç tarihi",False)
    target_date = day("Hedef tarih",False)
    budget_base = money("Bütçe",False)
    remaining_estimate_base = money("Kalan tahmini maliyet",False)

    def __init__(self,data,org,edit=False,**kwargs):
        super().__init__(data,**kwargs)
        self.fields["manager_id"]=choice("Sorumlu yönetici",options(active_members(org).filter(role__in=("admin","project_manager")),"user__full_name"))
        self.fields["client_party_id"]=choice("Müşteri firması",customers(org),required=False)
        if edit:
            del self.fields["platforms"]
        self.order_fields(["code","name","kind","manager_id","client_party_id","start_date","target_date","budget_base","remaining_estimate_base","platforms"])

    def clean(self):
        data=super().clean()
        data["client_party_id"]=data.get("client_party_id") or None
        if data.get("kind")=="client_codev" and not data["client_party_id"]:
            self.add_error("client_party_id","Müşteri projesi için firma seçin.")
        if data.get("target_date") and data.get("start_date") and data["target_date"]<data["start_date"]:
            self.add_error("target_date","Hedef tarih başlangıçtan önce olamaz.")
        return data


class AssignmentForm(CommandForm):
    def __init__(self,data,project,assignment=None,**kwargs):
        super().__init__(data,**kwargs)
        rows=active_members(project.organization_id).exclude(role="tester").filter(
            ~Q(role="client") | Q(client_party=project.client_party_id))
        if assignment:
            rows=rows.filter(pk=assignment.member_id)
        self.fields["member_id"]=choice("Organizasyon üyesi",options(rows,"user__full_name"))
        self.fields["project_role"]=choice("Proje rolü",choices(ProjectRole))
        self.fields["finance_access"]=forms.BooleanField(label="Projede iç finans verilerini okuyabilir",required=False,
            help_text="Yönettiği projede yönetici ataması olan proje yöneticisi için geçerlidir.")


class TaskForm(CommandForm):
    title = forms.CharField(label="Görev adı",max_length=255)
    status = choice("Durum",choices(TaskStatus))
    priority = choice("Öncelik",choices(Priority))
    due_date = day("Hedef tarih",False)
    estimate_minutes = forms.IntegerField(label="Tahmin (dk)",min_value=0,required=False)
    blocked_reason = forms.CharField(label="Engel açıklaması",widget=forms.Textarea(attrs={"rows":2}),required=False)

    def __init__(self,data,project,role,**kwargs):
        super().__init__(data,**kwargs)
        if role=="member":
            for key in ("title","priority","estimate_minutes","due_date"):
                del self.fields[key]
        else:
            self.fields["owner_member_id"]=choice("Sorumlu",options(team(project),"user__full_name"),required=False)
            self.fields["deliverable_id"]=choice("Teslimat",options(Deliverable.objects.filter(project=project),"title"),required=False)
            self.fields["change_request_id"]=choice("Ek iş talebi",options(ChangeRequest.objects.filter(project=project),"title"),required=False)

    def clean(self):
        data=super().clean()
        if data.get("status")=="blocked" and not data.get("blocked_reason"):
            self.add_error("blocked_reason","Engellenen görev için açıklama girin.")
        for key in ("owner_member_id","deliverable_id","change_request_id"):
            if key in data:
                data[key]=data[key] or None
        return data
