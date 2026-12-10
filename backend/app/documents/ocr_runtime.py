from __future__ import annotations

import importlib.util
import logging
import sys
import threading
import types
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_engine: Any | None = None
_initialized = False
_shim_installed = False


class _Polygon:
    def __init__(self, points: Any) -> None:
        import numpy as np

        self.points = np.asarray(points, dtype=float)

    @property
    def area(self) -> float:
        import numpy as np

        points = self.points
        if len(points) < 3:
            return 0.0
        cross = np.dot(points[:, 0], np.roll(points[:, 1], -1)) - np.dot(points[:, 1], np.roll(points[:, 0], -1))
        return abs(float(cross)) / 2

    @property
    def length(self) -> float:
        import numpy as np

        points = self.points
        if len(points) < 2:
            return 0.0
        return float(np.linalg.norm(points - np.roll(points, -1, axis=0), axis=1).sum())


def _install_shapely_shim() -> None:
    global _shim_installed
    if _shim_installed:
        return
    try:
        from shapely.geometry import Polygon  # noqa: F401

        _shim_installed = True
        return
    except Exception:
        logger.warning("Shapely geometry module unavailable; installing minimal in-process Polygon shim for OCR")
    shapely_module = types.ModuleType("shapely")
    shapely_module.__path__ = []
    geometry_module = types.ModuleType("shapely.geometry")
    geometry_module.Polygon = _Polygon
    sys.modules["shapely"] = shapely_module
    sys.modules["shapely.geometry"] = geometry_module
    _shim_installed = True


def ocr_available() -> bool:
    if importlib.util.find_spec("rapidocr_onnxruntime") is None:
        return False
    if settings.environment == "production":
        return not _initialized or _engine is not None
    try:
        _install_shapely_shim()
        import rapidocr_onnxruntime  # noqa: F401

        return True
    except Exception:
        return False


def engine_label() -> str:
    return "rapidocr-onnxruntime" if ocr_available() else "unavailable"


def run_ocr(image: Any) -> list[dict[str, Any]]:
    global _engine, _initialized
    with _lock:
        if not _initialized:
            _install_shapely_shim()
            try:
                from rapidocr_onnxruntime import RapidOCR

                _engine = RapidOCR()
            except Exception as exc:
                logger.warning("OCR engine initialization failed: %s", exc)
                _engine = None
            _initialized = True
        if _engine is None:
            return []
    result, _ = _engine(image)
    if not result:
        return []
    output: list[dict[str, Any]] = []
    for item in result:
        if len(item) < 2:
            continue
        box, text, score = item[0], str(item[1]), float(item[2] if len(item) > 2 else 0.0)
        output.append(
            {
                "text": text,
                "confidence": round(score, 4),
                "bbox": [[float(point[0]), float(point[1])] for point in box],
            }
        )
    return output
