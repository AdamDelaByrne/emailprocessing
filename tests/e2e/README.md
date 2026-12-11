# Dashboard UI tests (Playwright + pytest)

End-to-end tests for [`student_support_officer_dashboard.html`](../../student_support_officer_dashboard.html).

- **Offline and deterministic.** Every CDN request the dashboard makes (Tailwind, Chart.js, FontAwesome, Google Fonts, the avatar placeholder) is intercepted and served from pinned copies in `vendor/`. Any other external request is blocked, and the smoke test fails on it.
- **Served over HTTP.** A throwaway static server hosts the repo root on `127.0.0.1` with a random port. Tests use relative URLs.
- **Page Object.** Selectors live in [`pages/dashboard_page.py`](pages/dashboard_page.py). When the markup changes, update that file rather than the tests.

## Layout

| Path | Purpose |
| --- | --- |
| `conftest.py` | Static server, `base_url`, CDN routing, `dashboard` fixture, `--update-snapshots` |
| `support/static_server.py` | Threaded HTTP server for the repo root |
| `support/cdn.py` | Routes CDN URLs to `vendor/` and blocks everything else |
| `support/snapshots.py` | `assert_snapshot()` for visual regression (Pillow + pixelmatch) |
| `pages/dashboard_page.py` | `DashboardPage` Page Object |
| `tests/` | The test modules |
| `vendor/` | Pinned CDN assets plus `manifest.json` (committed) |
| `scripts/fetch_vendor.py` | Re-downloads `vendor/` |
| `snapshots/linux/` | Visual baselines (committed) |

## Setup

Requires Python 3.11 or later. Create the venv anywhere you like; `tests/e2e/.venv` is git-ignored.

```bash
python -m venv tests/e2e/.venv
# Windows: tests\e2e\.venv\Scripts\activate    macOS/Linux: source tests/e2e/.venv/bin/activate
pip install -r tests/e2e/requirements.txt
python -m playwright install chromium
```

## Running

Run these from the repo root:

```bash
pytest tests/e2e                          # everything
pytest tests/e2e -m "not visual"          # skip screenshot tests
pytest tests/e2e -k students              # filter by name
pytest tests/e2e --headed --slowmo 300    # watch it run
pytest tests/e2e --browser firefox        # other engines (install them first)
```

When a test fails, its trace is kept in `tests/e2e/test-results/`. Open it with:

```bash
playwright show-trace tests/e2e/test-results/<test>/trace.zip
```

## Known dashboard bugs (`xfail`)

Some tests document bugs in the dashboard. They are marked `xfail` with `xfail_strict = true`, so once a bug is fixed the test reports **XPASS** and fails the run. When that happens, remove the `xfail` marker.

- An apostrophe in a name (James O'Connor) breaks the inline `onclick`, so "Reply directly" throws a SyntaxError.
- The id `forwarded-emails-container` is used twice, so the Teams messages card never gets content.
- The mobile hamburger button does nothing, so there is no navigation below the `md` breakpoint.

## Visual regression

Tests marked `visual` (in `tests/test_visual.py`) compare screenshots with `snapshots/<platform>/<name>.png`. Fonts render differently on each OS, so **only Linux baselines are committed**. They are generated in the same Docker image CI uses. On Windows and macOS the visual tests **skip** unless you create local baselines, which are git-ignored:

```bash
pytest tests/e2e -m visual --update-snapshots   # local, uncommitted baselines
```

To create or update the committed Linux baselines, use either option below.

**Option A: Docker.** Run from the repo root. The image tag must match `playwright==` in `requirements.txt`.

```bash
docker run --rm -v "$PWD":/work -w /work mcr.microsoft.com/playwright/python:v1.65.2-noble \
  sh -c "pip install -r tests/e2e/requirements.txt && pytest tests/e2e -m visual --update-snapshots"
```

In PowerShell, use `${PWD}` instead of `"$PWD"`.

**Option B: GitHub Actions.** Run the *UI tests (Playwright)* workflow manually with **update_snapshots** ticked. Download the `visual-baselines` artifact into `tests/e2e/snapshots/linux/` and commit it.

When a comparison fails, the expected, actual and diff images are written to `snapshots/<platform>/__diff__/`. In CI they are uploaded as the `playwright-artifacts` artifact.

## Vendored CDN assets

The dashboard loads Tailwind and Chart.js **unpinned**, so real users may get newer versions than the tests use. The pinned versions are set in `scripts/fetch_vendor.py`; the current values are recorded in `vendor/manifest.json`. To bump or refresh them:

```bash
python tests/e2e/scripts/fetch_vendor.py
pytest tests/e2e                                  # then regenerate the Linux baselines (above)
```

If the dashboard adds a new external `<script>` or `<link>`, `test_every_external_request_is_served_from_vendor` fails and lists the URL. Add the asset to `fetch_vendor.py` and re-run the script.

## CI

[`.github/workflows/ui-tests.yml`](../../.github/workflows/ui-tests.yml) runs the whole suite inside `mcr.microsoft.com/playwright/python:v1.65.2-noble`. It runs on pushes and PRs that touch the dashboard, `tests/e2e/` or the workflow file. When you bump Playwright, update the image tag and `requirements.txt` together.

## Writing new tests

```python
from playwright.sync_api import expect
from pages.dashboard_page import DashboardPage

def test_something(dashboard: DashboardPage) -> None:   # page already loaded
    dashboard.switch_tab("students")
    expect(dashboard.student_rows).to_have_count(7)
```

- Add selectors and actions to `DashboardPage`, not to the tests.
- For a different viewport, use `@pytest.mark.browser_context_args(viewport={"width": 375, "height": 812})`.
- Once the dashboard calls real backend APIs, stub them per test with `dashboard.page.route("**/api/**", ...)`. Register the route before `goto()`: build `DashboardPage(page)` yourself instead of using the `dashboard` fixture.
