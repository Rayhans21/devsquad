"""Single source of business logic for KPDK Terminal."""

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

import db
import gemini_client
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


def _sync_hardware_counts(sesi_id: int) -> None:
    data = db.get_summary_data(sesi_id)
    hardware.update_attendance_counts(
        hadir=data["hadir"],
        total=data["total"],
        min_percent=_get_min_percent(),
    )


_sync_hardware_counts(1)


def bootstrap_data() -> dict[str, Any]:
    """Return initial data for UI dropdowns and cached AI results."""
    latest_minutes = db.get_latest_hasil_ai("minutes")
    latest_ask = db.get_latest_hasil_ai("ask")
    return {
        "event_name": _get_event_name(),
        "min_attendance_percent": _get_min_percent(),
        "peserta": db.list_peserta(),
        "sesi": db.list_sesi(),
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


def checkin(peserta_id: int, sesi_id: int) -> dict[str, Any]:
    """Process participant check-in for a session."""
    peserta = db.get_peserta(peserta_id)
    sesi = db.get_sesi(sesi_id)
    if not peserta or not sesi:
        hardware.trigger_status("ERR")
        return {
            "status": "ERR",
            "message": "Peserta atau sesi tidak ditemukan.",
            "peserta": None,
            "sesi": None,
            "waktu_wib": None,
            "download_url": None,
            "materi_file": None,
        }

    status, waktu_utc = db.record_presensi(peserta_id, sesi_id)
    _sync_hardware_counts(sesi_id)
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

    hardware.update_attendance_counts(hadir=hadir, total=total, min_percent=min_pct)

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
