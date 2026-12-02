"""
WSGI entry for PythonAnywhere classic Web app (free tier friendly).

PythonAnywhere Web tab → WSGI configuration file → point to this file.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Visible in Web → Server log (Error log stays empty if the worker hangs before requests).
print(f"[cw] wsgi loading from {ROOT}", file=sys.stderr, flush=True)

os.environ.setdefault("SECRET_KEY", "change-me-on-pythonanywhere")

from a2wsgi import ASGIMiddleware

from app.db import init_db
from app.main import app as asgi_app

init_db()
print("[cw] db ready", file=sys.stderr, flush=True)

# Short wait_time: do not block PA Reload on ASGI lifespan.
application = ASGIMiddleware(asgi_app, wait_time=0.1)
print("[cw] application ready", file=sys.stderr, flush=True)
