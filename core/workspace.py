"""Shared presentation and POST handling for authenticated workspace screens."""
from functools import wraps
from types import SimpleNamespace
from uuid import uuid4
from zoneinfo import ZoneInfo

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import DatabaseError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from common.services import PayloadConflict
from core.access import require_membership
from core.shell import shell_context
from core.templatetags.studio import state_label
from costing.services import CostingError
from contracts.services import CommercialError
from releases.services import WorkflowError


def screen(section, roles, *, write=False):
    def decorate(view):
        @login_required(login_url="home")
        @require_http_methods(["GET", "POST"] if write else ["GET"])
        @wraps(view)
        def scoped(request, *args, **kwargs):
            context = shell_context(request, section)
            member = context["member"]
            if not member or member.role not in roles:
                raise PermissionDenied
            if request.method == "POST" and request.POST.get("workspace_id") != str(member.organization_id):
                raise PermissionDenied("Çalışma alanı değişti. Sayfayı yeniden açın.")
            request.studio = member
            request.workspace = context
            return view(request, *args, **kwargs)
        return scoped
    return decorate


def today(request):
    return timezone.localdate(timezone=ZoneInfo(request.studio.organization.timezone))


def link(label, name, *args, **query):
    return {"label": label, "url": reverse(name, args=args, query=query)}


def show(request, title, **context):
    return render(request, "work/page.html", {**request.workspace, "page_title": title, **context})


class CommandForm(forms.Form):
    request_id = forms.UUIDField(widget=forms.HiddenInput, initial=uuid4)


def form_data(request):
    return request.POST if request.method == "POST" else None


def workspace_form(request, title, fields, save, back, *, initial=None, confirm=None, description=None):
    form = CommandForm(form_data(request), initial=initial)
    form.fields.update(fields)
    return posted(request, title, form, save, back["url"], trail=[back], confirm=confirm, description=description)


def posted(request, title, form, operation, cancel, *, confirm=None, **context):
    if request.method == "POST" and form.is_valid():
        values = form.cleaned_data.copy()
        key = str(values.pop("request_id"))
        try:
            with transaction.atomic():
                require_membership(request.user, request.studio.organization_id, roles=[request.studio.role])
                destination = operation(key, values)
            messages.success(request, "İşlem kaydedildi.")
            return redirect(destination)
        except (CostingError, CommercialError, WorkflowError, PayloadConflict) as error:
            form.add_error(None, str(error))
        except ValidationError as error:
            form.add_error(None, " ".join(error.messages))
        except ObjectDoesNotExist:
            form.add_error(None, "Seçilen kayıt artık bu çalışma alanında kullanılamıyor.")
        except DatabaseError as error:
            cause = error.__cause__
            state = getattr(cause, "sqlstate", "")
            constraint = getattr(getattr(cause, "diag", None), "constraint_name", "")
            if state not in ("23505","23503","23514","23502","23P01","22003","25006"):
                raise
            known = {
                "membership_org_user_uq": "Bu e-posta adresi zaten stüdyoya bağlı.",
                "users_email_lower_unique": "E-posta adresi zaten kayıtlı. Üyeliği kontrol edin.",
                "project_org_code_uq": "Bu proje kodu stüdyoda kullanılıyor.",
                "project_member_uq": "Üye zaten bu projenin ekibinde.",
                "project_platform_uq": "Platform zaten bu projeye bağlı.",
                "task_blocked_reason_ck": "Engel açıklamasını girin.",
            }
            message = known.get(constraint, "İşlem kayıt kurallarıyla uyuşmuyor. Alanları ve güncel durumu kontrol edin.")
            if state == "25006":
                message = "Bu inceleme ortamı salt okunur. İşlem için yazılabilir demoyu açın."
            form.add_error(None, message)
    return show(request, title, form=form, cancel=cancel, confirm=confirm, **context)


def choices(enum):
    return [(value, state_label(value)) for value in enum.values]


def choice(label, options, *, required=True):
    return forms.ChoiceField(label=label, required=required,
                             choices=list(options) if required else [("", "Seçilmedi"), *options])


def day(label, required=True):
    return forms.DateField(label=label, required=required, widget=forms.DateInput(format="%Y-%m-%d", attrs={"type":"date"}))


def money(label, required=True, places=2):
    return forms.DecimalField(label=label, required=required, min_value=0, max_digits=18, decimal_places=places)


def options(rows, label):
    return [(str(pk), name) for pk, name in rows.order_by(label, "pk").values_list("pk", label)]


class ListFilter(forms.Form):
    """Only declared filters and ordering values enter a query."""
    def __init__(self, request, fields, ordering):
        super().__init__(request.GET)
        self.fields.update(fields)
        self.fields["sort"] = choice("Sıra", ordering, required=False)
        for key, field in self.fields.items():
            if isinstance(field, forms.ChoiceField):
                field.choices = [("", "Varsayılan" if key == "sort" else "Tümü"),
                                 *((value, label) for value, label in field.choices if value)]
        self.fields["page_size"] = forms.IntegerField(label="Sayfa boyutu", min_value=1, max_value=100,
                                                     required=False, widget=forms.NumberInput(attrs={"placeholder":"25"}))
        self.is_valid()

    @property
    def values(self):
        return self.cleaned_data


def page_links(page):
    """Pass navigation metadata to templates without exposing the source queryset."""
    return SimpleNamespace(number=page.number, paginator=SimpleNamespace(num_pages=page.paginator.num_pages),
        has_other_pages=page.has_other_pages(),has_previous=page.has_previous(),has_next=page.has_next(),
        previous_page_number=page.number-1,next_page_number=page.number+1)


def listing(request, title, query, filters, order, columns, row, **context):
    if filters.errors:
        query = query.none()
    page = Paginator(query.order_by(order, "pk"), filters.values.get("page_size") or 25).get_page(request.GET.get("page"))
    return show(request, title, filters=filters, page=page_links(page), columns=columns,
                rows=[row(item) for item in page], **context)


def allow_open(project):
    if project.state == "archived":
        raise PermissionDenied("Arşivlenmiş proje salt okunur.")
