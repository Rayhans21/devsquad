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
    raw_pid = payload.get("peserta_id")
    peserta_id = int(raw_pid) if raw_pid is not None else None
    sesi_id = int(payload.get("sesi_id", 1))
    nama = str(payload.get("nama", ""))
    kab_kota = str(payload.get("kab_kota", ""))
    return service.checkin(peserta_id=peserta_id, sesi_id=sesi_id, nama=nama, kab_kota=kab_kota)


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


def handle_upload_material(payload: dict[str, Any]) -> dict[str, Any]:  # VERIFY ON BOARD
    sesi_id = int(payload.get("sesi_id", 1))
    filename = str(payload.get("filename", ""))
    content_base64 = str(payload.get("content_base64", ""))
    return service.admin_upload_material(str(payload.get("token", "")), sesi_id, filename, content_base64)


def handle_ip_hint(payload: dict[str, Any]) -> dict[str, Any]:  # VERIFY ON BOARD
    return service.ip_hint(str(payload.get("host", "")), str(payload.get("port", "")))


def handle_show_ip(payload: dict[str, Any] | None = None) -> dict[str, Any]:  # VERIFY ON BOARD
    return service.show_ip()


def handle_admin_active_session(payload: dict[str, Any]) -> dict[str, Any]:  # VERIFY ON BOARD
    return service.admin_set_active_sesi(str(payload.get("token", "")), int(payload.get("sesi_id", 0)))


def handle_admin_login(payload: dict[str, Any]) -> dict[str, Any]:  # VERIFY ON BOARD
    return service.admin_login(str(payload.get("password", "")))


def handle_admin_logout(payload: dict[str, Any]) -> dict[str, Any]:  # VERIFY ON BOARD
    return service.admin_logout(str(payload.get("token", "")))


def handle_db_view(payload: dict[str, Any]) -> dict[str, Any]:  # VERIFY ON BOARD
    return service.admin_db_view(str(payload.get("token", "")))


def handle_admin_delete(payload: dict[str, Any]) -> dict[str, Any]:  # VERIFY ON BOARD
    return service.admin_delete_row(
        str(payload.get("token", "")), str(payload.get("table", "")), int(payload.get("id", 0))
    )


def handle_admin_reset(payload: dict[str, Any]) -> dict[str, Any]:  # VERIFY ON BOARD
    return service.admin_reset(str(payload.get("token", "")), str(payload.get("scope", "")))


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
ui.expose_api("POST", "/api/upload-material", handle_upload_material)  # VERIFY ON BOARD
ui.expose_api("POST", "/api/ip-hint", handle_ip_hint)  # VERIFY ON BOARD
ui.expose_api("POST", "/api/show-ip", handle_show_ip)  # VERIFY ON BOARD
ui.expose_api("POST", "/api/admin/active-session", handle_admin_active_session)  # VERIFY ON BOARD
ui.expose_api("POST", "/api/admin/login", handle_admin_login)  # VERIFY ON BOARD
ui.expose_api("POST", "/api/admin/logout", handle_admin_logout)  # VERIFY ON BOARD
ui.expose_api("POST", "/api/admin/db-view", handle_db_view)  # VERIFY ON BOARD
ui.expose_api("POST", "/api/admin/delete", handle_admin_delete)  # VERIFY ON BOARD
ui.expose_api("POST", "/api/admin/reset", handle_admin_reset)  # VERIFY ON BOARD
ui.expose_api("GET", "/api/materials/{filename}", handle_download_material)  # VERIFY ON BOARD

App.run()  # VERIFY ON BOARD
