"""Servidor local (FastAPI) para la app de escritorio stemSEP."""

from __future__ import annotations

import json
import os
import secrets
import time
import zipfile
from pathlib import Path
from typing import Literal

from fastapi import (
    Depends, FastAPI, File, Header, HTTPException, Query, UploadFile,
)
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import naming
import paths
import progress
import stemsep
from jobs import JobManager
import app_engine
import models

SESSION_TOKEN = os.environ.get("STEMSEP_TOKEN") or secrets.token_urlsafe(18)
WEB_DIR = paths.resource_dir() / "web"
TERMINAL = {"done", "error", "cancelled"}

app = FastAPI(title="stemSEP", docs_url=None, redoc_url=None)
manager = JobManager()


def require_token(
    token: str | None = Query(default=None),
    x_token: str | None = Header(default=None, alias="X-Token"),
) -> None:
    if token != SESSION_TOKEN and x_token != SESSION_TOKEN:
        raise HTTPException(status_code=401, detail="Token invalido")


class JobRequest(BaseModel):
    input_path: str
    output_dir: str
    mode: Literal["guitar", "full"] = "guitar"
    options: dict = Field(default_factory=dict)


class OpenFolderRequest(BaseModel):
    path: str


def _job_or_404(job_id: str):
    job = manager.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job no encontrado")
    return job


def _job_dict(job) -> dict:
    data = job.base_dict()
    data["queue_position"] = manager.position(job.id)
    if job.status == "running":
        data["progress"] = progress.snapshot()
    return data


@app.get("/")
def index():
    index_path = WEB_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=500, detail="UI no encontrada")
    html = index_path.read_text(encoding="utf-8").replace("%%TOKEN%%", SESSION_TOKEN)
    return HTMLResponse(html)


@app.get("/api/health")
def health():
    return {"ok": True, "version": "0.1.0"}


@app.get("/api/config", dependencies=[Depends(require_token)])
def config():
    defaults = stemsep.load_config(paths.config_path())
    model_info = {}
    for spec in models.list_models():
        ckpt = paths.models_dir() / spec.checkpoint
        model_info[spec.key] = {
            "engine": spec.engine,
            "model_type": spec.model_type,
            "instruments": list(spec.instruments),
            "note": spec.note,
            "downloaded": ckpt.exists(),
            "size_mb": round(ckpt.stat().st_size / 1024 / 1024) if ckpt.exists() else None,
        }
    return {
        "defaults": defaults,
        "presets": app_engine.PRESETS,
        "factors": app_engine._FACTORS,
        "models": model_info,
        "last_output_dir": str(paths.last_output_dir()),
        "default_output_dir": str(paths.default_output_dir()),
        "data_dir": str(paths.user_data_dir()),
    }


@app.get("/api/probe", dependencies=[Depends(require_token)])
def probe(path: str):
    import soundfile as sf

    p = Path(path).expanduser()
    if not p.exists():
        raise HTTPException(status_code=404, detail="Archivo inexistente")
    if p.suffix.lower() not in (".wav", ".mp3"):
        raise HTTPException(status_code=400, detail="Solo WAV o MP3")
    try:
        info = sf.info(str(p))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"No se pudo leer: {exc}") from exc
    return {
        "path": str(p),
        "name": p.name,
        "duration_s": float(info.duration),
        "samplerate": info.samplerate,
        "channels": info.channels,
        "format": info.format,
        "subtype": info.subtype,
    }


@app.post("/api/jobs", dependencies=[Depends(require_token)])
def create_job(request: JobRequest):
    try:
        stemsep.validate_input(request.input_path)
    except stemsep.StemsepError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    out_dir = Path(request.output_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    paths.set_last_output_dir(out_dir)
    job = manager.submit(
        input_path=request.input_path,
        output_dir=str(out_dir),
        mode=request.mode,
        options=request.options,
    )
    return JSONResponse(status_code=202, content={"job": _job_dict(job)})


@app.get("/api/jobs", dependencies=[Depends(require_token)])
def list_jobs():
    return {"jobs": [_job_dict(j) for j in manager.list()[:20]]}


@app.get("/api/jobs/{job_id}", dependencies=[Depends(require_token)])
def get_job(job_id: str):
    return _job_dict(_job_or_404(job_id))


@app.get("/api/jobs/{job_id}/events", dependencies=[Depends(require_token)])
def job_events(job_id: str):
    _job_or_404(job_id)

    def stream():
        last = None
        while True:
            job = manager.get(job_id)
            if job is None:
                yield "event: error\ndata: {\"detail\":\"job perdido\"}\n\n"
                return
            payload = json.dumps(_job_dict(job), ensure_ascii=False)
            if payload != last:
                yield f"data: {payload}\n\n"
                last = payload
            if job.status in TERMINAL:
                return
            time.sleep(0.5)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


@app.post("/api/jobs/{job_id}/cancel", dependencies=[Depends(require_token)])
def cancel_job(job_id: str):
    _job_or_404(job_id)
    return {"cancelled": manager.cancel(job_id)}


def _output_by_name(job, name: str) -> Path:
    if Path(name).name != name:
        raise HTTPException(status_code=400, detail="Nombre invalido")
    for item in (job.result or {}).get("outputs", []):
        if item["name"] == name:
            path = Path(item["path"])
            if path.exists():
                return path
    raise HTTPException(status_code=404, detail="Archivo no encontrado")


@app.get("/api/jobs/{job_id}/file/{name}", dependencies=[Depends(require_token)])
def get_file(job_id: str, name: str):
    job = _job_or_404(job_id)
    path = _output_by_name(job, name)
    media = "audio/wav" if path.suffix.lower() == ".wav" else "audio/mpeg"
    return FileResponse(path, media_type=media, filename=path.name)


@app.get("/api/jobs/{job_id}/zip", dependencies=[Depends(require_token)])
def get_zip(job_id: str):
    job = _job_or_404(job_id)
    outputs = (job.result or {}).get("outputs", [])
    if not outputs:
        raise HTTPException(status_code=404, detail="El job no tiene archivos")
    tmp_dir = paths.user_data_dir() / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    zip_path = tmp_dir / f"{job.id}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for item in outputs:
            path = Path(item["path"])
            if path.exists():
                zf.write(path, arcname=path.name)
    return FileResponse(zip_path, media_type="application/zip", filename=f"stemSEP_{job.id}.zip")


@app.post("/api/open-folder", dependencies=[Depends(require_token)])
def open_folder(request: OpenFolderRequest):
    path = Path(request.path).expanduser()
    if not path.exists() or not path.is_dir():
        raise HTTPException(status_code=400, detail="Carpeta inexistente")
    if os.name == "nt":
        os.startfile(str(path))  # type: ignore[attr-defined]
    return {"ok": True}


@app.post("/api/upload", dependencies=[Depends(require_token)])
async def upload(file: UploadFile = File(...)):
    suffix = Path(file.filename or "audio.wav").suffix.lower()
    if suffix not in (".wav", ".mp3"):
        raise HTTPException(status_code=400, detail="Solo WAV o MP3")
    tmp_dir = paths.user_data_dir() / "uploads"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    base = naming.sanitize_base(Path(file.filename or "audio").stem, 64)
    name = f"{secrets.token_hex(4)}_{base}{suffix}"
    dest = tmp_dir / name
    with open(dest, "wb") as out:
        while chunk := await file.read(1024 * 1024):
            out.write(chunk)
    return {"path": str(dest), "name": file.filename}


if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


def run(host: str = "127.0.0.1", port: int = 8765) -> None:
    import uvicorn

    uvicorn.run(app, host=host, port=port, log_level="warning")
