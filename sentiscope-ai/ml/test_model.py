import hashlib
import math
import unittest

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from model import SentimentModel, load_model
from train import DATA, LABELS, normalize, prepare_records, sentiment_from_rating, split_records


class SentimentModelTests(unittest.TestCase):
    model: SentimentModel
    records: list[tuple[str, str, str, str]]
    cleaning: dict
    train_rows: list[tuple[str, str, str, str]]
    test_rows: list[tuple[str, str, str, str]]

    @classmethod
    def setUpClass(cls):
        cls.model = load_model()
        cls.records, cls.cleaning = prepare_records()
        cls.train_rows, cls.test_rows = split_records(cls.records)

    def test_interface_and_features(self):
        texts = ["The product is good.", "The product is bad.", "The product is okay.", "", "qzxwvvzz"]
        results = self.model.predict(texts)
        self.assertEqual(len(results), len(texts))
        self.assertEqual(self.model.predict([]), [])
        for result in results:
            self.assertEqual(set(result), {"sentiment", "decision_score", "important_words"})
            self.assertIn(result["sentiment"], LABELS)
            self.assertTrue(math.isfinite(result["decision_score"]))
            self.assertIsInstance(result["important_words"], list)
            self.assertLessEqual(len(result["important_words"]), 5)
            self.assertTrue(all(isinstance(word, str) for word in result["important_words"]))
        self.assertEqual(results[-1]["important_words"], [])
        self.assertEqual(results[-2]["important_words"], [])
        self.assertEqual([r["sentiment"] for r in results], list(self.model._pipeline.predict(texts)))
        margins = self.model._pipeline.decision_function(texts)
        classes = list(self.model._pipeline.classes_)
        expected = margins[:, classes.index("positive")] - margins[:, classes.index("negative")]
        np.testing.assert_allclose([r["decision_score"] for r in results], expected)

    def test_review_examples(self):
        texts = [
            "I love this product. It works perfectly and is excellent quality.",
            "This product is terrible. It broke after one day and I want a refund.",
            "The product is okay. It works, but the quality is average.",
        ]
        self.assertEqual([r["sentiment"] for r in self.model.predict(texts)], ["positive", "negative", "neutral"])

    def test_star_mapping(self):
        self.assertEqual([sentiment_from_rating(i) for i in range(1, 6)], ["negative", "negative", "neutral", "positive", "positive"])
        for invalid in (0, 6, 3.0, True, "3", None):
            with self.assertRaises(ValueError):
                sentiment_from_rating(invalid)

    def test_invalid_input(self):
        for value in ("single string", None, ["valid", 7], [None]):
            with self.assertRaises(TypeError):
                self.model.predict(value)

    def test_info_is_independent(self):
        info = self.model.info()
        self.assertEqual(info["dataset"]["cleaning"], self.cleaning)
        info["dataset"]["name"] = "changed"
        self.assertNotEqual(self.model.info()["dataset"]["name"], "changed")

    def test_holdout_and_stored_metrics(self):
        info = self.model.info()
        evaluation = info["evaluation"]
        train_keys = {normalize(row[0]) for row in self.train_rows}
        test_keys = {normalize(row[0]) for row in self.test_rows}
        self.assertTrue(train_keys.isdisjoint(test_keys))
        self.assertTrue({row[2] for row in self.train_rows}.isdisjoint({row[2] for row in self.test_rows}))
        self.assertEqual(len(train_keys), len(self.train_rows))
        self.assertEqual(len(test_keys), len(self.test_rows))
        self.assertEqual(hashlib.sha256(DATA.read_bytes()).hexdigest(), info["dataset"]["data_sha256"])
        self.assertEqual(hashlib.sha256("\n".join(sorted(test_keys)).encode("utf-8")).hexdigest(), evaluation["test_normalized_text_sha256"])
        self.assertEqual(len(self.train_rows), evaluation["train_size"])
        self.assertEqual(len(self.test_rows), evaluation["test_size"])
        test_texts = [row[0] for row in self.test_rows]
        test_labels = [row[1] for row in self.test_rows]
        predictions = [result["sentiment"] for result in self.model.predict(test_texts)]
        metrics = evaluation["metrics"]
        self.assertAlmostEqual(accuracy_score(test_labels, predictions), metrics["accuracy"])
        report = classification_report(test_labels, predictions, labels=LABELS, output_dict=True, zero_division=0)
        self.assertAlmostEqual(report["macro avg"]["f1-score"], metrics["macro_f1"])
        self.assertEqual(confusion_matrix(test_labels, predictions, labels=LABELS).tolist(), metrics["confusion_matrix"]["rows_true_columns_predicted"])
        for label in LABELS:
            for metric in ("precision", "recall", "f1-score", "support"):
                self.assertAlmostEqual(report[label][metric], metrics["per_class"][label][metric])


if __name__ == "__main__":
    unittest.main()
