"""Page-level health checks: loads cleanly, offline, with styles applied."""

import pytest
from playwright.sync_api import expect

from pages.dashboard_page import DashboardPage


def test_page_title(dashboard: DashboardPage) -> None:
    expect(dashboard.page).to_have_title("Student Support Dashboard")


def test_no_console_or_page_errors_on_load(dashboard: DashboardPage) -> None:
    assert dashboard.errors == []


def test_every_external_request_is_served_from_vendor(
    dashboard: DashboardPage, unexpected_requests: list[str]
) -> None:
    assert unexpected_requests == [], (
        "The dashboard requested URLs with no vendored copy. Add them to "
        "scripts/fetch_vendor.py and re-run it."
    )


def test_vendored_tailwind_is_applied(dashboard: DashboardPage) -> None:
    # `w-64` on the sidebar only resolves to 256px if Tailwind ran.
    expect(dashboard.sidebar).to_have_css("width", "256px")


@pytest.mark.parametrize(
    "font",
    ['900 16px "Font Awesome 6 Free"', '400 16px "Inter"'],
    ids=["font-awesome", "inter"],
)
def test_vendored_fonts_are_loaded(dashboard: DashboardPage, font: str) -> None:
    loaded = dashboard.page.evaluate(
        "f => document.fonts.load(f).then(faces => faces.length > 0)", font
    )
    assert loaded, f"{font} did not load from the vendored files"


@pytest.mark.xfail(
    reason="Dashboard bug: id 'forwarded-emails-container' is used twice "
    "(Auto-Forwarded Emails card and the Teams messages card).",
)
def test_element_ids_are_unique(dashboard: DashboardPage) -> None:
    duplicates = dashboard.page.evaluate(
        """() => {
            const seen = {};
            document.querySelectorAll('[id]').forEach(el => {
                seen[el.id] = (seen[el.id] || 0) + 1;
            });
            return Object.keys(seen).filter(id => seen[id] > 1);
        }"""
    )
    assert duplicates == []
