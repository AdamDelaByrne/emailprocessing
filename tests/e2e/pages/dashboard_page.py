"""Page Object for student_support_officer_dashboard.html.

Keep selectors here so tests read as user intent and only this file changes
when the markup does. Selectors use the ids already present in the HTML;
no test-only attributes have been added to the dashboard.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from playwright.sync_api import Locator, Page

Tab = Literal["dashboard", "students", "alerts"]

TAB_HEADINGS: dict[str, str] = {
    "dashboard": "Dashboard Overview",
    "students": "Student Metrics",
    "alerts": "Intervention Inbox",
}


@dataclass
class StudentRow:
    root: Locator

    @property
    def risk_badge(self) -> Locator:
        return self.root.locator("td").nth(1).locator("span")

    @property
    def attendance(self) -> Locator:
        return self.root.locator("td").nth(3)

    @property
    def contact_button(self) -> Locator:
        return self.root.get_by_role("button", name="Contact")


@dataclass
class AlertItem:
    root: Locator

    @property
    def dismiss_button(self) -> Locator:
        return self.root.get_by_role("button", name="Dismiss")

    @property
    def view_profile_button(self) -> Locator:
        return self.root.get_by_role("button", name="View Profile")


@dataclass
class EmailItem:
    root: Locator

    @property
    def reply_button(self) -> Locator:
        return self.root.get_by_role("button", name="Reply directly")


class DashboardPage:
    PATH = "/student_support_officer_dashboard.html"

    def __init__(self, page: Page) -> None:
        self.page = page

        # Console errors and uncaught exceptions, collected from construction.
        self.errors: list[str] = []
        page.on(
            "console",
            lambda msg: self.errors.append(f"console.error: {msg.text}")
            if msg.type == "error"
            else None,
        )
        page.on("pageerror", lambda exc: self.errors.append(f"pageerror: {exc}"))

        # Layout
        self.sidebar = page.locator("aside")
        self.mobile_header = page.locator("main > header")
        self.mobile_menu_button = self.mobile_header.get_by_role("button")
        self.active_tab = page.locator(".tab-content.active")

        # Overview KPIs
        self.kpi_total = page.locator("#kpi-total")
        self.kpi_high_risk = page.locator("#kpi-high-risk")
        self.kpi_med_risk = page.locator("#kpi-med-risk")
        self.kpi_alerts = page.locator("#kpi-alerts")

        # Lists
        self.student_rows = page.locator("#student-table-body > tr")
        self.alert_items = page.locator("#system-alerts-container > div")
        # NOTE: the id is duplicated in the HTML; JS renders into the first one.
        self.email_items = page.locator("#forwarded-emails-container").first.locator(
            ":scope > div"
        )

        # Modal
        self.modal = page.locator("#action-modal")
        self.modal_title = page.locator("#modal-title")
        self.modal_message = page.locator("#modal-message")
        self.modal_close_button = self.modal.get_by_role("button", name="Close")

    # --- navigation -------------------------------------------------------
    def goto(self) -> "DashboardPage":
        self.page.goto(self.PATH)
        # Fonts (Inter + FontAwesome) must be ready for stable layout/screenshots.
        self.page.evaluate("() => document.fonts.ready.then(() => true)")
        return self

    def nav(self, tab: Tab) -> Locator:
        return self.page.locator(f"#nav-{tab}")

    def tab(self, tab: Tab) -> Locator:
        return self.page.locator(f"#tab-{tab}")

    def heading(self, tab: Tab) -> Locator:
        return self.tab(tab).get_by_role("heading", level=1)

    def switch_tab(self, tab: Tab) -> None:
        self.nav(tab).click()

    # --- lookups ----------------------------------------------------------
    def student_row(self, name: str) -> StudentRow:
        return StudentRow(self.student_rows.filter(has_text=name))

    def alert_item(self, student: str) -> AlertItem:
        return AlertItem(self.alert_items.filter(has_text=student))

    def email_item(self, student: str) -> EmailItem:
        return EmailItem(self.email_items.filter(has_text=student))

    # --- charts -----------------------------------------------------------
    def chart_config(self, canvas_id: str) -> dict | None:
        """Return the labels/data of a Chart.js instance, or None if absent."""
        return self.page.evaluate(
            """id => {
                const c = window.Chart && Chart.getChart(id);
                return c ? { type: c.config.type,
                             labels: c.data.labels,
                             data: c.data.datasets[0].data } : null;
            }""",
            canvas_id,
        )

    def chart_canvas(self, canvas_id: str) -> Locator:
        return self.page.locator(f"canvas#{canvas_id}")

    # --- modal ------------------------------------------------------------
    def close_modal(self) -> None:
        self.modal_close_button.click()
