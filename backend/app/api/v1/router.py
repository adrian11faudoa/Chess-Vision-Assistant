"""API v1 router — collects all sub-routers."""
from fastapi import APIRouter

from app.api.v1.endpoints import analysis, upload, games, ws

api_router = APIRouter()

api_router.include_router(upload.router,   prefix="/upload",   tags=["upload"])
api_router.include_router(analysis.router, prefix="/analysis", tags=["analysis"])
api_router.include_router(games.router,    prefix="/games",    tags=["games"])
api_router.include_router(ws.router,       prefix="/ws",       tags=["websocket"])
