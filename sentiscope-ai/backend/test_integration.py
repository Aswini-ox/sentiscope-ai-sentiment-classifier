import importlib.util
from pathlib import Path

import pytest

from backend import model_service
from backend.test_api import client as client


def test_real_model_if_available(client, monkeypatch):
    root = Path(__file__).resolve().parent.parent
    if not (root / "ml" / "artifacts" / "sentiment_pipeline.joblib").exists() or importlib.util.find_spec("sklearn") is None:
        pytest.skip("ML model or dependencies not installed")
    http, _ = client
    monkeypatch.setattr(model_service, "_model", None)
    response = http.post("/api/analyze", json={"text": "I love this product. It works perfectly."})
    assert response.status_code == 201, response.text
    assert response.json()["sentiment"] in ("positive", "negative", "neutral")
    assert isinstance(response.json()["decision_score"], float)
    assert isinstance(response.json()["important_words"], list)
    info = http.get("/api/model").json()
    assert response.json()["model_version"] == info["trained_at_utc"]


@pytest.mark.parametrize("path", ["/api/analyze/batch", "/api/analyze/bulk"])
def test_streamed_upload_is_limited(client, path):
    http, _ = client
    boundary = "limit-test"

    def chunks():
        yield f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.csv\"\r\nContent-Type: text/csv\r\n\r\ntext\n".encode()
        for _ in range(34):
            yield b"x" * 65536
        yield f"\r\n--{boundary}--\r\n".encode()

    response = http.post(path, content=chunks(), headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    assert response.status_code == 413, response.text
    assert http.get("/api/history").json()["total"] == 0


def test_pdf_long_text(client):
    http, _ = client
    assert http.post("/api/analyze", json={"text": "x" * 5000}).status_code == 201
    assert http.get("/api/reports/pdf").status_code == 200


def test_real_model_batch_history_and_reports(client, monkeypatch):
    root = Path(__file__).resolve().parent.parent
    if not (root / "ml" / "artifacts" / "sentiment_pipeline.joblib").exists() or importlib.util.find_spec("sklearn") is None:
        pytest.skip("ML model or dependencies not installed")
    http, _ = client
    monkeypatch.setattr(model_service, "_model", None)
    data = b"text\nThe company reported a profit.\nThe company reported a loss.\n"
    response = http.post("/api/analyze/batch", files={"file": ("template.csv", data, "text/csv")})
    assert response.status_code == 201, response.text
    items = response.json()["items"]
    assert len(items) == 2 and all(item["source"] == "batch" for item in items)
    assert http.get("/api/history", params={"source": "batch"}).json()["total"] == 2
    assert http.get("/api/analytics").json()["total"] == 2
    assert http.get("/api/reports/csv").content.decode("utf-8-sig").count("\n") == 3
    assert http.get("/api/reports/pdf").content.startswith(b"%PDF-")
    assert http.request("DELETE", "/api/history", json={"confirm": "DELETE ALL"}).json()["deleted"] == 2
