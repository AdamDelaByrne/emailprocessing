# Ryan McCone - 40403535
"""Static checks on the alert rules: no Prometheus needed."""
import pathlib
import re

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
RULES = [r for g in yaml.safe_load((ROOT / "monitoring/alerts.yml").read_text())["groups"] for r in g["rules"]]
PROMTOOL = yaml.safe_load((ROOT / "tests/monitoring/alerts_test.yml").read_text())

# Metrics alerts rely on that no service exports yet. Remove entries as they are implemented.
KNOWN_PENDING = {"dead_letter_queue_depth"}          # worker is still a placeholder

PROMQL_WORDS = {"increase", "rate", "irate", "delta", "time", "absent", "sum", "avg", "min", "max", "count",
                "by", "without", "on", "ignoring", "and", "or", "unless", "bool", "offset", "vector", "scalar"}


def metrics_in(expr):
    expr = re.sub(r"\{[^}]*\}|\[[^\]]*\]", "", expr)
    return set(re.findall(r"[a-zA-Z_:][a-zA-Z0-9_:]*", expr)) - PROMQL_WORDS


def exported_metrics():
    names = {"up"}
    for folder in ("ingestor/src", "worker/src", "classifier/app"):
        for path in (ROOT / folder).rglob("*.py"):
            for kind, name in re.findall(r"\b(Counter|Gauge|Histogram|Summary)\(\s*[\"']([a-zA-Z0-9_:]+)[\"']",
                                         path.read_text()):
                if kind == "Counter":
                    names.add(name if name.endswith("_total") else name + "_total")
                else:
                    names.add(name)
    return names


def test_every_alert_has_a_name_expression_and_severity():
    assert len({r["alert"] for r in RULES}) == len(RULES)
    for r in RULES:
        assert r["expr"] and r["labels"]["severity"] in {"warning", "critical"}, r["alert"]


def test_alerts_only_reference_metrics_that_are_exported():
    exported = exported_metrics()
    assert "emails_ingested_total" in exported        # sanity check on the source scan
    missing = set()
    for r in RULES:
        missing |= metrics_in(r["expr"]) - exported
    assert missing - KNOWN_PENDING == set(), f"alerts use metrics nothing exports: {missing - KNOWN_PENDING}"
    assert not (KNOWN_PENDING - missing), f"now exported, remove from KNOWN_PENDING: {KNOWN_PENDING - missing}"


def test_every_alert_has_a_firing_and_a_quiet_promtool_case():
    seen = {}
    for group in PROMTOOL["tests"]:
        for case in group["alert_rule_test"]:
            seen.setdefault(case["alertname"], set()).add(bool(case["exp_alerts"]))
    for r in RULES:
        assert seen.get(r["alert"]) == {True, False}, f"{r['alert']} needs both a firing and a quiet test"


def test_heartbeat_has_a_missing_metric_guard():
    assert any("absent(emails_ingested_total" in r["expr"] for r in RULES)
