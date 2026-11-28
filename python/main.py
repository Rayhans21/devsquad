"""Thin Arduino App Lab WebUI adapter for running KPDK Terminal on Arduino UNO Q."""

from pathlib import Path
from typing import Any

from arduino.app_bricks.web_ui import WebUI  # VERIFY ON BOARD
from arduino.app_utils import App  # VERIFY ON BOARD

import service

STATIC_DIR = Path(__file__).resolve().parent / "static"

ui = WebUI(assets_dir_path=str(STATIC_DIR))  # VERIFY ON BOARD


def handle_bootstrap() -> dict[str, Any]:
    return service.bootstrap_data()


def handle_checkin(payload: dict[str, Any]) -> dict[str, Any]:  # VERIFY ON BOARD: confirm WebUI body param shape
    peserta_id = int(payload.get("peserta_id", 0))
    sesi_id = int(payload.get("sesi_id", 1))
    return service.checkin(peserta_id, sesi_id)


def handle_summary(sesi_id: int = 1) -> dict[str, Any]:  # VERIFY ON BOARD: confirm query param forwarding
    return service.summary(int(sesi_id))


def handle_led() -> dict[str, Any]:
    return service.led_state()


def handle_health() -> dict[str, Any]:
    return service.health()


def handle_generate_minutes(payload: dict[str, Any]) -> dict[str, Any]:  # VERIFY ON BOARD
    sesi_id = int(payload.get("sesi_id", 1))
    catatan = str(payload.get("catatan", ""))
    return service.minutes(sesi_id, catatan)


def handle_ask(payload: dict[str, Any]) -> dict[str, Any]:  # VERIFY ON BOARD
    pertanyaan = str(payload.get("pertanyaan", ""))
    return service.ask(pertanyaan)


def handle_download_material(filename: str) -> Any:  # VERIFY ON BOARD: confirm static/file download handling in WebUI
    path = service.get_material_path(filename)
    if not path:
        return {"error": "Berkas materi tidak ditemukan."}
    return {"filename": path.name, "content": path.read_text(encoding="utf-8")}


ui.expose_api("GET", "/api/bootstrap", handle_bootstrap)  # VERIFY ON BOARD
ui.expose_api("POST", "/api/checkin", handle_checkin)  # VERIFY ON BOARD
ui.expose_api("GET", "/api/summary", handle_summary)  # VERIFY ON BOARD
ui.expose_api("GET", "/api/led", handle_led)  # VERIFY ON BOARD
ui.expose_api("GET", "/api/health", handle_health)  # VERIFY ON BOARD
ui.expose_api("POST", "/api/generate-minutes", handle_generate_minutes)  # VERIFY ON BOARD
ui.expose_api("POST", "/api/ask", handle_ask)  # VERIFY ON BOARD
ui.expose_api("GET", "/api/materials/{filename}", handle_download_material)  # VERIFY ON BOARD

App.run()  # VERIFY ON BOARD
