"""
Upload endpoint — accepts multipart file or URL, validates, stores to S3,
enqueues Celery analysis task, returns job_id for polling.
"""
import hashlib
import mimetypes
from typing import Annotated, Optional

import structlog
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.main import limiter
from app.models.db import AnalysisJob
from app.schemas.analysis import AnalyzeUrlRequest, UploadResponse
from app.services.storage import StorageService
from app.tasks.analysis_task import run_analysis

logger = structlog.get_logger()
settings = get_settings()
router = APIRouter()

ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_FILE_MB = 20


@router.post("/image", response_model=UploadResponse, status_code=status.HTTP_202_ACCEPTED)
@limiter.limit(settings.rate_limit_upload)
async def upload_image(
    request: Request,
    file: UploadFile = File(...),
    platform_hint: Optional[str] = Form(None),
    turn: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
):
    """Accept a board image file, store it, and queue analysis."""
    # Validate MIME
    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported file type: {file.content_type}. Use JPEG, PNG or WebP.",
        )

    data = await file.read()
    if len(data) > MAX_FILE_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_FILE_MB}MB limit.")

    image_hash = hashlib.sha256(data).hexdigest()

    # Dedup: return existing result if same image already analysed
    from sqlalchemy import select
    existing = await db.execute(
        select(AnalysisJob)
        .where(AnalysisJob.image_hash == image_hash, AnalysisJob.status == "done")
        .limit(1)
    )
    existing_job = existing.scalar_one_or_none()
    if existing_job:
        return UploadResponse(
            job_id=existing_job.id,
            image_url=existing_job.image_url,
            status=existing_job.status,
            message="Duplicate image — returning cached result.",
        )

    # Upload to S3
    storage = StorageService()
    ext = mimetypes.guess_extension(file.content_type) or ".jpg"
    image_url = await storage.upload_bytes(data, f"uploads/{image_hash}{ext}", file.content_type)

    # Persist job record
    job = AnalysisJob(
        image_url=image_url,
        image_hash=image_hash,
        source_type="upload",
        platform_hint=platform_hint,
        status="queued",
    )
    db.add(job)
    await db.flush()
    job_id = job.id

    # Enqueue Celery task
    task = run_analysis.apply_async(
        kwargs={"job_id": job_id, "turn_hint": turn},
        queue="analysis",
        priority=5,
    )
    job.celery_task_id = task.id
    await db.commit()

    logger.info("job_queued", job_id=job_id, task_id=task.id)
    return UploadResponse(job_id=job_id, image_url=image_url)


@router.post("/url", response_model=UploadResponse, status_code=status.HTTP_202_ACCEPTED)
@limiter.limit(settings.rate_limit_upload)
async def upload_from_url(
    request: Request,
    payload: AnalyzeUrlRequest,
    db: AsyncSession = Depends(get_db),
):
    """Fetch a board image from URL, store it, and queue analysis."""
    import httpx

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(str(payload.url), follow_redirects=True)
            resp.raise_for_status()
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not fetch URL: {exc}")

    data = resp.content
    content_type = resp.headers.get("content-type", "image/jpeg").split(";")[0]
    if content_type not in ALLOWED_MIME:
        raise HTTPException(status_code=422, detail="URL does not point to a supported image.")

    image_hash = hashlib.sha256(data).hexdigest()
    storage = StorageService()
    ext = mimetypes.guess_extension(content_type) or ".jpg"
    image_url = await storage.upload_bytes(data, f"urls/{image_hash}{ext}", content_type)

    job = AnalysisJob(
        image_url=image_url,
        image_hash=image_hash,
        source_type="url",
        platform_hint=payload.platform_hint,
        status="queued",
    )
    db.add(job)
    await db.flush()
    job_id = job.id

    task = run_analysis.apply_async(
        kwargs={"job_id": job_id, "turn_hint": str(payload.turn) if payload.turn else None},
        queue="analysis",
    )
    job.celery_task_id = task.id
    await db.commit()

    return UploadResponse(job_id=job_id, image_url=image_url)
