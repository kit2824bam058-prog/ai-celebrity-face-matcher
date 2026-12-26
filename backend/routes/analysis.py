"""AI face analysis pipeline, live status tracking, and results retrieval routes."""

from __future__ import annotations

import hmac
import json
import logging
import threading
import uuid
from pathlib import Path
from typing import Any

from flask import Blueprint, jsonify, request, send_file

from backend.celebrity_database import load_celebrity_database, resolve_celebrity_image
from backend.config import RESULTS_STORE_DIR
from backend.face_detector import (
    FaceDetectionError,
    detect_and_embed,
    optional_gemini_visual_check,
)
from backend.face_matcher import match_celebrities
from backend.routes.upload import get_upload_entry, remove_upload_file

logger = logging.getLogger(__name__)

analysis_bp = Blueprint("analysis", __name__)

_jobs_lock = threading.Lock()
_jobs: dict[str, dict[str, Any]] = {}

STAGES = [
    {"id": 1, "label": "Uploading image"},
    {"id": 2, "label": "Detecting face"},
    {"id": 3, "label": "Extracting facial features"},
    {"id": 4, "label": "Comparing celebrity faces"},
    {"id": 5, "label": "Finding Hero, Heroine and Villain matches"},
]


def _update_job(job_id: str, **updates: Any) -> None:
    with _jobs_lock:
        if job_id in _jobs:
            _jobs[job_id].update(updates)


def _run_analysis_worker(job_id: str, upload_id: str, image_path: Path, token: str) -> None:
    """Execute the real face-matching pipeline and update live stage status."""
    try:
        # Stage 2: Detecting face
        _update_job(job_id, stage=2, progress=25, stage_label=STAGES[1]["label"])
        detected = detect_and_embed(image_path)

        # Share normalized bbox & landmarks for real-time scanning overlay
        _update_job(
            job_id,
            bbox=detected.bbox_norm,
            landmarks=detected.landmarks_norm,
        )

        # Stage 3: Extracting facial features
        _update_job(job_id, stage=3, progress=50, stage_label=STAGES[2]["label"])
        # Optional Gemini visual check (non-blocking, never used for identity matching)
        optional_gemini_visual_check(image_path)

        # Stage 4: Comparing celebrity faces
        _update_job(job_id, stage=4, progress=75, stage_label=STAGES[3]["label"])
        load_celebrity_database()

        # Stage 5: Finding Hero, Heroine and Villain matches
        _update_job(job_id, stage=5, progress=92, stage_label=STAGES[4]["label"])
        matches = match_celebrities(detected.embedding)

        result_payload = {
            "result_id": job_id,
            "token": token,
            "matches": matches,
        }

        result_file = RESULTS_STORE_DIR / f"{job_id}.json"
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result_payload, f, indent=2)

        _update_job(
            job_id,
            status="completed",
            stage=5,
            progress=100,
            stage_label=STAGES[4]["label"],
            result_id=job_id,
        )
    except FaceDetectionError as exc:
        _update_job(job_id, status="failed", error=str(exc))
    except Exception as exc:
        logger.exception("Analysis failed for job %s: %s", job_id, exc)
        _update_job(
            job_id,
            status="failed",
            error="An unexpected error occurred during facial analysis.",
        )
    finally:
        # Delete temporary uploaded user photograph after processing
        remove_upload_file(upload_id)


@analysis_bp.route("/api/analyze", methods=["POST"])
def start_analysis():
    """Start asynchronous facial analysis for a validated upload_id."""
    data = request.get_json(silent=True) or {}
    upload_id = str(data.get("upload_id", "")).strip()
    token = str(data.get("token", "")).strip()

    if not upload_id or not token:
        return jsonify({"error": "Missing upload_id or token."}), 400

    entry = get_upload_entry(upload_id, token)
    if not entry:
        return jsonify({"error": "Invalid or expired upload reference."}), 403

    image_path = Path(entry["path"])
    if not image_path.is_file():
        return jsonify({"error": "Uploaded image not found."}), 404

    job_id = uuid.uuid4().hex
    with _jobs_lock:
        _jobs[job_id] = {
            "job_id": job_id,
            "token": token,
            "status": "processing",
            "stage": 1,
            "progress": 10,
            "stage_label": STAGES[0]["label"],
            "stages": STAGES,
            "bbox": None,
            "landmarks": [],
            "result_id": None,
            "error": None,
        }

    thread = threading.Thread(
        target=_run_analysis_worker,
        args=(job_id, upload_id, image_path, token),
        daemon=True,
    )
    thread.start()

    return jsonify({"job_id": job_id, "status": "processing"}), 202


@analysis_bp.route("/api/status/<job_id>", methods=["GET"])
def get_analysis_status(job_id: str):
    """Return live backend processing status for the analysis page."""
    token = request.args.get("token") or request.headers.get("X-Upload-Token") or ""
    with _jobs_lock:
        job = _jobs.get(job_id)
        if not job or not hmac.compare_digest(job["token"], token):
            return jsonify({"error": "Analysis job not found or unauthorized."}), 404

        return jsonify(
            {
                "job_id": job["job_id"],
                "status": job["status"],
                "stage": job["stage"],
                "progress": job["progress"],
                "stage_label": job["stage_label"],
                "stages": job["stages"],
                "bbox": job["bbox"],
                "landmarks": job["landmarks"],
                "result_id": job["result_id"],
                "error": job["error"],
            }
        )


@analysis_bp.route("/api/results/<result_id>", methods=["GET"])
def get_results(result_id: str):
    """Return completed celebrity matches (category, full name, image URL only)."""
    token = request.args.get("token") or request.headers.get("X-Upload-Token") or ""
    result_file = RESULTS_STORE_DIR / f"{result_id}.json"
    if not result_file.is_file():
        return jsonify({"error": "Results not found."}), 404

    with open(result_file, "r", encoding="utf-8") as f:
        payload = json.load(f)

    if not hmac.compare_digest(str(payload.get("token", "")), token):
        return jsonify({"error": "Unauthorized access to results."}), 403

    return jsonify(
        {
            "result_id": payload["result_id"],
            "matches": payload["matches"],
        }
    )


@analysis_bp.route("/api/celebrity-image/<path:rel_path>", methods=["GET"])
def serve_celebrity_image(rel_path: str):
    """Serve verified celebrity reference photographs from celebrity_dataset/."""
    resolved = resolve_celebrity_image(rel_path)
    if not resolved:
        return jsonify({"error": "Celebrity image not found."}), 404
    return send_file(resolved)
