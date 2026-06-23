"""
Pytest configuration and shared fixtures.
"""
import asyncio
import io
from unittest.mock import AsyncMock, MagicMock

import cv2
import numpy as np
import pytest
from PIL import Image


@pytest.fixture(scope="session")
def event_loop_policy():
    """Use default event loop policy for the test session."""
    return asyncio.DefaultEventLoopPolicy()


@pytest.fixture
def mock_db():
    """Mock async DB session."""
    db = AsyncMock()
    db.commit = AsyncMock()
    db.flush = AsyncMock()
    db.rollback = AsyncMock()
    db.add = MagicMock()
    return db


@pytest.fixture
def sample_board_image() -> bytes:
    """
    Return a synthetic 400x400 BGR checkerboard image as JPEG bytes.
    Useful for testing board detection without a real board photo.
    """
    img = np.zeros((400, 400, 3), dtype=np.uint8)
    cell = 50
    for r in range(8):
        for c in range(8):
            val = 200 if (r + c) % 2 == 0 else 60
            img[r * cell:(r + 1) * cell, c * cell:(c + 1) * cell] = val

    pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    buf = io.BytesIO()
    pil.save(buf, format="JPEG")
    return buf.getvalue()


@pytest.fixture
def starting_fen() -> str:
    return "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


@pytest.fixture
def sicilian_fen() -> str:
    """A common mid-game position for engine testing."""
    return "rnbqkbnr/pp1ppppp/8/2p5/4P3/8/PPPP1PPP/RNBQKBNR w KQkq c6 0 2"
