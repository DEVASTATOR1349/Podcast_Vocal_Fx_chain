from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .audio import process
from .presets import ENVIRONMENTS, PRESETS

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
JOBS = ROOT / "data" / "jobs"
JOBS.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Voice Sample Studio", version="0.1.0")


@app.get("/api/presets")
def presets():
    return {"presets": PRESETS, "environments": ENVIRONMENTS}


@app.post("/api/process")
def process_audio(
    file: UploadFile = File(...),
    preset: str = Form(...),
    environment: str = Form(...),
    strength: float = Form(0.7),
):
    if preset not in PRESETS or environment not in ENVIRONMENTS:
        raise HTTPException(400, "Неизвестный пресет или окружение")
    if not 0 <= strength <= 1:
        raise HTTPException(400, "Интенсивность должна быть от 0 до 1")
    job_id = uuid.uuid4().hex
    job_dir = JOBS / job_id
    job_dir.mkdir()
    suffix = Path(file.filename or "input.wav").suffix or ".wav"
    input_path = job_dir / f"original{suffix}"
    output_path = job_dir / "processed.wav"
    report_path = job_dir / "report.json"
    with input_path.open("wb") as destination:
        shutil.copyfileobj(file.file, destination)
    try:
        report = process(input_path, output_path, report_path, preset, environment, strength)
    except Exception as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(422, f"Не удалось обработать аудио: {exc}") from exc
    return {
        "job_id": job_id,
        "original_url": f"/api/jobs/{job_id}/original",
        "processed_url": f"/api/jobs/{job_id}/processed",
        "report_url": f"/api/jobs/{job_id}/report",
        "report": report,
    }


def _job_file(job_id: str, kind: str) -> Path:
    if not job_id.isalnum():
        raise HTTPException(404)
    job_dir = JOBS / job_id
    if kind == "processed":
        path = job_dir / "processed.wav"
    elif kind == "report":
        path = job_dir / "report.json"
    else:
        matches = list(job_dir.glob("original.*")) if job_dir.exists() else []
        path = matches[0] if matches else job_dir / "missing"
    if not path.is_file():
        raise HTTPException(404)
    return path


@app.get("/api/jobs/{job_id}/{kind}")
def artifact(job_id: str, kind: str):
    if kind not in {"original", "processed", "report"}:
        raise HTTPException(404)
    path = _job_file(job_id, kind)
    return FileResponse(path, filename=path.name)


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")

