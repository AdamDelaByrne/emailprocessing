"""Alerts & Emails tab: AI alerts and auto-forwarded emails."""

import pytest
from playwright.sync_api import expect

from pages.dashboard_page import DashboardPage


@pytest.fixture
def inbox(dashboard: DashboardPage) -> DashboardPage:
    dashboard.switch_tab("alerts")
    return dashboard


def test_lists_all_ai_alerts(inbox: DashboardPage) -> None:
    expect(inbox.alert_items).to_have_count(3)


def test_alert_actions_only_appear_on_hover(inbox: DashboardPage) -> None:
    alert = inbox.alert_item("Alice Walker")
    expect(alert.dismiss_button).to_be_hidden()

    alert.root.hover()

    expect(alert.dismiss_button).to_be_visible()
    expect(alert.view_profile_button).to_be_visible()


def test_dismiss_alert_shows_confirmation(inbox: DashboardPage) -> None:
    alert = inbox.alert_item("David Chen")
    alert.root.hover()
    alert.dismiss_button.click()

    expect(inbox.modal).to_be_visible()
    expect(inbox.modal_title).to_have_text("Alert Dismissed")
    expect(inbox.modal_message).to_contain_text("David Chen")


def test_view_profile_switches_to_student_metrics(inbox: DashboardPage) -> None:
    alert = inbox.alert_item("Sarah Jenkins")
    alert.root.hover()
    alert.view_profile_button.click()

    expect(inbox.tab("students")).to_be_visible()
    expect(inbox.tab("alerts")).to_be_hidden()


def test_lists_all_forwarded_emails(inbox: DashboardPage) -> None:
    expect(inbox.email_items).to_have_count(2)


def test_reply_directly_opens_draft_modal(inbox: DashboardPage) -> None:
    inbox.email_item("Priya Patel").reply_button.click()

    expect(inbox.modal).to_be_visible()
    expect(inbox.modal_title).to_have_text("Replying to thread")
    expect(inbox.modal_message).to_have_text(
        "Drafting reply to Priya Patel and CCing Prof. Jones."
    )
    assert inbox.errors == []


@pytest.mark.xfail(
    reason="Dashboard bug: names are interpolated unescaped into inline onclick "
    "strings, so the apostrophe in \"James O'Connor\" causes a SyntaxError and "
    "the modal never opens.",
)
def test_reply_directly_handles_apostrophes_in_names(inbox: DashboardPage) -> None:
    inbox.email_item("James O'Connor").reply_button.click()

    expect(inbox.modal).to_be_visible(timeout=2_000)
    assert inbox.errors == []
