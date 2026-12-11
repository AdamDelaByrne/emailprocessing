"""
SSO correction tool.
  add       the SSO adds an example email (in their own words) with the correct label
  retrain   trains a new version, regression-tests it, and only makes it live if it passes
  remove    deletes a correction example
  rollback  makes an older version live again
  history   shows every change

Usage (from email-triage/classifier):
  python -m scripts.correct add --label no_refer --by sso --note "tech rant" --subject "..." --body "..."
  python -m scripts.correct retrain v2 --by sso
  python -m scripts.correct remove C002 --by sso
  python -m scripts.correct rollback v1 --by sso
  python -m scripts.correct history
"""
import argparse
import json
from pathlib import Path

from app.decision import decide
from app.model import load_embedder, load_head, predict_proba, prepare_text, save_head, train_head
from app.registry import get_active_version, log_event, read_history, set_active_version
from app.rules_engine import load_rules, score_email

EMAILS_FILE = Path("data/synthetic_emails.json")
CORRECTIONS_FILE = Path("data/corrections.json")


# Author: Abdelmoneim Elserafy (40408771)
def load_corrections() -> list:
    """Return the SSO's correction examples (empty list if there are none yet)."""
    if not CORRECTIONS_FILE.exists():
        return []
    with open(CORRECTIONS_FILE, encoding="utf-8") as f:
        return json.load(f)


# Author: Abdelmoneim Elserafy (40408771)
def add_correction(args) -> None:
    """Save a new correction example written by the SSO."""
    corrections = load_corrections()
    next_number = max((int(c["id"][1:]) for c in corrections), default=0) + 1
    corrections.append({"id": f"C{next_number:03d}", "subject": args.subject,
                        "body": args.body, "label": args.label, "note": args.note, "added_by": args.by})
    with open(CORRECTIONS_FILE, "w", encoding="utf-8") as f:
        json.dump(corrections, f, indent=2)
    log_event({"event": "correction_added", "actor": args.by, "id": corrections[-1]["id"],
               "label": args.label, "note": args.note})
    print(f"Added {corrections[-1]['id']} ({args.label}). Run 'retrain' to use it.")


# Author: Abdelmoneim Elserafy (40408771)
def remove_correction(args) -> None:
    """Delete a correction example (e.g. one that caused a rejected retrain)."""
    corrections = [c for c in load_corrections() if c["id"] != args.id]
    with open(CORRECTIONS_FILE, "w", encoding="utf-8") as f:
        json.dump(corrections, f, indent=2)
    log_event({"event": "correction_removed", "actor": args.by, "id": args.id})
    print(f"Removed {args.id}.")


# Author: Abdelmoneim Elserafy (40408771)
def evaluate(embedder, head, emails: list) -> dict:
    """Run the full hybrid decision on some emails and count recall and false alarms."""
    config = load_rules()
    texts = [prepare_text(e["subject"], e["body"]) for e in emails]
    probs = predict_proba(embedder, head, texts)
    decisions = [decide(p, score_email(t, config)).decision for p, t in zip(probs, texts)]
    refer_total = sum(1 for e in emails if e["label"] == "refer")
    caught = sum(1 for e, d in zip(emails, decisions) if e["label"] == "refer" and d == "refer")
    false_alarms = sum(1 for e, d in zip(emails, decisions) if e["label"] == "no_refer" and d == "refer")
    wrong = [e["id"] for e, d in zip(emails, decisions) if d != e["label"]]
    return {"recall": caught / refer_total if refer_total else 1.0,
            "false_alarms": false_alarms, "wrong": wrong}


# Author: Abdelmoneim Elserafy (40408771)
def retrain(args) -> None:
    """Train a candidate on dev + corrections, regression-test it, and promote it only if it passes."""
    with open(EMAILS_FILE, encoding="utf-8") as f:
        benchmark = json.load(f)["emails"]           # all 60: the regression test suite
    dev = [e for e in benchmark if e["split"] == "dev"]  # training uses dev only
    corrections = load_corrections()
    training = dev + corrections
    labels = [1 if e["label"] == "refer" else 0 for e in training]

    embedder = load_embedder()
    candidate = train_head(embedder, [prepare_text(e["subject"], e["body"]) for e in training], labels)
    current_version = get_active_version()
    current = load_head(current_version)

    old = evaluate(embedder, current, benchmark)
    new = evaluate(embedder, candidate, benchmark)
    fixed = evaluate(embedder, candidate, corrections) if corrections else {"wrong": []}
    print(f"Current {current_version}: benchmark recall {old['recall']:.0%}, false alarms {old['false_alarms']}")
    print(f"Candidate {args.version}: benchmark recall {new['recall']:.0%}, false alarms {new['false_alarms']}")
    print(f"Concerns the candidate would miss: {[i for i in new['wrong'] if i not in old['wrong']] or 'none new'}")
    print(f"Corrections still wrong: {fixed['wrong'] or 'none'}")

    # Regression gate: never miss more concerns, never add false alarms, and fix every correction
    checks = {
        "recall not lower": new["recall"] >= old["recall"],
        "false alarms not higher": new["false_alarms"] <= old["false_alarms"],
        "all corrections learned": not fixed["wrong"],
    }
    for name, ok in checks.items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    passed = all(checks.values())

    save_head(candidate, args.version)
    log_event({"event": "promoted" if passed else "rejected", "actor": args.by,
               "from": current_version, "to": args.version, "corrections": len(corrections),
               "recall": new["recall"], "false_alarms": new["false_alarms"]})
    if passed:
        set_active_version(args.version)
        print(f"PROMOTED: {args.version} is now live.")
    else:
        print(f"REJECTED: {current_version} stays live.")


# Author: Abdelmoneim Elserafy (40408771)
def rollback(args) -> None:
    """Make an older, already-trained version live again."""
    load_head(args.version)  # fails here if that version doesn't exist
    previous = get_active_version()
    set_active_version(args.version)
    log_event({"event": "rollback", "actor": args.by, "from": previous, "to": args.version})
    print(f"Rolled back from {previous} to {args.version}.")


# Author: Abdelmoneim Elserafy (40408771)
def history(args) -> None:
    """Print every logged change."""
    print(f"Live version: {get_active_version()}")
    for event in read_history():
        print(" ", json.dumps(event))


# Author: Abdelmoneim Elserafy (40408771)
def main() -> None:
    """Read the command line and run the chosen command."""
    parser = argparse.ArgumentParser(description="SSO correction tool")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("add")
    p.add_argument("--subject", default="")
    p.add_argument("--body", required=True)
    p.add_argument("--label", required=True, choices=["refer", "no_refer"])
    p.add_argument("--note", default="")
    p.add_argument("--by", required=True)
    p.set_defaults(func=add_correction)

    p = sub.add_parser("remove")
    p.add_argument("id")
    p.add_argument("--by", required=True)
    p.set_defaults(func=remove_correction)

    p = sub.add_parser("retrain")
    p.add_argument("version")
    p.add_argument("--by", required=True)
    p.set_defaults(func=retrain)

    p = sub.add_parser("rollback")
    p.add_argument("version")
    p.add_argument("--by", required=True)
    p.set_defaults(func=rollback)

    p = sub.add_parser("history")
    p.set_defaults(func=history)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()