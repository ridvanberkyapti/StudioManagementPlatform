"""Run integrations on the existing isolated demo without external mail."""
import os

os.environ["NOTICE_EMAIL_ENABLED"] = "False"

from serve_demo_4c import call_command, settings, verify_target


if __name__ == "__main__":
    verify_target()
    settings.SESSION_COOKIE_NAME = "studio_5_session"
    settings.CSRF_COOKIE_NAME = "studio_5_csrf"
    port = int(os.getenv("PIKSEL_DEMO_PORT","8007"))
    settings.ACCOUNT_PUBLIC_ORIGIN = f"http://127.0.0.1:{port}"
    if port != 8007:
        settings.SESSION_COOKIE_NAME = f"studio_demo_{port}_session"
        settings.CSRF_COOKIE_NAME = f"studio_demo_{port}_csrf"
    call_command("runserver", f"127.0.0.1:{port}", use_reloader=False, insecure_serving=True)
