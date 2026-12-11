# Ryan McCone - 40403535
"""Static checks on docker-compose.yml: no Docker needed."""
import pathlib
import re

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
COMPOSE_TEXT = (ROOT / "docker-compose.yml").read_text()
COMPOSE = yaml.safe_load(COMPOSE_TEXT)
SERVICES = COMPOSE["services"]
APP_SERVICES = ["ingestor", "worker", "classifier"]

EXPECTED_SECRETS = {
    "ingestor": {"graph_key", "app_db_password", "redis_password"},
    "worker": {"graph_key", "app_db_password", "redis_password"},
    "postgres": {"db_password", "app_db_password"},
    "redis": {"redis_password"},
    "backup": {"db_password"},
    "grafana": {"grafana_admin_password"},
    "prometheus": set(),
    "classifier": set(),
}
SENSITIVE = re.compile(r"(PASSWORD|SECRET|PRIVATE_KEY|API_KEY)")


@pytest.mark.parametrize("svc", sorted(SERVICES))
def test_restart_policy_and_log_rotation(svc):
    s = SERVICES[svc]
    assert s["restart"] == "unless-stopped"
    assert s["logging"]["driver"] == "json-file"
    assert {"max-size", "max-file"} <= set(s["logging"]["options"])


@pytest.mark.parametrize("svc", APP_SERVICES)
def test_app_containers_are_hardened(svc):
    s = SERVICES[svc]
    assert s["read_only"] is True
    assert s["cap_drop"] == ["ALL"]
    assert "no-new-privileges:true" in s["security_opt"]
    assert s["init"] is True
    assert "/tmp" in s["tmpfs"]
    assert s["deploy"]["resources"]["limits"]["memory"]
    assert s["healthcheck"]["test"]


@pytest.mark.parametrize("svc", ["ingestor", "worker"])
def test_pipeline_services_get_time_to_shut_down(svc):
    seconds = int(re.match(r"(\d+)s", SERVICES[svc]["stop_grace_period"]).group(1))
    assert seconds >= 30


def test_only_grafana_publishes_a_port_and_only_on_localhost():
    published = {n: s["ports"] for n, s in SERVICES.items() if "ports" in s}
    assert list(published) == ["grafana"]
    assert all(p.startswith("127.0.0.1:") for p in published["grafana"])


def test_backend_network_has_no_internet_route():
    assert COMPOSE["networks"]["backend"]["internal"] is True


def test_only_expected_services_can_reach_the_internet():
    on_edge = {n for n, s in SERVICES.items() if "edge" in s.get("networks", [])}
    assert on_edge == {"ingestor", "worker", "grafana"}


@pytest.mark.parametrize("svc", sorted(SERVICES))
def test_every_service_is_on_the_backend_network(svc):
    assert "backend" in SERVICES[svc]["networks"]


@pytest.mark.parametrize("svc", sorted(EXPECTED_SECRETS))
def test_each_service_gets_only_the_secrets_it_needs(svc):
    assert set(SERVICES[svc].get("secrets", [])) == EXPECTED_SECRETS[svc]


@pytest.mark.parametrize("svc", sorted(SERVICES))
def test_no_plaintext_secrets_in_environment(svc):
    for key in SERVICES[svc].get("environment", {}):
        if SENSITIVE.search(key):
            assert key.endswith("_FILE"), f"{svc}: {key} should point at a secret file"


def test_dependencies_wait_for_health_and_have_healthchecks():
    for name, s in SERVICES.items():
        deps = s.get("depends_on", {})
        if isinstance(deps, dict):
            for dep, cfg in deps.items():
                assert cfg["condition"] == "service_healthy", f"{name} -> {dep}"
                assert "healthcheck" in SERVICES[dep], f"{dep} has no healthcheck"
    assert {"postgres", "redis", "classifier"} <= set(SERVICES["worker"]["depends_on"])


def test_secret_files_live_in_a_gitignored_folder():
    ignored = (ROOT / ".gitignore").read_text().split()
    assert ".env" in ignored and "secrets/*" in ignored
    for name, cfg in COMPOSE["secrets"].items():
        assert cfg["file"].startswith("./secrets/"), name


def test_every_variable_used_by_compose_is_documented_in_env_example():
    used = set(re.findall(r"\$\{([A-Z0-9_]+)", COMPOSE_TEXT))
    documented = {m.group(1) for m in re.finditer(r"^([A-Z0-9_]+)=", (ROOT / ".env.example").read_text(), re.M)}
    assert used <= documented, used - documented


@pytest.mark.parametrize("svc", [n for n, s in SERVICES.items() if "build" not in s])
def test_third_party_images_are_version_tagged(svc):
    image = SERVICES[svc]["image"]
    assert ":" in image and not image.endswith(":latest"), image


def test_database_files_live_on_a_named_volume_and_backups_do_not():
    assert "pgdata:/var/lib/postgresql/data" in SERVICES["postgres"]["volumes"]
    assert "pgdata" in COMPOSE["volumes"]
    assert not any(v.startswith("pgdata") for v in SERVICES["backup"]["volumes"])
