"""Local custom-format backup and restore to a newly provisioned, empty drill database."""
import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import sys

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ["LOCALAPPDATA"]) / "StudioManagementPlatform"
VAULT = HOME / "backups" / "daily"
BIN = HOME / "PostgreSQL" / "17" / "pgsql" / "bin"


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def protect(data, encrypt):
    buf = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(buf, ctypes.c_void_p))
    result = Blob()
    api = ctypes.windll.crypt32
    fn = api.CryptProtectData if encrypt else api.CryptUnprotectData
    if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise OSError("DPAPI işlemi başarısız.")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(result.data))


def run(program, args, env, data=None):
    result = subprocess.run([BIN / (program + ".exe"), *args], env=env, input=data,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(program + " başarısız.")
    return result.stdout


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("backup")
    restore = sub.add_parser("restore")
    restore.add_argument("archive", type=Path)
    restore.add_argument("target")
    restore.add_argument("--maintenance", action="store_true", help="Use the local maintenance role from PGUSER/PGPASSWORD.")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env", interpolate=False)
    env = os.environ.copy()
    env.update(PGHOST="127.0.0.1", PGPORT=os.getenv("POSTGRES_PORT", "5432"),
               PGUSER=os.environ["POSTGRES_USER"], PGPASSWORD=os.environ["POSTGRES_PASSWORD"],
               PGCONNECT_TIMEOUT="5")
    if args.action == "backup":
        data = run("pg_dump", ["-w","-Fc","-d","studio_management"], env)
        ciphertext = protect(data, True)
        recovered = protect(ciphertext, False)
        if sha256(data).digest() != sha256(recovered).digest():
            raise RuntimeError("Arşiv özeti uyuşmuyor.")
        run("pg_restore", ["-f","NUL"], env, recovered)
        name = datetime.now(timezone.utc).strftime("studio-%Y%m%dT%H%M%S%fZ.dump.dpapi")
        temp = (VAULT / name).with_suffix(".partial")
        with temp.open("xb") as f:
            f.write(ciphertext)
            f.flush()
            os.fsync(f.fileno())
        temp.rename(VAULT / name)
        print(name)
    else:
        if not re.fullmatch(r"studio_recovery_6b_[0-9a-f]{8}", args.target):
            raise ValueError("Ayrılmış kurtarma hedefi gerekli.")
        if args.archive.resolve().parent != VAULT.resolve() or args.archive.suffix != ".dpapi":
            raise ValueError("Korumalı yerel yedek dizininden bir arşiv seçin.")
        with psycopg.connect(host=env["PGHOST"], port=env["PGPORT"], user=env["PGUSER"],
                             password=env["PGPASSWORD"], dbname=args.target) as conn:
            if conn.execute("SELECT EXISTS(SELECT FROM pg_tables WHERE schemaname='public')").fetchone()[0]:
                raise ValueError("Kurtarma hedefi boş olmalı.")
        if args.maintenance:
            env.update(PGUSER=os.environ["PGUSER"], PGPASSWORD=os.environ["PGPASSWORD"])
        data = protect(args.archive.read_bytes(), False)
        run("pg_restore", ["-w","-1","--exit-on-error","-d",args.target], env, data)
        print("Kurtarma tamamlandı.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("Arşiv işlemi başarısız:", type(error).__name__, file=sys.stderr)
        sys.exit(1)
