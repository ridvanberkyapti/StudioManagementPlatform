"""Synthetic Core/Common examples. Stable UUIDs isolate this dataset."""

from uuid import NAMESPACE_URL, uuid5

from django.core.management.base import BaseCommand
from django.db import transaction
from django.urls import reverse

from common.models import AuditEvent, File, Notification
from common.services import execute_once
from core.choices import PartyKind, Platform, Priority, ProjectKind, ProjectRole, ProjectState, Role, TaskStatus
from core.models import Contact, Membership, Organization, Party, Project, ProjectMember, ProjectPlatform, Task, User


def demo_id(label):
    return uuid5(NAMESPACE_URL, f"https://studio.example.invalid/demo/2a/{label}")


class Command(BaseCommand):
    help = "Tekrar çalıştırılabilir sentetik Core ve Common kayıtlarını oluşturur."

    def add_arguments(self, parser):
        parser.add_argument("--playtest", action="store_true", help="Sentetik yayın, QA ve teslimat build kanıtı örneği.")
        parser.add_argument("--contracts", action="store_true", help="Sentetik sözleşme ve kısmi tahsilat örneğini oluştur.")
        parser.add_argument("--costing", action="store_true", help="Sentetik maliyet ve kapasite örneklerini de oluştur.")

    @transaction.atomic
    def handle(self, *args, **options):
        org, _ = Organization.objects.get_or_create(
            pk=demo_id("org"), defaults={"name": "Örnek Piksel Stüdyosu", "base_currency": "TRY", "timezone": "Europe/Istanbul"},
        )

        def scoped(model, label, **fields):
            obj, _ = model.objects.get_or_create(
                pk=demo_id(label), organization=org, defaults=fields,
            )
            return obj

        party = scoped(Party, "party", name="Sentetik Müşteri", kind=PartyKind.CLIENT)
        scoped(Contact, "contact", party=party, name="Örnek İletişim")
        actors = {}
        for role in Role:
            user, created = User.objects.get_or_create(
                pk=demo_id(f"user/{role}"),
                defaults={"email": f"{role}@studio.example.invalid", "full_name": f"Demo {role.label}"},
            )
            if created:
                user.set_unusable_password()
                user.save(update_fields=["password", "updated_at"])
            actors[role] = scoped(
                Membership, f"member/{role}", user=user, role=role,
                client_party=party if role == Role.CLIENT else None,
            )
        project = scoped(Project, "project", code="DEMO-2A", name="Piksel Bahçesi", kind=ProjectKind.CLIENT_CODEV,
                         state=ProjectState.PLANNED, manager_member=actors[Role.PROJECT_MANAGER], client_party=party)
        for role, project_role in [(Role.PROJECT_MANAGER, ProjectRole.MANAGER), (Role.MEMBER, ProjectRole.MEMBER),
                                   (Role.CLIENT, ProjectRole.CLIENT_VIEWER)]:
            scoped(ProjectMember, f"assignment/{role}", project=project, member=actors[role], project_role=project_role)
        scoped(ProjectPlatform, "platform", project=project, platform=Platform.WEB)
        task = scoped(Task, "task", project=project, title="Örnek görev", status=TaskStatus.TODO,
                      priority=Priority.NORMAL, owner_member=actors[Role.MEMBER])
        scoped(File, "file", name="Örnek açıklama", kind="document", visibility="internal",
               external_url="https://studio.example.invalid/demo.txt", owner_member=actors[Role.ADMIN])
        scoped(Notification, "notice", recipient_member=actors[Role.MEMBER], event_key="demo.task",
               message="Örnek görev oluşturuldu.", target_path=reverse("notification_detail",args=[org.pk,demo_id("notice")]))

        def record_demo_event():
            event = scoped(AuditEvent, "event", actor_member=actors[Role.ADMIN], action="demo.seed",
                           entity_type="task", entity_id=task.pk, request_id="demo-2a")
            return {"event_id": str(event.pk)}

        execute_once(actor=actors[Role.ADMIN], action="demo.seed", request_id="demo-2a",
                     payload={"task": str(task.pk)}, operation=record_demo_event)
        if options["costing"]:
            from costing.demo import seed_costing
            seed_costing(org, actors, project)
        if options["contracts"]:
            from contracts.demo import seed_contracts
            seed_contracts(org, actors, project)
        if options["playtest"]:
            from qa.demo import seed_playtest
            seed_playtest(org, actors, project)
        self.stdout.write("Demo kayıtları hazır.")
