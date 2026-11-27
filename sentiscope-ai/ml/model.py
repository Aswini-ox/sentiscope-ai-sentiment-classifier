import copy
import json
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parent


class SentimentModel:
    def __init__(self, pipeline, metadata):
        self._pipeline = pipeline
        self._metadata = metadata

    def predict(self, texts):
        if isinstance(texts, (str, bytes)):
            raise TypeError("texts must be an iterable of strings, not a single string")
        try:
            texts = list(texts)
        except TypeError as exc:
            raise TypeError("texts must be an iterable of strings") from exc
        if any(not isinstance(text, str) for text in texts):
            raise TypeError("every text must be a string")
        if not texts:
            return []
        vectorizer = self._pipeline.named_steps["tfidf"]
        classifier = self._pipeline.named_steps["classifier"]
        features = vectorizer.transform(texts)
        margins = classifier.decision_function(features)
        classes = classifier.classes_
        vocabulary = vectorizer.get_feature_names_out()
        negative = int(np.flatnonzero(classes == "negative")[0])
        positive = int(np.flatnonzero(classes == "positive")[0])
        results = []
        for i in range(len(texts)):
            winner = int(np.argmax(margins[i]))
            remaining = margins[i].copy()
            remaining[winner] = -np.inf
            runner_up = int(np.argmax(remaining))
            row = features.getrow(i)
            contributions = row.data * (classifier.coef_[winner, row.indices] - classifier.coef_[runner_up, row.indices])
            ranked = sorted(zip(row.indices, contributions), key=lambda item: (-item[1], vocabulary[item[0]]))
            words = [str(vocabulary[index]) for index, value in ranked if value > 0][:5]
            results.append({
                "sentiment": str(classes[winner]),
                "decision_score": float(margins[i, positive] - margins[i, negative]),
                "important_words": words,
            })
        return results

    def info(self):
        return copy.deepcopy(self._metadata)


def load_model():
    """Load the bundled, trusted scikit-learn artifact and metadata."""
    metadata_path = ROOT / "artifacts" / "metadata.json"
    artifact_path = ROOT / "artifacts" / "sentiment_pipeline.joblib"
    with metadata_path.open(encoding="utf-8") as stream:
        metadata = json.load(stream)
    return SentimentModel(joblib.load(artifact_path), metadata)
