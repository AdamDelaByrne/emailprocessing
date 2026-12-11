"""Tests for the decision function."""
from app.decision import decide
from app.rules_engine import RuleResult


# Author: Abdelmoneim Elserafy (40408771)
def test_crisis_rule_overrides_low_model_score():
    crisis = RuleResult(score=1.0, always_refer=True, matched=[])
    d = decide(0.01, crisis, threshold=0.30)
    assert d.decision == "refer"
    assert d.reason == "crisis_rule"
    assert d.score == 1.0


# Author: Abdelmoneim Elserafy (40408771)
def test_combined_score_formula():
    rules = RuleResult(score=0.5, always_refer=False, matched=[])
    d = decide(0.4, rules, threshold=0.30)
    assert d.score == round(0.7 * 0.4 + 0.3 * 0.5, 4)   # 0.43
    assert d.decision == "refer"


# Author: Abdelmoneim Elserafy (40408771)
def test_below_threshold_is_no_refer():
    no_rules = RuleResult(score=0.0, always_refer=False, matched=[])
    d = decide(0.2, no_rules, threshold=0.30)
    assert d.decision == "no_refer"


# Author: Abdelmoneim Elserafy (40408771)
def test_exactly_at_threshold_refers():
    no_rules = RuleResult(score=0.0, always_refer=False, matched=[])
    d = decide(0.5, no_rules, threshold=0.35)   # 0.7 * 0.5 = 0.35
    assert d.decision == "refer"