from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection


class Command(BaseCommand):
    help = "PostgreSQL bağlantısını salt okunur bir sorguyla sınar."

    def handle(self, *args, **options):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_database(), current_setting('server_version')")
                database, version = cursor.fetchone()
        except DatabaseError as error:
            raise CommandError(f"PostgreSQL bağlantısı başarısız. {error}") from error

        self.stdout.write(self.style.SUCCESS(f"PostgreSQL {version} · {database}"))
