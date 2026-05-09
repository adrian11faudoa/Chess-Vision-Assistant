"""
Chess Vision Pipeline — orchestrates all CV stages end-to-end.

Input:  raw image bytes (JPEG/PNG/WebP)
Output: dict with board detection, piece predictions, FEN, and metadata
"""
from __future__ import annotations

import time
from typing import Optional

import cv2
import numpy as np
import structlog
from PIL import Image, ImageEnhance, ImageFilter
import io

from app.cv.board_detector import BoardDetector
from app.cv.piece_classifier import PieceClassifier
from app.cv.fen_builder import FENBuilder

logger = structlog.get_logger()


class ChessVisionPipeline:
    """
    Runs the full detection pipeline synchronously.
    Designed to be called in a thread pool executor from async contexts.
    """

    def __init__(self):
        self.board_detector = BoardDetector()
        self.fen_builder = FENBuilder()

    def run(
        self,
        image_bytes: bytes,
        turn_hint: Optional[str] = None,
        platform_hint: Optional[str] = None,
    ) -> dict:
        """
        Full pipeline: bytes → analysis dict

        Returns:
        {
            "board_detected": bool,
            "corners": list|None,
            "orientation": str,
            "fen": str|None,
            "turn": str|None,
            "castling_rights": str|None,
            "piece_confidence": float,
            "detections": [...],  # per-square
            "errors": [...],
            "warnings": [...],
            "processing_stages_ms": {...},
        }
        """
        t0 = time.monotonic()
        stages: dict[str, float] = {}

        # ── 1. Decode image ────────────────────────────────────────
        image_bgr = self._decode_image(image_bytes)
        if image_bgr is None:
            return {"board_detected": False, "errors": ["Could not decode image."]}

        stages["decode_ms"] = round((time.monotonic() - t0) * 1000, 1)

        # ── 2. Platform-specific preprocessing ────────────────────
        t1 = time.monotonic()
        if platform_hint == "chesscom":
            image_bgr = self._preprocess_chesscom(image_bgr)
        elif platform_hint == "lichess":
            image_bgr = self._preprocess_lichess(image_bgr)
        stages["preprocess_ms"] = round((time.monotonic() - t1) * 1000, 1)

        # ── 3. Board detection ────────────────────────────────────
        t2 = time.monotonic()
        detection = self.board_detector.detect(image_bgr)
        stages["board_detect_ms"] = round((time.monotonic() - t2) * 1000, 1)

        if not detection.success:
            logger.warning("board_not_detected", error=detection.error)
            return {
                "board_detected": False,
                "errors": [detection.error],
                "processing_stages_ms": stages,
            }

        # ── 4. Piece classification ───────────────────────────────
        t3 = time.monotonic()
        classifier = PieceClassifier.get_instance()
        predictions = classifier.classify_cells(detection.cells, detection.orientation)
        stages["piece_classify_ms"] = round((time.monotonic() - t3) * 1000, 1)

        # ── 5. FEN reconstruction ─────────────────────────────────
        t4 = time.monotonic()
        fen_result = self.fen_builder.build(predictions, turn_hint, detection.orientation)
        stages["fen_build_ms"] = round((time.monotonic() - t4) * 1000, 1)

        # ── 6. Compute average detection confidence ───────────────
        confidences = [p["confidence"] for p in predictions if not p["empty"]]
        avg_confidence = float(np.mean(confidences)) if confidences else 0.0

        stages["total_ms"] = round((time.monotonic() - t0) * 1000, 1)

        corners_list = None
        if detection.corners is not None:
            c = detection.corners
            corners_list = {
                "tl": c[0].tolist(),
                "tr": c[1].tolist(),
                "br": c[2].tolist(),
                "bl": c[3].tolist(),
            }

        return {
            "board_detected": True,
            "corners": corners_list,
            "orientation": detection.orientation,
            "board_confidence": detection.confidence,
            "fen": fen_result.fen if fen_result.valid else None,
            "raw_fen": fen_result.fen,  # include even if invalid for debugging
            "turn": fen_result.turn,
            "castling_rights": fen_result.castling_rights,
            "piece_confidence": avg_confidence,
            "detections": predictions,
            "fen_valid": fen_result.valid,
            "errors": fen_result.errors,
            "warnings": fen_result.warnings,
            "processing_stages_ms": stages,
        }

    # ── Image decoding ────────────────────────────────────────────

    def _decode_image(self, image_bytes: bytes) -> Optional[np.ndarray]:
        """Decode bytes to BGR numpy array; handle JPEG, PNG, WebP."""
        try:
            # PIL for broader format support, then convert to OpenCV
            pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        except Exception as exc:
            logger.warning("image_decode_error", exc=str(exc))
            return None

    # ── Platform-specific preprocessing ──────────────────────────

    def _preprocess_chesscom(self, image: np.ndarray) -> np.ndarray:
        """
        chess.com boards have high-contrast squares. No special preprocessing needed.
        Could crop UI chrome if screenshot dimensions are consistent.
        """
        return image

    def _preprocess_lichess(self, image: np.ndarray) -> np.ndarray:
        """
        Lichess boards are sometimes lower contrast. Slight contrast boost helps.
        """
        pil = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        pil = ImageEnhance.Contrast(pil).enhance(1.2)
        return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)

    def get_warped_image_bytes(self, warped: np.ndarray) -> bytes:
        """Encode warped board back to JPEG bytes for storage."""
        _, buf = cv2.imencode(".jpg", warped, [cv2.IMWRITE_JPEG_QUALITY, 90])
        return buf.tobytes()
