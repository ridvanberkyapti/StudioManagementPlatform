from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from django.db import connections
from django.test import SimpleTestCase

from common.models import IdempotencyRecord, Notification
from common.services import execute_once
from core.models import Membership, Organization, User


class ConcurrentRequestTests(SimpleTestCase):
    # Real commits on independent connections; clean only this test's private rows.
    databases = {"default"}

    def test_concurrent_requests_commit_one_operation(self):
        org = Organization.objects.create(name="Concurrency test", base_currency="TRY", timezone="UTC")
        self.addCleanup(org.delete)
        user = User.objects.create_user(f"{uuid4()}@example.invalid", "Test")
        self.addCleanup(user.delete)
        actor = Membership.objects.create(organization=org, user=user, role="member")
        self.addCleanup(actor.delete)
        self.addCleanup(IdempotencyRecord.objects.filter(actor_member=actor).delete)
        self.addCleanup(Notification.objects.filter(recipient_member=actor).delete)
        start = Barrier(2, timeout=10)

        def request():
            def operation():
                notification = Notification.objects.create(
                    organization=org, recipient_member=actor, event_key=str(uuid4()),
                    message="Test", target_path="/",
                )
                return {"id": str(notification.pk)}

            try:
                start.wait()
                return execute_once(actor=actor, action="notify", request_id="same",
                                    payload={"event": "test"}, operation=operation)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(request) for _ in range(2)]
            first, second = [future.result(timeout=20) for future in futures]
        self.assertEqual(first, second)
        self.assertEqual(Notification.objects.filter(recipient_member=actor).count(), 1)
        self.assertEqual(IdempotencyRecord.objects.filter(actor_member=actor).count(), 1)
