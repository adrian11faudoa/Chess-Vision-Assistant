"""
Celery task: full image analysis pipeline.

Executed by a Celery worker (separate process from the API).
Can run on GPU-equipped machines independently.
"""
import time
from typing import Optional

import httpx
import structlog
from celery import Celery
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.cv.pipeline import ChessVisionPipeline
from app.services.stockfish_service import StockfishService
from app.services.storage import StorageService

logger = structlog.get_logger()
settings = get_settings()

# ── Celery app ────────────────────────────────────────────────────
celery_app = Celery(
    "chess_vision",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "app.tasks.analysis_task.run_analysis": {"queue": "analysis"},
    },
    task_soft_time_limit=120,   # 2 minutes
    task_time_limit=180,
)

# ── Sync DB session for Celery (separate from async FastAPI session) ──
_sync_engine = create_engine(
    settings.database_url.replace("+asyncpg", ""),
    pool_pre_ping=True,
)

# ── Pipeline singletons (process-level caching) ───────────────────
_pipeline: Optional[ChessVisionPipeline] = None
_engine_service: Optional[StockfishService] = None


def _get_pipeline() -> ChessVisionPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = ChessVisionPipeline()
    return _pipeline


def _get_engine() -> StockfishService:
    global _engine_service
    if _engine_service is None:
        _engine_service = StockfishService()
    return _engine_service


@celery_app.task(bind=True, name="app.tasks.analysis_task.run_analysis", max_retries=2)
def run_analysis(self, job_id: str, turn_hint: Optional[str] = None):
    """
    Main analysis task:
    1. Load image from S3
    2. Run CV pipeline (board detect + piece classify + FEN)
    3. Run Stockfish analysis
    4. Update DB with results
    """
    t0 = time.monotonic()
    log = logger.bind(job_id=job_id, task_id=self.request.id)
    log.info("task_started")

    with Session(_sync_engine) as db:
        from app.models.db import AnalysisJob, PieceDetection
        job: Optional[AnalysisJob] = db.get(AnalysisJob, job_id)

        if not job:
            log.error("job_not_found")
            return

        try:
            job.status = "processing"
            db.commit()

            # ── 1. Fetch image ────────────────────────────────────
            storage = StorageService()
            image_bytes = storage.download_bytes_sync(job.image_url)

            # ── 2. CV pipeline ────────────────────────────────────
            pipeline = _get_pipeline()
            cv_result = pipeline.run(
                image_bytes,
                turn_hint=turn_hint,
                platform_hint=job.platform_hint,
            )

            if not cv_result["board_detected"]:
                job.status = "failed"
                job.error_message = "; ".join(cv_result.get("errors", ["Board not detected"]))
                db.commit()
                log.warning("board_not_detected", error=job.error_message)
                return

            # ── 3. Store perspective-corrected board image ────────
            # (warped board is not currently returned; add if needed)

            # Populate job with CV results
            job.board_detected = True
            job.board_corners = cv_result.get("corners")
            job.orientation = cv_result.get("orientation")
            job.fen = cv_result.get("fen")
            job.turn = cv_result.get("turn")
            job.castling_rights = cv_result.get("castling_rights")
            job.piece_confidence = cv_result.get("piece_confidence")

            # Store individual detections
            for pred in cv_result.get("detections", []):
                if not pred["empty"]:
                    bbox = pred.get("bbox") or {}
                    db.add(PieceDetection(
                        job_id=job_id,
                        square=pred["square"],
                        piece_type=pred["piece"],
                        confidence=pred["confidence"],
                        bbox_x=bbox.get("x", 0),
                        bbox_y=bbox.get("y", 0),
                        bbox_w=bbox.get("w", 0),
                        bbox_h=bbox.get("h", 0),
                    ))

            # ── 4. Stockfish analysis ─────────────────────────────
            if job.fen:
                engine = _get_engine()
                engine_result = engine.analyze(
                    fen=job.fen,
                    turn=job.turn or "w",
                    depth=settings.stockfish_depth,
                    multipv=settings.stockfish_multipv,
                )
                job.best_move_uci = engine_result.best_move_uci
                job.best_move_san = engine_result.best_move_san
                job.evaluation_cp = engine_result.eval_cp
                job.evaluation_mate = engine_result.eval_mate
                job.depth_reached = engine_result.depth
                job.candidate_moves = engine_result.candidates
                job.threats = engine_result.threats
            else:
                log.warning("no_valid_fen_skipping_engine")

            # ── 5. Finalize ───────────────────────────────────────
            job.status = "done"
            job.processing_ms = round((time.monotonic() - t0) * 1000)
            db.commit()
            log.info("task_done", processing_ms=job.processing_ms, fen=job.fen)

        except Exception as exc:
            log.exception("task_failed", exc=str(exc))
            db.rollback()
            job.status = "failed"
            job.error_message = str(exc)
            db.commit()

            # Retry with exponential backoff
            raise self.retry(exc=exc, countdown=10 * (2 ** self.request.retries))
