# Ryan McCone - 40403535
"""Log format and metric registration. Needs the ingestor's dependencies installed."""
import json
import logging
import sys

import pytest

main = pytest.importorskip("src.main")


def record(msg="poll complete", exc_info=None):
    return logging.LogRecord("ingestor", logging.INFO, __file__, 1, msg, None, exc_info)


def test_log_lines_are_json_with_the_required_fields():
    rec = record()
    rec.ctx = {"new_messages": 3}
    out = json.loads(main.JsonFormatter().format(rec))
    assert {"ts", "level", "service", "msg"} <= set(out)
    assert out["service"] == "ingestor" and out["new_messages"] == 3


def test_exceptions_are_logged_as_a_field_not_a_multiline_blob():
    try:
        raise ValueError("boom")
    except ValueError:
        out = json.loads(main.JsonFormatter().format(record(exc_info=sys.exc_info())))
    assert "ValueError" in out["exc"]


def test_metrics_exist_at_zero_from_startup_so_the_alerts_can_evaluate():
    from prometheus_client import REGISTRY
    assert REGISTRY.get_sample_value("emails_ingested_total") == 0
    assert REGISTRY.get_sample_value("graph_auth_failures_total") == 0
