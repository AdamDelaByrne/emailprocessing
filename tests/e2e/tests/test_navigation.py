"""Sidebar tab switching and the mobile layout."""

import re

import pytest
from playwright.sync_api import expect

from pages.dashboard_page import TAB_HEADINGS, DashboardPage

ACTIVE = re.compile(r"\bactive\b")
TABS = list(TAB_HEADINGS)


def test_overview_is_active_by_default(dashboard: DashboardPage) -> None:
    expect(dashboard.active_tab).to_have_count(1)
    expect(dashboard.tab("dashboard")).to_have_class(ACTIVE)
    expect(dashboard.nav("dashboard")).to_have_class(ACTIVE)
    expect(dashboard.heading("dashboard")).to_have_text(TAB_HEADINGS["dashboard"])


@pytest.mark.parametrize("tab", ["students", "alerts", "dashboard"])
def test_switching_tabs_shows_only_that_tab(dashboard: DashboardPage, tab: str) -> None:
    # Start somewhere else so switching back to "dashboard" is also exercised.
    dashboard.switch_tab("alerts" if tab != "alerts" else "students")
    dashboard.switch_tab(tab)

    expect(dashboard.active_tab).to_have_count(1)
    expect(dashboard.tab(tab)).to_be_visible()
    expect(dashboard.heading(tab)).to_have_text(TAB_HEADINGS[tab])

    for other in TABS:
        if other == tab:
            expect(dashboard.nav(other)).to_have_class(ACTIVE)
        else:
            expect(dashboard.nav(other)).not_to_have_class(ACTIVE)
            expect(dashboard.tab(other)).to_be_hidden()


@pytest.mark.browser_context_args(viewport={"width": 375, "height": 812})
def test_mobile_layout_hides_sidebar_and_shows_header(dashboard: DashboardPage) -> None:
    expect(dashboard.sidebar).to_be_hidden()
    expect(dashboard.mobile_header).to_be_visible()
    expect(dashboard.mobile_menu_button).to_be_visible()


@pytest.mark.xfail(
    reason="Dashboard bug: the mobile hamburger button has no handler, so the "
    "sidebar (hidden below md) can never be opened on small screens.",
)
@pytest.mark.browser_context_args(viewport={"width": 375, "height": 812})
def test_mobile_menu_button_reveals_navigation(dashboard: DashboardPage) -> None:
    dashboard.mobile_menu_button.click()
    expect(dashboard.nav("students")).to_be_visible(timeout=2_000)
