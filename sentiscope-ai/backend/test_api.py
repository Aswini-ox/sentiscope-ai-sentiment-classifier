import csv
import io
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend import database, main, model_service


class StubModel:
    def predict(self, texts):
        return [{"sentiment": "negative" if "bad" in text.lower() else "positive",
                 "decision_score": -0.5 if "bad" in text.lower() else 0.75,
                 "important_words": ["Good", "good"] if "good" in text.lower() else ["bad"]}
                for text in texts]

    def info(self):
        return {"name": "test-model", "model_version": "test-v1"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(model_service, "_model", StubModel())

    def override_db():
        with sessions() as session:
            yield session

    main.app.dependency_overrides[database.get_db] = override_db
    with TestClient(main.app, raise_server_exceptions=False) as test_client:
        yield test_client, sessions
    main.app.dependency_overrides.clear()
    engine.dispose()


def create(client, text):
    response = client.post("/api/analyze", json={"text": text})
    assert response.status_code == 201, response.text
    return response.json()


def upload(client, content):
    return client.post("/api/analyze/batch", files={"file": ("input.csv", content, "text/csv")})


def test_health_info_single_persistence_and_validation(client):
    http, sessions = client
    assert http.get("/api/health").json() == {"status": "ok", "database": "ok", "model": "ready"}
    assert http.get("/api/model").json() == {"name": "test-model", "model_version": "test-v1"}
    item = create(http, "  Good result  ")
    assert item["text"] == "Good result"
    assert item["sentiment"] == "positive" and item["source"] == "single"
    assert item["model_version"] == "test-v1"
    assert item["important_words"] == ["Good", "good"] and item["created_at"].endswith("Z")
    with sessions() as db:
        assert db.get(database.Analysis, item["id"]).text == "Good result"
    assert http.get(f"/api/history/{item['id']}").json() == item
    for text in [" ", "x" * 5001, "a\u0000b"]:
        assert http.post("/api/analyze", json={"text": text}).status_code == 422
    assert http.post("/api/analyze", json={"text": 1}).status_code == 422
    assert http.get("/api/history").json()["total"] == 1


def test_csv_atomic_batch_and_limits(client):
    http, _ = client
    result = upload(http, b'\xef\xbb\xbftext,ignored\n"Good, day",1\nbad,2\n')
    assert result.status_code == 201, result.text
    assert result.json()["count"] == 2
    assert [item["text"] for item in result.json()["items"]] == ["Good, day", "bad"]
    assert all(item["source"] == "batch" for item in result.json()["items"])
    for data in [b"", b"wrong\nfoo\n", b"text,text\na,b\n", b"text\nok\n \n", b'text\n"unclosed', b"text\nok\na,b\n", b"text\n\xff\n", b"text\n" + b"ok\n" * 1001]:
        assert upload(http, data).status_code == 422
    assert upload(http, b"text\n" + b"x" * (2 * 1024 * 1024)).status_code == 413
    assert http.get("/api/history").json()["total"] == 2


def test_filters_pagination_sort_and_analytics(client):
    http, sessions = client
    first = create(http, "Good 100%")
    second = create(http, "bad_thing")
    third = create(http, "Good other")
    with sessions() as db:
        db.get(database.Analysis, first["id"]).created_at = datetime(2026, 1, 1, 23, 59)
        db.get(database.Analysis, second["id"]).created_at = datetime(2026, 1, 2)
        db.get(database.Analysis, third["id"]).created_at = datetime(2026, 1, 2, 12)
        db.commit()
    page = http.get("/api/history", params={"page": 2, "page_size": 1, "sort_by": "id", "order": "asc"}).json()
    assert page["total"] == 3 and page["total_pages"] == 3 and page["items"][0]["id"] == second["id"]
    assert http.get("/api/history", params={"search": "%"}).json()["total"] == 1
    assert http.get("/api/history", params={"search": "_"}).json()["total"] == 1
    assert http.get("/api/history", params={"sentiment": "positive", "date_to": "2026-01-01"}).json()["total"] == 1
    assert http.get("/api/history", params={"date_from": "2026-01-03", "date_to": "2026-01-01"}).status_code == 422
    assert http.get("/api/history", params={"page_size": 101}).status_code == 422
    stats = http.get("/api/analytics", params={"date_from": "2026-01-02"}).json()
    assert stats["total"] == 2 and stats["sentiments"] == {"positive": 1, "negative": 1, "neutral": 0}
    assert stats["daily"] == [{"date": "2026-01-02", "positive": 1, "negative": 1, "neutral": 0, "total": 2}]
    assert stats["top_words"] == [{"word": "good", "count": 2}, {"word": "bad", "count": 1}]
    assert stats["average_decision_score"] == 0.125


def test_reports_and_delete_confirmation(client):
    http, _ = client
    first = create(http, "=SUM(1,2)")
    create(http, "bad result")
    report = http.get("/api/reports/csv", params={"sentiment": "positive"})
    assert report.status_code == 200 and report.content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.DictReader(io.StringIO(report.content.decode("utf-8-sig"))))
    assert len(rows) == 1 and rows[0]["text"] == "'=SUM(1,2)"
    assert rows[0]["id"] == str(first["id"])
    pdf = http.get("/api/reports/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
    assert http.request("DELETE", "/api/history", json={"confirm": "yes"}).status_code == 422
    assert http.get("/api/history").json()["total"] == 2
    assert http.delete(f"/api/history/{first['id']}").json() == {"deleted": 1}
    assert http.delete(f"/api/history/{first['id']}").status_code == 404
    assert http.request("DELETE", "/api/history", json={"confirm": "DELETE ALL"}).json() == {"deleted": 1}
    assert http.get("/api/analytics").json()["average_decision_score"] is None


def test_model_failure_is_safe_and_no_partial_writes(client, monkeypatch):
    http, _ = client

    class BrokenModel:
        def predict(self, texts):
            raise RuntimeError("secret data")

        def info(self):
            return {}

    monkeypatch.setattr(model_service, "_model", BrokenModel())
    result = upload(http, b"text\none\ntwo\n")
    assert result.status_code == 503 and "secret" not in result.text
    assert http.get("/api/history").json()["total"] == 0

    class BadResults(BrokenModel):
        def predict(self, texts):
            return [{"sentiment": "positive", "decision_score": float("nan"), "important_words": []}]

    monkeypatch.setattr(model_service, "_model", BadResults())
    assert http.post("/api/analyze", json={"text": "hello"}).status_code == 503
    assert http.get("/api/history").json()["total"] == 0


def test_cors_and_invalid_requests(client):
    http, _ = client
    headers = {"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    response = http.options("/api/analyze", headers=headers)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    headers["Origin"] = "https://untrusted.example"
    assert "access-control-allow-origin" not in http.options("/api/analyze", headers=headers).headers
    assert http.get("/api/history/99999").status_code == 404
    response = http.post("/api/analyze", json={"text": "private" * 1000})
    assert response.status_code == 422 and "private" not in response.text


def test_postgres_url_configuration(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://user:password@localhost/db")
    assert database.database_url() == "postgresql+psycopg://user:password@localhost/db"
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/db")
    assert database.database_url() == "postgresql+psycopg://localhost/db"


def test_cross_origin_writes_are_rejected(client):
    http, _ = client
    files = {"file": ("input.csv", b"text\nmalicious entry\n", "text/csv")}
    response = http.post("/api/analyze/batch", files=files, headers={"Origin": "https://untrusted.example"})
    assert response.status_code == 403
    assert http.get("/api/history").json()["total"] == 0
    response = http.post("/api/analyze/batch", files=files, headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 201
    response = http.post("/api/analyze", json={"text": "same-origin"}, headers={"Origin": "http://testserver"})
    assert response.status_code == 201
