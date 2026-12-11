"""
Runs the trained AI classifier over the synthetic emails and prints how well it did.
Usage (from email-triage/classifier):  python -m scripts.evaluate_model heldout v1
"""
import json
import sys

from app.model import load_embedder, load_head, predict_proba, prepare_text

THRESHOLD = 0.30  # same default as DECISION_THRESHOLD in the pipeline


# Author: Abdelmoneim Elserafy (40408771)
def main(split: str, version: str) -> None:
    """Score every email in the chosen split and print counts, metrics and mistakes."""
    with open("data/synthetic_emails.json", encoding="utf-8") as f:
        emails = [e for e in json.load(f)["emails"] if e["split"] == split]
    embedder = load_embedder()
    head = load_head(version)
    probs = predict_proba(embedder, head, [prepare_text(e["subject"], e["body"]) for e in emails])

    tp = fp = tn = fn = 0
    mistakes = []
    for e, p in zip(emails, probs):
        predicted = "refer" if p >= THRESHOLD else "no_refer"
        actual = e["label"]
        if predicted == "refer" and actual == "refer":
            tp += 1
        elif predicted == "refer" and actual == "no_refer":
            fp += 1
            mistakes.append(("FALSE ALARM", e, p))
        elif predicted == "no_refer" and actual == "refer":
            fn += 1
            mistakes.append(("MISSED", e, p))
        else:
            tn += 1

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    print(f"Model: {version}   Split: {split}   emails: {len(emails)}   threshold: {THRESHOLD}")
    print(f"Correctly referred: {tp}   Missed concerns: {fn}   False alarms: {fp}   Correctly ignored: {tn}")
    print(f"Recall (concerns caught): {recall:.0%}   Precision (referrals that were right): {precision:.0%}")
    print("\nMistakes:")
    for kind, e, p in mistakes:
        print(f"  {kind:11} {e['id']} probability={p:.2f}  ({e['reason']})")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "heldout",
         sys.argv[2] if len(sys.argv) > 2 else "v1")