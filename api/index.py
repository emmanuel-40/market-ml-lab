"""Vercel Python entrypoint.

Vercel looks for `app` in this module. The FastAPI application itself lives in
app/main.py so the same code runs locally, in Docker, and on Vercel.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.main import app  # noqa: E402,F401
