"""
Decision function.
Combines the AI model's probability and the rules engine's score into one final decision.

    1. If a crisis rule matched           -> refer (safety floor, score = 1.0)
    2. Otherwise score = 0.7 * model probability + 0.3 * rule score
    3. score >= threshold                  -> refer, else no_refer
"""
import os
from dataclasses import dataclass, field

from app.rules_engine import RuleResult

MODEL_WEIGHT = 0.7   # the model is the main signal: it understands new wording
RULES_WEIGHT = 0.3   # the rules are supporting evidence
DEFAULT_THRESHOLD = float(os.getenv("DECISION_THRESHOLD", "0.30"))


# Author: Abdelmoneim Elserafy (40408771)
@dataclass
class Decision:
    """The final decision for one email, with everything needed to explain it."""
    decision: str              # "refer" or "no_refer"
    score: float               # combined score, 0.0 to 1.0
    threshold: float
    reason: str                # "crisis_rule" or "combined_score"
    model_probability: float
    rule_score: float
    matched_rules: list = field(default_factory=list)


# Author: Abdelmoneim Elserafy (40408771)
def decide(model_probability: float, rule_result: RuleResult,
           threshold: float = DEFAULT_THRESHOLD) -> Decision:
    """Combine the model probability and the rule result into a final decision."""
    if rule_result.always_refer:
        score = 1.0
        reason = "crisis_rule"
    else:
        score = MODEL_WEIGHT * model_probability + RULES_WEIGHT * rule_result.score
        reason = "combined_score"
    decision = "refer" if score >= threshold else "no_refer"
    return Decision(decision=decision, score=round(score, 4), threshold=threshold,
                    reason=reason, model_probability=round(model_probability, 4),
                    rule_score=rule_result.score, matched_rules=rule_result.matched)