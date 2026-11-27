# SentiScope AI

A single-user sentiment analysis workspace for English product reviews. A React/Vite frontend talks to a FastAPI backend using a bundled TF-IDF + LinearSVC model. Analyze one review or a CSV, explore saved history and analytics, and export CSV or PDF reports. There is no login by design.

> **Security:** This is not safe to expose to the public Internet as-is. There is no authentication, authorization, secure multitenancy, or rate limiting. Anyone with API access can read and delete the shared history. CORS and origin checks are not access control. Use only on a trusted network, or add appropriate authentication, authorization, isolation and rate limiting before public deployment. Do not submit sensitive data to an untrusted deployment.

## Requirements

- Python 3.10–3.13; Python 3.13 is a suitable default. The ML packages are pinned in `requirements-ml.txt` to match the serialized model.
- Node.js 20.19+ within the 20.x series, or 22.12+; npm is required. Node 22.14.0 is an example supported version.
- The bundled `ml/artifacts/sentiment_pipeline.joblib` and `ml/artifacts/metadata.json` must both be present and trusted. The data snapshot is `ml/data/customer_reviews.jsonl`. Include these files when copying or deploying the project. Never load an untrusted joblib artifact: it can execute code.

## Local installation and run

Run these commands from the project root. On Windows, activate the virtual environment with `.venv\Scripts\activate` instead.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The root requirements file includes both the ML and backend requirements. The fitted model is already bundled; training is **optional**. To retrain from the bundled data:

```sh
python ml/train.py
```

Training overwrites the model artifact and metadata; back them up first if you need to preserve the packaged version. For normal use, start the API from the project root:

```sh
uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, from the project root:

```sh
cd frontend
npm ci
npm run dev
```

Open the local address printed by Vite, normally `http://localhost:5173`. The development server proxies `/api` to `http://127.0.0.1:8000`. Check `http://127.0.0.1:8000/api/health` for both `database: ok` and `model: ready`; HTTP 200 alone can also mean a degraded model. API documentation is at `http://127.0.0.1:8000/docs`. If the model cannot load, the server stays up but model-dependent requests return 503. See `backend/API.md` for endpoints and error details.

## Configuration

Set environment variables in the shell or hosting service before starting or building; the backend does not automatically load a `.env` file.

| Variable | Where | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | Backend runtime | SQLAlchemy database URL. Defaults to the project-root `sentiscope.db` SQLite file. `postgres://` and `postgresql://` URLs use psycopg 3. |
| `CORS_ORIGINS` | Backend runtime | Comma-separated exact allowed browser origins, with scheme and port, but no path or trailing slash. Defaults to `http://localhost:5173,http://127.0.0.1:5173`. Wildcards and credentials are not enabled. |
| `VITE_PROXY_TARGET` | Vite development server | Proxy target for `/api`, default `http://127.0.0.1:8000`. Set in the shell before `npm run dev`. It does not configure a production static site. |
| `VITE_API_BASE_URL` | Frontend build/dev | API base URL, default `/api`. For a separately hosted API, set the full HTTPS API URL **including `/api`**, before building. Vite embeds it in the frontend bundle; rebuild after changes and never put secrets in Vite variables. |
| `PORT` | Render backend runtime | Provided by Render and consumed by the start command below; the app itself does not read it. |

If `VITE_API_BASE_URL` is set to an absolute URL during development, the browser calls that URL directly instead of using Vite's proxy, and the backend must allow the frontend origin. For other production setups, provide a reverse proxy for `/api` or set the full API URL. Do not use `npm run preview` as a production API proxy.

SQLite is convenient locally, but the default database on Render's ephemeral filesystem can disappear on restart or redeploy. Use appropriately managed persistent storage and backups for data you need to retain. PostgreSQL URL conversion is tested, but a live PostgreSQL deployment has not been tested. Tables are created at startup; no migrations are provided. For an older database missing `model_version`, back up and follow the migration in `backend/API.md`.

## CSV input

The bulk UI accepts UTF-8 CSV (with or without BOM), previews it, and lets you choose a text column. It sends only that selected column as `text`; other columns stay in the browser. Both the original and transformed files must be at most 2 MiB, with 1–1,000 data rows. Headers must be unique; rows must have the same number of columns, valid CSV quoting, and no blank rows. Selected text must contain 1–5,000 characters after trimming, with no NUL or unpaired surrogate.

For direct API uploads, use multipart field `file` with exactly one case-sensitive `text` header; other columns are ignored. The file limit is 2 MiB and the complete multipart request limit is 2 MiB plus 64 KiB. Configure any reverse proxy to allow a request body of at least that size, or it may reject valid uploads before they reach the API. A bad row rejects the entire batch without saving it. Example:

```csv
text
"The fabric feels soft and the fit is perfect."
"The item arrived damaged."
```

Batch results can be downloaded immediately; past batches are not separately identified in history. Reports export all matching records, not just the visible page. CSV preserves Unicode, while the PDF's standard fonts may not render all Unicode scripts.

## Tests and checks

From the project root, after installing Python dependencies and running `npm ci` in `frontend`:

```sh
python -m pytest -q -p no:cacheprovider backend
python -m unittest discover -s ml -p 'test_*.py' -v
cd frontend
npm test
npm run lint
npm run build
```

The backend integration test uses the real model when the artifact and dependencies are available; otherwise it skips. Optional backend lint and type checks require additional tools:

```sh
python -m pip install ruff mypy
ruff check --isolated --select E4,E7,E9,F --no-cache backend
mypy --ignore-missing-imports --follow-imports=silent --check-untyped-defs backend
```

Run these last commands from the project root. The automated backend tests use SQLite, not a live PostgreSQL server.

## Render deployment

**Do not deploy this unprotected API publicly.** The following describes the build configuration, not a security solution. First add real authentication and authorization, tenant isolation and rate limiting, or restrict both services to a trusted network using suitable external controls. Origin checks alone do not protect API reads, non-browser requests or shared data.

Assuming this directory is the repository root, create two Render services from the same repository. If it is a subdirectory, configure each service's root directory accordingly. Make sure the trusted model artifact and metadata are included in the repository/deployment; also include the data snapshot if retraining there.

1. **Python web service (API):** leave the root directory at the project root. Set `PYTHON_VERSION` to `3.13.2` and, for durable storage, set `DATABASE_URL` to a provisioned PostgreSQL connection URL. PostgreSQL has not been live-tested. Set `CORS_ORIGINS` to the exact HTTPS origin of the static site, without a trailing slash; add other trusted origins separated by commas if needed.
   - Build command: `python -m pip install -r requirements.txt`
   - Start command: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
   - Health check path: `/api/health`. Check the response body for model readiness as well as database health.
2. **Static site (frontend):** set root directory to `frontend`, `NODE_VERSION` to `22.14.0`, and `VITE_API_BASE_URL` to your API service's full HTTPS origin followed by `/api`, with no trailing slash. Set these before building.
   - Build command: `npm ci && npm run build`
   - Publish directory: `dist`
   - Add a **Rewrite** rule from `/*` to `/index.html` for client-side routes. The frontend uses the absolute API URL, so API requests go directly to the backend rather than this SPA rewrite.
3. Redeploy after changing frontend build variables. Verify the health response, single analysis, CSV upload, history and report downloads from the intended allowed origin. The default SQLite database is ephemeral on Render; a persistent database and backup plan are needed for durable history.

## Model, data and limitations

The model is trained on predominantly women's clothing reviews plus a smaller Walmart product-review sample. Its labels are rating-derived proxies: 1–2 stars are negative, 3 neutral, and 4–5 positive; they are not independently annotated sentiments. In the packaged product-group holdout, neutral recall was 33.77% and neutral F1 was 37.59%; validate on your own domain and do not rely on neutral detection. Performance can differ for other products, non-English text, sarcasm and short or unusual feedback. The decision score is a signed, unbounded margin difference, not a probability or confidence; important words are model features, not causal explanations.

The clothing dataset is published by [nicapotato](https://www.kaggle.com/datasets/nicapotato/womens-ecommerce-clothing-reviews), with CC0 1.0 declared by the publisher; the snapshot uses the [chibifire repack](https://huggingface.co/datasets/chibifire/kaggle-womens-ecom-clothing-reviews). The [Walmart Product Reviews Dataset](https://huggingface.co/datasets/crawlfeeds/walmart-reviews-dataset) is published by CrawlFeeds under its declared [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); attribute CrawlFeeds and link the source and license when sharing. These are publisher declarations, not independently verified rights to the underlying review text. Confirm rights for your intended use and redistribution; review text may contain personal information. See `ml/README.md` and `ml/artifacts/metadata.json` for attribution, provenance, evaluation and further limitations.
