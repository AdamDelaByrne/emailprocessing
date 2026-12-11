"""
Compares rules-only, model-only and the hybrid decision on the synthetic emails.
Usage (from email-triage/classifier):  python -m scripts.compare heldout v1
"""
import json
import sys

from app.decision import DEFAULT_THRESHOLD, decide
from app.model import load_embedder, load_head, predict_proba, prepare_text
from app.rules_engine import load_rules, rules_decision, score_email


# Author: Abdelmoneim Elserafy (40408771)
def metrics(predicted: list, actual: list) -> str:
    """Return recall, precision, missed and false-alarm counts as one line of text."""
    tp = sum(1 for p, a in zip(predicted, actual) if p == "refer" and a == "refer")
    fp = sum(1 for p, a in zip(predicted, actual) if p == "refer" and a == "no_refer")
    fn = sum(1 for p, a in zip(predicted, actual) if p == "no_refer" and a == "refer")
    recall = tp / (tp + fn) if tp + fn else 0.0
    precision = tp / (tp + fp) if tp + fp else 0.0
    return f"recall {recall:4.0%}   precision {precision:4.0%}   missed {fn}   false alarms {fp}"


# Author: Abdelmoneim Elserafy (40408771)
def main(split: str, version: str) -> None:
    """Run all three approaches on one split and print them side by side."""
    with open("data/synthetic_emails.json", encoding="utf-8") as f:
        emails = [e for e in json.load(f)["emails"] if e["split"] == split]
    texts = [prepare_text(e["subject"], e["body"]) for e in emails]
    actual = [e["label"] for e in emails]

    config = load_rules()
    rule_results = [score_email(t, config) for t in texts]
    probs = predict_proba(load_embedder(), load_head(version), texts)

    rules_only = [rules_decision(r, config["threshold"]) for r in rule_results]
    model_only = ["refer" if p >= DEFAULT_THRESHOLD else "no_refer" for p in probs]
    hybrid = [decide(p, r) for p, r in zip(probs, rule_results)]

    print(f"Split: {split}   emails: {len(emails)}   model: {version}   threshold: {DEFAULT_THRESHOLD}")
    print(f"  Rules only : {metrics(rules_only, actual)}")
    print(f"  Model only : {metrics(model_only, actual)}")
    print(f"  Hybrid     : {metrics([d.decision for d in hybrid], actual)}")

    print("\nHybrid mistakes:")
    for e, d in zip(emails, hybrid):
        if d.decision != e["label"]:
            kind = "MISSED" if e["label"] == "refer" else "FALSE ALARM"
            print(f"  {kind:11} {e['id']} score={d.score:.2f} (model {d.model_probability:.2f}, "
                  f"rules {d.rule_score:.2f})  ({e['reason']})")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "heldout",
         sys.argv[2] if len(sys.argv) > 2 else "v1")