"""Run Completed Works web app (Python — no Node required)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import uvicorn

from app.db import init_db


def main():
    init_db()
    # Seed if empty
    from app.db import get_db

    with get_db() as conn:
        n = conn.execute("SELECT COUNT(*) AS c FROM periods").fetchone()["c"]
    if n == 0:
        from scripts.seed_from_excel import seed

        seed()

    print("Completed Works — Ipoteka bank OTP Group")
    print("Local:   http://127.0.0.1:8000/")
    print("LAN:     http://0.0.0.0:8000/  (use your PC IP, e.g. http://192.168.x.x:8000/)")
    print("Admin:   /admin/login  (admin / admin123)")
    # 0.0.0.0 = reachable from other devices on the same network via your IP
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    main()
