# SentiScope AI backend API

Run from `sentiscope-ai/`: `uvicorn backend.main:app --host 127.0.0.1 --port 8000`. Install `backend/requirements.txt` and `requirements-ml.txt`. Interactive OpenAPI documentation: `/docs`. All routes below are prefixed `/api`. No authentication is implemented; do not expose this API to untrusted networks without adding real authentication and access controls, especially because history and deletion are shared globally.

## Configuration

- `DATABASE_URL`: SQLAlchemy URL; defaults to a SQLite file `sentiscope.db` in the project directory. PostgreSQL URLs `postgresql://...` and `postgres://...` use psycopg 3. Tables are created at startup; there is no migration system. Existing databases created before `model_version` was added need a manual migration; see below.
- `CORS_ORIGINS`: comma-separated exact origins. Defaults to `http://localhost:5173,http://127.0.0.1:5173`. No wildcard, no credentials. Browser-origin writes are rejected unless the Origin is the API’s own origin or one of these configured origins. Requests without an Origin remain allowed; this check is not authentication or a network access control.
- The ML integration imports `ml.model.load_model()` from the project directory. The returned object must implement `predict(list[str]) -> list[dict]` and `info() -> dict`. Each result requires `sentiment` (`positive`, `negative`, or `neutral`, lowercase), finite numeric `decision_score` (a model score, not necessarily a probability), and `important_words` (a list of strings). Inference runs as a single batch and results are persisted atomically. The server remains available if the model is missing or fails to load; model-dependent operations return 503, not fake predictions. For each inference, the same loaded model provides both predictions and metadata; the first usable nonempty string among `model_version`, `version`, and `trained_at_utc` from `.info()` is stored as `model_version`. The timestamp is a provenance fallback, not an artifact hash. If none exists, it is `null`; no version is invented. A failed or non-dictionary `.info()` causes inference to return 503 without saving.

## Data types and errors

An analysis record is `{"id":1,"text":"Great!","sentiment":"positive","decision_score":1.23,"important_words":["great"],"source":"single","model_version":"2026-01-01T00:00:00Z","created_at":"2026-01-01T12:00:00Z"}`. `source` is `single` or `batch`. Timestamps are UTC. Text is trimmed, must not contain NUL or unpaired Unicode surrogates, and must contain 1–5000 characters; leading/trailing whitespace is removed. No content is sent to third-party services by this backend. `model_version` is captured at inference and does not change when a model changes; historical unknowns are `null`. Non-batch request bodies are limited to 64 KiB.

Errors have `{"detail":"message"}`; request validation failures use 422 with a safe generic detail. 400 is malformed input, 404 is not found, 413 is oversized upload, 422 is invalid parameters/content, 503 is unavailable model or database, and 500 is an unexpected error. Error responses do not expose traces or submitted text.

## Endpoints

- `GET /api/health` → `{"status":"ok"|"degraded","database":"ok"|"unavailable","model":"ready"|"unavailable"}`. Returns 200 if the database is available, otherwise 503. Degraded means the model is unavailable.
- `GET /api/model` and `GET /api/model-info` (aliases) → the model's `.info()` dictionary; 503 if unavailable. Metadata is passed through, so the model must expose JSON-safe, non-sensitive values.
- `POST /api/analyze` with JSON `{"text":"..."}` → 201 with one analysis record.
- `POST /api/analyze/batch` and `POST /api/analyze/bulk` (aliases) with multipart form field `file`: the filename basename (after either `/` or `\` separators) must have at least one character before a case-insensitive `.csv` extension; missing or invalid filenames return 422 before content processing. The MIME type is not trusted as validation. The content must be UTF-8 or UTF-8 BOM CSV, maximum 2 MiB and 1,000 data rows; the complete multipart request is limited to 2 MiB plus 64 KiB of overhead. The header must contain exactly one case-sensitive `text` column; other columns are ignored. Each row must have a valid text and the correct number of columns. No empty CSV, blank rows, malformed quoting or duplicate headers. Invalid input rejects the whole file without saving anything. → 201 `{"count":2,"items":[record,record]}` in input order.
- `GET /api/history` → `{"items":[record],"total":0,"page":1,"page_size":20,"total_pages":0}`. Parameters: `page` (integer >=1, default 1), `page_size` (1–100, default 20), `sort_by` (`created_at`, `sentiment`, `decision_score`, `id`; default `created_at`), `order` (`asc` or `desc`, default `desc`), and the common filters below. Stable ties are resolved by `id` in the same order.
- `GET /api/history/{id}` → record; 404 if absent.
- `DELETE /api/history/{id}` → `{"deleted":1}`; 404 if absent.
- `DELETE /api/history` with JSON body `{"confirm":"DELETE ALL"}` → `{"deleted":N}`. Any other confirmation is rejected. This deletes all records, not just filtered records.
- `GET /api/analytics` and `GET /api/reports` (JSON aliases) with common filters → `{"total":N,"sentiments":{"positive":N,"negative":N,"neutral":N},"average_decision_score":number|null,"daily":[{"date":"YYYY-MM-DD","positive":N,"negative":N,"neutral":N,"total":N}],"top_words":[{"word":"...","count":N}]}`. Days are UTC and ascending; no empty days are synthesized. Words are counted case-insensitively over all stored important-word occurrences; top 10 sort by descending count, then alphabetically.
- `GET /api/reports/csv` and `GET /api/reports/pdf` accept the common filters and `sort_by`/`order` as for history; export all matches, ignoring pagination. CSV is UTF-8 with BOM and columns `id,text,sentiment,decision_score,important_words,source,model_version,created_at`; important words are JSON text, and spreadsheet-formula-leading fields are prefixed with an apostrophe. A null version is an empty CSV cell and is rendered as `not recorded` in PDF. PDF contains sentiment counts and the matching records including model version; its standard PDF fonts may not render all Unicode scripts. CSV preserves Unicode.

## Common filters

All filters are optional and combine with AND: `sentiment=positive|negative|neutral`, `source=single|batch`, `search` (1–200 characters, case-insensitive literal substring of text), `date_from=YYYY-MM-DD`, `date_to=YYYY-MM-DD`. Dates are inclusive UTC calendar days; `date_from` must not be after `date_to`. Search treats `%` and `_` literally. Case-insensitive search follows database collation; SQLite without an ICU extension folds ASCII letters only. Invalid filter values return 422.

## Existing database migration

Back up the database and stop all backend instances first. For a database whose `analyses` table predates this release, run `ALTER TABLE analyses ADD COLUMN model_version TEXT NULL;` once (works with SQLite and PostgreSQL), then restart. This deliberately leaves existing rows as `NULL`; never backfill them with the currently loaded model unless their original version is independently known. `create_all()` does not alter existing tables, and the health check reports an unmigrated database as unavailable. A new database needs no migration.

## Checks

Run from the project directory after installing `backend/requirements.txt` and `requirements-ml.txt`:

```sh
python -m pytest -q -p no:cacheprovider backend
ruff check --isolated --select E4,E7,E9,F --no-cache backend
mypy --ignore-missing-imports --follow-imports=silent --check-untyped-defs backend
```

The lint and type checks require separately installing `ruff` and `mypy`. The integration test uses the real model if its artifact and dependencies are available; otherwise it skips. A running PostgreSQL instance is required to verify PostgreSQL connectivity; the automated suite uses SQLite and checks URL conversion, not a live PostgreSQL database. See `ml/README.md` for the customer-review model, publisher-declared CC0/CC BY licenses, attribution and unverified underlying rights, plus model limitations.
