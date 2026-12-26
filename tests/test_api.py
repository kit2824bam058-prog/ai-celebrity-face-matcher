"""End-to-end API and security tests for AI Celebrity Face Matcher."""

from __future__ import annotations

import io
import time
from pathlib import Path

import pytest
from PIL import Image

from backend.app import create_app
from backend.config import DATASET_DIR, TMP_UPLOAD_DIR


@pytest.fixture(scope="module")
def client():
    app = create_app(preload_models=True)
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"


def test_invalid_file_format(client):
    data = {"image": (io.BytesIO(b"not an image"), "notes.txt")}
    resp = client.post("/api/upload", data=data, content_type="multipart/form-data")
    assert resp.status_code == 400
    assert "Unsupported file format" in resp.get_json()["error"]


def test_corrupted_image(client):
    data = {"image": (io.BytesIO(b"corrupted-jpeg-bytes"), "broken.jpg")}
    resp = client.post("/api/upload", data=data, content_type="multipart/form-data")
    assert resp.status_code == 400


def test_no_face_detected(client):
    buf = io.BytesIO()
    Image.new("RGB", (300, 300), color=(20, 30, 40)).save(buf, format="PNG")
    buf.seek(0)
    data = {"image": (buf, "blank.png")}
    resp = client.post("/api/upload", data=data, content_type="multipart/form-data")
    assert resp.status_code == 422
    payload = resp.get_json()
    assert payload["code"] == "NO_FACE_DETECTED"


def test_full_upload_analyze_results_workflow(client):
    # Use a real celebrity portrait as a test face input
    sample_img = next((DATASET_DIR / "hero").glob("*.jpg"))
    with open(sample_img, "rb") as f:
        resp = client.post(
            "/api/upload",
            data={"image": (f, "portrait.jpg")},
            content_type="multipart/form-data",
        )
    assert resp.status_code == 201
    up_data = resp.get_json()
    upload_id = up_data["upload_id"]
    token = up_data["token"]

    # Unauthorized preview access should fail
    unauth = client.get(f"/api/upload-preview/{upload_id}?token=wrong-token")
    assert unauth.status_code == 403

    # Authorized preview access should succeed before analysis completes
    auth_prev = client.get(f"/api/upload-preview/{upload_id}?token={token}")
    assert auth_prev.status_code == 200
    auth_prev.close()

    # Start analysis
    start_resp = client.post(
        "/api/analyze",
        json={"upload_id": upload_id, "token": token},
    )
    assert start_resp.status_code == 202
    job_id = start_resp.get_json()["job_id"]

    # Poll until completed
    status_data = {}
    for _ in range(40):
        st_resp = client.get(f"/api/status/{job_id}?token={token}")
        assert st_resp.status_code == 200
        status_data = st_resp.get_json()
        if status_data["status"] in {"completed", "failed"}:
            break
        time.sleep(0.2)

    assert status_data["status"] == "completed", status_data.get("error")
    result_id = status_data["result_id"]

    # Temporary uploaded image must be deleted after processing
    leftover = list(TMP_UPLOAD_DIR.glob(f"{upload_id}.*"))
    assert leftover == []

    # Retrieve final results
    res_resp = client.get(f"/api/results/{result_id}?token={token}")
    assert res_resp.status_code == 200
    matches = res_resp.get_json()["matches"]
    assert len(matches) == 3
    assert [m["category"] for m in matches] == ["HERO", "HEROINE", "VILLAIN"]

    # Strict output rule: no similarity scores, descriptions, or extra fields
    allowed_keys = {"category", "available", "full_name", "image_url"}
    for match in matches:
        assert set(match.keys()) == allowed_keys
        if match["available"]:
            img_resp = client.get(match["image_url"])
            assert img_resp.status_code == 200
            img_resp.close()


def test_no_api_key_in_frontend():
    frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
    for js_file in (frontend_dir / "js").glob("*.js"):
        content = js_file.read_text(encoding="utf-8")
        assert "GEMINI_API_KEY" not in content
        assert "AIza" not in content
