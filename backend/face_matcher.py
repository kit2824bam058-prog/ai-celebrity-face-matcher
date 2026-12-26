"""Cosine-similarity celebrity matching across Hero, Heroine, and Villain categories."""

from __future__ import annotations

from typing import Any

import numpy as np

from backend.celebrity_database import CelebrityRecord, load_celebrity_database
from backend.config import MIN_MATCH_THRESHOLD

CATEGORIES = ("hero", "heroine", "villain")


def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    """Compute cosine similarity between two L2-normalized vectors."""
    denom = float(np.linalg.norm(vec_a) * np.linalg.norm(vec_b))
    if denom == 0.0:
        return -1.0
    return float(np.dot(vec_a, vec_b) / denom)


def match_celebrities(user_embedding: np.ndarray) -> list[dict[str, Any]]:
    """Find the best matching celebrity in each category: Hero, Heroine, and Villain.

    Returns strictly the category, celebrity full name, image URL, and availability status.
    """
    records = load_celebrity_database()
    results: list[dict[str, Any]] = []

    for category in CATEGORIES:
        eligible: list[CelebrityRecord] = [
            rec for rec in records if category in rec.category_eligibility
        ]

        best_record: CelebrityRecord | None = None
        best_score = -1.0

        for rec in eligible:
            score = cosine_similarity(user_embedding, rec.embedding)
            if score > best_score:
                best_score = score
                best_record = rec

        if best_record is None or best_score < MIN_MATCH_THRESHOLD:
            results.append(
                {
                    "category": category.upper(),
                    "available": False,
                    "full_name": "Unavailable",
                    "image_url": None,
                }
            )
        else:
            results.append(
                {
                    "category": category.upper(),
                    "available": True,
                    "full_name": best_record.full_name,
                    "image_url": f"/api/celebrity-image/{best_record.image_path}",
                }
            )

    return results
