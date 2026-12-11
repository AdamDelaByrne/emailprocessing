"""Serve the dashboard's CDN dependencies from tests/e2e/vendor/.

Every request made by a browser context is intercepted:

* requests to the local test server pass through untouched;
* requests matching a prefix in vendor/manifest.json are fulfilled from disk;
* anything else is aborted and recorded, so tests never touch the network and a
  newly added external dependency is caught by the smoke test.

Refresh the vendored files with ``python tests/e2e/scripts/fetch_vendor.py``.
"""

from __future__ import annotations

import json
import mimetypes
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import BrowserContext, Route

VENDOR_DIR = Path(__file__).resolve().parents[1] / "vendor"
MANIFEST_PATH = VENDOR_DIR / "manifest.json"

# Disable Chart.js animations so charts render in a single frame (stable
# screenshots, no waiting for tweens). Appended to the vendored bundle.
CHART_JS_SUFFIX = b"\n;if(window.Chart){Chart.defaults.animation=false;}\n"

mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("image/svg+xml", ".svg")


@dataclass
class CdnRouter:
    local_origin: str
    routes: list[dict] = field(default_factory=list)
    unexpected_requests: list[str] = field(default_factory=list)

    @classmethod
    def from_manifest(cls, local_origin: str) -> "CdnRouter":
        if not MANIFEST_PATH.exists():
            raise FileNotFoundError(
                f"{MANIFEST_PATH} is missing. Run: python tests/e2e/scripts/fetch_vendor.py"
            )
        manifest = json.loads(MANIFEST_PATH.read_text())
        # Longest prefix first so more specific entries win.
        routes = sorted(manifest["routes"], key=lambda r: len(r["prefix"]), reverse=True)
        return cls(local_origin=local_origin, routes=routes)

    def install(self, context: BrowserContext) -> None:
        context.route("**/*", self._handle)

    def _resolve(self, url: str) -> tuple[Path, str | None] | None:
        for entry in self.routes:
            prefix = entry["prefix"]
            if not url.startswith(prefix):
                continue
            if "file" in entry:
                return VENDOR_DIR / entry["file"], entry.get("content_type")
            # Directory mapping: the remainder of the URL path maps onto disk.
            rest = urlsplit(url[len(prefix):]).path.lstrip("/")
            base = (VENDOR_DIR / entry["dir"]).resolve()
            target = (base / rest).resolve()
            if not target.is_relative_to(base):
                return None
            return target, None
        return None

    def _handle(self, route: Route) -> None:
        url = route.request.url
        if url.startswith(self.local_origin) or url.startswith(("data:", "blob:")):
            route.continue_()
            return

        resolved = self._resolve(url)
        if resolved is None or not resolved[0].is_file():
            self.unexpected_requests.append(url)
            route.abort("blockedbyclient")
            return

        path, content_type = resolved
        body = path.read_bytes()
        if path.name.startswith("chart.umd"):
            body += CHART_JS_SUFFIX
        route.fulfill(
            status=200,
            body=body,
            content_type=content_type
            or mimetypes.guess_type(path.name)[0]
            or "application/octet-stream",
            headers={"access-control-allow-origin": "*"},
        )
