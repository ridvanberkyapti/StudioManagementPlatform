"""HTTPS (port 443) Django email backend for cloud hosts that block outbound SMTP (e.g. Render Free)."""
import email.utils
import logging

import requests
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

log = logging.getLogger(__name__)
HTTP_TIMEOUT = 12


def _parse_sender(raw: str) -> tuple[str, str]:
    name, addr = email.utils.parseaddr(raw or "")
    return (name or "Piksel"), (addr or "piksel@example.invalid")


class HttpEmailBackend(BaseEmailBackend):
    """Send Django EmailMessages over HTTPS via Brevo or Resend APIs (zero extra dependencies)."""

    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        brevo_key = getattr(settings, "BREVO_API_KEY", "").strip()
        resend_key = getattr(settings, "RESEND_API_KEY", "").strip()
        if not brevo_key and not resend_key:
            log.warning("HttpEmailBackend etkin ancak BREVO_API_KEY veya RESEND_API_KEY tanımlı değil.")
            return 0

        sent = 0
        for msg in email_messages:
            recipients = [r for r in (msg.to or []) if r]
            if not recipients:
                continue
            try:
                if brevo_key:
                    ok = self._send_brevo(brevo_key, msg, recipients)
                else:
                    ok = self._send_resend(resend_key, msg, recipients)
                if ok:
                    sent += 1
            except Exception as exc:
                log.warning("HTTPS e-posta gönderimi başarısız (%s).", type(exc).__name__)
                if not self.fail_silently:
                    raise
        return sent

    def _send_brevo(self, api_key: str, msg, recipients: list[str]) -> bool:
        sender_name, sender_addr = _parse_sender(msg.from_email or settings.DEFAULT_FROM_EMAIL)
        payload = {
            "sender": {"name": sender_name, "email": sender_addr},
            "to": [{"email": addr} for addr in recipients],
            "subject": msg.subject or "Piksel Bildirimi",
            "textContent": msg.body or "",
        }
        resp = requests.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={"api-key": api_key, "Content-Type": "application/json", "Accept": "application/json"},
            json=payload,
            timeout=HTTP_TIMEOUT,
        )
        if resp.status_code >= 400:
            log.warning("Brevo API hata kodu: %s", resp.status_code)
            if not self.fail_silently:
                raise RuntimeError(f"Brevo API HTTP {resp.status_code}")
            return False
        return True

    def _send_resend(self, api_key: str, msg, recipients: list[str]) -> bool:
        sender = msg.from_email or settings.DEFAULT_FROM_EMAIL
        payload = {
            "from": sender,
            "to": recipients,
            "subject": msg.subject or "Piksel Bildirimi",
            "text": msg.body or "",
        }
        resp = requests.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=HTTP_TIMEOUT,
        )
        if resp.status_code >= 400:
            log.warning("Resend API hata kodu: %s", resp.status_code)
            if not self.fail_silently:
                raise RuntimeError(f"Resend API HTTP {resp.status_code}")
            return False
        return True
