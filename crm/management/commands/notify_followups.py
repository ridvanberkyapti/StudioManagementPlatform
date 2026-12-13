from zoneinfo import ZoneInfo
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone
from common.models import Notification
from common.services import notification_target
from core.models import Organization
from crm.models import Opportunity
from crm.services import INACTIVE


def deliver_due(org_id, today):
    due = Opportunity.objects.filter(organization_id=org_id, next_followup_on__lte=today,
        owner_member__active=True, owner_member__user__is_active=True,
        owner_member__role__in=("admin","sales")).exclude(stage__in=INACTIVE)
    for pk in due.values_list("pk",flat=True).iterator():
        with transaction.atomic():
            row = due.select_for_update(of=("self",)).filter(pk=pk).first()
            if row:
                Notification.objects.get_or_create(organization_id=org_id, recipient_member_id=row.owner_member_id,
                    event_key=f"crm.followup:{row.pk}:{row.next_followup_on.isoformat()}",
                    defaults={"message":"Satış fırsatının takip tarihi geldi.", **notification_target(org_id)})


class Command(BaseCommand):
    help = "Etkin sahipler için organizasyonun yerel gününe göre vadesi gelen takipleri bildirir."

    def add_arguments(self, parser):
        parser.add_argument("--expected-database", help="İş başlamadan gerçek bağlantı hedefini doğrular.")

    def handle(self,*args,**options):
        if expected := options.get("expected_database"):
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_database()")
                if cursor.fetchone()[0] != expected:
                    raise CommandError("Bağlantı hedefi beklenen veritabanıyla eşleşmiyor.")
        for org in Organization.objects.only("id","timezone").iterator():
            today = timezone.localdate(timezone=ZoneInfo(org.timezone))
            transaction.on_commit(lambda org_id=org.pk, day=today: deliver_due(org_id, day))
