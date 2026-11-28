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
    "Indragiri Hulu",
    "Indragiri Hilir",
    "Kampar",
    "Bengkalis",
    "Dumai",
    "Pekanbaru",
    "Kuantan Singingi",
    "Rokan Hulu",
    "Siak",
    "Rokan Hilir",
    "Pelalawan",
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

            CREATE TABLE IF NOT EXISTS pengaturan (
                kunci TEXT PRIMARY KEY,
                nilai TEXT NOT NULL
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
            # Start with empty peserta table; participants register via Nama + Asal Cabang on check-in
            pass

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


def count_unique_branches_present() -> int:
    """Count distinct RIAU_DISTRICTS branches with at least one check-in across all sessions."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT p.kab_kota FROM presensi pr JOIN peserta p ON p.id = pr.peserta_id"
        ).fetchall()
        return sum(1 for r in rows if r["kab_kota"] in RIAU_DISTRICTS)


def get_or_create_peserta(nama: str, kab_kota: str) -> dict[str, Any]:
    """Find participant by (case-insensitive nama, kab_kota) or create a new row."""
    clean_nama = nama.strip()
    clean_cabang = kab_kota.strip()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, nama, kab_kota FROM peserta WHERE LOWER(nama) = LOWER(?) AND kab_kota = ?",
            (clean_nama, clean_cabang),
        ).fetchone()
        if row:
            return dict(row)
        cur = conn.execute(
            "INSERT INTO peserta (nama, kab_kota) VALUES (?, ?)",
            (clean_nama, clean_cabang),
        )
        conn.commit()
        return {"id": cur.lastrowid, "nama": clean_nama, "kab_kota": clean_cabang}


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
    """Return attendance summary across the 12 Riau branches for a session."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT p.id AS peserta_id, p.nama, p.kab_kota, pr.waktu_utc
            FROM presensi pr
            JOIN peserta p ON p.id = pr.peserta_id
            WHERE pr.sesi_id = ?
            ORDER BY pr.id ASC
            """,
            (sesi_id,),
        ).fetchall()

        by_branch: dict[str, list[sqlite3.Row]] = {d: [] for d in RIAU_DISTRICTS}
        for r in rows:
            if r["kab_kota"] in by_branch:
                by_branch[r["kab_kota"]].append(r)

        per_kab_kota = []
        hadir_cabang = 0
        for idx, district in enumerate(RIAU_DISTRICTS, start=1):
            branch_rows = by_branch[district]
            is_present = len(branch_rows) > 0
            if is_present:
                hadir_cabang += 1
            names = ", ".join(r["nama"] for r in branch_rows) if is_present else "-"
            latest_wib = format_wib(branch_rows[-1]["waktu_utc"]) if is_present else None
            per_kab_kota.append(
                {
                    "no": idx,
                    "nama": names,
                    "kab_kota": district,
                    "hadir": is_present,
                    "jumlah_peserta": len(branch_rows),
                    "waktu_wib": latest_wib,
                }
            )
        return {
            "total": len(RIAU_DISTRICTS),
            "hadir": hadir_cabang,
            "total_checkins": len(rows),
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


def update_sesi_material(sesi_id: int, materi_file: str) -> bool:
    """Update the downloadable material filename for a session."""
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE sesi SET materi_file = ? WHERE id = ?",
            (materi_file, sesi_id),
        )
        conn.commit()
        return cur.rowcount > 0


def dump_all_tables() -> dict[str, list[dict[str, Any]]]:
    """Return all SQLite tables formatted for the Database UI tab."""
    with get_connection() as conn:
        peserta_rows = [
            dict(r)
            for r in conn.execute("SELECT id, nama, kab_kota FROM peserta ORDER BY id").fetchall()
        ]
        sesi_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT id, nama, materi_file, urutan FROM sesi ORDER BY urutan"
            ).fetchall()
        ]
        presensi_rows = [
            {
                "id": r["id"],
                "peserta": f"{r['nama']} ({r['kab_kota']})",
                "sesi": r["sesi_nama"],
                "waktu_wib": format_wib(r["waktu_utc"]),
            }
            for r in conn.execute(
                """
                SELECT pr.id, p.nama, p.kab_kota, s.nama AS sesi_nama, pr.waktu_utc
                FROM presensi pr
                JOIN peserta p ON p.id = pr.peserta_id
                JOIN sesi s ON s.id = pr.sesi_id
                ORDER BY pr.id DESC
                """
            ).fetchall()
        ]
        catatan_rows = [
            {
                "id": r["id"],
                "sesi_id": r["sesi_id"],
                "isi": r["isi"],
                "waktu_wib": format_wib(r["created_at_utc"]),
            }
            for r in conn.execute(
                "SELECT id, sesi_id, isi, created_at_utc FROM catatan ORDER BY id DESC"
            ).fetchall()
        ]
        hasil_ai_rows = [
            {
                "id": r["id"],
                "sesi_id": r["sesi_id"],
                "jenis": r["jenis"],
                "prompt_ringkas": r["prompt_ringkas"],
                "fallback": bool(r["fallback"]),
                "waktu_wib": format_wib(r["created_at_utc"]),
            }
            for r in conn.execute(
                """
                SELECT id, sesi_id, jenis, prompt_ringkas, fallback, created_at_utc
                FROM hasil_ai
                ORDER BY id DESC
                LIMIT 20
                """
            ).fetchall()
        ]
        return {
            "peserta": peserta_rows,
            "sesi": sesi_rows,
            "presensi": presensi_rows,
            "catatan": catatan_rows,
            "hasil_ai": hasil_ai_rows,
        }


DELETABLE_TABLES = ("presensi", "peserta", "catatan", "hasil_ai")


def delete_row(table: str, row_id: int) -> int:
    """Delete one row from a whitelisted table. Deleting a peserta also removes their presensi."""
    if table not in DELETABLE_TABLES:
        raise ValueError("Tabel tidak boleh dihapus.")
    with get_connection() as conn:
        if table == "peserta":
            conn.execute("DELETE FROM presensi WHERE peserta_id = ?", (row_id,))
        cur = conn.execute(f"DELETE FROM {table} WHERE id = ?", (row_id,))  # table is whitelisted above
        conn.commit()
        return cur.rowcount


def reset_data(scope: str) -> dict[str, int]:
    """Clear data. 'presensi' clears attendance only; 'all' clears every data table except sesi."""
    if scope == "presensi":
        tables = ["presensi"]
    elif scope == "all":
        tables = ["presensi", "peserta", "catatan", "hasil_ai"]
    else:
        raise ValueError("Cakupan reset tidak valid.")
    deleted: dict[str, int] = {}
    with get_connection() as conn:
        for t in tables:
            deleted[t] = conn.execute(f"DELETE FROM {t}").rowcount  # fixed names above
        conn.commit()
    return deleted


def get_setting(key: str, default: Optional[str] = None) -> Optional[str]:
    with get_connection() as conn:
        row = conn.execute("SELECT nilai FROM pengaturan WHERE kunci = ?", (key,)).fetchone()
        return row["nilai"] if row else default


def set_setting(key: str, value: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO pengaturan (kunci, nilai) VALUES (?, ?) "
            "ON CONFLICT(kunci) DO UPDATE SET nilai = excluded.nilai",
            (key, value),
        )
        conn.commit()
