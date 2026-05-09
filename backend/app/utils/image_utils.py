"""
Image preprocessing utilities used across the CV pipeline.
"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
import io


def load_image_from_bytes(data: bytes) -> np.ndarray:
    """Decode image bytes to BGR numpy array."""
    pil_img = Image.open(io.BytesIO(data)).convert("RGB")
    return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)


def normalize_image(image: np.ndarray, max_dim: int = 1200) -> np.ndarray:
    """Resize image so longest side ≤ max_dim, preserving aspect ratio."""
    h, w = image.shape[:2]
    if max(h, w) <= max_dim:
        return image
    scale = max_dim / max(h, w)
    new_w, new_h = int(w * scale), int(h * scale)
    return cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)


def enhance_contrast(image: np.ndarray, clip_limit: float = 2.0) -> np.ndarray:
    """Apply CLAHE (adaptive histogram equalization) per channel."""
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(8, 8))
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    l_enhanced = clahe.apply(l)
    enhanced = cv2.merge([l_enhanced, a, b])
    return cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR)


def remove_jpeg_artifacts(image: np.ndarray) -> np.ndarray:
    """Apply light bilateral filter to reduce JPEG artifacts."""
    return cv2.bilateralFilter(image, d=5, sigmaColor=35, sigmaSpace=35)


def encode_to_jpeg(image: np.ndarray, quality: int = 90) -> bytes:
    """Encode BGR numpy array to JPEG bytes."""
    _, buf = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return buf.tobytes()


def encode_to_png(image: np.ndarray) -> bytes:
    """Encode BGR numpy array to PNG bytes."""
    _, buf = cv2.imencode(".png", image)
    return buf.tobytes()


def draw_board_corners(
    image: np.ndarray,
    corners: np.ndarray,
    color: tuple = (0, 255, 100),
    thickness: int = 3,
) -> np.ndarray:
    """Draw the detected board quadrilateral on the image (for debugging)."""
    debug = image.copy()
    pts = corners.astype(np.int32).reshape((-1, 1, 2))
    cv2.polylines(debug, [pts], isClosed=True, color=color, thickness=thickness)
    for i, pt in enumerate(corners):
        cv2.circle(debug, tuple(pt.astype(int)), 8, (0, 200, 255), -1)
        cv2.putText(debug, ["TL", "TR", "BR", "BL"][i],
                    tuple(pt.astype(int) + [5, -5]),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    return debug


def draw_detections(
    board_image: np.ndarray,
    detections: list[dict],
    cell_size: int = 100,
) -> np.ndarray:
    """
    Draw piece labels on a board image (for debugging/visualization).
    board_image should be the warped 800×800 board.
    """
    debug = board_image.copy()
    h_img, w_img = debug.shape[:2]
    cell_w = w_img // 8
    cell_h = h_img // 8

    for pred in detections:
        if pred["empty"]:
            continue
        sq = pred["square"]
        file_idx = ord(sq[0]) - ord('a')
        rank_idx = int(sq[1]) - 1
        x = file_idx * cell_w
        y = (7 - rank_idx) * cell_h   # flip: rank 1 at bottom

        # Confidence coloring
        conf = pred["confidence"]
        color = (0, int(200 * conf), int(100 * (1 - conf)))
        cv2.putText(debug, pred["piece"],
                    (x + 4, y + cell_h - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)

    return debug
