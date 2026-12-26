"""Flask application entry point for AI Celebrity Face Matcher."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

# Ensure project root is on sys.path when running `python backend/app.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.celebrity_database import load_celebrity_database
from backend.config import (
    FLASK_DEBUG,
    FLASK_HOST,
    FLASK_PORT,
    FRONTEND_DIR,
    MAX_CONTENT_LENGTH,
    SECRET_KEY,
)
from backend.face_detector import get_face_app
from backend.routes.analysis import analysis_bp
from backend.routes.upload import upload_bp

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def create_app(preload_models: bool = True) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        static_folder=str(FRONTEND_DIR),
        static_url_path="",
    )
    app.config["SECRET_KEY"] = SECRET_KEY
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH
    CORS(app)

    app.register_blueprint(upload_bp)
    app.register_blueprint(analysis_bp)

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({"status": "ok"})

    @app.route("/")
    def index_page():
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.route("/<path:filename>")
    def frontend_files(filename: str):
        target = (FRONTEND_DIR / filename).resolve()
        if FRONTEND_DIR.resolve() in target.parents and target.is_file():
            return send_from_directory(FRONTEND_DIR, filename)
        return send_from_directory(FRONTEND_DIR, "index.html")

    if preload_models:
        try:
            get_face_app()
            load_celebrity_database()
        except Exception as exc:
            logging.getLogger(__name__).warning("Preload warning: %s", exc)

    return app


if __name__ == "__main__":
    application = create_app(preload_models=True)
    application.run(host=FLASK_HOST, port=FLASK_PORT, debug=FLASK_DEBUG, threaded=True)
