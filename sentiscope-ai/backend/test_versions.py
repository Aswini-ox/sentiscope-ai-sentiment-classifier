import csv
import io

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend import database, main, model_service
from backend.test_api import StubModel, client as client, create


def test_aliases_and_filtered_reports(client):
    http, _ = client
    assert http.get("/api/model-info").json() == http.get("/api/model").json()
    create(http, "good one")
    create(http, "bad two")
    response = http.post("/api/analyze/bulk", files={"file": ("bulk.csv", b"text,ignored\ngood three," + b"a" * 200000 + b"\n", "text/csv")})
    assert response.status_code == 201, response.text
    assert response.json()["items"][0]["model_version"] == "test-v1"
    for params in ({}, {"sentiment": "positive"}, {"source": "batch"}, {"search": "missing"}, {"date_to": "2000-01-01"}):
        summary = http.get("/api/reports", params=params)
        assert summary.status_code == 200
        assert summary.json() == http.get("/api/analytics", params=params).json()
        assert summary.json()["total"] == http.get("/api/history", params=params).json()["total"]
    assert http.get("/api/reports", params={"sentiment": "invalid"}).status_code == 422


@pytest.mark.parametrize("path", ["/api/analyze/batch", "/api/analyze/bulk"])
def test_bulk_alias_limits_and_origin(client, path):
    http, _ = client
    oversize = b"text\n" + b"x" * (2 * 1024 * 1024)
    assert http.post(path, files={"file": ("input.csv", oversize, "text/csv")}).status_code == 413
    assert http.post(path, files={"file": ("input.csv", b"text\na\n", "text/csv")}, headers={"Origin": "https://untrusted.example"}).status_code == 403
    assert http.get("/api/history").json()["total"] == 0


def test_version_snapshots_and_exports(client, monkeypatch):
    http, sessions = client
    first = create(http, "good first")

    class ModelTwo(StubModel):
        def info(self):
            return {"model_version": "test-v2", "version": "other", "trained_at_utc": "2026-01-01T00:00:00Z"}

    monkeypatch.setattr(model_service, "_model", ModelTwo())
    second = create(http, "bad second")
    batch = http.post("/api/analyze/bulk", files={"file": ("input.csv", b"text\ngood third\nbad fourth\n", "text/csv")}).json()
    assert first["model_version"] == "test-v1"
    assert second["model_version"] == "test-v2"
    assert all(item["model_version"] == "test-v2" for item in batch["items"])
    assert http.get(f"/api/history/{first['id']}").json()["model_version"] == "test-v1"
    with sessions() as db:
        assert db.get(database.Analysis, first["id"]).model_version == "test-v1"
    rows = list(csv.DictReader(io.StringIO(http.get("/api/reports/csv").content.decode("utf-8-sig"))))
    assert {row["model_version"] for row in rows} == {"test-v1", "test-v2"}
    captured = []
    paragraph = main.Paragraph

    def capture(text, *args, **kwargs):
        captured.append(text)
        return paragraph(text, *args, **kwargs)

    monkeypatch.setattr(main, "Paragraph", capture)
    assert http.get("/api/reports/pdf").content.startswith(b"%PDF-")
    assert "Model version: test-v1" in captured and "Model version: test-v2" in captured


def test_version_fallback_unknown_and_invalid_metadata(client, monkeypatch):
    http, _ = client

    class MetadataModel(StubModel):
        metadata: dict[str, str] | None = {"version": "v3", "trained_at_utc": "2026-02-01T00:00:00Z"}

        def info(self):
            return self.metadata

    model = MetadataModel()
    monkeypatch.setattr(model_service, "_model", model)
    assert create(http, "one")["model_version"] == "v3"
    model.metadata = {"trained_at_utc": "2026-02-01T00:00:00Z"}
    assert create(http, "two")["model_version"] == "2026-02-01T00:00:00Z"
    model.metadata = {"version": "\u0000", "model_version": " ", "name": "not-a-version"}
    unknown = create(http, "three")
    assert unknown["model_version"] is None
    rows = list(csv.DictReader(io.StringIO(http.get("/api/reports/csv").content.decode("utf-8-sig"))))
    assert next(row for row in rows if row["id"] == str(unknown["id"]))["model_version"] == ""
    before = http.get("/api/history").json()["total"]
    model.metadata = None
    failure = http.post("/api/analyze", json={"text": "four"})
    assert failure.status_code == 503
    assert http.get("/api/history").json()["total"] == before


def test_version_csv_formula_is_escaped(client, monkeypatch):
    http, _ = client

    class FormulaModel(StubModel):
        def info(self):
            return {"version": "=danger"}

    monkeypatch.setattr(model_service, "_model", FormulaModel())
    assert create(http, "test")["model_version"] == "=danger"
    rows = list(csv.DictReader(io.StringIO(http.get("/api/reports/csv").content.decode("utf-8-sig"))))
    assert rows[0]["model_version"] == "'=danger"


def test_existing_database_requires_and_supports_documented_migration(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}", connect_args={"check_same_thread": False})
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE analyses (id INTEGER PRIMARY KEY, text TEXT NOT NULL, sentiment VARCHAR(16) NOT NULL, decision_score FLOAT NOT NULL, important_words JSON NOT NULL, source VARCHAR(16) NOT NULL, created_at DATETIME NOT NULL)")
        connection.exec_driver_sql("INSERT INTO analyses VALUES (1, 'old', 'positive', 0.2, '[]', 'single', '2026-01-01 00:00:00')")
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(model_service, "_model", StubModel())

    def override_db():
        with sessions() as session:
            yield session

    main.app.dependency_overrides[database.get_db] = override_db
    try:
        with TestClient(main.app, raise_server_exceptions=False) as http:
            assert http.get("/api/health").status_code == 503
            with engine.begin() as connection:
                connection.exec_driver_sql("ALTER TABLE analyses ADD COLUMN model_version TEXT NULL")
            assert http.get("/api/health").status_code == 200
            assert http.get("/api/history/1").json()["model_version"] is None
            assert create(http, "new")["model_version"] == "test-v1"
            assert http.get("/api/history/1").json()["model_version"] is None
    finally:
        main.app.dependency_overrides.clear()
        engine.dispose()


@pytest.mark.parametrize("path", ["/api/analyze/batch", "/api/analyze/bulk"])
def test_batch_requires_csv_filename_and_valid_content(client, monkeypatch, path):
    http, _ = client

    class CountingModel(StubModel):
        calls = 0

        def predict(self, texts):
            self.calls += 1
            return super().predict(texts)

    model = CountingModel()
    monkeypatch.setattr(model_service, "_model", model)
    for filename in ("input.txt", "input.csv.exe", "input", ".csv", "folder.csv/other.txt", "folder.csv/", ""):
        response = http.post(path, files={"file": (filename, b"text\nvalid text\n", "text/csv")})
        assert response.status_code == 422, (filename, response.text)
    assert model.calls == 0
    assert http.get("/api/history").json()["total"] == 0
    malformed = http.post(path, files={"file": ("input.CSV", b"text\n\"unclosed", "text/csv")})
    assert malformed.status_code == 422 and model.calls == 0
    assert http.get("/api/history").json()["total"] == 0
    for filename in ("input.csv", "INPUT.CSV", "folder/review.CsV", "C:\\fakepath\\review.CSV"):
        response = http.post(path, files={"file": (filename, b"text\nvalid text\n", "text/plain")})
        assert response.status_code == 201, (filename, response.text)
    assert model.calls == 4
    assert http.get("/api/history").json()["total"] == 4
