import hashlib
import json
import os
import subprocess
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import scipy
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "customer_reviews.jsonl"
LABELS = ["negative", "neutral", "positive"]
SEED = 42


def normalize(text):
    return " ".join(text.casefold().split())


def sentiment_from_rating(rating):
    if type(rating) is not int or rating not in (1, 2, 3, 4, 5):
        raise ValueError("Rating must be an integer between 1 and 5")
    return "negative" if rating <= 2 else "neutral" if rating == 3 else "positive"


def prepare_records(path=DATA):
    groups = defaultdict(list)
    total = 0
    missing_text = 0
    source_rows: Counter[str] = Counter()
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            total += 1
            source_rows[row["source"]] += 1
            label = sentiment_from_rating(row["rating"])
            text = row["text"]
            if text is None or (isinstance(text, str) and not text.strip()):
                missing_text += 1
                continue
            if not isinstance(text, str) or not row["product_id"] or row["product_id"] == "None":
                raise ValueError("Invalid review or missing product id")
            text = text.strip()
            groups[normalize(text)].append((text, label, f'{row["source"]}:{row["product_id"]}', row["source"]))
    records = []
    conflicts = 0
    for key in sorted(groups):
        rows = groups[key]
        if len({row[1] for row in rows}) != 1:
            conflicts += 1
            continue
        records.append(rows[0])
    return records, {
        "source_rows": total,
        "source_row_counts": dict(source_rows),
        "missing_or_blank_text_rows_removed": missing_text,
        "normalized_unique_text_groups": len(groups),
        "conflicting_label_groups_removed": conflicts,
        "usable_unique_rows": len(records),
        "duplicate_or_conflicting_nonempty_rows_removed": total - missing_text - len(records),
        "usable_class_counts": dict(Counter(row[1] for row in records)),
        "usable_source_counts": dict(Counter(row[3] for row in records)),
    }


def split_records(records):
    labels = [row[1] for row in records]
    groups = [row[2] for row in records]
    splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    train_indices, test_indices = next(splitter.split(np.zeros(len(records)), labels, groups))
    return [records[i] for i in train_indices], [records[i] for i in test_indices]


def main():
    records, cleaning = prepare_records()
    train_rows, test_rows = split_records(records)
    train_texts, train_labels = [row[0] for row in train_rows], [row[1] for row in train_rows]
    test_texts, test_labels = [row[0] for row in test_rows], [row[1] for row in test_rows]
    model = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)),
        ("classifier", LinearSVC(C=1.0, class_weight="balanced", dual=False, random_state=SEED)),
    ])
    model.fit(train_texts, train_labels)
    predictions = model.predict(test_texts)
    report = classification_report(test_labels, predictions, labels=LABELS, output_dict=True, zero_division=0)
    metrics = {
        "accuracy": accuracy_score(test_labels, predictions),
        "macro_f1": report["macro avg"]["f1-score"],
        "weighted_f1": report["weighted avg"]["f1-score"],
        "per_class": {label: report[label] for label in LABELS},
        "confusion_matrix": {"labels": LABELS, "rows_true_columns_predicted": confusion_matrix(test_labels, predictions, labels=LABELS).tolist()},
    }
    split_hash = hashlib.sha256("\n".join(sorted(normalize(t) for t in test_texts)).encode("utf-8")).hexdigest()
    metadata = {
        "model": "TF-IDF + LinearSVC",
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "name": "Women's E-Commerce Clothing Reviews and CrawlFeeds Walmart Product Reviews",
            "source": "https://www.kaggle.com/datasets/nicapotato/womens-ecommerce-clothing-reviews",
            "sources": [
                {"name": "Women's E-Commerce Clothing Reviews", "publisher": "nicapotato", "license": "CC0-1.0 (publisher declaration)", "source": "https://www.kaggle.com/datasets/nicapotato/womens-ecommerce-clothing-reviews", "mirror": "https://huggingface.co/datasets/chibifire/kaggle-womens-ecom-clothing-reviews", "mirror_sha256": "2350fc698612b568149115425014a94565ea46daa5d3e6136989876d8f4a1637"},
                {"name": "Walmart Product Reviews Dataset", "publisher": "CrawlFeeds", "license": "CC BY 4.0 (publisher declaration)", "source": "https://huggingface.co/datasets/crawlfeeds/walmart-reviews-dataset", "source_file_sha256": "7f59c60486dd4298d1f6f321ef899e50eff4f797e79223a1cb8714159aefefda"},
            ],
            "license": "CC0-1.0 and CC BY 4.0 as declared by publishers; underlying review rights not independently verified",
            "data_sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
            "domain": "English customer product reviews, predominantly women's clothing, plus Walmart products",
            "labels": "Customer 1-2 star ratings mapped to negative, 3 stars to neutral, and 4-5 stars to positive; not independent sentiment annotations",
            "cleaning": cleaning,
        },
        "evaluation": {
            "method": "First fold of five-fold stratified group split by source/product, seed 42, after normalized exact deduplication; conflicting duplicate labels excluded; vectorizer and classifier fit on training only; saved model is evaluated train-only model",
            "random_state": SEED,
            "train_size": len(train_rows),
            "test_size": len(test_rows),
            "train_class_counts": dict(Counter(train_labels)),
            "test_class_counts": dict(Counter(test_labels)),
            "train_source_counts": dict(Counter(row[3] for row in train_rows)),
            "test_source_counts": dict(Counter(row[3] for row in test_rows)),
            "test_normalized_text_sha256": split_hash,
            "metrics": metrics,
        },
        "decision_score": "positive-class LinearSVC decision margin minus negative-class margin; signed and unbounded, not a probability or confidence. Neutral predictions may have either sign.",
        "important_words": "Up to five present unigram or bigram features with the strongest positive TF-IDF-weighted contribution toward the predicted class versus its runner-up; empty if no positive contributions or no known features.",
        "limitations": "Star ratings are imperfect sentiment proxies, especially 3-star mixed/neutral reviews. Most data is clothing, from an anonymous original retailer; Walmart covers one retailer. Publisher license claims and reviewer rights not independently verified. Near duplicates and distribution shift remain possible.",
        "versions": {"scikit_learn": sklearn.__version__, "numpy": np.__version__, "scipy": scipy.__version__, "joblib": joblib.__version__},
    }
    output = ROOT / "artifacts"
    output.mkdir(exist_ok=True)
    joblib.dump(model, output / "sentiment_pipeline.joblib", compress=3)
    metadata_text = json.dumps(metadata, indent=2, ensure_ascii=False) + "\n"
    writer = Path("/app/v4-stack")
    if writer.is_file():
        subprocess.run([str(writer), "artifact-write", str(output / "metadata.json")], input=metadata_text, text=True, encoding="utf-8", check=True)
    else:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output, delete=False) as stream:
            stream.write(metadata_text)
            temporary_path = Path(stream.name)
        os.replace(temporary_path, output / "metadata.json")
    print(json.dumps(metadata, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
