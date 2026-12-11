"""
Runs the rules engine over the synthetic emails and prints how well it did.
Usage (from email-triage/classifier):  python -m scripts.evaluate_rules dev
                                       python -m scripts.evaluate_rules heldout
"""
import json
import sys

from app.cleaner import strip_quoted_text
from app.rules_engine import load_rules, score_email, rules_decision


# Author: Abdelmoneim Elserafy (40408771)
def main(split: str) -> None:
    """Score every email in the chosen split and print counts, metrics and mistakes."""
    with open("data/synthetic_emails.json", encoding="utf-8") as f:
        emails = [e for e in json.load(f)["emails"] if e["split"] == split]
    config = load_rules()

    tp = fp = tn = fn = 0
    mistakes = []
    for e in emails:
        text = e["subject"] + "\n" + strip_quoted_text(e["body"])
        result = score_email(text, config)
        predicted = rules_decision(result, config["threshold"])
        actual = e["label"]
        if predicted == "refer" and actual == "refer":
            tp += 1
        elif predicted == "refer" and actual == "no_refer":
            fp += 1
            mistakes.append(("FALSE ALARM", e, result))
        elif predicted == "no_refer" and actual == "refer":
            fn += 1
            mistakes.append(("MISSED", e, result))
        else:
            tn += 1

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    print(f"Split: {split}   emails: {len(emails)}")
    print(f"Correctly referred: {tp}   Missed concerns: {fn}   False alarms: {fp}   Correctly ignored: {tn}")
    print(f"Recall (concerns caught): {recall:.0%}   Precision (referrals that were right): {precision:.0%}")
    print("\nMistakes:")
    for kind, e, result in mistakes:
        rules = ", ".join(f"{m['id']}:'{m['text']}'" for m in result.matched) or "none"
        print(f"  {kind:11} {e['id']} score={result.score:.2f} rules=[{rules}]  ({e['reason']})")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "dev")