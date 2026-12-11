"""Tests for the keyword rules engine."""
import pytest

from app.rules_engine import load_rules, rules_decision, score_email


# Author: Abdelmoneim Elserafy (40408771)
@pytest.fixture(scope="module")
def config():
    return load_rules()


# Author: Abdelmoneim Elserafy (40408771)
def test_crisis_wording_always_refers(config):
    result = score_email("I want to end my life", config)
    assert result.always_refer
    assert rules_decision(result, config["threshold"]) == "refer"


# Author: Abdelmoneim Elserafy (40408771)
def test_ordinary_email_scores_zero(config):
    result = score_email("Can I swap my tutorial to Thursday?", config)
    assert result.score == 0.0
    assert rules_decision(result, config["threshold"]) == "no_refer"


# Author: Abdelmoneim Elserafy (40408771)
def test_matching_is_case_insensitive(config):
    result = score_email("My mum is in HOSPITAL", config)
    assert any(m["id"] == "R03" for m in result.matched)


# Author: Abdelmoneim Elserafy (40408771)
def test_each_rule_counts_only_once(config):
    result = score_email("funeral funeral funeral", config)
    assert [m["id"] for m in result.matched] == ["R02"]


# Author: Abdelmoneim Elserafy (40408771)
def test_hyperbole_lowers_the_score(config):
    plain = score_email("I feel anxious", config).score
    joking = score_email("I feel anxious lol", config).score
    assert joking < plain


# Author: Abdelmoneim Elserafy (40408771)
def test_score_stays_between_0_and_1(config):
    text = "funeral, hospital, evicted, can't afford rent, feeling low"
    assert score_email(text, config).score == 1.0
    assert score_email("haha lol all sorted", config).score == 0.0