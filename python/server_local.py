"""Thin FastAPI adapter for running KPDK Terminal on a laptop (mock hardware mode)."""

import mimetypes
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import service

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="KPDK Terminal Local Adapter")


class CheckinRequest(BaseModel):
    sesi_id: int = 1
    nama: str = ""
    kab_kota: str = ""
    peserta_id: int | None = None


class MinutesRequest(BaseModel):
    sesi_id: int = 1
    catatan: str = ""


class AskRequest(BaseModel):
    pertanyaan: str


class UploadMaterialRequest(BaseModel):
    sesi_id: int
    filename: str
    content_base64: str
    token: str = ""


class IpHintRequest(BaseModel):
    host: str = ""
    port: str = ""


class LoginRequest(BaseModel):
    password: str = ""


class TokenRequest(BaseModel):
    token: str = ""


class DeleteRequest(BaseModel):
    token: str = ""
    table: str
    id: int


class ActiveSesiRequest(BaseModel):
    token: str = ""
    sesi_id: int


class ResetRequest(BaseModel):
    token: str = ""
    scope: str


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/bootstrap")
def api_bootstrap() -> dict:
    return service.bootstrap_data()


@app.post("/api/checkin")
def api_checkin(payload: CheckinRequest) -> dict:
    return service.checkin(
        peserta_id=payload.peserta_id,
        sesi_id=payload.sesi_id,
        nama=payload.nama,
        kab_kota=payload.kab_kota,
    )


@app.get("/api/summary")
def api_summary(sesi_id: int = Query(default=1)) -> dict:
    return service.summary(sesi_id)


@app.get("/api/led")
def api_led() -> dict:
    return service.led_state()


@app.get("/api/health")
def api_health() -> dict:
    return service.health()


@app.post("/api/generate-minutes")
def api_generate_minutes(payload: MinutesRequest) -> dict:
    return service.minutes(payload.sesi_id, payload.catatan)


@app.post("/api/ask")
def api_ask(payload: AskRequest) -> dict:
    return service.ask(payload.pertanyaan)


@app.post("/api/upload-material")
def api_upload_material(payload: UploadMaterialRequest) -> dict:
    return service.admin_upload_material(payload.token, payload.sesi_id, payload.filename, payload.content_base64)


@app.post("/api/ip-hint")
def api_ip_hint(payload: IpHintRequest) -> dict:
    return service.ip_hint(payload.host, payload.port)


@app.post("/api/show-ip")
def api_show_ip() -> dict:
    return service.show_ip()


@app.post("/api/admin/login")
def api_admin_login(payload: LoginRequest) -> dict:
    return service.admin_login(payload.password)


@app.post("/api/admin/logout")
def api_admin_logout(payload: TokenRequest) -> dict:
    return service.admin_logout(payload.token)


@app.post("/api/admin/db-view")
def api_db_view(payload: TokenRequest) -> dict:
    return service.admin_db_view(payload.token)


@app.post("/api/admin/delete")
def api_admin_delete(payload: DeleteRequest) -> dict:
    return service.admin_delete_row(payload.token, payload.table, payload.id)


@app.post("/api/admin/active-session")
def api_admin_active_session(payload: ActiveSesiRequest) -> dict:
    return service.admin_set_active_sesi(payload.token, payload.sesi_id)


@app.post("/api/admin/reset")
def api_admin_reset(payload: ResetRequest) -> dict:
    return service.admin_reset(payload.token, payload.scope)


@app.get("/api/materials/{filename}")
def api_download_material(filename: str) -> FileResponse:
    path = service.get_material_path(filename)
    if not path:
        raise HTTPException(status_code=404, detail="Berkas materi tidak ditemukan.")
    mime_type, _ = mimetypes.guess_type(path.name)
    return FileResponse(
        path,
        media_type=mime_type or "application/octet-stream",
        filename=path.name,
    )


# Berkas statis (mis. qrcode.min.js). Dipasang terakhir agar rute /api dan / tetap diprioritaskan.
app.mount("/", StaticFiles(directory=STATIC_DIR), name="static")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
