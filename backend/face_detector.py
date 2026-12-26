"""Face detection, landmark extraction, and embedding generation using InsightFace."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from insightface.app import FaceAnalysis
from PIL import Image, ImageOps

from backend.config import GEMINI_API_KEY, MODEL_NAME

logger = logging.getLogger(__name__)

_model_lock = threading.Lock()
_face_app: FaceAnalysis | None = None


class FaceDetectionError(Exception):
    """Raised when an image cannot be decoded or contains no valid face."""


@dataclass
class DetectedFace:
    embedding: np.ndarray
    bbox_norm: list[float]
    landmarks_norm: list[list[float]]
    det_score: float


def get_face_app() -> FaceAnalysis:
    """Lazily initialize and cache the InsightFace FaceAnalysis model."""
    global _face_app
    if _face_app is not None:
        return _face_app

    with _model_lock:
        if _face_app is None:
            logger.info("Initializing InsightFace model '%s'...", MODEL_NAME)
            app = FaceAnalysis(
                name=MODEL_NAME,
                providers=["CPUExecutionProvider"],
            )
            app.prepare(ctx_id=-1, det_size=(640, 640))
            _face_app = app
            logger.info("InsightFace model '%s' ready.", MODEL_NAME)
    return _face_app


def load_image_bgr(image_path: Path) -> np.ndarray:
    """Load an image file (JPG/PNG/WEBP) with EXIF orientation applied as BGR numpy array."""
    try:
        with Image.open(image_path) as pil_img:
            pil_img = ImageOps.exif_transpose(pil_img)
            rgb = pil_img.convert("RGB")
            arr = np.array(rgb)
            return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
    except Exception as exc:
        raise FaceDetectionError("Invalid or corrupted image file.") from exc


def detect_and_embed(image_path: Path) -> DetectedFace:
    """Detect the primary face in an image and return its normalized embedding and landmarks."""
    img_bgr = load_image_bgr(image_path)
    height, width = img_bgr.shape[:2]
    if height < 32 or width < 32:
        raise FaceDetectionError("Image resolution is too small for facial analysis.")

    app = get_face_app()
    faces = app.get(img_bgr)
    if not faces:
        raise FaceDetectionError(
            "No face detected in the uploaded image. Please upload a clear, front-facing photograph."
        )

    # Select the largest / highest-confidence face
    def _face_area_score(face: Any) -> float:
        x1, y1, x2, y2 = face.bbox
        area = max(0.0, float((x2 - x1) * (y2 - y1)))
        return area * float(getattr(face, "det_score", 1.0))

    primary = max(faces, key=_face_area_score)
    embedding = np.asarray(primary.normed_embedding, dtype=np.float32)
    norm = float(np.linalg.norm(embedding))
    if norm == 0.0:
        raise FaceDetectionError("Could not extract a valid facial embedding.")
    embedding = embedding / norm

    x1, y1, x2, y2 = [float(v) for v in primary.bbox]
    bbox_norm = [
        round(max(0.0, min(1.0, x1 / width)), 4),
        round(max(0.0, min(1.0, y1 / height)), 4),
        round(max(0.0, min(1.0, x2 / width)), 4),
        round(max(0.0, min(1.0, y2 / height)), 4),
    ]

    landmarks_norm: list[list[float]] = []
    if getattr(primary, "landmark_2d_106", None) is not None:
        pts = primary.landmark_2d_106
        for pt in pts[::3]:  # Sample ~35 key points for clean UI visualization
            landmarks_norm.append(
                [
                    round(max(0.0, min(1.0, float(pt[0]) / width)), 4),
                    round(max(0.0, min(1.0, float(pt[1]) / height)), 4),
                ]
            )
    elif getattr(primary, "kps", None) is not None:
        for pt in primary.kps:
            landmarks_norm.append(
                [
                    round(max(0.0, min(1.0, float(pt[0]) / width)), 4),
                    round(max(0.0, min(1.0, float(pt[1]) / height)), 4),
                ]
            )

    return DetectedFace(
        embedding=embedding,
        bbox_norm=bbox_norm,
        landmarks_norm=landmarks_norm,
        det_score=float(getattr(primary, "det_score", 1.0)),
    )


def optional_gemini_visual_check(image_path: Path) -> str | None:
    """Optionally use Gemini Vision API for visual scene/portrait quality check (never for biometric matching)."""
    if not GEMINI_API_KEY:
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=GEMINI_API_KEY,
            http_options=types.HttpOptions(timeout=4000),
        )
        with open(image_path, "rb") as f:
            image_bytes = f.read()

        ext = image_path.suffix.lower().lstrip(".")
        mime_type = "image/jpeg" if ext in {"jpg", "jpeg"} else f"image/{ext}"
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                "In one short sentence, confirm whether this portrait has clear visibility of a human face.",
            ],
        )
        return (response.text or "").strip() or None
    except Exception as exc:
        logger.warning("Optional Gemini visual check skipped: %s", exc)
        return None
