# Ryan McCone - 40403535
"""Checks that prometheus.yml, compose and the Dockerfiles agree: no Docker needed."""
import pathlib
import re

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROM = yaml.safe_load((ROOT / "monitoring/prometheus.yml").read_text())
SERVICES = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]
JOBS = {j["job_name"]: j for j in PROM["scrape_configs"]}


def test_scrape_jobs_cover_the_three_app_services():
    assert set(JOBS) == {"ingestor", "worker", "classifier"}


def test_targets_resolve_to_compose_services_and_the_right_ports():
    host, port = JOBS["ingestor"]["static_configs"][0]["targets"][0].split(":")
    assert host in SERVICES and port == SERVICES["ingestor"]["environment"]["METRICS_PORT"]
    host, port = JOBS["classifier"]["static_configs"][0]["targets"][0].split(":")
    assert host in SERVICES
    assert f"EXPOSE {port}" in (ROOT / "classifier/Dockerfile").read_text()


def test_worker_replicas_are_discovered_through_dns():
    sd = JOBS["worker"]["dns_sd_configs"][0]
    assert sd["names"] == ["worker"] and sd["type"] == "A"
    assert str(sd["port"]) == SERVICES["worker"]["environment"]["METRICS_PORT"]


def test_rule_file_path_matches_the_compose_mount():
    mounts = SERVICES["prometheus"]["volumes"]
    assert "./monitoring/alerts.yml:/etc/prometheus/alerts.yml:ro" in mounts
    assert "./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml:ro" in mounts
    assert PROM["rule_files"] == ["/etc/prometheus/alerts.yml"]


def test_metrics_are_retained_and_prometheus_is_not_published():
    assert any("retention" in arg for arg in SERVICES["prometheus"]["command"])
    assert "ports" not in SERVICES["prometheus"]
