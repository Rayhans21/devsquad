"""SQLite database schema, seed data, and query helpers for KPDK Terminal."""

import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

WIB_TZ = timezone(timedelta(hours=7))

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "kpdk_riau.db"

RIAU_DISTRICTS = [
    "Pekanbaru",
    "Dumai",
    "Kampar",
    "Rokan Hulu",
    "Rokan Hilir",
    "Siak",
    "Pelalawan",
    "Indragiri Hulu",
    "Indragiri Hilir",
    "Bengkalis",
    "Kuantan Singingi",
    "Kepulauan Meranti",
]

DUMMY_SESSIONS = [
    (1, "Sesi 1: Kepemimpinan Dewan Kerja", "sesi_1_kepemimpinan.md", 1),
    (2, "Sesi 2: Manajemen Program Kerja", "sesi_2_manajemen_program.md", 2),
    (3, "Sesi 3: Administrasi & Evaluasi", "sesi_3_administrasi_evaluasi.md", 3),
]


def get_db_path() -> Path:
    """Return the configured SQLite database file path."""
    env_path = os.getenv("KPDK_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection with row factory enabled."""
    conn = sqlite3.connect(get_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def format_wib(utc_iso: str) -> str:
    """Convert a UTC ISO-8601 timestamp string to WIB (UTC+7) display string."""
    dt = datetime.fromisoformat(utc_iso)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(WIB_TZ).strftime("%Y-%m-%d %H:%M:%S WIB")


def init_db() -> None:
    """Create tables if missing and seed dummy participants and sessions."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS peserta (
                id INTEGER PRIMARY KEY,
                nama TEXT NOT NULL,
                kab_kota TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sesi (
                id INTEGER PRIMARY KEY,
                nama TEXT NOT NULL,
                materi_file TEXT NOT NULL,
                urutan INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS presensi (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                peserta_id INTEGER NOT NULL,
                sesi_id INTEGER NOT NULL,
                waktu_utc TEXT NOT NULL,
                UNIQUE(peserta_id, sesi_id),
                FOREIGN KEY(peserta_id) REFERENCES peserta(id),
                FOREIGN KEY(sesi_id) REFERENCES sesi(id)
            );

            CREATE TABLE IF NOT EXISTS catatan (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sesi_id INTEGER NOT NULL,
                isi TEXT NOT NULL,
                created_at_utc TEXT NOT NULL,
                FOREIGN KEY(sesi_id) REFERENCES sesi(id)
            );

            CREATE TABLE IF NOT EXISTS hasil_ai (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sesi_id INTEGER,
                jenis TEXT NOT NULL,
                prompt_ringkas TEXT NOT NULL,
                hasil_json TEXT NOT NULL,
                fallback INTEGER NOT NULL DEFAULT 0,
                created_at_utc TEXT NOT NULL
            );
            """
        )

        count_peserta = conn.execute("SELECT COUNT(*) FROM peserta").fetchone()[0]
        if count_peserta == 0:
            conn.executemany(
                "INSERT INTO peserta (id, nama, kab_kota) VALUES (?, ?, ?)",
                [
                    (idx, f"Peserta {idx:02d}", district)
                    for idx, district in enumerate(RIAU_DISTRICTS, start=1)
                ],
            )

        count_sesi = conn.execute("SELECT COUNT(*) FROM sesi").fetchone()[0]
        if count_sesi == 0:
            conn.executemany(
                "INSERT INTO sesi (id, nama, materi_file, urutan) VALUES (?, ?, ?, ?)",
                DUMMY_SESSIONS,
            )

        conn.commit()


def list_peserta() -> list[dict[str, Any]]:
    """Return all participants ordered by id."""
    with get_connection() as conn:
        rows = conn.execute("SELECT id, nama, kab_kota FROM peserta ORDER BY id").fetchall()
        return [dict(r) for r in rows]


def list_sesi() -> list[dict[str, Any]]:
    """Return all sessions ordered by urutan."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, nama, materi_file, urutan FROM sesi ORDER BY urutan"
        ).fetchall()
        return [dict(r) for r in rows]


def get_peserta(peserta_id: int) -> Optional[dict[str, Any]]:
    """Return a participant by id or None."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, nama, kab_kota FROM peserta WHERE id = ?", (peserta_id,)
        ).fetchone()
        return dict(row) if row else None


def get_sesi(sesi_id: int) -> Optional[dict[str, Any]]:
    """Return a session by id or None."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, nama, materi_file, urutan FROM sesi WHERE id = ?", (sesi_id,)
        ).fetchone()
        return dict(row) if row else None


def record_presensi(peserta_id: int, sesi_id: int) -> tuple[str, Optional[str]]:
    """Insert attendance record. Returns ('OK'|'DUP', waktu_utc)."""
    now_utc = utc_now_iso()
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT waktu_utc FROM presensi WHERE peserta_id = ? AND sesi_id = ?",
            (peserta_id, sesi_id),
        ).fetchone()
        if existing:
            return "DUP", existing["waktu_utc"]
        conn.execute(
            "INSERT INTO presensi (peserta_id, sesi_id, waktu_utc) VALUES (?, ?, ?)",
            (peserta_id, sesi_id, now_utc),
        )
        conn.commit()
        return "OK", now_utc


def get_summary_data(sesi_id: int) -> dict[str, Any]:
    """Return attendance summary and per-district breakdown for a session."""
    with get_connection() as conn:
        total_peserta = conn.execute("SELECT COUNT(*) FROM peserta").fetchone()[0]
        rows = conn.execute(
            """
            SELECT p.id AS peserta_id, p.nama, p.kab_kota, pr.waktu_utc
            FROM peserta p
            LEFT JOIN presensi pr
              ON p.id = pr.peserta_id AND pr.sesi_id = ?
            ORDER BY p.id
            """,
            (sesi_id,),
        ).fetchall()

        per_kab_kota = []
        hadir = 0
        for r in rows:
            is_present = r["waktu_utc"] is not None
            if is_present:
                hadir += 1
            per_kab_kota.append(
                {
                    "peserta_id": r["peserta_id"],
                    "nama": r["nama"],
                    "kab_kota": r["kab_kota"],
                    "hadir": is_present,
                    "waktu_wib": format_wib(r["waktu_utc"]) if is_present else None,
                }
            )
        return {
            "total": total_peserta,
            "hadir": hadir,
            "per_kab_kota": per_kab_kota,
        }


def add_catatan(sesi_id: int, isi: str) -> None:
    """Store a session note if non-empty."""
    clean = isi.strip()
    if not clean:
        return
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO catatan (sesi_id, isi, created_at_utc) VALUES (?, ?, ?)",
            (sesi_id, clean, utc_now_iso()),
        )
        conn.commit()


def list_catatan(sesi_id: int) -> list[dict[str, Any]]:
    """Return notes for a given session."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, isi, created_at_utc FROM catatan WHERE sesi_id = ? ORDER BY id DESC",
            (sesi_id,),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "isi": r["isi"],
                "waktu_wib": format_wib(r["created_at_utc"]),
            }
            for r in rows
        ]


def save_hasil_ai(
    sesi_id: Optional[int],
    jenis: str,
    prompt_ringkas: str,
    hasil_json: str,
    fallback: bool,
) -> None:
    """Persist AI result (or fallback result) to hasil_ai table."""
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO hasil_ai (sesi_id, jenis, prompt_ringkas, hasil_json, fallback, created_at_utc)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (sesi_id, jenis, prompt_ringkas[:200], hasil_json, 1 if fallback else 0, utc_now_iso()),
        )
        conn.commit()


def get_latest_hasil_ai(jenis: str, sesi_id: Optional[int] = None) -> Optional[dict[str, Any]]:
    """Return the most recent cached AI result for a given type and optional session."""
    with get_connection() as conn:
        if sesi_id is not None:
            row = conn.execute(
                """
                SELECT id, sesi_id, jenis, hasil_json, fallback, created_at_utc
                FROM hasil_ai
                WHERE jenis = ? AND sesi_id = ?
                ORDER BY id DESC LIMIT 1
                """,
                (jenis, sesi_id),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT id, sesi_id, jenis, hasil_json, fallback, created_at_utc
                FROM hasil_ai
                WHERE jenis = ?
                ORDER BY id DESC LIMIT 1
                """,
                (jenis,),
            ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "sesi_id": row["sesi_id"],
            "jenis": row["jenis"],
            "hasil_json": row["hasil_json"],
            "fallback": bool(row["fallback"]),
            "waktu_wib": format_wib(row["created_at_utc"]),
        }
