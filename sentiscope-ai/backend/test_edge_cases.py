import sys

from backend import model_service
from backend.test_api import client as client


def test_unavailable_model_is_degraded_and_safe(client, monkeypatch):
    http, _ = client
    monkeypatch.setattr(model_service, "_model", None)
    monkeypatch.setitem(sys.modules, "ml.model", None)
    assert http.get("/api/health").json() == {"status": "degraded", "database": "ok", "model": "unavailable"}
    assert http.get("/api/model").status_code == 503
    assert http.post("/api/analyze", json={"text": "test"}).status_code == 503
    assert http.get("/api/history").json()["total"] == 0


def test_large_page_and_unused_csv_column(client):
    http, _ = client
    result = http.post("/api/analyze/batch", files={"file": ("a.csv", b"text,other\nhello," + b"x" * 200000 + b"\n", "text/csv")})
    assert result.status_code == 201, result.text
    page = http.get("/api/history", params={"page": "99999999999999999999999"})
    assert page.status_code == 200 and page.json()["items"] == [] and page.json()["total"] == 1


def test_invalid_unicode_and_search_are_rejected(client):
    http, _ = client
    response = http.post("/api/analyze", content=b'{"text":"\\ud800"}', headers={"content-type": "application/json"})
    assert response.status_code == 422
    assert http.get("/api/history?search=%00").status_code == 422
    assert http.get("/api/history").json()["total"] == 0
