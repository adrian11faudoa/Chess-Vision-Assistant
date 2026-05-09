"""Pydantic v2 schemas — request/response contracts."""
from __future__ import annotations
from typing import Optional, List
from pydantic import BaseModel, Field, HttpUrl, field_validator
from datetime import datetime


# ── Upload ────────────────────────────────────────────────────────────────────

class UploadResponse(BaseModel):
    job_id: str
    image_url: str
    status: str = "queued"
    message: str = "Image uploaded, analysis queued."


class AnalyzeUrlRequest(BaseModel):
    url: HttpUrl
    platform_hint: Optional[str] = None  # "chesscom" | "lichess" | "otb"
    turn: Optional[str] = Field(None, pattern="^[wb]$")


# ── Detection results ─────────────────────────────────────────────────────────

class BoundingBox(BaseModel):
    x: float
    y: float
    w: float
    h: float


class PieceDetectionResult(BaseModel):
    square: str
    piece_type: str   # "wP" | "bK" etc.
    confidence: float
    bbox: BoundingBox


class BoardCorners(BaseModel):
    tl: list[float]   # [x, y]
    tr: list[float]
    br: list[float]
    bl: list[float]


# ── Candidate move ────────────────────────────────────────────────────────────

class CandidateMove(BaseModel):
    rank: int
    uci: str                    # e.g. "e2e4"
    san: str                    # e.g. "e4"
    evaluation_cp: Optional[int] = None
    evaluation_mate: Optional[int] = None
    pv: List[str] = []          # principal variation (UCI)
    pv_san: List[str] = []


# ── Threat ────────────────────────────────────────────────────────────────────

class Threat(BaseModel):
    attacker_square: str
    attacker_piece: str
    target_square: str
    target_piece: str
    threat_type: str    # "capture" | "fork" | "pin" | "skewer" | "discovered"


# ── Full analysis result ──────────────────────────────────────────────────────

class AnalysisResult(BaseModel):
    job_id: str
    status: str
    created_at: datetime
    processing_ms: Optional[int] = None

    # Board detection
    board_detected: bool = False
    board_corners: Optional[BoardCorners] = None
    perspective_corrected_url: Optional[str] = None
    orientation: Optional[str] = None

    # Position
    fen: Optional[str] = None
    turn: Optional[str] = None
    castling_rights: Optional[str] = None
    piece_confidence: Optional[float] = None
    detections: List[PieceDetectionResult] = []

    # Engine
    best_move_uci: Optional[str] = None
    best_move_san: Optional[str] = None
    evaluation_cp: Optional[int] = None
    evaluation_mate: Optional[int] = None
    depth_reached: Optional[int] = None
    candidate_moves: List[CandidateMove] = []
    threats: List[Threat] = []

    # Error
    error_message: Optional[str] = None

    class Config:
        from_attributes = True


# ── Job status (polling) ──────────────────────────────────────────────────────

class JobStatus(BaseModel):
    job_id: str
    status: str
    progress_pct: Optional[int] = None
    message: Optional[str] = None


# ── Game session ──────────────────────────────────────────────────────────────

class GameSessionCreate(BaseModel):
    name: Optional[str] = None


class GameSessionResponse(BaseModel):
    id: str
    name: Optional[str]
    created_at: datetime
    pgn: Optional[str] = None

    class Config:
        from_attributes = True
