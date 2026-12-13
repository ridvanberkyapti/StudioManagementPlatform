"""Run integrations on the existing isolated demo without external mail."""
import os

os.environ["NOTICE_EMAIL_ENABLED"] = "False"

from serve_demo_4c import call_command, settings, verify_target


if __name__ == "__main__":
    verify_target()
    settings.SESSION_COOKIE_NAME = "studio_5_session"
    settings.CSRF_COOKIE_NAME = "studio_5_csrf"
    call_command("runserver", "127.0.0.1:8007", use_reloader=False, insecure_serving=True)
