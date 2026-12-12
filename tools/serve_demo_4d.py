"""Serve Release and QA using the existing isolated, seeded PostgreSQL demo."""
from serve_demo_4c import call_command, settings, verify_target

if __name__ == "__main__":
    verify_target()
    settings.SESSION_COOKIE_NAME = "studio_4d_session"
    settings.CSRF_COOKIE_NAME = "studio_4d_csrf"
    call_command("runserver","127.0.0.1:8004",use_reloader=False,insecure_serving=True)
