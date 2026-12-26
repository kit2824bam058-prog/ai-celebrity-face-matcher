"""Celebrity reference database management and embedding cache."""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from backend.config import DATASET_DIR, EMBEDDINGS_CACHE_PATH, MANIFEST_PATH
from backend.face_detector import detect_and_embed

logger = logging.getLogger(__name__)

_db_lock = threading.Lock()
_cached_records: list["CelebrityRecord"] | None = None


@dataclass
class CelebrityRecord:
    id: str
    full_name: str
    image_path: str
    cinema_industry: str
    category_eligibility: list[str]
    embedding: np.ndarray


def _load_existing_cache() -> dict[str, tuple[float, np.ndarray]]:
    """Load cached embeddings keyed by celebrity ID with file mtime."""
    if not EMBEDDINGS_CACHE_PATH.exists():
        return {}
    try:
        data = np.load(EMBEDDINGS_CACHE_PATH, allow_pickle=True)
        cache: dict[str, tuple[float, np.ndarray]] = {}
        ids = data["ids"]
        mtimes = data["mtimes"]
        embeddings = data["embeddings"]
        for cid, mtime, emb in zip(ids, mtimes, embeddings):
            cache[str(cid)] = (float(mtime), np.asarray(emb, dtype=np.float32))
        return cache
    except Exception as exc:
        logger.warning("Could not load embeddings cache, rebuilding: %s", exc)
        return {}


def _save_cache(entries: list[tuple[str, float, np.ndarray]]) -> None:
    """Persist celebrity embeddings to disk."""
    if not entries:
        return
    ids = np.array([e[0] for e in entries], dtype=object)
    mtimes = np.array([e[1] for e in entries], dtype=np.float64)
    embeddings = np.stack([e[2] for e in entries], axis=0).astype(np.float32)
    np.savez(EMBEDDINGS_CACHE_PATH, ids=ids, mtimes=mtimes, embeddings=embeddings)


def load_celebrity_database(force_reload: bool = False) -> list[CelebrityRecord]:
    """Load celebrity metadata and compute/cache facial embeddings."""
    global _cached_records
    if _cached_records is not None and not force_reload:
        return _cached_records

    with _db_lock:
        if _cached_records is not None and not force_reload:
            return _cached_records

        if not MANIFEST_PATH.exists():
            logger.error("Celebrity manifest not found at %s", MANIFEST_PATH)
            _cached_records = []
            return _cached_records

        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            manifest: dict[str, Any] = json.load(f)

        raw_list = manifest.get("celebrities", [])
        disk_cache = _load_existing_cache()
        new_cache_entries: list[tuple[str, float, np.ndarray]] = []
        cache_dirty = False
        records: list[CelebrityRecord] = []

        for item in raw_list:
            cid = str(item["id"])
            rel_path = str(item["image_path"])
            abs_path = DATASET_DIR / rel_path
            if not abs_path.exists():
                logger.warning("Missing celebrity image for %s at %s", cid, abs_path)
                continue

            mtime = abs_path.stat().st_mtime
            cached = disk_cache.get(cid)
            if cached is not None and abs(cached[0] - mtime) < 1e-6:
                embedding = cached[1]
            else:
                try:
                    detected = detect_and_embed(abs_path)
                    embedding = detected.embedding
                    cache_dirty = True
                    logger.info("Computed embedding for %s", item["full_name"])
                except Exception as exc:
                    logger.warning("Skipping celebrity %s (%s): %s", cid, abs_path, exc)
                    continue

            new_cache_entries.append((cid, mtime, embedding))
            records.append(
                CelebrityRecord(
                    id=cid,
                    full_name=str(item["full_name"]),
                    image_path=rel_path.replace("\\", "/"),
                    cinema_industry=str(item.get("cinema_industry", "")),
                    category_eligibility=[str(c).lower() for c in item.get("category_eligibility", [])],
                    embedding=embedding,
                )
            )

        if cache_dirty or not EMBEDDINGS_CACHE_PATH.exists():
            _save_cache(new_cache_entries)

        _cached_records = records
        logger.info("Loaded %d celebrity reference records.", len(records))
        return _cached_records


def resolve_celebrity_image(rel_path: str) -> Path | None:
    """Safely resolve a celebrity image path inside DATASET_DIR."""
    clean = rel_path.replace("\\", "/").lstrip("/")
    candidate = (DATASET_DIR / clean).resolve()
    dataset_root = DATASET_DIR.resolve()
    if dataset_root not in candidate.parents:
        return None
    if not candidate.is_file():
        return None
    return candidate
