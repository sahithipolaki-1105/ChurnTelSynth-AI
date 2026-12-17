"""
Vercel Python Serverless Function entrypoint for ChurnTelSynth AI.
Adds backend/ to sys.path so app.main package-relative imports resolve cleanly.
"""

from pathlib import Path
import sys

_BACKEND_DIR = str(Path(__file__).resolve().parent.parent / "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from app.main import app  # noqa: E402, F401
