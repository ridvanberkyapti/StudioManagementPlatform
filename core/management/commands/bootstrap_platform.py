from getpass import getpass, GetPassWarning
import warnings
from uuid import uuid4

from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from common.models import AuditEvent
from core.models import Membership, Organization, User
from core.work_forms import StudioForm


class Command(BaseCommand):
    help = "İlk platform yöneticisini yetkili işletim konsolundan oluşturur."

    def add_arguments(self, parser):
        parser.add_argument("--organization", type=str, help="Mevcut ilk stüdyonun UUID değeri")

    def handle(self, *args, **options):
        if User.objects.filter(is_superuser=True).exists():
            raise CommandError("Platform yöneticisi zaten var.")
        try:
            email = forms.EmailField().clean(input("Yönetici e-postası: "))
            name = forms.CharField(max_length=255).clean(input("Ad soyad: "))
            user = User(email=email, full_name=name)
            with warnings.catch_warnings():
                warnings.simplefilter("error", GetPassWarning)
                password = getpass("Yeni parola: ")
                validate_password(password, user)
                if password != getpass("Yeni parola tekrar: "):
                    raise CommandError("Parolalar eşleşmedi.")
            org_id = options["organization"]
            if org_id:
                org_id = forms.UUIDField().clean(org_id)
            else:
                if Organization.objects.exists():
                    raise CommandError("Mevcut stüdyoyu --organization ile seçin.")
                form = StudioForm({"request_id": uuid4(), "name": input("Stüdyo adı: "),
                    "base_currency": input("Temel para birimi: "), "timezone": input("Saat dilimi: ")})
                if not form.is_valid():
                    raise CommandError("Stüdyo bilgilerini kontrol edin.")
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from None
        except (GetPassWarning, EOFError):
            raise CommandError("Parolayı gizleyen etkileşimli bir işletim konsolu kullanın.") from None
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(681101)")
            if User.objects.filter(is_superuser=True).exists() or User.objects.filter(email__iexact=email).exists():
                raise CommandError("İlk kurulum için yeni bir hesap gerekir.")
            if org_id:
                org = Organization.objects.select_for_update().filter(pk=org_id).first()
                if org is None:
                    raise CommandError("Stüdyo bulunamadı.")
            else:
                org = Organization.objects.create(**{k: form.cleaned_data[k] for k in ("name", "base_currency", "timezone")})
            user = User.objects.create_superuser(email, name, password)
            member = Membership.objects.create(organization=org, user=user, role="admin")
            AuditEvent.objects.create(organization=org, actor_member=member, action="platform.bootstrap",
                entity_type="memberships", entity_id=member.pk, request_id=str(uuid4()))
        self.stdout.write("Platform yöneticisi ve stüdyo üyeliği hazır.")
