"""Imports the two REAL app modules (backend-zakera/app.py, tts-service/app.py) on top of fake_fastapi."""
import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
import fake_fastapi  # noqa: E402

fake_fastapi.install()


def load(dirname: str, alias: str, env: dict | None = None):
    for k, v in (env or {}).items():
        os.environ[k] = v
    d = str(ROOT / dirname)
    sys.path.insert(0, d)
    spec = importlib.util.spec_from_file_location(alias, ROOT / dirname / "app.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    sys.path.remove(d)
    return m
