"""Project-scoped presentation helpers shared by release and playtest screens."""
from django import forms
from django.shortcuts import get_object_or_404
from django.urls import reverse

from common.models import File
from core.models import Membership
from core.work_queries import projects, search, filtered
from core.workspace import CommandForm, ListFilter, allow_open, choice, link, listing, options, posted
from releases.models import Build

LABELS = dict(available="Kullanılabilir", retired="Emekliye ayrıldı", preparing="Hazırlanıyor",
    ready="Hazır", released="Yayımlandı", cancelled="İptal", todo="Bekliyor", done="Tamamlandı",
    waived="Gerekçeli muaf", draft="Taslak", open="Açık", closed="Kapalı", invited="Davet edildi",
    started="Başladı", completed="Tamamlandı", withdrawn="Çekildi", text="Metin", rating="Puan (1–5)",
    minor="Düşük", major="Önemli", critical="Kritik", blocker="Engelleyici", triaged="İncelendi",
    in_progress="Çalışılıyor", resolved="Düzeltildi", verified="Doğrulandı", reopened="Yeniden açıldı",
    duplicate="Tekrar", not_applicable="Geçerli değil", technical="Teknik", functional="İşlevsel",
    visual_audio="Görsel ve ses", language="Dil", monetization="Gelir modeli", operations="Operasyon", platform="Platform")

def label(value):
    return LABELS.get(value,value)

def enum(title, values, required=True):
    return choice(title,[(v,label(v)) for v in values],required=required)

def field(title, required=True):
    return forms.CharField(label=title,required=required,max_length=12000,widget=forms.Textarea(attrs={"rows":2}))

def select(title, rows, column, required=True):
    return choice(title,options(rows,column),required=required)

def builds(project):
    return Build.objects.filter(project=project,status="available",file__archived_at=None)

def files(request,project):
    qs=File.objects.filter(project=project,archived_at=None)
    return qs.filter(owner_member=request.studio) if request.studio.role in ("tester","member") else qs

def owners(project):
    from django.db.models import Q
    return Membership.objects.filter(organization=project.organization,active=True,user__is_active=True).filter(
        Q(pk=project.manager_member_id)|Q(projectmember__project=project,projectmember__project_role__in=("member","manager"))).distinct()

def record(request,model,pk,path="project"):
    scope={path+"__in":projects(request)}
    return get_object_or_404(model.objects.select_related(path),pk=pk,organization_id=request.studio.organization_id,**scope)

def worklist(request,title,rows,columns,row,search_column,order,fields=None,mapping=None,**context):
    sort_options = [(order,"En yeni"),("created_at","En eski")] if order=="-created_at" else [(order,"Varsayılan"),("-created_at","En yeni")]
    filters=ListFilter(request,{"q":search("Ara"),**(fields or {})},sort_options)
    rows=filtered(rows,filters.values,{"q":search_column+"__icontains",**(mapping or {})})
    return listing(request,title,rows,filters,filters.values.get("sort") or order,columns,row,**context)

def command_page(request,project,title,fields,save,back,*,initial=None,confirm=None,facts=None):
    allow_open(project)
    form=CommandForm(request.POST if request.method=="POST" else None,initial=initial)
    form.fields.update(fields)
    return posted(request,title,form,save,back["url"],trail=[back],confirm=confirm,facts=facts)

def destination(route,result):
    return reverse(route,args=[result["id"]])
