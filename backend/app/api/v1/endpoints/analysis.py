"""
Analysis endpoint — poll job status and retrieve full results.
"""
import structlog
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.main import limiter
from app.core.config import get_settings
from app.models.db import AnalysisJob
from app.schemas.analysis import AnalysisResult, JobStatus, BoundingBox, PieceDetectionResult, BoardCorners, CandidateMove, Threat

logger = structlog.get_logger()
settings = get_settings()
router = APIRouter()


def _serialize_job(job: AnalysisJob) -> AnalysisResult:
    """Map ORM job → Pydantic response schema."""
    detections = []
    for d in job.detections:
        detections.append(PieceDetectionResult(
            square=d.square,
            piece_type=d.piece_type,
            confidence=d.confidence,
            bbox=BoundingBox(x=d.bbox_x, y=d.bbox_y, w=d.bbox_w, h=d.bbox_h),
        ))

    corners = None
    if job.board_corners:
        c = job.board_corners
        corners = BoardCorners(tl=c["tl"], tr=c["tr"], br=c["br"], bl=c["bl"])

    candidates = [CandidateMove(**m) for m in (job.candidate_moves or [])]
    threats = [Threat(**t) for t in (job.threats or [])]

    return AnalysisResult(
        job_id=job.id,
        status=job.status,
        created_at=job.created_at,
        processing_ms=job.processing_ms,
        board_detected=job.board_detected,
        board_corners=corners,
        perspective_corrected_url=job.perspective_corrected_url,
        orientation=job.orientation,
        fen=job.fen,
        turn=job.turn,
        castling_rights=job.castling_rights,
        piece_confidence=job.piece_confidence,
        detections=detections,
        best_move_uci=job.best_move_uci,
        best_move_san=job.best_move_san,
        evaluation_cp=job.evaluation_cp,
        evaluation_mate=job.evaluation_mate,
        depth_reached=job.depth_reached,
        candidate_moves=candidates,
        threats=threats,
        error_message=job.error_message,
    )


@router.get("/{job_id}/status", response_model=JobStatus)
async def get_job_status(job_id: str, db: AsyncSession = Depends(get_db)):
    """Lightweight status check — no heavy fields."""
    result = await db.execute(
        select(AnalysisJob.id, AnalysisJob.status).where(AnalysisJob.id == job_id)
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Job not found.")

    status_map = {"queued": 10, "processing": 50, "done": 100, "failed": 0}
    return JobStatus(
        job_id=row.id,
        status=row.status,
        progress_pct=status_map.get(row.status, 0),
    )


@router.get("/{job_id}", response_model=AnalysisResult)
@limiter.limit(settings.rate_limit_analysis)
async def get_analysis(
    request: Request,
    job_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Full analysis result including all detection data and engine output."""
    result = await db.execute(
        select(AnalysisJob)
        .where(AnalysisJob.id == job_id)
        .options(selectinload(AnalysisJob.detections))
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    if job.status not in ("done", "failed"):
        raise HTTPException(
            status_code=202,
            detail=f"Analysis in progress. Status: {job.status}",
            headers={"Retry-After": "2"},
        )

    return _serialize_job(job)
