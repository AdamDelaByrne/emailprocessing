"""
AI classifier.
Turns an email into numbers with a small local embedding model, then a
logistic-regression "head" turns those numbers into a probability of 'refer'.
"""
import os
from pathlib import Path

import joblib
from sentence_transformers import SentenceTransformer
from sklearn.linear_model import LogisticRegression

from app.cleaner import strip_quoted_text

MODELS_DIR = Path(os.getenv("MODEL_DIR", "models"))
EMBEDDER_NAME = "sentence-transformers/all-MiniLM-L6-v2"


# Author: Abdelmoneim Elserafy (40408771)
def prepare_text(subject: str, body: str) -> str:
    """Join subject and body, with quoted earlier messages removed."""
    return subject + "\n" + strip_quoted_text(body)


# Author: Abdelmoneim Elserafy (40408771)
def load_embedder() -> SentenceTransformer:
    """Load the embedding model from the local models folder (downloads it once if missing)."""
    local_path = MODELS_DIR / "embedder"
    if not local_path.exists():
        SentenceTransformer(EMBEDDER_NAME).save(str(local_path))
    return SentenceTransformer(str(local_path))


# Author: Abdelmoneim Elserafy (40408771)
def train_head(embedder: SentenceTransformer, texts: list, labels: list) -> LogisticRegression:
    """Train the small logistic-regression head on labelled examples (1 = refer, 0 = no_refer)."""
    vectors = embedder.encode(texts, normalize_embeddings=True)
    head = LogisticRegression(C=10, class_weight="balanced", max_iter=1000)
    head.fit(vectors, labels)
    return head


# Author: Abdelmoneim Elserafy (40408771)
def save_head(head: LogisticRegression, version: str) -> Path:
    """Save the trained head as models/<version>/head.joblib."""
    folder = MODELS_DIR / version
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "head.joblib"
    joblib.dump(head, path)
    return path


# Author: Abdelmoneim Elserafy (40408771)
def load_head(version: str) -> LogisticRegression:
    """Load a previously saved head."""
    return joblib.load(MODELS_DIR / version / "head.joblib")


# Author: Abdelmoneim Elserafy (40408771)
def predict_proba(embedder: SentenceTransformer, head: LogisticRegression, texts: list) -> list:
    """Return the probability of 'refer' (0.0 to 1.0) for each text."""
    vectors = embedder.encode(texts, normalize_embeddings=True)
    return [float(p) for p in head.predict_proba(vectors)[:, 1]]