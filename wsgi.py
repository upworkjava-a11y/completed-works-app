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

os.environ.setdefault("SECRET_KEY", "change-me-on-pythonanywhere")

from a2wsgi import ASGIMiddleware

from app.db import init_db
from app.main import app as asgi_app

# Create tables at import time so the ASGI lifespan/startup is minimal on PA.
init_db()

# wait_time caps how long PA Reload waits for ASGI lifespan startup.
# Without it, the worker can hang and PA shows "took a long time to reload".
application = ASGIMiddleware(asgi_app, wait_time=5.0)
