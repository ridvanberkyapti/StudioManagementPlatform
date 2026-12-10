from decimal import Decimal

from django import forms

from core.work_forms import active_members, team
from core.workspace import CommandForm, choice, choices, day, money, options
from core.access import accessible_tasks
from costing.models import ExpenseType


def staff(org):
    return active_members(org).exclude(role__in=("tester","client"))


class TimeForm(CommandForm):
    work_date=day("Çalışma tarihi")
    minutes=forms.IntegerField(label="Süre (dakika)",min_value=1,max_value=1440,help_text="Örneğin 1 saat 30 dakika için 90 girin.")
    note=forms.CharField(label="Açıklama",required=False,max_length=5000,widget=forms.Textarea(attrs={"rows":3}))

    def __init__(self,data,project,user,**kwargs):
        super().__init__(data,**kwargs)
        tasks = accessible_tasks(user, project.organization_id).filter(project=project)
        self.fields["task_id"]=choice("Görev",options(tasks,"title"),required=False)


class RateForm(CommandForm):
    valid_from=day("Geçerlilik başlangıcı")
    valid_to=day("Bitiş (hariç)",False)
    hourly_base=money("Saatlik maliyet")

    def __init__(self,data,org,member_id=None,**kwargs):
        super().__init__(data,**kwargs)
        rows=staff(org)
        if member_id:
            rows=rows.filter(pk=member_id)
        self.fields["member_id"]=choice("Çalışan",options(rows,"user__full_name"))
        self.order_fields(["member_id","valid_from","valid_to","hourly_base"])

    def clean(self):
        d=super().clean()
        if d.get("valid_to") and d.get("valid_from") and d["valid_to"]<=d["valid_from"]:
            self.add_error("valid_to","Bitiş tarihi başlangıçtan sonra olmalı.")
        return d


class ExpenseForm(CommandForm):
    expense_type=choice("Gider türü",choices(ExpenseType))
    description=forms.CharField(label="Açıklama",widget=forms.Textarea(attrs={"rows":2}),max_length=5000)
    incurred_on=day("Gider tarihi")
    document_ref=forms.CharField(label="Belge referansı",max_length=255,required=False)
    amount_original=money("Özgün tutar")
    currency=forms.RegexField(r"^[A-Z]{3}$",label="Para birimi",max_length=3)
    fx_rate=forms.DecimalField(label="Baz para birimine kur",max_digits=18,decimal_places=6,min_value=Decimal("0.000001"))
    fx_date=day("Kur tarihi")
    fx_source=forms.CharField(label="Kur kaynağı",max_length=255)


class PlanForm(CommandForm):
    week_start=day("Hafta başlangıcı")
    def __init__(self,data,org,project=None,**kwargs):
        super().__init__(data,**kwargs)
        rows=team(project) if project else staff(org)
        self.fields["member_id"]=choice("Çalışan",options(rows,"user__full_name"))
        self.fields["hours"]=forms.DecimalField(label="Atama (sa)" if project else "Kullanılabilir kapasite (sa)",
            max_digits=7,decimal_places=2,min_value=0)
        if project:
            self.fields["reason"]=forms.CharField(label="Kapasite aşım gerekçesi",required=False,max_length=2000)
    def clean_week_start(self):
        week=self.cleaned_data["week_start"]
        if week.weekday()!=0:
            raise forms.ValidationError("Hafta pazartesi başlamalıdır.")
        return week
