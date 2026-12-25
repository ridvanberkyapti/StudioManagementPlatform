"""CLI wrapper to import an AI-packaged Game Pack (.zip or directory) into Piksel."""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

from core.models import Membership, Organization
from integrations.game_pack import import_game_pack_dir, import_game_pack_zip


def main():
    parser = argparse.ArgumentParser(description="Piksel Oyun Paketi (.zip / klasör) İçe Aktarıcı")
    parser.add_argument("source", help="oyun_paketi.json içeren .zip dosyası veya klasör yolu")
    parser.add_argument("--org", default="Magna Mater Studio", help="Hedef organizasyon adı")
    parser.add_argument("--all-allowed", action="store_true", help="Tüm varlıkları İzinli (allowed) olarak işaretle")
    args = parser.parse_args()

    org = Organization.objects.get(name=args.org)
    admin = Membership.objects.select_related("user").filter(
        organization=org, role="admin", active=True, user__is_active=True
    ).order_by("id").first()
    if not admin:
        raise SystemExit("Hedef organizasyonda etkin yönetici bulunamadı.")

    src = Path(args.source)
    if src.is_file() and src.suffix.lower() == ".zip":
        with src.open("rb") as fh:
            summary = import_game_pack_zip(admin.user, org.pk, fh, mark_all_allowed=args.all_allowed)
    elif src.is_dir():
        summary = import_game_pack_dir(admin.user, org.pk, src, mark_all_allowed=args.all_allowed)
    else:
        raise SystemExit(f"Geçersiz kaynak yolu: {src}")

    print("Oyun paketi başarıyla aktarıldı:")
    for k, v in summary.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
