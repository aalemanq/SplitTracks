"""Loopback-only local workspace and one isolated separation worker."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import secrets
import subprocess
import sys
import threading
from urllib.parse import unquote
from uuid import uuid4
import zipfile

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from .media import DEMUXERS, MAX_FILE_BYTES, inspect_audio
from .models import BASELINE, verify_model_files

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "app-data"
MODEL = DATA / "models" / "htdemucs"
PORT = 4245
ORIGINS = {f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"}
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
TOKEN = secrets.token_urlsafe(32)
ACTIVE = {"uploading", "preparing", "separating", "exporting", "validating", "packaging", "cancelling"}
STAGES = {"preparing", "separating", "exporting", "validating", "packaging"}
LOCK = threading.RLock()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

@dataclass
class Job:
    id: str
    name: str
    directory: Path
    input: Path
    state: str = "uploading"
    duration: float | None = None
    error: str | None = None
    cancelled: threading.Event = field(default_factory=threading.Event)

    def shown(self):
        return {"id": self.id, "name": self.name, "state": self.state,
                "duration": self.duration, "error": self.error,
                "stems": list(BASELINE.stems) if self.state == "complete" else []}

JOBS: dict[str, Job] = {}

@app.middleware("http")
async def local_boundary(request: Request, call_next):
    if request.headers.get("host") not in HOSTS:
        return JSONResponse({"detail": "Local host only"}, status_code=403)
    origin = request.headers.get("origin")
    if origin and origin not in ORIGINS:
        return JSONResponse({"detail": "Local origin only"}, status_code=403)
    if request.method not in {"GET", "HEAD"} and not secrets.compare_digest(
        request.headers.get("x-splittracks-token", ""), TOKEN
    ):
        return JSONResponse({"detail": "Local session expired; reload the page"}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "media-src 'self' blob:; connect-src 'self'; img-src 'self' data:; "
        "object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    )
    return response

def job_for(job_id: str) -> Job:
    with LOCK:
        job = JOBS.get(job_id)
    if job is None:
        raise HTTPException(404, "Project not found")
    return job

def run_job(job: Job):
    try:
        job.duration = inspect_audio(job.input).duration
        if job.cancelled.is_set():
            raise InterruptedError()
        command = [sys.executable, "-u", "-m", "splittracks.web_worker",
                   str(job.input), str(job.directory), str(MODEL)]
        kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
        with (job.directory / "worker.log").open("w", encoding="utf-8") as log:
            with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  encoding="utf-8", errors="replace", cwd=ROOT, **kwargs) as process:
                assert process.stdout is not None
                for line in process.stdout:
                    log.write(line)
                    log.flush()
                    stage = line.strip()
                    if stage in STAGES:
                        with LOCK:
                            if not job.cancelled.is_set():
                                job.state = stage
                code = process.wait()
        with LOCK:
            if job.cancelled.is_set():
                job.state = "cancelled"
            elif code or not (job.directory / "result" / "manifest.json").is_file() or not (job.directory / "stems.zip").is_file():
                job.state = "failed"
                job.error = "Separation failed. See the local worker log for details."
            else:
                job.state = "complete"
    except InterruptedError:
        with LOCK:
            job.state = "cancelled"
    except (ValueError, FileNotFoundError) as error:
        with LOCK:
            job.state = "cancelled" if job.cancelled.is_set() else "failed"
            job.error = str(error)
    except Exception:
        with LOCK:
            job.state = "failed"
            job.error = "Could not start the local separation worker."

@app.get("/api/session")
def session():
    with LOCK:
        current = next(reversed(JOBS.values()), None) if JOBS else None
        return {"token": TOKEN, "device": "NVIDIA CUDA", "model": "HTDemucs · 4 stems",
                "active": current.shown() if current else None}

@app.post("/api/projects", status_code=202)
async def upload(request: Request):
    name = unquote(request.headers.get("x-filename", ""))
    suffix = Path(name).suffix.lower()
    if suffix not in DEMUXERS or len(name) > 250 or any(x in name for x in ("/", "\\", "\x00")):
        raise HTTPException(400, "Choose WAV, FLAC, MP3, M4A or MP4")
    try:
        length = int(request.headers.get("content-length", "-1"))
    except ValueError:
        raise HTTPException(400, "Invalid file size")
    if not 0 < length <= MAX_FILE_BYTES:
        raise HTTPException(413, "File size must be between 1 byte and 1 GB")
    try:
        verify_model_files(MODEL)
    except (ValueError, FileNotFoundError):
        raise HTTPException(503, "Verified local model is not ready")
    with LOCK:
        if any(job.state in ACTIVE for job in JOBS.values()):
            raise HTTPException(409, "Wait for the current project or cancel it")
        job_id = uuid4().hex
        directory = DATA / "projects" / job_id
        directory.mkdir(parents=True, exist_ok=False)
        job = Job(job_id, name, directory, directory / f"input{suffix}")
        JOBS[job_id] = job
    total = 0
    try:
        with job.input.open("xb") as file:
            async for chunk in request.stream():
                total += len(chunk)
                if job.cancelled.is_set():
                    raise InterruptedError()
                if total > length or total > MAX_FILE_BYTES:
                    raise ValueError("File exceeds declared size")
                file.write(chunk)
        if length != total:
            raise ValueError("Incomplete upload")
    except Exception:
        job.input.unlink(missing_ok=True)
        with LOCK:
            job.state = "cancelled" if job.cancelled.is_set() else "failed"
            job.error = "Incomplete local upload"
        raise HTTPException(400, "Incomplete local upload")
    with LOCK:
        job.state = "preparing"
    threading.Thread(target=run_job, args=(job,), daemon=True).start()
    return job.shown()

@app.get("/api/projects/{job_id}")
def status(job_id: str):
    with LOCK:
        return job_for(job_id).shown()

@app.post("/api/projects/{job_id}/cancel")
def cancel(job_id: str):
    with LOCK:
        job = job_for(job_id)
        if job.state in ACTIVE:
            job.cancelled.set()
            (job.directory / "cancel").touch()
            job.state = "cancelling"
        return job.shown()

@app.get("/api/projects/{job_id}/artifacts/{stem}")
def artifact(job_id: str, stem: str, download: bool = False):
    job = job_for(job_id)
    if job.state != "complete":
        raise HTTPException(409, "Stems are not complete")
    if stem == "zip":
        return FileResponse(job.directory / "stems.zip", media_type="application/zip", filename="splittracks-stems.zip")
    if stem not in BASELINE.stems:
        raise HTTPException(404, "Unknown stem")
    return FileResponse(job.directory / "result" / f"{stem}.wav", media_type="audio/wav",
                       filename=f"{stem}.wav" if download else None)

app.mount("/", StaticFiles(directory=ROOT / "frontend" / "dist", html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=PORT, access_log=False)
