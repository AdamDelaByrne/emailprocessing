# Ryan McCone - 40403535
"""Static checks on the Dockerfiles, requirements and shell scripts: no Docker needed."""
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
PYTHON_SERVICES = ["ingestor", "worker", "classifier"]
ALL_SERVICES = PYTHON_SERVICES + ["backup"]


def instructions(svc):
    raw = (ROOT / svc / "Dockerfile").read_text().replace("\\\n", " ")
    return [l.strip() for l in raw.splitlines() if l.strip() and not l.strip().startswith("#")]


@pytest.mark.parametrize("svc", ALL_SERVICES)
def test_base_image_is_version_tagged(svc):
    image = next(l.split()[1] for l in instructions(svc) if l.startswith("FROM "))
    assert ":" in image and not image.endswith(":latest"), image


@pytest.mark.parametrize("svc", ALL_SERVICES)
def test_final_user_is_not_root_and_comes_after_the_build_steps(svc):
    ins = instructions(svc)
    users = [i for i, l in enumerate(ins) if l.startswith("USER ")]
    runs = [i for i, l in enumerate(ins) if l.startswith("RUN ")]
    assert users, "no USER instruction"
    assert ins[users[-1]].split()[1] not in ("root", "0")
    assert users[-1] > max(runs)


@pytest.mark.parametrize("svc", ALL_SERVICES)
def test_cmd_uses_exec_form_so_signals_reach_the_process(svc):
    assert any(l.startswith("CMD [") for l in instructions(svc))


@pytest.mark.parametrize("svc", ALL_SERVICES)
@pytest.mark.parametrize("bad", [r"\bADD\s+https?://", r"COPY\s+\.\s", r"\|\s*(sh|bash)\b", r"chmod\s+777", r"\bsudo\b"])
def test_no_risky_instructions(svc, bad):
    assert not any(re.search(bad, l) for l in instructions(svc)), bad


@pytest.mark.parametrize("svc", ALL_SERVICES)
def test_no_secrets_set_through_env(svc):
    for l in instructions(svc):
        if l.startswith(("ENV ", "ARG ")):
            assert not re.search(r"(PASSWORD|SECRET|TOKEN|KEY)=", l), l


@pytest.mark.parametrize("svc", PYTHON_SERVICES)
def test_pip_does_not_keep_a_cache(svc):
    text = (ROOT / svc / "Dockerfile").read_text()
    assert "PIP_NO_CACHE_DIR=1" in text or "--no-cache-dir" in text


@pytest.mark.parametrize("svc", ALL_SERVICES)
def test_build_context_has_a_dockerignore_that_excludes_secrets(svc):
    text = (ROOT / svc / ".dockerignore").read_text()
    assert ".env" in text and "secrets/" in text


@pytest.mark.parametrize("svc", PYTHON_SERVICES)
def test_every_requirement_has_an_upper_bound_or_pin(svc):
    for line in (ROOT / svc / "requirements.txt").read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            assert "==" in line or "<" in line, f"{svc}: {line} is unbounded"


@pytest.mark.parametrize("script", ["backup/backup.sh", "db/init/02_roles.sh"])
def test_shell_scripts_fail_fast_and_are_executable(script):
    path = ROOT / script
    text = path.read_text()
    assert text.startswith("#!/bin/sh")
    assert "set -eu" in text
    if sys.platform != "win32":      # Windows checkouts do not carry mode bits
        assert path.stat().st_mode & 0o111, f"{script} is not executable: git update-index --chmod=+x {script}"
