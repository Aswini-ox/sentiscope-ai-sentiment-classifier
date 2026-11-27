import csv
import io
import json
import os
from collections import Counter
from contextlib import asynccontextmanager
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal, cast
from xml.sax.saxutils import escape

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, field_validator
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from sqlalchemy import delete, func, select
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from .database import Analysis, Base, engine, get_db
from .model_service import get_model, model_info, predict


MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_ROWS = 1000
csv.field_size_limit(MAX_FILE_BYTES)
Sentiment = Literal["positive", "negative", "neutral"]
Source = Literal["single", "batch"]
SortBy = Literal["created_at", "sentiment", "decision_score", "id"]
Order = Literal["asc", "desc"]


def invalid_unicode(text: str) -> bool:
    return "\x00" in text or any(0xD800 <= ord(ch) <= 0xDFFF for ch in text)


def clean_text(text: str) -> str:
    text = text.strip()
    if not text or len(text) > 5000 or invalid_unicode(text):
        raise ValueError("Invalid text")
    return text


class AnalyzeRequest(BaseModel):
    text: str

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        return clean_text(value)


class DeleteRequest(BaseModel):
    confirm: Literal["DELETE ALL"]


class Record(BaseModel):
    id: int
    text: str
    sentiment: Sentiment
    decision_score: float
    important_words: list[str]
    source: Source
    model_version: str | None
    created_at: datetime


class Page(BaseModel):
    items: list[Record]
    total: int
    page: int
    page_size: int
    total_pages: int


class Batch(BaseModel):
    count: int
    items: list[Record]


class Filters:
    def __init__(
        self,
        sentiment: Sentiment | None = None,
        source: Source | None = None,
        search: str | None = Query(default=None, min_length=1, max_length=200),
        date_from: date | None = None,
        date_to: date | None = None,
    ):
        if search is not None and invalid_unicode(search):
            raise HTTPException(status_code=422, detail="Invalid search")
        if date_from and date_to and date_from > date_to:
            raise HTTPException(status_code=422, detail="Invalid date range")
        self.sentiment = sentiment
        self.source = source
        self.search = search
        self.date_from = date_from
        self.date_to = date_to

    def apply(self, statement):
        if self.sentiment:
            statement = statement.where(Analysis.sentiment == self.sentiment)
        if self.source:
            statement = statement.where(Analysis.source == self.source)
        if self.search is not None:
            statement = statement.where(Analysis.text.icontains(self.search, autoescape=True))
        if self.date_from:
            statement = statement.where(Analysis.created_at >= datetime.combine(self.date_from, time.min))
        if self.date_to:
            if self.date_to == date.max:
                statement = statement.where(Analysis.created_at <= datetime.max)
            else:
                statement = statement.where(Analysis.created_at < datetime.combine(self.date_to + timedelta(days=1), time.min))
        return statement


def sorted_query(statement, sort_by: SortBy, order: Order):
    column = getattr(Analysis, sort_by)
    order_column = column.asc() if order == "asc" else column.desc()
    tie = Analysis.id.asc() if order == "asc" else Analysis.id.desc()
    return statement.order_by(order_column, tie)


def record(row: Analysis) -> Record:
    created_at = row.created_at.replace(tzinfo=timezone.utc)
    return Record(id=row.id, text=row.text, sentiment=cast(Sentiment, row.sentiment), decision_score=row.decision_score,
                  important_words=row.important_words, source=cast(Source, row.source),
                  model_version=row.model_version, created_at=created_at)


def save_predictions(db: Session, texts: list[str], source: Source) -> list[Record]:
    results, model_version = predict(texts)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    rows = [Analysis(text=text, source=source, model_version=model_version, created_at=now, **result) for text, result in zip(texts, results)]
    db.add_all(rows)
    db.commit()
    return [record(row) for row in rows]


class BodyLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope.get("path", "")
        limit = MAX_FILE_BYTES + 65536 if path.rstrip("/") in ("/api/analyze/batch", "/api/analyze/bulk") else 65536
        headers = dict(scope.get("headers", []))
        origin = headers.get(b"origin")
        host = headers.get(b"host", b"").decode("latin-1")
        scheme = scope.get("scheme", "http")
        same_origin = f"{scheme}://{host}"
        if scope.get("method") in ("POST", "PUT", "PATCH", "DELETE") and origin is not None:
            if origin.decode("latin-1") not in origins and origin.decode("latin-1") != same_origin:
                response = JSONResponse({"detail": "Untrusted origin"}, status_code=403)
                return await response(scope, receive, send)
        try:
            length = int(headers.get(b"content-length", b"0"))
        except ValueError:
            length = 0
        if length > limit:
            response = JSONResponse({"detail": "Request too large"}, status_code=413)
            return await response(scope, receive, send)
        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                raise HTTPException(status_code=413, detail="Request too large")
            return message

        await self.app(scope, limited_receive, send)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        Base.metadata.create_all(engine)
    except SQLAlchemyError:
        pass
    try:
        get_model()
    except HTTPException:
        pass
    yield


app = FastAPI(title="SentiScope AI API", version="1.0.0", lifespan=lifespan)
app.add_middleware(BodyLimitMiddleware)
origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if origin.strip() and origin.strip() != "*"]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False,
                   allow_methods=["GET", "POST", "DELETE", "OPTIONS"], allow_headers=["Content-Type"])


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(status_code=422, content={"detail": "Invalid request"})


@app.exception_handler(SQLAlchemyError)
async def database_error(request, exc):
    return JSONResponse(status_code=503, content={"detail": "Database unavailable"})


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    database = "ok"
    model = "ready"
    try:
        db.execute(select(Analysis.id, Analysis.model_version).limit(1)).first()
    except SQLAlchemyError:
        database = "unavailable"
    try:
        get_model()
    except HTTPException:
        model = "unavailable"
    return JSONResponse(status_code=200 if database == "ok" else 503,
                        content={"status": "ok" if database == "ok" and model == "ready" else "degraded",
                                 "database": database, "model": model})


@app.get("/api/model-info")
@app.get("/api/model")
def model_metadata():
    return model_info()


@app.post("/api/analyze", status_code=201, response_model=Record)
def analyze(payload: AnalyzeRequest, db: Session = Depends(get_db)):
    return save_predictions(db, [payload.text], "single")[0]


@app.post("/api/analyze/bulk", status_code=201, response_model=Batch)
@app.post("/api/analyze/batch", status_code=201, response_model=Batch)
async def analyze_batch(file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
        if len(filename) <= 4 or not filename.lower().endswith(".csv"):
            raise HTTPException(status_code=422, detail="CSV filename required")
        data = await file.read(MAX_FILE_BYTES + 1)
    finally:
        await file.close()
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="File too large")
    try:
        stream = io.StringIO(data.decode("utf-8-sig"), newline="")
        reader = csv.reader(stream, strict=True)
        header = next(reader)
        if not header or len(header) != len(set(header)) or header.count("text") != 1:
            raise ValueError("Invalid header")
        index = header.index("text")
        texts = []
        for row in reader:
            if len(row) != len(header):
                raise ValueError("Invalid row")
            texts.append(clean_text(row[index]))
            if len(texts) > MAX_ROWS:
                raise ValueError("Too many rows")
        if not texts:
            raise ValueError("Empty CSV")
    except (UnicodeDecodeError, csv.Error, ValueError, StopIteration):
        raise HTTPException(status_code=422, detail="Invalid CSV") from None
    items = await run_in_threadpool(save_predictions, db, texts, "batch")
    return Batch(count=len(items), items=items)


@app.get("/api/history", response_model=Page)
def history(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
            sort_by: SortBy = "created_at", order: Order = "desc", filters: Filters = Depends(),
            db: Session = Depends(get_db)):
    total = db.scalar(filters.apply(select(func.count()).select_from(Analysis))) or 0
    statement = sorted_query(filters.apply(select(Analysis)), sort_by, order)
    offset = (page - 1) * page_size
    rows = db.scalars(statement.offset(offset).limit(page_size)).all() if offset < total else []
    return Page(items=[record(row) for row in rows], total=total, page=page, page_size=page_size,
                total_pages=(total + page_size - 1) // page_size)


@app.delete("/api/history")
def delete_all(payload: DeleteRequest, db: Session = Depends(get_db)):
    result = cast(CursorResult, db.execute(delete(Analysis)))
    db.commit()
    return {"deleted": result.rowcount}


@app.get("/api/history/{record_id}", response_model=Record)
def get_history_record(record_id: int, db: Session = Depends(get_db)):
    row = db.get(Analysis, record_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Record not found")
    return record(row)


@app.delete("/api/history/{record_id}")
def delete_history_record(record_id: int, db: Session = Depends(get_db)):
    row = db.get(Analysis, record_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Record not found")
    db.delete(row)
    db.commit()
    return {"deleted": 1}


@app.get("/api/reports")
@app.get("/api/analytics")
def analytics(filters: Filters = Depends(), db: Session = Depends(get_db)):
    summary = db.execute(filters.apply(select(func.count(Analysis.id), func.avg(Analysis.decision_score)))).one()
    counts = {"positive": 0, "negative": 0, "neutral": 0}
    for sentiment, count in db.execute(filters.apply(select(Analysis.sentiment, func.count()).group_by(Analysis.sentiment))):
        counts[sentiment] = count
    daily: dict[str, dict] = {}
    day = func.date(Analysis.created_at)
    for day_value, sentiment, count in db.execute(filters.apply(select(day, Analysis.sentiment, func.count()).group_by(day, Analysis.sentiment).order_by(day))):
        key = str(day_value)
        item = daily.setdefault(key, {"date": key, "positive": 0, "negative": 0, "neutral": 0, "total": 0})
        item[sentiment] = count
        item["total"] += count
    words: Counter[str] = Counter()
    for (important_words,) in db.execute(filters.apply(select(Analysis.important_words))).yield_per(500):
        words.update(word.lower() for word in important_words)
    top_words = [{"word": word, "count": count} for word, count in sorted(words.items(), key=lambda pair: (-pair[1], pair[0]))[:10]]
    return {"total": summary[0], "sentiments": counts, "average_decision_score": summary[1],
            "daily": list(daily.values()), "top_words": top_words}


def export_rows(db: Session, filters: Filters, sort_by: SortBy, order: Order):
    return db.scalars(sorted_query(filters.apply(select(Analysis)), sort_by, order)).yield_per(500)


def csv_safe(value):
    text = str(value)
    if text.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")):
        return "'" + text
    return text


@app.get("/api/reports/csv")
def report_csv(sort_by: SortBy = "created_at", order: Order = "desc", filters: Filters = Depends(), db: Session = Depends(get_db)):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["id", "text", "sentiment", "decision_score", "important_words", "source", "model_version", "created_at"])
    for row in export_rows(db, filters, sort_by, order):
        item = record(row)
        writer.writerow([item.id, csv_safe(item.text), item.sentiment, item.decision_score,
                         csv_safe(json.dumps(item.important_words, ensure_ascii=False)), item.source,
                         csv_safe(item.model_version) if item.model_version is not None else "", item.created_at.isoformat().replace("+00:00", "Z")])
    return Response(content=output.getvalue().encode("utf-8-sig"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="sentiscope-report.csv"'})


def pdf_text(value: str) -> str:
    valid = "".join(ch for ch in value if ch in "\t\n\r" or ord(ch) >= 32)
    return escape(valid).replace("\n", "<br/>")


@app.get("/api/reports/pdf")
def report_pdf(sort_by: SortBy = "created_at", order: Order = "desc", filters: Filters = Depends(), db: Session = Depends(get_db)):
    count = db.scalar(filters.apply(select(func.count()).select_from(Analysis))) or 0
    output = io.BytesIO()
    styles = getSampleStyleSheet()
    counts = {"positive": 0, "negative": 0, "neutral": 0}
    for sentiment, amount in db.execute(filters.apply(select(Analysis.sentiment, func.count()).group_by(Analysis.sentiment))):
        counts[sentiment] = amount
    summary = f"Matching records: {count} | Positive: {counts['positive']} | Negative: {counts['negative']} | Neutral: {counts['neutral']}"
    story = [Paragraph("SentiScope AI report", styles["Title"]),
             Paragraph(summary, styles["Normal"]), Spacer(1, 12)]
    for row in export_rows(db, filters, sort_by, order):
        item = record(row)
        info = f"#{item.id} | {item.created_at.isoformat().replace('+00:00', 'Z')} | {item.sentiment} | score: {item.decision_score:g} | {item.source}"
        story.extend([Paragraph(pdf_text(info), styles["Heading4"]),
                      Paragraph("Model version: " + pdf_text(item.model_version if item.model_version is not None else "not recorded"), styles["BodyText"]),
                      Paragraph(pdf_text(item.text), styles["BodyText"]),
                      Paragraph("Important words: " + pdf_text(", ".join(item.important_words)), styles["BodyText"]), Spacer(1, 10)])
    SimpleDocTemplate(output).build(story)
    return Response(content=output.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="sentiscope-report.pdf"'})
