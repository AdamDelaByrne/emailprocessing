"""
Keyword rules engine.
Scores an email using editable rules in rules.json and explains which rules matched.
"""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_RULES_PATH = Path(__file__).parent / "rules.json"


# Author: Abdelmoneim Elserafy (40408771)
@dataclass
class RuleResult:
    """The outcome of running the rules on one email."""
    score: float                                   # 0.0 to 1.0
    always_refer: bool                             # True if a crisis rule matched
    matched: list = field(default_factory=list)    # which rules fired, and on what text


# Author: Abdelmoneim Elserafy (40408771)
def load_rules(path=DEFAULT_RULES_PATH) -> dict:
    """Load the rules file and pre-compile every pattern (case-insensitive)."""
    with open(path, encoding="utf-8") as f:
        config = json.load(f)
    for rule in config["rules"]:
        rule["compiled"] = [re.compile(p, re.IGNORECASE) for p in rule["patterns"]]
    return config


# Author: Abdelmoneim Elserafy (40408771)
def score_email(text: str, config: dict) -> RuleResult:
    """Run every rule over the text. Each rule counts once, even if several patterns match."""
    total = 0.0
    always_refer = False
    matched = []
    for rule in config["rules"]:
        for pattern in rule["compiled"]:
            hit = pattern.search(text)
            if hit:
                total += rule["weight"]
                always_refer = always_refer or rule.get("always_refer", False)
                matched.append({"id": rule["id"], "category": rule["category"],
                                "weight": rule["weight"], "text": hit.group(0)})
                break  # stop after first matching pattern for this rule
    score = max(0.0, min(1.0, total))  # keep the score between 0 and 1
    return RuleResult(score=score, always_refer=always_refer, matched=matched)


# Author: Abdelmoneim Elserafy (40408771)
def rules_decision(result: RuleResult, threshold: float) -> str:
    """Turn a rules result into 'refer' or 'no_refer'."""
    if result.always_refer or result.score >= threshold:
        return "refer"
    return "no_refer"