from secrets import token_urlsafe
from time import time
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.test import Client, TestCase, override_settings
from django.urls import reverse
from joserfc import jwt
from joserfc.jwk import RSAKey

from core.models import Membership, Organization, User
from .google import ISSUER, google_client
from .models import GoogleIdentity


@override_settings(GOOGLE_CLIENT_ID="test-client", GOOGLE_CLIENT_SECRET="test-only",
                   GOOGLE_CALLBACK_URL="http://localhost/giris/google/donus/")
class GoogleFlowTests(TestCase):
    def setUp(self):
        self.password = token_urlsafe(24)
        self.user = User.objects.create_user("player@example.invalid", "Örnek", self.password)
        self.key = RSAKey.generate_key(2048)
        self.provider = google_client()
        self.provider.server_metadata.update(_loaded_at=time(), issuer=ISSUER,
            authorization_endpoint=ISSUER + "/test/authorize", id_token_signing_alg_values_supported=["RS256"],
            jwks={"keys": [self.key.as_dict(private=False)]})
        self.enterContext(patch("integrations.google.google_client", return_value=self.provider))

    def start(self, link=False):
        data = {"mode": "link", "password": self.password} if link else {}
        response = self.client.post(reverse("google_start"), data)
        self.assertEqual(response.status_code, 302)
        query = parse_qs(urlsplit(response.url).query)
        self.assertEqual(query["code_challenge_method"], ["S256"])
        return {key: values[0] for key, values in query.items()}

    def finish(self, query, *, signing_key=None, **changes):
        claims = {"iss": ISSUER, "aud": "test-client", "sub": "local-subject", "email": self.user.email,
                  "iat": int(time()), "exp": int(time()) + 300, "email_verified": True, "nonce": query["nonce"]}
        token = jwt.encode({"alg": "RS256"}, {**claims, **changes}, signing_key or self.key)
        with patch.object(self.provider, "fetch_access_token", return_value={"id_token": token, "access_token": "local"}) as exchange:
            response = self.client.get(reverse("google_callback"), {"state": query["state"], "code": "local"})
            self.assertIn("code_verifier", exchange.call_args.kwargs)
        return response

    def test_verified_binding_login_preserves_roles(self):
        org = Organization.objects.create(name="Örnek", base_currency="TRY", timezone="UTC")
        member = Membership.objects.create(user=self.user, organization=org, role="member", active=False)
        self.assertEqual(self.finish(self.start()).status_code, 403)
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(reverse("google_start"), {"mode": "link", "password":"incorrect"}).status_code, 403)
        query = self.start(True)
        self.assertRedirects(self.finish(query), reverse("settings"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("google_callback"), {"state": query["state"]}).status_code, 403)
        self.client.logout()
        self.assertRedirects(self.finish(self.start()), reverse("dashboard"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("report_center")).status_code, 403)
        member.refresh_from_db()
        self.assertFalse(member.active)
        self.assertEqual(member.role, "member")
        self.assertEqual(Membership.objects.count(), 1)

    def test_claims_and_signature(self):
        self.client.force_login(self.user)
        for change in [{"nonce":"incorrect"}, {"iss":"https://example.invalid"}, {"aud":"other","azp":"test-client"},
                       {"exp":int(time())-500}, {"email_verified":False}, {"email":"other@example.invalid"},
                       {"signing_key":RSAKey.generate_key(2048)}]:
            with self.subTest(fields=list(change)):
                self.assertEqual(self.finish(self.start(True), **change).status_code, 403)
        self.assertFalse(GoogleIdentity.objects.exists())

    def test_disabled_csrf_state_and_inactive_user(self):
        with override_settings(GOOGLE_CLIENT_SECRET=""):
            self.assertNotContains(self.client.get("/"), "Google ile giriş yap")
            self.assertEqual(self.client.post(reverse("google_start")).status_code, 404)
        self.assertEqual(Client(enforce_csrf_checks=True).post(reverse("google_start")).status_code, 403)
        self.start()
        self.assertEqual(self.client.get(reverse("google_callback"), {"state":"unknown"}).status_code, 403)
        GoogleIdentity.objects.create(user=self.user, subject="local-subject")
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        self.assertEqual(self.finish(self.start()).status_code, 403)
