"""
Database models — all entities for the Chess Vision system.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Integer,
    String, Text, JSON, Enum as PgEnum, func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def new_uuid() -> str:
    return str(uuid.uuid4())


class AnalysisJob(Base):
    """Represents one image → analysis request."""
    __tablename__ = "analysis_jobs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

    # Input
    image_url: Mapped[str] = mapped_column(String(1024))
    image_hash: Mapped[str] = mapped_column(String(64), index=True)  # SHA-256 for dedup
    source_type: Mapped[str] = mapped_column(String(32))  # "upload" | "url" | "screenshot"
    platform_hint: Mapped[Optional[str]] = mapped_column(String(32))  # "chesscom" | "lichess" | "otb"

    # Processing state
    status: Mapped[str] = mapped_column(
        String(32), default="queued", index=True
    )  # queued | processing | done | failed
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    processing_ms: Mapped[Optional[int]] = mapped_column(Integer)
    error_message: Mapped[Optional[str]] = mapped_column(Text)

    # Detection results
    board_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    board_corners: Mapped[Optional[dict]] = mapped_column(JSON)  # {tl, tr, br, bl}
    perspective_corrected_url: Mapped[Optional[str]] = mapped_column(String(1024))

    # Chess results
    fen: Mapped[Optional[str]] = mapped_column(String(256))
    turn: Mapped[Optional[str]] = mapped_column(String(1))  # 'w' | 'b'
    castling_rights: Mapped[Optional[str]] = mapped_column(String(8))
    orientation: Mapped[Optional[str]] = mapped_column(String(8))  # "white" | "black"
    piece_confidence: Mapped[Optional[float]] = mapped_column(Float)

    # Analysis results (from Stockfish)
    best_move_uci: Mapped[Optional[str]] = mapped_column(String(8))
    best_move_san: Mapped[Optional[str]] = mapped_column(String(16))
    evaluation_cp: Mapped[Optional[int]] = mapped_column(Integer)  # centipawns
    evaluation_mate: Mapped[Optional[int]] = mapped_column(Integer)  # mate in N
    depth_reached: Mapped[Optional[int]] = mapped_column(Integer)
    candidate_moves: Mapped[Optional[list]] = mapped_column(JSON)  # [{move, eval, pv}]
    threats: Mapped[Optional[list]] = mapped_column(JSON)

    # Relationships
    detections: Mapped[list["PieceDetection"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )
    game: Mapped[Optional["GameSession"]] = relationship(back_populates="jobs")
    game_id: Mapped[Optional[str]] = mapped_column(
        UUID(as_uuid=False), ForeignKey("game_sessions.id"), nullable=True
    )


class PieceDetection(Base):
    """Individual piece detection result for a job."""
    __tablename__ = "piece_detections"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    job_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("analysis_jobs.id", ondelete="CASCADE"))

    square: Mapped[str] = mapped_column(String(2))   # e.g. "e4"
    piece_type: Mapped[str] = mapped_column(String(2)) # e.g. "wP", "bK"
    confidence: Mapped[float] = mapped_column(Float)
    bbox_x: Mapped[float] = mapped_column(Float)
    bbox_y: Mapped[float] = mapped_column(Float)
    bbox_w: Mapped[float] = mapped_column(Float)
    bbox_h: Mapped[float] = mapped_column(Float)

    job: Mapped["AnalysisJob"] = relationship(back_populates="detections")


class GameSession(Base):
    """Optional: group jobs into a game for PGN reconstruction."""
    __tablename__ = "game_sessions"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    name: Mapped[Optional[str]] = mapped_column(String(256))
    pgn: Mapped[Optional[str]] = mapped_column(Text)
    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", JSON)

    jobs: Mapped[list["AnalysisJob"]] = relationship(back_populates="game")
