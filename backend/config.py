"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

FRONTEND_DIR = PROJECT_ROOT / "frontend"
BACKEND_DIR = PROJECT_ROOT / "backend"
DATASET_DIR = PROJECT_ROOT / "celebrity_dataset"
MANIFEST_PATH = DATASET_DIR / "celebrities.json"
EMBEDDINGS_CACHE_PATH = DATASET_DIR / "embeddings_cache.npz"

TMP_UPLOAD_DIR = BACKEND_DIR / "tmp_uploads"
RESULTS_STORE_DIR = BACKEND_DIR / "results_store"

TMP_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_STORE_DIR.mkdir(parents=True, exist_ok=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
SECRET_KEY = os.getenv("SECRET_KEY", "dev-cinema-matcher-key").strip()
FLASK_HOST = os.getenv("FLASK_HOST", "127.0.0.1").strip()
FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))
FLASK_DEBUG = os.getenv("FLASK_DEBUG", "0").strip() in {"1", "true", "True"}

MAX_CONTENT_LENGTH_MB = int(os.getenv("MAX_CONTENT_LENGTH_MB", "10"))
MAX_CONTENT_LENGTH = MAX_CONTENT_LENGTH_MB * 1024 * 1024
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

MODEL_NAME = os.getenv("MODEL_NAME", "buffalo_l").strip()
MIN_MATCH_THRESHOLD = float(os.getenv("MIN_MATCH_THRESHOLD", "0.15"))
