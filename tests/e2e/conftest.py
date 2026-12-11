"""Shared fixtures for the dashboard's Playwright suite.

* Serves the repo root over HTTP on 127.0.0.1 (random free port) and points
  Playwright's ``base_url`` at it.
* Routes every browser context through ``CdnRouter`` so CDN assets come from
  tests/e2e/vendor/ and no request leaves the machine.
* Adds ``--update-snapshots`` for the visual-regression tests.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import BrowserContext, Page

from pages.dashboard_page import DashboardPage
from support.cdn import CdnRouter
from support.static_server import StaticServer

E2E_DIR = Path(__file__).resolve().parent
REPO_ROOT = E2E_DIR.parents[1]


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--update-snapshots",
        action="store_true",
        default=False,
        help="Write/overwrite visual baselines in tests/e2e/snapshots/<platform>/.",
    )


def pytest_configure(config: pytest.Config) -> None:
    # Keep Playwright artifacts (traces, screenshots) inside tests/e2e/ no
    # matter which directory pytest is launched from.
    if getattr(config.option, "output", None) == "test-results":
        config.option.output = str(E2E_DIR / "test-results")


@pytest.fixture(scope="session")
def dashboard_server():
    server = StaticServer(REPO_ROOT).start()
    yield server
    server.stop()


@pytest.fixture(scope="session")
def base_url(dashboard_server: StaticServer) -> str:
    return dashboard_server.url


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args: dict) -> dict:
    # Deterministic environment; override per test with
    # @pytest.mark.browser_context_args(viewport=...).
    return {
        **browser_context_args,
        "viewport": {"width": 1440, "height": 900},
        "device_scale_factor": 1,
        "locale": "en-GB",
        "timezone_id": "Europe/London",
        "reduced_motion": "reduce",
    }


@pytest.fixture
def cdn(dashboard_server: StaticServer) -> CdnRouter:
    return CdnRouter.from_manifest(dashboard_server.url)


@pytest.fixture
def context(new_context, cdn: CdnRouter) -> BrowserContext:
    ctx = new_context()
    cdn.install(ctx)
    return ctx


@pytest.fixture
def unexpected_requests(cdn: CdnRouter) -> list[str]:
    """External URLs that were blocked because no vendored copy exists."""
    return cdn.unexpected_requests


@pytest.fixture
def dashboard(page: Page) -> DashboardPage:
    """A DashboardPage that has already loaded the dashboard."""
    return DashboardPage(page).goto()


@pytest.fixture
def update_snapshots(pytestconfig: pytest.Config) -> bool:
    return bool(pytestconfig.getoption("--update-snapshots"))
