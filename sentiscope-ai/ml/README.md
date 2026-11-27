# SentiScope AI sentiment model

## Training data and rights

The bundled `data/customer_reviews.jsonl` is a transformed snapshot containing review body, customer star rating, source and product ID only. It combines:

1. [Women's E-Commerce Clothing Reviews](https://www.kaggle.com/datasets/nicapotato/womens-ecommerce-clothing-reviews), published by nicapotato (23,486 rows). The publisher describes the original retailer as anonymous but says the data is real commercial customer feedback and declares **CC0 1.0**. The snapshot uses the [chibifire repack](https://huggingface.co/datasets/chibifire/kaggle-womens-ecom-clothing-reviews), SHA-256 `2350fc698612b568149115425014a94565ea46daa5d3e6136989876d8f4a1637`. The input columns are `review_text`, `rating`, and `clothing_id`.
2. [Walmart Product Reviews Dataset](https://huggingface.co/datasets/crawlfeeds/walmart-reviews-dataset), published by CrawlFeeds (6,760 rows). The publisher declares **CC BY 4.0**. Attribute CrawlFeeds and link the source and [license](https://creativecommons.org/licenses/by/4.0/) when sharing this material. Source JSON SHA-256: `7f59c60486dd4298d1f6f321ef899e50eff4f797e79223a1cb8714159aefefda`. The snapshot uses the `description` (observed as review body in the data), `rating`, and `sku` fields.

These are **publisher license declarations**, not an independent verification that the publishers had authority to license all underlying reviewer text. Confirm rights appropriate to the intended use, particularly commercial use, before deployment or redistribution. The original clothing retailer is unidentified. Review text may still contain personal details, despite excluding explicit author and age fields.

Each customer provided a 1–5-star product rating. For this model, **1–2 stars map to negative, 3 to neutral, and 4–5 to positive**. These are rating-derived proxy labels, not independently annotated text sentiments; a 3-star review may be mixed rather than neutral, and its text can disagree with its rating. No synthetic reviews or invented ratings were used.

## Install and use

From the project root, with Python 3.10–3.13:

```sh
pip install -r requirements-ml.txt
```

```python
from ml.model import load_model

model = load_model()
results = model.predict(["I love this product. It works perfectly and is excellent quality."])
metadata = model.info()
```

`predict` accepts an iterable of strings, not a single string, and returns one dictionary per input in order. Each has `sentiment` (`positive`, `negative`, or `neutral`), `decision_score` (float), and `important_words` (list of strings). An empty iterable returns `[]`; invalid input raises `TypeError`. Empty or unknown-vocabulary text still yields the intercept-based class and no important words: treat that result with caution.

`decision_score` is the positive-class decision margin minus the negative-class margin. It is signed and unbounded, **not a probability or confidence**; neutral predictions can have either sign. `important_words` lists up to five present unigram/bigram features with the greatest positive TF-IDF-weighted contribution to the predicted class versus its closest competing class. The intercept is not included. These are model features, not causal explanations.

`info()` returns a fresh metadata dictionary; metrics live in `info()["evaluation"]["metrics"]`. Joblib artifacts can execute code when loaded: only load trusted files. Use the pinned dependency versions to avoid scikit-learn serialization incompatibilities.

## Training and evaluation

```sh
python ml/train.py
python -m unittest discover -s ml -p 'test_*.py' -v
```

After removing blank text and casefold/whitespace-normalized exact duplicates, 26,158 reviews remain: 22,634 clothing and 3,524 Walmart. Any normalized duplicate group with conflicting proxy labels is dropped. The first fold of a five-fold stratified group split (seed 42) separates source/product IDs between training and holdout. TF-IDF and LinearSVC are fitted on training data only; the saved pipeline is that same evaluated model. Similar but nonidentical reviews, a misassigned product ID, or reviewers with multiple products can still create overlap. This is one holdout, not a guarantee of performance on new domains.

The packaged run used 21,451 training and 4,707 holdout reviews. Accuracy was **83.45%**, macro F1 **62.72%**. F1 by class: negative **57.74%**, neutral **37.59%**, positive **92.83%**. Neutral recall was **33.77%**; do not rely on neutral detection without domain-specific validation. The majority-class baseline on this holdout is **77.56%**. Full class counts, confusion matrix, hashes and versions are in `artifacts/metadata.json`. These scores measure agreement with mapped ratings, not independently verified sentiment.

The corpus is predominantly women's clothing from one anonymous retailer, with a smaller Walmart sample. Other types of product, non-English text, sarcasm, and short/atypical feedback may perform differently. Retraining overwrites the artifact and metadata; scores can differ with different data or versions.

## Files

- `model.py`: reusable inference interface.
- `train.py`: preparation, training, and product-group holdout evaluation.
- `test_model.py`: contract, rating mapping, examples, disjointness and metric checks.
- `data/customer_reviews.jsonl`: derived source snapshot; one JSON object per review.
- `artifacts/sentiment_pipeline.joblib`: fitted scikit-learn pipeline.
- `artifacts/metadata.json`: sources, rights declarations, split and measured metrics.
- `../requirements-ml.txt`: pinned Python dependencies.
