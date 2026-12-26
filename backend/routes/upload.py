"""Image upload, validation, and temporary preview routes."""

from __future__ import annotations

import hmac
import secrets
import uuid
from pathlib import Path

from flask import Blueprint, jsonify, request, send_file
from PIL import Image

from backend.config import ALLOWED_EXTENSIONS, MAX_CONTENT_LENGTH_MB, TMP_UPLOAD_DIR
from backend.face_detector import FaceDetectionError, detect_and_embed

upload_bp = Blueprint("upload", __name__)

# In-memory registry mapping upload_id -> {path, token}
_upload_registry: dict[str, dict[str, str]] = {}


def get_upload_entry(upload_id: str, token: str | None) -> dict[str, str] | None:
    """Return upload metadata only if upload_id exists and token matches."""
    entry = _upload_registry.get(upload_id)
    if not entry or not token:
        return None
    if not hmac.compare_digest(entry["token"], token):
        return None
    return entry


def remove_upload_file(upload_id: str) -> None:
    """Delete the temporary uploaded image from disk and registry."""
    entry = _upload_registry.pop(upload_id, None)
    if entry:
        path = Path(entry["path"])
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass


def _is_allowed_extension(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@upload_bp.route("/api/upload", methods=["POST"])
def upload_image():
    """Accept, validate, and register a user-uploaded portrait image."""
    if "image" not in request.files:
        return jsonify({"error": "No image file provided."}), 400

    file = request.files["image"]
    if not file or not file.filename:
        return jsonify({"error": "No image selected."}), 400

    if not _is_allowed_extension(file.filename):
        return (
            jsonify(
                {
                    "error": "Unsupported file format. Please upload a JPG, JPEG, PNG, or WEBP image."
                }
            ),
            400,
        )

    ext = file.filename.rsplit(".", 1)[1].lower()
    upload_id = uuid.uuid4().hex
    token = secrets.token_urlsafe(24)
    dest_path = TMP_UPLOAD_DIR / f"{upload_id}.{ext}"

    try:
        file.save(dest_path)

        # Verify actual image integrity with Pillow
        try:
            with Image.open(dest_path) as img:
                img.verify()
        except Exception:
            dest_path.unlink(missing_ok=True)
            return jsonify({"error": "The uploaded file is not a valid image."}), 400

        # Validate that a detectable human face is present
        try:
            detected = detect_and_embed(dest_path)
        except FaceDetectionError as exc:
            dest_path.unlink(missing_ok=True)
            return jsonify({"error": str(exc), "code": "NO_FACE_DETECTED"}), 422

        _upload_registry[upload_id] = {
            "path": str(dest_path),
            "token": token,
            "det_score": f"{detected.det_score:.4f}",
        }

        return (
            jsonify(
                {
                    "upload_id": upload_id,
                    "token": token,
                    "message": "Image validated successfully.",
                }
            ),
            201,
        )
    except Exception:
        dest_path.unlink(missing_ok=True)
        return jsonify({"error": "Failed to process uploaded image."}), 500


@upload_bp.route("/api/upload-preview/<upload_id>", methods=["GET"])
def get_upload_preview(upload_id: str):
    """Serve the temporary uploaded image only to the owning session token."""
    token = request.args.get("token") or request.headers.get("X-Upload-Token")
    entry = get_upload_entry(upload_id, token)
    if not entry:
        return jsonify({"error": "Unauthorized or expired upload reference."}), 403

    path = Path(entry["path"])
    if not path.is_file():
        return jsonify({"error": "Temporary image is no longer available."}), 404

    return send_file(path)


@upload_bp.app_errorhandler(413)
def handle_file_too_large(_err):
    return (
        jsonify(
            {"error": f"Image exceeds maximum allowed size of {MAX_CONTENT_LENGTH_MB} MB."}
        ),
        413,
    )
