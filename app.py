"""Entrypoint Vercel untuk KPDK Terminal.

Vercel mencari aplikasi FastAPI di app.py pada root repo. Kode aplikasi ada di
folder python/ dan memakai import datar (import service, import db), jadi folder
itu ditambahkan ke sys.path sebelum server_local diimpor.

Di Vercel hanya /tmp yang bisa ditulisi, dan isinya tidak permanen: database
SQLite di sana bisa hilang saat instance berganti. Cocok untuk demo, bukan untuk
menyimpan presensi sungguhan.
"""

import os
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent / "python"
sys.path.insert(0, str(APP_DIR))

if os.getenv("VERCEL"):
    os.environ.setdefault("KPDK_DB_PATH", "/tmp/kpdk_riau.db")

from server_local import app  # noqa: E402,F401
