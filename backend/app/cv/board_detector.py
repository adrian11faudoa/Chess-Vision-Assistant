"""
Board detection pipeline using OpenCV.

Stages:
  1. Preprocess (denoise, resize, normalize)
  2. Edge detection (Canny + morphological ops)
  3. Contour detection → find the largest quadrilateral
  4. Perspective transform → 800×800 warped board
  5. Grid extraction → 64 cell images (8×8)
  6. Orientation heuristics

Supports: digital screenshots (chess.com, lichess), OTB photos,
          printed diagrams.
"""
from __future__ import annotations

import cv2
import numpy as np
from dataclasses import dataclass, field
from typing import Optional, Tuple


@dataclass
class BoardDetectionResult:
    success: bool
    corners: Optional[np.ndarray] = None       # shape (4,2) — tl, tr, br, bl order
    warped: Optional[np.ndarray] = None        # 800x800 BGR
    cells: Optional[list[np.ndarray]] = None   # 64 cell images, a1..h8 order
    orientation: str = "white"                 # "white" | "black"
    confidence: float = 0.0
    error: str = ""


WARP_SIZE = 800   # output board size in pixels
CELL_SIZE = WARP_SIZE // 8


class BoardDetector:
    """
    Detects a chessboard in an image and extracts the 64-square grid.

    Usage:
        detector = BoardDetector()
        result = detector.detect(image_bgr)
    """

    def __init__(
        self,
        min_board_area_fraction: float = 0.05,
        canny_low: int = 30,
        canny_high: int = 120,
        debug: bool = False,
    ):
        self.min_board_area_fraction = min_board_area_fraction
        self.canny_low = canny_low
        self.canny_high = canny_high
        self.debug = debug

    # ── Public API ────────────────────────────────────────────────

    def detect(self, image_bgr: np.ndarray) -> BoardDetectionResult:
        """Run full board detection pipeline."""
        h, w = image_bgr.shape[:2]
        min_area = h * w * self.min_board_area_fraction

        # 1. Preprocess
        preprocessed = self._preprocess(image_bgr)

        # 2. Try multiple detection strategies, return first success
        corners = (
            self._detect_by_contour(preprocessed, min_area)
            or self._detect_by_hough_lines(preprocessed, image_bgr, min_area)
            or self._detect_by_color_grid(image_bgr)
        )

        if corners is None:
            return BoardDetectionResult(
                success=False, error="Could not locate chessboard in image."
            )

        # 3. Order corners: tl, tr, br, bl
        corners = self._order_corners(corners)

        # 4. Perspective warp → 800×800
        warped = self._perspective_warp(image_bgr, corners)

        # 5. Extract 64 cells
        cells = self._extract_cells(warped)

        # 6. Orientation detection
        orientation = self._detect_orientation(warped)

        confidence = self._estimate_confidence(warped)

        return BoardDetectionResult(
            success=True,
            corners=corners,
            warped=warped,
            cells=cells,
            orientation=orientation,
            confidence=confidence,
        )

    # ── Stage 1: Preprocess ───────────────────────────────────────

    def _preprocess(self, image: np.ndarray) -> np.ndarray:
        """Resize if huge, denoise, convert to grayscale, normalize contrast."""
        h, w = image.shape[:2]
        # Cap at 1200px on longest side for speed
        if max(h, w) > 1200:
            scale = 1200 / max(h, w)
            image = cv2.resize(image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        gray = cv2.bilateralFilter(gray, 9, 75, 75)   # edge-preserving denoise
        # CLAHE for low-contrast OTB photos
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        gray = clahe.apply(gray)
        return gray

    # ── Stage 2: Contour-based detection ─────────────────────────

    def _detect_by_contour(
        self, gray: np.ndarray, min_area: float
    ) -> Optional[np.ndarray]:
        """
        Canny edges → dilate → find largest quadrilateral contour.
        Works well on screenshots and clean OTB photos.
        """
        edges = cv2.Canny(gray, self.canny_low, self.canny_high, apertureSize=3)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        edges = cv2.dilate(edges, kernel, iterations=2)

        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contours = sorted(contours, key=cv2.contourArea, reverse=True)

        for cnt in contours[:10]:
            if cv2.contourArea(cnt) < min_area:
                break
            peri = cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
            if len(approx) == 4:
                return approx.reshape(4, 2).astype(np.float32)

        return None

    # ── Stage 3: Hough line intersection (fallback) ───────────────

    def _detect_by_hough_lines(
        self, gray: np.ndarray, original: np.ndarray, min_area: float
    ) -> Optional[np.ndarray]:
        """
        Use Hough lines to find the board grid, then derive corners.
        Useful when board edges are partially occluded.
        """
        edges = cv2.Canny(gray, 40, 150, apertureSize=3)
        lines = cv2.HoughLines(edges, 1, np.pi / 180, threshold=100)
        if lines is None or len(lines) < 4:
            return None

        h_lines, v_lines = [], []
        for rho, theta in lines[:, 0]:
            if abs(theta) < 0.3 or abs(theta - np.pi) < 0.3:
                v_lines.append((rho, theta))
            elif abs(theta - np.pi / 2) < 0.3:
                h_lines.append((rho, theta))

        if len(h_lines) < 2 or len(v_lines) < 2:
            return None

        # Take outermost lines
        h_lines.sort(key=lambda l: l[0])
        v_lines.sort(key=lambda l: l[0])

        corners = self._lines_to_corners(
            [h_lines[0], h_lines[-1], v_lines[0], v_lines[-1]],
            gray.shape,
        )
        if corners is None:
            return None

        area = cv2.contourArea(corners)
        return corners if area >= min_area else None

    def _lines_to_corners(self, lines, shape) -> Optional[np.ndarray]:
        """Compute 4 intersection points from 2 horizontal + 2 vertical lines."""
        if len(lines) < 4:
            return None
        h, w = shape[:2]
        pts = []
        for i in range(2):
            for j in range(2, 4):
                rho1, theta1 = lines[i]
                rho2, theta2 = lines[j]
                A = np.array([
                    [np.cos(theta1), np.sin(theta1)],
                    [np.cos(theta2), np.sin(theta2)],
                ])
                b = np.array([rho1, rho2])
                try:
                    x, y = np.linalg.solve(A, b)
                    if -50 <= x <= w + 50 and -50 <= y <= h + 50:
                        pts.append([x, y])
                except np.linalg.LinAlgError:
                    continue
        if len(pts) < 4:
            return None
        return np.array(pts[:4], dtype=np.float32)

    # ── Stage 4: Color grid detection (digital screenshots) ───────

    def _detect_by_color_grid(self, image: np.ndarray) -> Optional[np.ndarray]:
        """
        Detect chessboard by finding the dominant alternating color grid.
        Works specifically well for chess.com and lichess screenshots.
        """
        # Convert to HSV and look for regions with two alternating hues
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        h, w = image.shape[:2]

        # Sample a central strip and look for the grid pattern
        # This is a simplified heuristic; production would use template matching
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        squares = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < 200:
                continue
            peri = cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, 0.04 * peri, True)
            if len(approx) == 4:
                x, y, bw, bh = cv2.boundingRect(approx)
                aspect = bw / max(bh, 1)
                if 0.7 <= aspect <= 1.3 and 20 <= bw <= 200:
                    squares.append((x, y, bw, bh))

        if len(squares) < 16:  # need at least 16 squares visible
            return None

        # Find bounding box of all detected squares
        xs = [s[0] for s in squares]
        ys = [s[1] for s in squares]
        xe = [s[0] + s[2] for s in squares]
        ye = [s[1] + s[3] for s in squares]

        x1, y1 = min(xs), min(ys)
        x2, y2 = max(xe), max(ye)
        min_area = (x2 - x1) * (y2 - y1)
        if min_area < h * w * 0.03:
            return None

        return np.array([
            [x1, y1], [x2, y1], [x2, y2], [x1, y2]
        ], dtype=np.float32)

    # ── Stage 5: Corner ordering ──────────────────────────────────

    def _order_corners(self, corners: np.ndarray) -> np.ndarray:
        """
        Reorder 4 points into: top-left, top-right, bottom-right, bottom-left.
        Robust to arbitrary input ordering.
        """
        pts = corners.reshape(4, 2).astype(np.float32)
        s = pts.sum(axis=1)
        d = np.diff(pts, axis=1)

        tl = pts[np.argmin(s)]
        br = pts[np.argmax(s)]
        tr = pts[np.argmin(d)]
        bl = pts[np.argmax(d)]
        return np.array([tl, tr, br, bl], dtype=np.float32)

    # ── Stage 6: Perspective warp ─────────────────────────────────

    def _perspective_warp(self, image: np.ndarray, corners: np.ndarray) -> np.ndarray:
        """Apply perspective transform to produce a square, top-down board view."""
        dst = np.array([
            [0, 0],
            [WARP_SIZE - 1, 0],
            [WARP_SIZE - 1, WARP_SIZE - 1],
            [0, WARP_SIZE - 1],
        ], dtype=np.float32)

        M = cv2.getPerspectiveTransform(corners, dst)
        warped = cv2.warpPerspective(image, M, (WARP_SIZE, WARP_SIZE))
        return warped

    # ── Stage 7: Cell extraction ──────────────────────────────────

    def _extract_cells(self, warped: np.ndarray) -> list[np.ndarray]:
        """
        Cut the 800×800 warped board into 64 individual cell images.
        Returns cells in a1..h8 order (bottom-left to top-right, row-major).
        """
        cells = []
        # Rows from bottom (rank 1) to top (rank 8)
        for rank in range(7, -1, -1):      # rank 8 → rank 1 in image coords: top → bottom
            for file in range(8):          # file a → h
                y1 = rank * CELL_SIZE
                y2 = y1 + CELL_SIZE
                x1 = file * CELL_SIZE
                x2 = x1 + CELL_SIZE
                cell = warped[y1:y2, x1:x2]
                # Add slight padding removal to avoid border artifacts
                pad = 4
                cell = cell[pad:CELL_SIZE-pad, pad:CELL_SIZE-pad]
                cells.append(cell)
        # Reverse so index 0 = a1 (bottom-left, white's queen rook)
        cells = cells[::-1]
        return cells

    # ── Stage 8: Orientation detection ───────────────────────────

    def _detect_orientation(self, warped: np.ndarray) -> str:
        """
        Determine if the board is shown from white's perspective (a1 at bottom-left)
        or black's perspective (a1 at top-right).

        Heuristic: In standard orientation, white pieces are in ranks 1–2 (bottom rows).
        We look at the average brightness of the bottom vs top third of the board.
        White pieces on light squares tend to be brighter overall.

        For production: use piece color distribution from YOLO results instead.
        """
        gray = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY) if len(warped.shape) == 3 else warped
        h = gray.shape[0]
        bottom_third = gray[int(h * 2 / 3):, :]
        top_third = gray[:int(h / 3), :]

        bottom_mean = np.mean(bottom_third)
        top_mean = np.mean(top_third)

        # If bottom has more light content → white's side at bottom = white's POV
        return "white" if bottom_mean > top_mean else "black"

    # ── Confidence estimation ─────────────────────────────────────

    def _estimate_confidence(self, warped: np.ndarray) -> float:
        """
        Estimate how much the warped board looks like a chessboard:
        check for alternating light/dark square pattern.
        """
        gray = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY) if len(warped.shape) == 3 else warped
        scores = []
        for rank in range(8):
            for file in range(8):
                y1, y2 = rank * CELL_SIZE, (rank + 1) * CELL_SIZE
                x1, x2 = file * CELL_SIZE, (file + 1) * CELL_SIZE
                cell = gray[y1:y2, x1:x2]
                mean = float(np.mean(cell))
                expected = "light" if (rank + file) % 2 == 0 else "dark"
                is_light = mean > 128
                correct = (expected == "light") == is_light
                scores.append(1.0 if correct else 0.0)

        return float(np.mean(scores))
