"""
Trains the AI classifier on the dev emails and saves it.
Usage (from email-triage/classifier):  python -m scripts.train_model v1
"""
import json
import sys

from app.model import load_embedder, prepare_text, save_head, train_head


# Author: Abdelmoneim Elserafy (40408771)
def main(version: str) -> None:
    """Train on the dev split only, so heldout stays unseen for a fair test."""
    with open("data/synthetic_emails.json", encoding="utf-8") as f:
        emails = [e for e in json.load(f)["emails"] if e["split"] == "dev"]
    texts = [prepare_text(e["subject"], e["body"]) for e in emails]
    labels = [1 if e["label"] == "refer" else 0 for e in emails]

    embedder = load_embedder()
    head = train_head(embedder, texts, labels)
    path = save_head(head, version)
    print(f"Trained on {len(emails)} dev emails. Saved to {path}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "v1")