"""Run integrations on the existing isolated demo; uses local Mailpit when configured."""
import os
from urllib.parse import urlsplit

from serve_demo_4c import call_command, settings, verify_target


if __name__ == "__main__":
    verify_target()
    use_mailpit = (
        os.getenv("PIKSEL_DEMO_MAILPIT", "").lower() in {"1", "true", "yes"}
        or (os.getenv("EMAIL_HOST") == "127.0.0.1" and str(os.getenv("EMAIL_PORT")) == "1025")
    )
    if use_mailpit:
        settings.NOTICE_EMAIL_ENABLED = True
        settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
        settings.ACCOUNT_EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
        settings.EMAIL_HOST = "127.0.0.1"
        settings.EMAIL_PORT = 1025
        settings.EMAIL_USE_TLS = False
    else:
        settings.NOTICE_EMAIL_ENABLED = False
    settings.SESSION_COOKIE_NAME = "studio_5_session"
    settings.CSRF_COOKIE_NAME = "studio_5_csrf"
    port = int(os.getenv("PIKSEL_DEMO_PORT", "8007"))
    public_origin = os.getenv("PIKSEL_PUBLIC_ORIGIN", "").strip().rstrip("/")
    if public_origin:
        settings.ACCOUNT_PUBLIC_ORIGIN = public_origin
        if public_origin not in settings.CSRF_TRUSTED_ORIGINS:
            settings.CSRF_TRUSTED_ORIGINS = [*settings.CSRF_TRUSTED_ORIGINS, public_origin]
        host = urlsplit(public_origin).hostname
        if host and host not in settings.ALLOWED_HOSTS:
            settings.ALLOWED_HOSTS = [*settings.ALLOWED_HOSTS, host]
    else:
        settings.ACCOUNT_PUBLIC_ORIGIN = f"http://127.0.0.1:{port}"
    if port != 8007:
        settings.SESSION_COOKIE_NAME = f"studio_demo_{port}_session"
        settings.CSRF_COOKIE_NAME = f"studio_demo_{port}_csrf"
    call_command("runserver", f"127.0.0.1:{port}", use_reloader=False, insecure_serving=True)
