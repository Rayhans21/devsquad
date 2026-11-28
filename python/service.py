"""Single source of business logic for KPDK Terminal."""

import base64
import hmac
import json
import os
import re
import secrets
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

import db
import gemini_client
import netinfo
from hardware import hardware

BASE_DIR = Path(__file__).resolve().parent
MATERIALS_DIR = BASE_DIR / "materials"
DOCS_DIR = BASE_DIR / "docs"
MATERI_PATH = DOCS_DIR / "materi_kpdk.txt"

load_dotenv(BASE_DIR.parent / ".env")
db.init_db()


def _get_min_percent() -> float:
    try:
        return float(os.getenv("MIN_ATTENDANCE_PERCENT", "75"))
    except ValueError:
        return 75.0


def _get_event_name() -> str:
    return os.getenv("EVENT_NAME", "KPDK Daerah Riau 2027")


def get_active_sesi_id() -> int:
    """Sesi yang ditampilkan di LED matrix dan jadi default check-in (disimpan di DB, tahan reboot)."""
    sesi_ids = [s["id"] for s in db.list_sesi()]
    try:
        saved = int(db.get_setting("sesi_aktif", "") or 0)
    except ValueError:
        saved = 0
    return saved if saved in sesi_ids else sesi_ids[0]


def _sync_hardware_counts_global() -> None:
    """Sinkronkan LED dengan kehadiran SESI AKTIF (bukan gabungan semua sesi)."""
    sesi_id = get_active_sesi_id()
    data = db.get_summary_data(sesi_id)
    sesi = db.get_sesi(sesi_id)
    hardware.update_attendance_counts(
        hadir=data["hadir"],
        total=data["total"],
        min_percent=_get_min_percent(),
        sesi_no=sesi["urutan"] if sesi else None,
    )


def _sync_hardware_counts(sesi_id: int) -> None:
    data = db.get_summary_data(sesi_id)
    hardware.update_attendance_counts(
        hadir=data["hadir"],
        total=data["total"],
        min_percent=_get_min_percent(),
    )


_sync_hardware_counts_global()


def bootstrap_data() -> dict[str, Any]:
    """Return initial data for UI dropdowns and cached AI results."""
    latest_minutes = db.get_latest_hasil_ai("minutes")
    latest_ask = db.get_latest_hasil_ai("ask")
    return {
        "event_name": _get_event_name(),
        "min_attendance_percent": _get_min_percent(),
        "cabang": db.RIAU_DISTRICTS,
        "peserta": db.list_peserta(),
        "sesi": db.list_sesi(),
        "sesi_aktif": get_active_sesi_id(),
        "cached_minutes": (
            {
                "data": json.loads(latest_minutes["hasil_json"]),
                "fallback": latest_minutes["fallback"],
                "waktu_wib": latest_minutes["waktu_wib"],
            }
            if latest_minutes
            else None
        ),
        "cached_ask": (
            {
                "data": json.loads(latest_ask["hasil_json"]),
                "fallback": latest_ask["fallback"],
                "waktu_wib": latest_ask["waktu_wib"],
            }
            if latest_ask
            else None
        ),
    }


def checkin(
    peserta_id: int | None = None,
    sesi_id: int = 1,
    nama: str = "",
    kab_kota: str = "",
) -> dict[str, Any]:
    """Process participant check-in by (nama + asal cabang) or peserta_id."""
    sesi = db.get_sesi(sesi_id)
    if not sesi:
        hardware.trigger_status("ERR")
        return {
            "status": "ERR",
            "message": "Sesi tidak ditemukan.",
            "peserta": None,
            "sesi": None,
            "waktu_wib": None,
            "download_url": None,
            "materi_file": None,
        }

    peserta = None
    clean_nama = (nama or "").strip()
    clean_cabang = (kab_kota or "").strip()
    if clean_nama or clean_cabang:
        if not clean_nama:
            hardware.trigger_status("ERR")
            return {
                "status": "ERR",
                "message": "Nama peserta wajib diisi.",
                "peserta": None,
                "sesi": None,
                "waktu_wib": None,
                "download_url": None,
                "materi_file": None,
            }
        if clean_cabang not in db.RIAU_DISTRICTS:
            hardware.trigger_status("ERR")
            return {
                "status": "ERR",
                "message": "Asal cabang tidak valid.",
                "peserta": None,
                "sesi": None,
                "waktu_wib": None,
                "download_url": None,
                "materi_file": None,
            }
        peserta = db.get_or_create_peserta(clean_nama, clean_cabang)
    elif peserta_id is not None:
        peserta = db.get_peserta(peserta_id)

    if not peserta:
        hardware.trigger_status("ERR")
        return {
            "status": "ERR",
            "message": "Peserta tidak ditemukan.",
            "peserta": None,
            "sesi": None,
            "waktu_wib": None,
            "download_url": None,
            "materi_file": None,
        }

    status, waktu_utc = db.record_presensi(peserta["id"], sesi_id)
    _sync_hardware_counts_global()
    hardware.trigger_status(status)

    msg = (
        f"Check-in berhasil: {peserta['nama']} ({peserta['kab_kota']})."
        if status == "OK"
        else f"Sudah check-in sebelumnya: {peserta['nama']} ({peserta['kab_kota']})."
    )
    return {
        "status": status,
        "message": msg,
        "peserta": peserta,
        "sesi": sesi,
        "waktu_wib": db.format_wib(waktu_utc) if waktu_utc else None,
        "download_url": f"/api/materials/{sesi['materi_file']}",
        "materi_file": sesi["materi_file"],
    }


def summary(sesi_id: int = 1) -> dict[str, Any]:
    """Return session attendance summary and threshold indicator."""
    sesi = db.get_sesi(sesi_id) or db.list_sesi()[0]
    actual_sesi_id = sesi["id"]
    data = db.get_summary_data(actual_sesi_id)
    hadir = data["hadir"]
    total = data["total"]
    persen = round((100.0 * hadir / total), 1) if total > 0 else 0.0
    min_pct = _get_min_percent()

    _sync_hardware_counts_global()  # LED mengikuti sesi aktif, bukan sesi yang sedang dilihat di dashboard

    return {
        "sesi": sesi,
        "hadir": hadir,
        "total": total,
        "persen": persen,
        "min_attendance_percent": min_pct,
        "ambang_label": f"Ambang contoh simulasi ({min_pct:.0f}%)",
        "tercapai": persen >= min_pct,
        "per_kab_kota": data["per_kab_kota"],
        "catatan": db.list_catatan(actual_sesi_id),
    }


def minutes(sesi_id: int = 1, catatan_baru: str = "") -> dict[str, Any]:
    """Save optional note and generate daily minutes/evaluation via Gemini or fallback."""
    sesi = db.get_sesi(sesi_id) or db.list_sesi()[0]
    actual_sesi_id = sesi["id"]

    if catatan_baru and catatan_baru.strip():
        db.add_catatan(actual_sesi_id, catatan_baru)

    sum_data = db.get_summary_data(actual_sesi_id)
    hadir = sum_data["hadir"]
    total = sum_data["total"]
    persen = round((100.0 * hadir / total), 1) if total > 0 else 0.0
    min_pct = _get_min_percent()

    hadir_districts = [r["kab_kota"] for r in sum_data["per_kab_kota"] if r["hadir"]]
    absen_districts = [r["kab_kota"] for r in sum_data["per_kab_kota"] if not r["hadir"]]
    catatan_list = [c["isi"] for c in db.list_catatan(actual_sesi_id)]

    result, is_fallback, offline_msg = gemini_client.generate_minutes(
        event_name=_get_event_name(),
        sesi_nama=sesi["nama"],
        hadir=hadir,
        total=total,
        persen=persen,
        min_percent=min_pct,
        hadir_districts=hadir_districts,
        absen_districts=absen_districts,
        catatan_list=catatan_list,
    )

    db.save_hasil_ai(
        sesi_id=actual_sesi_id,
        jenis="minutes",
        prompt_ringkas=f"{sesi['nama']} ({hadir}/{total})",
        hasil_json=json.dumps(result, ensure_ascii=False),
        fallback=is_fallback,
    )
    hardware.trigger_status("AI", duration_sec=3.0)

    return {
        "sesi": sesi,
        "hasil": result,
        "fallback": is_fallback,
        "message": offline_msg,
    }


def ask(pertanyaan: str) -> dict[str, Any]:
    """Answer a question strictly from materi_kpdk.txt via Gemini or fallback."""
    clean_q = (pertanyaan or "").strip()
    if not clean_q:
        return {
            "pertanyaan": "",
            "hasil": {
                "jawaban": "Silakan masukkan pertanyaan terlebih dahulu.",
                "bagian_dirujuk": [],
                "ditemukan": False,
            },
            "fallback": True,
            "message": "Pertanyaan kosong.",
        }

    materi_text = (
        MATERI_PATH.read_text(encoding="utf-8")
        if MATERI_PATH.exists()
        else "CONTOH, ganti dengan materi resmi\n(Berkas materi tidak ditemukan)"
    )

    result, is_fallback, offline_msg = gemini_client.ask_material(clean_q, materi_text)
    db.save_hasil_ai(
        sesi_id=None,
        jenis="ask",
        prompt_ringkas=clean_q,
        hasil_json=json.dumps(result, ensure_ascii=False),
        fallback=is_fallback,
    )
    hardware.trigger_status("AI", duration_sec=3.0)

    return {
        "pertanyaan": clean_q,
        "hasil": result,
        "fallback": is_fallback,
        "message": offline_msg,
    }


def health() -> dict[str, Any]:
    """Return system, hardware, and Gemini connectivity status."""
    return {
        "event_name": _get_event_name(),
        "hardware_mode": hardware.hardware_mode,
        "selected_model": gemini_client.get_selected_model(),
        "api_key_configured": gemini_client.has_api_key(),
        "online": gemini_client.check_online(),
        "gemini_last_error": gemini_client.get_last_error(),
        "board_ip": netinfo.get_board_ip(),
        "min_attendance_percent": _get_min_percent(),
    }


def led_state() -> dict[str, Any]:
    """Return current virtual/physical 8x13 LED matrix and RGB state."""
    return hardware.get_state()


def get_material_path(filename: str) -> Path | None:
    """Safely resolve a session material file inside python/materials/."""
    safe_name = Path(filename).name
    target = (MATERIALS_DIR / safe_name).resolve()
    if target.parent == MATERIALS_DIR.resolve() and target.is_file():
        return target
    return None


def upload_material(sesi_id: int, filename: str, content_base64: str) -> dict[str, Any]:
    """Save an uploaded PDF/MD material into python/materials/ and bind it to a session."""
    sesi = db.get_sesi(sesi_id)
    if not sesi:
        return {"ok": False, "message": "Sesi tidak ditemukan."}

    raw_name = Path(filename or "").name
    clean_name = re.sub(r"[^A-Za-z0-9._-]", "_", raw_name)
    ext = Path(clean_name).suffix.lower()
    if ext not in (".pdf", ".md"):
        return {"ok": False, "message": "Hanya berkas .pdf atau .md yang didukung."}

    try:
        raw_bytes = base64.b64decode(content_base64, validate=True)
    except Exception:
        return {"ok": False, "message": "Data berkas base64 tidak valid."}

    if len(raw_bytes) == 0:
        return {"ok": False, "message": "Berkas kosong."}
    if len(raw_bytes) > 10 * 1024 * 1024:
        return {"ok": False, "message": "Ukuran berkas maksimal 10 MB."}

    MATERIALS_DIR.mkdir(parents=True, exist_ok=True)
    target = (MATERIALS_DIR / clean_name).resolve()
    if target.parent != MATERIALS_DIR.resolve():
        return {"ok": False, "message": "Nama berkas tidak valid."}

    target.write_bytes(raw_bytes)
    db.update_sesi_material(sesi_id, clean_name)

    return {
        "ok": True,
        "message": f"Materi '{clean_name}' berhasil diunggah untuk {sesi['nama']}.",
        "sesi_id": sesi_id,
        "materi_file": clean_name,
        "size_bytes": len(raw_bytes),
    }


def db_view() -> dict[str, Any]:
    """Return SQLite database tables for the Database UI tab."""
    return {
        "db_path": str(db.get_db_path()),
        "tables": db.dump_all_tables(),
    }


# ── Admin auth (token sesi disimpan di memori; hilang saat app restart) ──────
TOKEN_TTL_SEC = 8 * 3600
MAX_FAILED_LOGINS = 5
LOCKOUT_SEC = 30
_admin_tokens: dict[str, float] = {}
_failed_logins = 0
_locked_until = 0.0


def _admin_password() -> str:
    return os.getenv("ADMIN_PASSWORD", "")


def admin_login(password: str) -> dict[str, Any]:
    """Verify the admin password and issue a session token."""
    global _failed_logins, _locked_until
    expected = _admin_password()
    if not expected:
        return {"ok": False, "message": "ADMIN_PASSWORD belum diatur di file .env pada board."}
    now = time.monotonic()
    if now < _locked_until:
        return {"ok": False, "message": f"Terlalu banyak percobaan. Coba lagi dalam {int(_locked_until - now) + 1} detik."}
    if not hmac.compare_digest(str(password).encode(), expected.encode()):
        _failed_logins += 1
        if _failed_logins >= MAX_FAILED_LOGINS:
            _failed_logins = 0
            _locked_until = now + LOCKOUT_SEC
        return {"ok": False, "message": "Kata sandi salah."}
    _failed_logins = 0
    token = secrets.token_urlsafe(32)
    _admin_tokens[token] = now + TOKEN_TTL_SEC
    return {"ok": True, "token": token, "message": "Login berhasil."}


def admin_logout(token: str) -> dict[str, Any]:
    _admin_tokens.pop(str(token), None)
    return {"ok": True}


def _check_token(token: str) -> bool:
    now = time.monotonic()
    for t in [t for t, exp in _admin_tokens.items() if exp < now]:
        del _admin_tokens[t]
    return str(token) in _admin_tokens


def _unauthorized() -> dict[str, Any]:
    return {"ok": False, "auth": False, "message": "Sesi admin berakhir. Silakan login lagi."}


def admin_db_view(token: str) -> dict[str, Any]:
    if not _check_token(token):
        return _unauthorized()
    return {"ok": True, **db_view()}


def admin_upload_material(token: str, sesi_id: int, filename: str, content_base64: str) -> dict[str, Any]:
    if not _check_token(token):
        return _unauthorized()
    return upload_material(sesi_id, filename, content_base64)


def admin_delete_row(token: str, table: str, row_id: int) -> dict[str, Any]:
    if not _check_token(token):
        return _unauthorized()
    try:
        n = db.delete_row(str(table), int(row_id))
    except ValueError as exc:
        return {"ok": False, "message": str(exc)}
    _sync_hardware_counts_global()
    return {"ok": n > 0, "deleted": n, "message": "Data dihapus." if n else "Data tidak ditemukan."}


def admin_reset(token: str, scope: str) -> dict[str, Any]:
    if not _check_token(token):
        return _unauthorized()
    try:
        deleted = db.reset_data(str(scope))
    except ValueError as exc:
        return {"ok": False, "message": str(exc)}
    _sync_hardware_counts_global()
    return {"ok": True, "deleted": deleted, "message": f"Reset selesai ({sum(deleted.values())} baris dihapus)."}


def ip_hint(host: str, port: str = "") -> dict[str, Any]:
    """Catat alamat yang dipakai browser untuk membuka UI (hanya IPv4 valid; nama host diabaikan)."""
    return {"ok": netinfo.set_hint(host, port), "ip": netinfo.get_board_ip()}


def show_ip() -> dict[str, Any]:
    """Tampilkan IP board sebagai teks berjalan di LED matrix."""
    return hardware.show_ip()


def admin_set_active_sesi(token: str, sesi_id: int) -> dict[str, Any]:
    if not _check_token(token):
        return _unauthorized()
    sesi = db.get_sesi(int(sesi_id))
    if not sesi:
        return {"ok": False, "message": "Sesi tidak ditemukan."}
    db.set_setting("sesi_aktif", str(sesi["id"]))
    _sync_hardware_counts_global()
    return {"ok": True, "sesi_aktif": sesi["id"], "message": f"Sesi aktif: {sesi['nama']}."}
