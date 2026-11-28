"""Google Gemini API client with model fallback, connectivity check, and offline templates."""

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any, Optional

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

OFFLINE_MESSAGE = "Offline: hasil dibuat tanpa Gemini. Sambungkan internet lalu coba lagi."
DEFAULT_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
]

_online_cache: dict[str, Any] = {"checked_at": 0.0, "online": False}
_selected_model_name: Optional[str] = None
_last_error: Optional[str] = None  # alasan kegagalan Gemini terakhir (untuk UI/diagnosis)
_FATAL_MARKERS = ("api key", "api_key", "permission_denied", "unauthenticated", "401", "403")


def get_last_error() -> Optional[str]:
    return _last_error


def _fallback_message() -> str:
    """Pesan jujur: bedakan offline sungguhan dari galat Gemini."""
    if _last_error:
        return f"Gemini gagal ({_last_error}). Memakai jawaban cadangan."
    return OFFLINE_MESSAGE


class TindakLanjutItem(BaseModel):
    tugas: str = Field(description="Action item description")
    penanggung_jawab: str = Field(description="Person or role responsible")
    tenggat: Optional[str] = Field(default=None, description="Deadline or null")


class MinutesSchema(BaseModel):
    ringkasan: str
    keputusan: list[str]
    tindak_lanjut: list[TindakLanjutItem]
    evaluasi: str
    pesan_singkat: str


class AskSchema(BaseModel):
    jawaban: str
    bagian_dirujuk: list[str]
    ditemukan: bool


def get_candidate_models() -> list[str]:
    """Return ordered list of Gemini models to try."""
    env_model = os.getenv("GEMINI_MODEL", "").strip()
    models: list[str] = []
    if env_model:
        models.append(env_model)
    for m in DEFAULT_MODELS:
        if m not in models:
            models.append(m)
    return models


def get_selected_model() -> str:
    """Return currently selected model or first candidate."""
    if _selected_model_name:
        return _selected_model_name
    return get_candidate_models()[0]


def has_api_key() -> bool:
    """Check whether GEMINI_API_KEY is configured and non-empty."""
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def check_online(force: bool = False) -> bool:
    """HEAD generativelanguage.googleapis.com with 2s timeout and 10s cache."""
    now = time.monotonic()
    if not force and (now - _online_cache["checked_at"]) < 10.0:
        return bool(_online_cache["online"])

    is_online = False
    try:
        req = urllib.request.Request(
            "https://generativelanguage.googleapis.com",
            method="HEAD",
        )
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            is_online = resp.status < 500
    except urllib.error.HTTPError as err:
        # Server is reachable even if root path returns 404/405
        is_online = err.code < 500
    except Exception:
        is_online = False

    _online_cache["checked_at"] = now
    _online_cache["online"] = is_online
    return is_online


def _call_gemini_json(prompt: str, schema: type[BaseModel]) -> Optional[dict[str, Any]]:
    """Try candidate models in sequence with 20s timeout and 1 retry."""
    global _selected_model_name, _last_error

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        _last_error = "GEMINI_API_KEY kosong di .env"
        return None
    if not check_online():
        _last_error = None  # benar-benar offline -> pakai pesan offline biasa
        return None
    _last_error = None

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=20000),
    )

    for model_name in get_candidate_models():
        for attempt in range(2):  # 1 initial + 1 retry
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=schema,
                        temperature=0.2,
                    ),
                )
                if response.text:
                    parsed = json.loads(response.text)
                    _selected_model_name = model_name
                    _last_error = None
                    return parsed
                _last_error = f"{model_name}: respons kosong"
            except Exception as exc:
                detail = " ".join(str(exc).split())[:240]
                _last_error = f"{model_name}: {type(exc).__name__}: {detail}"
                print(f"[gemini] {_last_error}", flush=True)
                if any(m in detail.lower() for m in _FATAL_MARKERS):
                    return None  # kunci/izin salah: model lain tidak akan membantu
                if attempt == 0:
                    time.sleep(0.3)
                continue
    return None


def _fallback_minutes(
    event_name: str,
    sesi_nama: str,
    hadir: int,
    total: int,
    persen: float,
    min_percent: float,
    hadir_districts: list[str],
    absen_districts: list[str],
    catatan_list: list[str],
) -> dict[str, Any]:
    """Build deterministic template-based minutes when offline or Gemini unavailable."""
    status_ambang = (
        f"mencapai ambang simulasi ({min_percent:.0f}%)"
        if persen >= min_percent
        else f"belum mencapai ambang simulasi ({min_percent:.0f}%)"
    )
    notes_summary = (
        "; ".join(catatan_list[:3])
        if catatan_list
        else "Belum ada catatan tambahan yang diinput panitia."
    )
    return {
        "ringkasan": (
            f"Rekap {sesi_nama} pada {event_name} mencatat {hadir} dari {total} peserta "
            f"({persen:.1f}%), {status_ambang}. Catatan sesi: {notes_summary}"
        ),
        "keputusan": [
            f"Mengesahkan daftar hadir sementara {sesi_nama} ({hadir}/{total} utusan DKC).",
            "Melanjutkan distribusi bahan sesi kepada peserta yang telah check-in.",
        ],
        "tindak_lanjut": [
            {
                "tugas": (
                    f"Konfirmasi kehadiran DKC yang belum tercatat: {', '.join(absen_districts)}"
                    if absen_districts
                    else "Seluruh utusan DKC telah tercatat hadir."
                ),
                "penanggung_jawab": "Sekretariat / Panitia Presensi",
                "tenggat": "Sebelum sesi berikutnya",
            },
            {
                "tugas": "Finalisasi notulen resmi setelah koneksi internet tersedia.",
                "penanggung_jawab": "Tim Perumus DKD Riau",
                "tenggat": None,
            },
        ],
        "evaluasi": (
            f"Partisipasi tercatat dari {len(hadir_districts)} kabupaten/kota. "
            f"Mode cadangan aktif karena koneksi Gemini tidak tersedia."
        ),
        "pesan_singkat": (
            f"[{sesi_nama}] Hadir {hadir}/{total} ({persen:.1f}%). "
            f"Ambang {min_percent:.0f}%: {'TERCAPAI' if persen >= min_percent else 'BELUM'}."
        ),
    }


def generate_minutes(
    event_name: str,
    sesi_nama: str,
    hadir: int,
    total: int,
    persen: float,
    min_percent: float,
    hadir_districts: list[str],
    absen_districts: list[str],
    catatan_list: list[str],
) -> tuple[dict[str, Any], bool, Optional[str]]:
    """Generate structured session minutes via Gemini or offline fallback."""
    catatan_text = "\n".join(f"- {c}" for c in catatan_list) if catatan_list else "- (tidak ada catatan)"
    prompt = (
        f"Anda adalah sekretaris kegiatan '{event_name}' (Gerakan Pramuka Riau, data simulasi).\n"
        f"Susun notulen & evaluasi harian berbahasa Indonesia yang ringkas, formal, dan akurat "
        f"hanya berdasarkan data berikut:\n"
        f"- Sesi: {sesi_nama}\n"
        f"- Kehadiran: {hadir}/{total} peserta ({persen:.1f}%), ambang contoh {min_percent:.0f}%\n"
        f"- DKC Hadir: {', '.join(hadir_districts) if hadir_districts else 'Belum ada'}\n"
        f"- DKC Belum Hadir: {', '.join(absen_districts) if absen_districts else 'Tidak ada'}\n"
        f"- Catatan Panitia:\n{catatan_text}\n"
    )

    ai_result = _call_gemini_json(prompt, MinutesSchema)
    if ai_result is not None:
        return ai_result, False, None

    fallback_result = _fallback_minutes(
        event_name=event_name,
        sesi_nama=sesi_nama,
        hadir=hadir,
        total=total,
        persen=persen,
        min_percent=min_percent,
        hadir_districts=hadir_districts,
        absen_districts=absen_districts,
        catatan_list=catatan_list,
    )
    return fallback_result, True, _fallback_message()


def ask_material(pertanyaan: str, materi_text: str) -> tuple[dict[str, Any], bool, Optional[str]]:
    """Answer a question strictly using materi_kpdk.txt or return offline fallback."""
    prompt = (
        "Anda adalah asisten materi KPDK Daerah Riau.\n"
        "Jawablah pertanyaan HANYA berdasarkan dokumen materi di bawah ini.\n"
        "ATURAN WAJIB:\n"
        "1. Setiap jawaban WAJIB menyebut nama/nomor bagian yang dirujuk di field 'bagian_dirujuk'.\n"
        "2. Jika informasi TIDAK ada di dokumen, set 'ditemukan' = false dan tolak menjawab "
        "dengan sopan pada field 'jawaban'.\n\n"
        f"=== DOKUMEN MATERI ===\n{materi_text}\n=== AKHIR DOKUMEN ===\n\n"
        f"Pertanyaan: {pertanyaan}"
    )

    ai_result = _call_gemini_json(prompt, AskSchema)
    if ai_result is not None:
        return ai_result, False, None

    fallback_result = {
        "jawaban": (
            f"{_fallback_message()} "
            "Sebagai rujukan sementara, silakan periksa langsung bagian bernomor (1-5) "
            "pada berkas materi KPDK yang tersedia."
        ),
        "bagian_dirujuk": ["Mode Cadangan (Dokumen Lokal)"],
        "ditemukan": False,
    }
    return fallback_result, True, _fallback_message()
