"""Minimal visual-regression helper (Python Playwright has no toHaveScreenshot).

Baselines live in tests/e2e/snapshots/<platform>/<name>.png. Font rendering
differs between operating systems, so baselines are per-platform; only the
Linux set (generated in the Playwright Docker image, same as CI) is committed.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest
from PIL import Image
from pixelmatch.contrib.PIL import pixelmatch
from playwright.sync_api import Locator, Page

SNAPSHOT_ROOT = Path(__file__).resolve().parents[1] / "snapshots"
PLATFORM_DIR = SNAPSHOT_ROOT / sys.platform
DIFF_DIR = PLATFORM_DIR / "__diff__"

# Per-pixel colour tolerance (0..1) and fraction of pixels allowed to differ.
PIXEL_THRESHOLD = 0.1
MAX_DIFF_RATIO = 0.001


def _capture(target: Page | Locator, full_page: bool) -> Image.Image:
    kwargs = {"animations": "disabled", "caret": "hide"}
    if isinstance(target, Page):
        kwargs["full_page"] = full_page
    return Image.open(io.BytesIO(target.screenshot(**kwargs))).convert("RGBA")


def assert_snapshot(
    target: Page | Locator,
    name: str,
    *,
    update: bool,
    full_page: bool = True,
) -> None:
    """Compare a screenshot of ``target`` with the stored baseline ``name``.

    With ``update=True`` (``--update-snapshots``) the baseline is (re)written.
    A missing baseline skips the test rather than failing, so platforms without
    committed baselines (e.g. Windows dev machines) are not blocked.
    """
    baseline = PLATFORM_DIR / f"{name}.png"
    actual = _capture(target, full_page)

    if update:
        baseline.parent.mkdir(parents=True, exist_ok=True)
        actual.save(baseline)
        return

    if not baseline.exists():
        pytest.skip(
            f"No '{sys.platform}' baseline for '{name}'. "
            "Create one with: pytest tests/e2e -m visual --update-snapshots"
        )

    expected = Image.open(baseline).convert("RGBA")
    failure: str | None = None
    diff = None
    if expected.size != actual.size:
        failure = f"size changed: expected {expected.size}, got {actual.size}"
    else:
        diff = Image.new("RGBA", actual.size)
        mismatched = pixelmatch(expected, actual, diff, threshold=PIXEL_THRESHOLD)
        ratio = mismatched / (actual.width * actual.height)
        if ratio > MAX_DIFF_RATIO:
            failure = f"{mismatched} pixels differ ({ratio:.3%} > {MAX_DIFF_RATIO:.3%})"

    if failure:
        DIFF_DIR.mkdir(parents=True, exist_ok=True)
        actual.save(DIFF_DIR / f"{name}-actual.png")
        expected.save(DIFF_DIR / f"{name}-expected.png")
        if diff is not None:
            diff.save(DIFF_DIR / f"{name}-diff.png")
        pytest.fail(f"Snapshot '{name}' mismatch: {failure}. See {DIFF_DIR}")
