"""Game session management — group jobs into PGN-exportable games."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.db import GameSession, AnalysisJob
from app.schemas.analysis import GameSessionCreate, GameSessionResponse

router = APIRouter()


@router.post("/", response_model=GameSessionResponse, status_code=201)
async def create_game(payload: GameSessionCreate, db: AsyncSession = Depends(get_db)):
    game = GameSession(name=payload.name)
    db.add(game)
    await db.commit()
    await db.refresh(game)
    return game


@router.get("/{game_id}", response_model=GameSessionResponse)
async def get_game(game_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(GameSession).where(GameSession.id == game_id)
    )
    game = result.scalar_one_or_none()
    if not game:
        raise HTTPException(404, "Game not found.")
    return game


@router.post("/{game_id}/jobs/{job_id}")
async def attach_job(game_id: str, job_id: str, db: AsyncSession = Depends(get_db)):
    """Attach an analysis job to a game session for move sequence tracking."""
    result = await db.execute(select(AnalysisJob).where(AnalysisJob.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(404, "Job not found.")
    job.game_id = game_id
    await db.commit()
    return {"attached": True}
