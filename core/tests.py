import uuid

from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils.timezone import is_aware

from core.models import Organization


class HomeTests(SimpleTestCase):
    def test_home_renders_without_database(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Oyun Stüdyosu Yönetim Platformu")
        self.assertTemplateUsed(response, "base.html")


class FoundationTests(TestCase):
    def test_uuid_user_can_authenticate_with_different_email_case(self):
        user = get_user_model().objects.create_user("Ada@example.test", "Ada Test", "example-pass")
        self.assertIsInstance(user.pk, uuid.UUID)
        self.assertNotEqual(user.password, "example-pass")
        self.assertEqual(authenticate(username="ADA@example.test", password="example-pass"), user)

    def test_postgres_rejects_duplicate_email_even_on_bulk_insert(self):
        users = get_user_model().objects
        users.create_user("Ada@example.test", "Ada Test")
        with self.assertRaises(IntegrityError), transaction.atomic():
            users.bulk_create([get_user_model()(email="ADA@example.test", full_name="Test")])

    def test_organization_timestamps_survive_a_round_trip(self):
        org = Organization.objects.create(name="Test", base_currency="TRY", timezone="Europe/Istanbul")
        created = org.created_at
        org.name = "Test Stüdyosu"
        org.save()
        org.refresh_from_db()
        self.assertIsInstance(org.pk, uuid.UUID)
        self.assertTrue(is_aware(org.updated_at))
        self.assertEqual(org.created_at, created)
        self.assertGreaterEqual(org.updated_at, created)
