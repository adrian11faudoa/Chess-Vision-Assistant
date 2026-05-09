"""ModelManager: loads and caches the YOLOv8 model at startup."""
import structlog
from app.core.config import get_settings
from app.cv.piece_classifier import PieceClassifier

logger = structlog.get_logger()
settings = get_settings()


class ModelManager:
    """Manages lifecycle of ML models — load once at startup, reuse across requests."""

    _initialized = False

    @classmethod
    async def initialize(cls):
        if cls._initialized:
            return
        import pathlib
        model_path = pathlib.Path(settings.yolo_model_path)
        if not model_path.exists():
            logger.warning(
                "yolo_model_not_found",
                path=str(model_path),
                hint="Download or train the model and place it at the configured path.",
            )
            return
        # Pre-load into singleton
        PieceClassifier.get_instance()
        cls._initialized = True

    @classmethod
    async def shutdown(cls):
        cls._initialized = False
