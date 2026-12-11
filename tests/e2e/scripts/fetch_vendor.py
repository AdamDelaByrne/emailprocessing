"""Download pinned copies of the dashboard's CDN assets into tests/e2e/vendor/.

The dashboard pulls Tailwind, Chart.js, FontAwesome, Google Fonts and a
placeholder avatar from CDNs. The test suite intercepts those requests
(see support/cdn.py) and serves these local copies instead, so tests run
offline and are not affected by upstream releases.

Run this only when you deliberately want to refresh or bump the vendored
versions, then commit the result:

    python tests/e2e/scripts/fetch_vendor.py
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urljoin, urlparse

# --- Pinned versions -------------------------------------------------------
# The dashboard itself references Tailwind and Chart.js *unpinned*, so these
# may drift from what real users get. Bump them here when needed.
TAILWIND_VERSION = "3.4.17"
CHARTJS_VERSION = "4.6.2"
FONTAWESOME_VERSION = "6.4.0"  # must match the version in the dashboard <link>

# URLs exactly as the dashboard references them (used as route prefixes).
GOOGLE_FONTS_CSS_URL = (
    "https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap"
)
AVATAR_URL = "https://placehold.co/40x40/4338ca/ffffff?text=SO"

# A modern Chrome UA makes Google Fonts return woff2 sources.
CHROME_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)

VENDOR_DIR = Path(__file__).resolve().parents[1] / "vendor"


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": CHROME_UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def save(rel_path: str, data: bytes) -> None:
    dest = VENDOR_DIR / rel_path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    print(f"  {rel_path} ({len(data):,} bytes)")


def css_urls(css: str) -> list[str]:
    return re.findall(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", css)


def main() -> int:
    if VENDOR_DIR.exists():
        shutil.rmtree(VENDOR_DIR)
    VENDOR_DIR.mkdir(parents=True)
    print(f"Vendoring into {VENDOR_DIR}")

    entries: list[dict] = []

    # Tailwind Play CDN (cdn.tailwindcss.com redirects to /<version>).
    tw_file = f"tailwindcss-{TAILWIND_VERSION}.js"
    save(tw_file, fetch(f"https://cdn.tailwindcss.com/{TAILWIND_VERSION}"))
    entries.append({"prefix": "https://cdn.tailwindcss.com", "file": tw_file,
                    "content_type": "application/javascript"})

    # Chart.js UMD build (what the unpinned jsDelivr URL resolves to).
    chart_file = f"chart.umd-{CHARTJS_VERSION}.min.js"
    save(chart_file, fetch(
        f"https://cdn.jsdelivr.net/npm/chart.js@{CHARTJS_VERSION}/dist/chart.umd.min.js"))
    entries.append({"prefix": "https://cdn.jsdelivr.net/npm/chart.js", "file": chart_file,
                    "content_type": "application/javascript"})

    # FontAwesome CSS plus the woff2 webfonts it references.
    fa_base = f"https://cdnjs.cloudflare.com/ajax/libs/font-awesome/{FONTAWESOME_VERSION}/"
    fa_dir = f"font-awesome-{FONTAWESOME_VERSION}"
    fa_css_url = urljoin(fa_base, "css/all.min.css")
    fa_css = fetch(fa_css_url)
    save(f"{fa_dir}/css/all.min.css", fa_css)
    for ref in sorted(set(css_urls(fa_css.decode("utf-8")))):
        if not ref.endswith(".woff2"):
            continue  # Chromium/Firefox/WebKit all pick woff2 first
        abs_url = urljoin(fa_css_url, ref)
        save(f"{fa_dir}/{abs_url[len(fa_base):]}", fetch(abs_url))
    entries.append({"prefix": fa_base, "dir": fa_dir})

    # Google Fonts: keep the CSS unchanged; mirror fonts.gstatic.com paths.
    gf_css = fetch(GOOGLE_FONTS_CSS_URL)
    save("google-fonts/inter.css", gf_css)
    for ref in sorted(set(css_urls(gf_css.decode("utf-8")))):
        parsed = urlparse(ref)
        if parsed.netloc != "fonts.gstatic.com":
            print(f"  ! unexpected font host in Google Fonts CSS: {ref}", file=sys.stderr)
            return 1
        save(f"google-fonts/gstatic{parsed.path}", fetch(ref))
    entries.append({"prefix": "https://fonts.googleapis.com/css2",
                    "file": "google-fonts/inter.css", "content_type": "text/css"})
    entries.append({"prefix": "https://fonts.gstatic.com/", "dir": "google-fonts/gstatic"})

    # Sidebar avatar placeholder (placehold.co serves SVG).
    save("placeholder-avatar.svg", fetch(AVATAR_URL))
    entries.append({"prefix": "https://placehold.co/", "file": "placeholder-avatar.svg",
                    "content_type": "image/svg+xml"})

    manifest = {
        "versions": {
            "tailwindcss": TAILWIND_VERSION,
            "chart.js": CHARTJS_VERSION,
            "font-awesome": FONTAWESOME_VERSION,
        },
        "routes": entries,
    }
    (VENDOR_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("  manifest.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
