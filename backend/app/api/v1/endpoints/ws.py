"""
WebSocket endpoint — real-time board monitoring.
Client sends base64 frames; server returns analysis diffs at ~2fps.
"""
import asyncio
import base64
import json
import time
from typing import Optional

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.cv.pipeline import ChessVisionPipeline
from app.services.stockfish_service import StockfishService

logger = structlog.get_logger()
router = APIRouter()

FRAME_INTERVAL = 0.5       # minimum seconds between analysis calls
DIFF_THRESHOLD = 0.05      # skip if position hash unchanged


class LiveSession:
    def __init__(self):
        self.last_fen: Optional[str] = None
        self.last_processed: float = 0.0
        self.pipeline = ChessVisionPipeline()
        self.engine = StockfishService()

    def should_process(self) -> bool:
        return time.monotonic() - self.last_processed >= FRAME_INTERVAL

    async def process_frame(self, image_bytes: bytes, turn_hint: str = "w") -> dict:
        result = await asyncio.get_event_loop().run_in_executor(
            None, self.pipeline.run, image_bytes
        )

        if not result["board_detected"]:
            return {"type": "no_board"}

        fen = result.get("fen")
        if fen == self.last_fen:
            return {"type": "unchanged"}

        self.last_fen = fen
        self.last_processed = time.monotonic()

        # Engine analysis (non-blocking)
        engine_result = await self.engine.analyze(fen, turn=turn_hint, depth=15, multipv=3)
        return {
            "type": "position",
            "fen": fen,
            "best_move_uci": engine_result.get("best_move"),
            "best_move_san": engine_result.get("best_move_san"),
            "evaluation_cp": engine_result.get("eval_cp"),
            "candidate_moves": engine_result.get("candidates", []),
        }


@router.websocket("/monitor")
async def live_monitor(websocket: WebSocket):
    await websocket.accept()
    session = LiveSession()
    logger.info("ws_connected", client=websocket.client)

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "message": "Invalid JSON"})
                continue

            if msg.get("action") == "ping":
                await websocket.send_json({"type": "pong"})
                continue

            if msg.get("action") != "frame":
                continue

            if not session.should_process():
                await websocket.send_json({"type": "throttled"})
                continue

            try:
                image_data = base64.b64decode(msg["data"])
                turn_hint = msg.get("turn", "w")
                result = await session.process_frame(image_data, turn_hint)
                await websocket.send_json(result)
            except Exception as exc:
                logger.warning("ws_frame_error", exc=str(exc))
                await websocket.send_json({"type": "error", "message": str(exc)})

    except WebSocketDisconnect:
        logger.info("ws_disconnected")
    finally:
        session.engine.close()
