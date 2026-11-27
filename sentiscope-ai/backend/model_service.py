import math
import threading
from numbers import Real

from fastapi import HTTPException


_model = None
_lock = threading.Lock()


def get_model():
    global _model
    with _lock:
        if _model is None:
            try:
                from ml.model import load_model

                model = load_model()
                if not callable(getattr(model, "predict", None)) or not callable(getattr(model, "info", None)):
                    raise ValueError("Invalid model interface")
                _model = model
            except Exception:
                raise HTTPException(status_code=503, detail="Model unavailable") from None
        return _model


def predict(texts: list[str]) -> tuple[list[dict], str | None]:
    model = get_model()
    try:
        with _lock:
            info = model.info()
            if not isinstance(info, dict):
                raise ValueError("Invalid model metadata")
            version = None
            for key in ("model_version", "version", "trained_at_utc"):
                candidate = info.get(key)
                if (isinstance(candidate, str) and candidate.strip() and "\x00" not in candidate
                        and not any(0xD800 <= ord(ch) <= 0xDFFF for ch in candidate)):
                    version = candidate
                    break
            results = model.predict(texts)
        if not isinstance(results, list) or len(results) != len(texts):
            raise ValueError("Invalid prediction count")
        cleaned = []
        for result in results:
            if not isinstance(result, dict):
                raise ValueError("Invalid prediction")
            sentiment = result.get("sentiment")
            score = result.get("decision_score")
            words = result.get("important_words")
            if sentiment not in ("positive", "negative", "neutral"):
                raise ValueError("Invalid sentiment")
            if isinstance(score, bool) or not isinstance(score, Real) or not math.isfinite(float(score)):
                raise ValueError("Invalid score")
            if not isinstance(words, list) or any(not isinstance(word, str) or "\x00" in word or any(0xD800 <= ord(ch) <= 0xDFFF for ch in word) for word in words):
                raise ValueError("Invalid important words")
            cleaned.append({"sentiment": sentiment, "decision_score": float(score), "important_words": words})
        return cleaned, version
    except Exception:
        raise HTTPException(status_code=503, detail="Model inference unavailable") from None


def model_info() -> dict:
    model = get_model()
    try:
        with _lock:
            info = model.info()
        if not isinstance(info, dict):
            raise ValueError("Invalid model metadata")
        return info
    except Exception:
        raise HTTPException(status_code=503, detail="Model information unavailable") from None
