# Ryan McCone - 40403535
"""Builds the real images and checks them. Needs Docker."""
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import uuid
import pathlib

import pytest

pytestmark = pytest.mark.docker
ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVICES = ["ingestor", "worker", "classifier", "backup"]
HOST = os.getenv("TEST_DOCKER_HOST", "127.0.0.1")
BIND = os.getenv("TEST_DOCKER_BIND", "127.0.0.1")


def sh(*args, check=True):
    return subprocess.run(args, capture_output=True, text=True, check=check)


@pytest.fixture(scope="session")
def images():
    if shutil.which("docker") is None:
        pytest.skip("docker not available")
    tags = {}
    for svc in SERVICES:
        tags[svc] = f"triage-test/{svc}:ci"
        sh("docker", "build", "-q", "-t", tags[svc], str(ROOT / svc))
    return tags


@pytest.mark.parametrize("svc", SERVICES)
def test_image_runs_as_a_non_root_user(images, svc):
    assert sh("docker", "run", "--rm", "--entrypoint", "id", images[svc], "-u").stdout.strip() == "10001"


@pytest.mark.parametrize("svc", SERVICES)
def test_nothing_sensitive_is_baked_into_the_image(images, svc):
    out = sh("docker", "run", "--rm", "--entrypoint", "sh", images[svc], "-c",
             "ls -A /app 2>/dev/null; test ! -e /run/secrets && echo NO_SECRETS_DIR").stdout.split()
    assert not ({".env", "secrets", ".git", "tests", "models"} & set(out))
    assert "NO_SECRETS_DIR" in out


def wait_for(url, seconds=30):
    deadline = time.time() + seconds
    while True:
        try:
            return urllib.request.urlopen(url, timeout=2)
        except (urllib.error.URLError, ConnectionError):
            if time.time() > deadline:
                raise
            time.sleep(0.5)


def test_classifier_fails_safe_when_no_model_is_loaded(images):
    name = f"triage-clf-{uuid.uuid4().hex[:6]}"
    sh("docker", "run", "-d", "--rm", "--name", name, "--read-only", "--tmpfs", "/tmp",
       "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
       "-e", "MODEL_VERSION=test-1", "-p", f"{BIND}::8000", images["classifier"])
    try:
        port = sh("docker", "port", name, "8000/tcp").stdout.splitlines()[0].rsplit(":", 1)[1]
        base = f"http://{HOST}:{port}"
        assert json.load(wait_for(base + "/health"))["model_loaded"] is False
        assert json.load(urllib.request.urlopen(base + "/version"))["model_version"] == "test-1"
        req = urllib.request.Request(base + "/predict", data=json.dumps({"body": "hello"}).encode(),
                                     headers={"Content-Type": "application/json"})
        with pytest.raises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(req)
        assert err.value.code == 503      # must never answer "not flagged" without a model
    finally:
        sh("docker", "rm", "-f", name, check=False)


def test_internal_network_has_no_route_to_microsoft(images):
    net = f"triage-int-{uuid.uuid4().hex[:6]}"
    sh("docker", "network", "create", "--internal", net)
    try:
        r = sh("docker", "run", "--rm", "--network", net, "--entrypoint", "python", images["classifier"], "-c",
               "import urllib.request as u; u.urlopen('https://login.microsoftonline.com', timeout=5)", check=False)
        assert r.returncode != 0
    finally:
        sh("docker", "network", "rm", net, check=False)
