"""Overview tab: KPI cards and Chart.js charts."""

import pytest
from playwright.sync_api import expect

from pages.dashboard_page import DashboardPage


@pytest.mark.parametrize(
    ("kpi", "value"),
    [
        ("kpi_total", "1,550"),
        ("kpi_high_risk", "42"),
        ("kpi_med_risk", "128"),
        ("kpi_alerts", "5"),
    ],
)
def test_kpi_cards(dashboard: DashboardPage, kpi: str, value: str) -> None:
    expect(getattr(dashboard, kpi)).to_have_text(value)


def test_risk_breakdown_chart(dashboard: DashboardPage) -> None:
    chart = dashboard.chart_config("riskChart")
    assert chart is not None, "riskChart was not initialised"
    assert chart["type"] == "doughnut"
    assert chart["data"] == [42, 65, 63]


def test_module_breakdown_chart(dashboard: DashboardPage) -> None:
    chart = dashboard.chart_config("moduleChart")
    assert chart is not None, "moduleChart was not initialised"
    assert chart["type"] == "bar"
    assert chart["labels"] == ["CSC1020", "CSC2040", "CSC3010", "CSC1030", "CSC3050"]
    assert chart["data"] == [18, 12, 5, 4, 3]


@pytest.mark.parametrize("canvas_id", ["riskChart", "moduleChart"])
def test_chart_canvases_have_size(dashboard: DashboardPage, canvas_id: str) -> None:
    canvas = dashboard.chart_canvas(canvas_id)
    expect(canvas).to_be_visible()
    box = canvas.bounding_box()
    assert box is not None and box["width"] > 0 and box["height"] > 0
