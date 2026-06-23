"""
YOLOv8-based chess piece classifier.

Classifies each of the 64 board squares into one of 13 classes:
  wK wQ wR wB wN wP   (white: King Queen Rook Bishop kNight Pawn)
  bK bQ bR bB bN bP   (black)
  empty

The model is a YOLOv8-cls (classification) variant fine-tuned on a
chess-piece dataset (e.g. Roboflow Chess Pieces dataset + custom OTB data).

Alternatively, this can be adapted to use a YOLOv8-det model that
directly detects pieces on the full board image — in that case replace
`classify_cells` with `detect_on_full_board`.
"""
from __future__ import annotations

import cv2
import numpy as np
from pathlib import Path
from typing import Optional

import structlog
from ultralytics import YOLO

from app.core.config import get_settings

logger = structlog.get_logger()
settings = get_settings()

# Class map: index → piece string.
# Must match the order used during training.
CLASSES = [
    "empty",
    "wK", "wQ", "wR", "wB", "wN", "wP",
    "bK", "bQ", "bR", "bB", "bN", "bP",
]

PIECE_TO_FEN: dict[str, str] = {
    "wK": "K", "wQ": "Q", "wR": "R", "wB": "B", "wN": "N", "wP": "P",
    "bK": "k", "bQ": "q", "bR": "r", "bB": "b", "bN": "n", "bP": "p",
    "empty": "",
}

INPUT_SIZE = 64   # model input resolution for each cell


class PieceClassifier:
    """
    Classifies all 64 cells of a warped board image.

    Inference is batched for GPU efficiency: all 64 cells are passed
    through the model in a single forward pass.
    """

    _instance: Optional["PieceClassifier"] = None
    _lock = __import__("threading").Lock()

    def __init__(self, model_path: str, device: str = "auto"):
        self.device = self._resolve_device(device)
        self.model = YOLO(model_path)
        self.model.to(self.device)
        logger.info("piece_classifier_loaded", path=model_path, device=self.device)

    @classmethod
    def get_instance(cls) -> "PieceClassifier":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:  # double-checked locking
                    cls._instance = cls(
                        model_path=settings.yolo_model_path,
                        device=settings.yolo_device,
                    )
        return cls._instance

    def classify_cells(
        self,
        cells: list[np.ndarray],
        orientation: str = "white",
    ) -> list[dict]:
        """
        Run classification on 64 cell images.

        Args:
            cells:       List of 64 BGR cell images (from BoardDetector)
            orientation: "white" | "black" — affects square labeling

        Returns:
            List of 64 dicts, one per square, a1..h8 order:
            {
                "square": "e4",
                "piece":  "wP",
                "fen_char": "P",
                "confidence": 0.97,
                "empty": False,
            }
        """
        if len(cells) != 64:
            raise ValueError(f"Expected 64 cells, got {len(cells)}")

        # Batch preprocess
        batch = np.stack([self._preprocess_cell(c) for c in cells])  # (64, 64, 64, 3)

        # Batched inference
        results = self.model(
            batch,
            imgsz=INPUT_SIZE,
            verbose=False,
            conf=settings.yolo_confidence,
            device=self.device,
        )

        predictions = []
        for i, result in enumerate(results):
            probs = result.probs
            class_idx = int(probs.top1)
            confidence = float(probs.top1conf)
            piece = CLASSES[class_idx] if class_idx < len(CLASSES) else "empty"
            square = self._index_to_square(i, orientation)

            predictions.append({
                "square": square,
                "piece": piece,
                "fen_char": PIECE_TO_FEN.get(piece, ""),
                "confidence": confidence,
                "empty": piece == "empty",
                "bbox": None,  # populated if using detection model
            })

        return predictions

    def detect_on_full_board(self, warped: np.ndarray) -> list[dict]:
        """
        Alternative: use YOLOv8-det directly on the full warped board.
        Pieces are detected by bounding box; square assignment is geometric.

        Use this when your model is trained for detection, not classification.
        """
        results = self.model(
            warped,
            imgsz=640,
            verbose=False,
            conf=settings.yolo_confidence,
            iou=settings.yolo_iou,
        )

        predictions = []
        for box in results[0].boxes:
            cls_idx = int(box.cls)
            piece = CLASSES[cls_idx] if cls_idx < len(CLASSES) else "empty"
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            cx = (x1 + x2) / 2
            cy = (y1 + y2) / 2
            square = self._pixel_to_square(cx, cy, warped.shape[1], warped.shape[0])
            predictions.append({
                "square": square,
                "piece": piece,
                "fen_char": PIECE_TO_FEN.get(piece, ""),
                "confidence": float(box.conf),
                "empty": piece == "empty",
                "bbox": {"x": x1, "y": y1, "w": x2 - x1, "h": y2 - y1},
            })

        # Fill empty squares
        detected_squares = {p["square"] for p in predictions}
        for sq in self._all_squares():
            if sq not in detected_squares:
                predictions.append({
                    "square": sq, "piece": "empty", "fen_char": "",
                    "confidence": 1.0, "empty": True, "bbox": None,
                })

        return predictions

    # ── Helpers ───────────────────────────────────────────────────

    @staticmethod
    def _preprocess_cell(cell: np.ndarray) -> np.ndarray:
        """Resize, normalize cell for model input."""
        resized = cv2.resize(cell, (INPUT_SIZE, INPUT_SIZE), interpolation=cv2.INTER_AREA)
        return cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

    @staticmethod
    def _resolve_device(device: str) -> str:
        if device == "auto":
            import torch
            if torch.cuda.is_available():
                return "cuda"
            if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
                return "mps"
            return "cpu"
        return device

    @staticmethod
    def _index_to_square(index: int, orientation: str) -> str:
        """
        Convert flat cell index (0..63) to algebraic square notation.
        Index 0 = a1 (bottom-left when orientation='white').
        """
        file_idx = index % 8
        rank_idx = index // 8
        if orientation == "black":
            file_idx = 7 - file_idx
            rank_idx = 7 - rank_idx
        return "abcdefgh"[file_idx] + str(rank_idx + 1)

    @staticmethod
    def _pixel_to_square(cx: float, cy: float, w: int, h: int) -> str:
        """Convert center pixel coords to square notation on an 800×800 board."""
        file_idx = int(cx / w * 8)
        rank_idx = 7 - int(cy / h * 8)
        file_idx = max(0, min(7, file_idx))
        rank_idx = max(0, min(7, rank_idx))
        return "abcdefgh"[file_idx] + str(rank_idx + 1)

    @staticmethod
    def _all_squares() -> list[str]:
        return [
            "abcdefgh"[f] + str(r + 1)
            for r in range(8)
            for f in range(8)
        ]
