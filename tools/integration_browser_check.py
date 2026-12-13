"""Verify the demo preview and report downloads without committing the import."""
import json
import subprocess

from serve_demo_4c import CREDENTIALS, ROOT, demo_id, dotenv_values, verify_target


if __name__ == "__main__":
    verify_target()
    values = dotenv_values(CREDENTIALS, interpolate=False)
    inputs = {"project": str(demo_id("project")),
              "accounts": {"admin": [values["ADMIN_EMAIL"], values["ADMIN_PASSWORD"]]}}
    subprocess.run(["node", str(ROOT / "tools/integration_browser_check.cjs")],
                   input=json.dumps(inputs), text=True, encoding="utf8", check=True)
    print("Chrome: firma önizlemesi, JSON ve XLSX indirme doğrulandı.")
