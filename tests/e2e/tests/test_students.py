"""Student Metrics tab: table rendering and the Contact action."""

import re

import pytest
from playwright.sync_api import expect

from pages.dashboard_page import DashboardPage


@pytest.fixture
def students_tab(dashboard: DashboardPage) -> DashboardPage:
    dashboard.switch_tab("students")
    return dashboard


def test_table_lists_all_students(students_tab: DashboardPage) -> None:
    expect(students_tab.student_rows).to_have_count(7)


@pytest.mark.parametrize(
    ("name", "student_id", "badge", "attendance", "colour"),
    [
        ("Alice Walker", "40019283", "High Risk", "35%", "text-red-600"),
        ("Sarah Jenkins", "40283746", "High Risk", "50%", "text-yellow-600"),
        ("Mohammed Ali", "40374829", "Medium Risk", "68%", "text-yellow-600"),
        ("Emma Thompson", "40485930", "Medium Risk", "75%", "text-green-600"),
        ("Lucas Garcia", "40596841", "Low Risk", "92%", "text-green-600"),
    ],
)
def test_student_row_badge_and_attendance_colour(
    students_tab: DashboardPage,
    name: str,
    student_id: str,
    badge: str,
    attendance: str,
    colour: str,
) -> None:
    row = students_tab.student_row(name)
    expect(row.root).to_have_count(1)
    expect(row.root).to_contain_text(student_id)
    expect(row.risk_badge).to_have_text(badge)
    expect(row.attendance).to_have_text(attendance)
    expect(row.attendance).to_have_class(re.compile(rf"\b{colour}\b"))


def test_contact_opens_and_close_dismisses_modal(students_tab: DashboardPage) -> None:
    expect(students_tab.modal).to_be_hidden()

    students_tab.student_row("David Chen").contact_button.click()

    expect(students_tab.modal).to_be_visible()
    expect(students_tab.modal_title).to_have_text("Intervention Initiated")
    expect(students_tab.modal_message).to_contain_text("David Chen")

    students_tab.close_modal()
    expect(students_tab.modal).to_be_hidden()
