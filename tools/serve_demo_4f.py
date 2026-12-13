"""Run the Common UI against the isolated local demo."""
from serve_demo_4c import call_command, settings, verify_target

if __name__ == "__main__":
    verify_target()
    settings.SESSION_COOKIE_NAME = "studio_4f_session"
    settings.CSRF_COOKIE_NAME = "studio_4f_csrf"
    call_command("runserver","127.0.0.1:8006",use_reloader=False,insecure_serving=True)
