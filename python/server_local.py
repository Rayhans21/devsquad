"""Thin FastAPI adapter for running KPDK Terminal on a laptop (mock hardware mode)."""

import mimetypes
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

import service

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="KPDK Terminal Local Adapter")


class CheckinRequest(BaseModel):
    peserta_id: int
    sesi_id: int


class MinutesRequest(BaseModel):
    sesi_id: int = 1
    catatan: str = ""


class AskRequest(BaseModel):
    pertanyaan: str


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/bootstrap")
def api_bootstrap() -> dict:
    return service.bootstrap_data()


@app.post("/api/checkin")
def api_checkin(payload: CheckinRequest) -> dict:
    return service.checkin(payload.peserta_id, payload.sesi_id)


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


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
