"""Visual regression: compare screenshots with baselines in snapshots/<platform>/.

Only Linux baselines are committed (generated in the Playwright Docker image
that CI uses). On other platforms these tests skip unless you create local
baselines with ``--update-snapshots``. See tests/e2e/README.md.
"""

import pytest
from playwright.sync_api import expect

from pages.dashboard_page import DashboardPage
from support.snapshots import assert_snapshot

pytestmark = pytest.mark.visual


@pytest.mark.parametrize("tab", ["dashboard", "students", "alerts"])
def test_tab(dashboard: DashboardPage, update_snapshots: bool, tab: str) -> None:
    dashboard.switch_tab(tab)
    expect(dashboard.tab(tab)).to_be_visible()
    assert_snapshot(dashboard.page, f"tab-{tab}", update=update_snapshots)


def test_action_modal(dashboard: DashboardPage, update_snapshots: bool) -> None:
    dashboard.switch_tab("students")
    dashboard.student_row("Alice Walker").contact_button.click()
    expect(dashboard.modal).to_be_visible()
    assert_snapshot(dashboard.page, "modal-contact", update=update_snapshots)


@pytest.mark.browser_context_args(viewport={"width": 375, "height": 812})
def test_mobile_overview(dashboard: DashboardPage, update_snapshots: bool) -> None:
    assert_snapshot(dashboard.page, "mobile-overview", update=update_snapshots)
