"""Run the Assets and CRM UI on the isolated development demo."""
from serve_demo_4c import call_command, settings, verify_target

if __name__ == "__main__":
    verify_target()
    settings.SESSION_COOKIE_NAME = "studio_4e_session"
    settings.CSRF_COOKIE_NAME = "studio_4e_csrf"
    call_command("runserver", "127.0.0.1:8005", use_reloader=False, insecure_serving=True)
