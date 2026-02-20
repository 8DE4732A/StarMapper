"""FastAPI application: routes, task management, and background processing."""

import logging
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .solver import solve_image
from .processor import annotate_image

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
STATIC_DIR = BASE_DIR / "static"
UPLOAD_DIR.mkdir(exist_ok=True)

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB
ALLOWED_TYPES = {"image/jpeg", "image/png"}
CLEANUP_INTERVAL = 300  # 5 minutes
FILE_TTL = 3600  # 1 hour

# In-memory job store
jobs: dict[str, "JobState"] = {}
executor: ThreadPoolExecutor | None = None


@dataclass
class JobState:
    status: Literal["pending", "processing", "success", "failed"] = "pending"
    error_message: str = ""
    original_filename: str = ""
    result_filename: str = ""
    created_at: float = field(default_factory=time.time)


def _process_job(job_id: str, image_path: Path) -> None:
    """Background worker: solve image and annotate."""
    job = jobs.get(job_id)
    if not job:
        return

    job.status = "processing"
    logger.info("Processing job %s: %s", job_id, image_path.name)

    try:
        wcs_header = solve_image(image_path)
        if wcs_header is None:
            job.status = "failed"
            job.error_message = (
                "Plate solving failed. Make sure the image contains "
                "a recognizable star field and the API key is valid."
            )
            return

        output_path = annotate_image(image_path, wcs_header)
        job.result_filename = output_path.name
        job.status = "success"
        logger.info("Job %s completed successfully", job_id)

    except Exception as e:
        logger.exception("Job %s failed", job_id)
        job.status = "failed"
        job.error_message = str(e)


def _cleanup_old_files() -> None:
    """Remove upload files older than FILE_TTL."""
    now = time.time()
    for path in UPLOAD_DIR.iterdir():
        if path.name == ".gitkeep":
            continue
        try:
            if now - path.stat().st_mtime > FILE_TTL:
                path.unlink()
                logger.info("Cleaned up old file: %s", path.name)
        except OSError:
            pass

    # Also purge old job records
    expired = [
        jid for jid, j in jobs.items() if now - j.created_at > FILE_TTL
    ]
    for jid in expired:
        del jobs[jid]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage executor lifecycle and periodic cleanup."""
    global executor
    executor = ThreadPoolExecutor(max_workers=3)
    logger.info("StarMapper started — executor ready")

    import asyncio

    async def cleanup_loop():
        while True:
            await asyncio.sleep(CLEANUP_INTERVAL)
            _cleanup_old_files()

    cleanup_task = asyncio.create_task(cleanup_loop())

    yield

    cleanup_task.cancel()
    executor.shutdown(wait=False)
    logger.info("StarMapper shutting down")


app = FastAPI(title="StarMapper", lifespan=lifespan)

# Serve uploaded/annotated files
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")


@app.get("/", response_class=HTMLResponse)
async def index():
    """Serve the frontend page."""
    html_path = STATIC_DIR / "index.html"
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    """Accept an image upload and start processing."""
    # Validate content type
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file.content_type}. Use JPEG or PNG.",
        )

    # Read and validate size
    data = await file.read()
    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large ({len(data) // 1024 // 1024}MB). Maximum is 20MB.",
        )

    # Save file
    job_id = uuid.uuid4().hex[:12]
    suffix = Path(file.filename or "image.jpg").suffix
    saved_name = f"{job_id}{suffix}"
    saved_path = UPLOAD_DIR / saved_name

    saved_path.write_bytes(data)
    logger.info("Saved upload: %s (%d bytes)", saved_name, len(data))

    # Create job and submit to executor
    job = JobState(original_filename=saved_name)
    jobs[job_id] = job

    if executor:
        executor.submit(_process_job, job_id, saved_path)

    return JSONResponse({"job_id": job_id})


@app.get("/status/{job_id}")
async def status(job_id: str):
    """Return current job status."""
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return JSONResponse(
        {
            "job_id": job_id,
            "status": job.status,
            "error_message": job.error_message,
        }
    )


@app.get("/result/{job_id}")
async def result(job_id: str):
    """Return URLs for original and annotated images."""
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job.status != "success":
        raise HTTPException(
            status_code=400,
            detail=f"Job is not complete (status: {job.status})",
        )

    return JSONResponse(
        {
            "original_url": f"/uploads/{job.original_filename}",
            "annotated_url": f"/uploads/{job.result_filename}",
        }
    )
