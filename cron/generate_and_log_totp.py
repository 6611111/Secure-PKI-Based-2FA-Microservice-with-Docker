#!/usr/bin/env python3
"""Cron job executed every minute.

This script is import-path robust so it can be executed by cron regardless
of the current working directory. It reads /data/seed.txt (64-char hex),
generates a TOTP, and appends a UTC timestamped line to /cron/last_code.txt:

YYYY-MM-DD HH:MM:SS - 2FA Code: XXXXXX

Timestamps are in UTC. Uses LF line endings.
"""
import os
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

# Make the repo root (/opt/app inside the container) importable so imports like
# `from app.crypto_utils import ...` work when cron executes the script.
# If this script is at /opt/app/cron/generate_and_log_totp.py then parent is /opt/app.
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.crypto_utils import seed_hex_to_base32, totp_now

DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
CRON_DIR = Path(os.getenv("CRON_DIR", "/cron"))
SEED_PATH = DATA_DIR / "seed.txt"
OUT_PATH = CRON_DIR / "last_code.txt"


def main():
    try:
        if not SEED_PATH.exists():
            print(f"ERROR: seed not found at {SEED_PATH}", file=sys.stderr)
            return 1
        seed_hex = SEED_PATH.read_text().strip()
        if len(seed_hex) != 64:
            print("ERROR: seed format invalid", file=sys.stderr)
            return 1
        base32 = seed_hex_to_base32(seed_hex)
        code, _ = totp_now(base32)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        CRON_DIR.mkdir(parents=True, exist_ok=True)
        # append code line; keep file ownership/permissions simple
        with open(OUT_PATH, "a", newline="\n") as f:
            f.write(f"{now} - 2FA Code: {code}\n")
        try:
            OUT_PATH.chmod(0o644)
        except Exception:
            pass
        return 0
    except Exception:
        print("ERROR in cron job:", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())