#!/usr/bin/env python3
"""Fetch the customer's own logo from their official website, for their private demo and pitch.

    python _tools/research/fetch_logo.py --url <logo file url> --page <page it was found on>
    python _tools/research/fetch_logo.py --find            try the site's header, icons and og:image

Rules (v1, agreed with the PhoenixDX presales lead): the logo is used only in the private
prototype and client pitch shown to that same customer, both labelled as a PhoenixDX concept
prototype, and never published publicly. It is fetched only from the customer's own website
domain (or a subdomain of it), never redrawn or altered, kept at 01_Research/brand/ with where it
came from, and capped at 2 MB. SVGs are cleaned of scripts, event handlers and outside links.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

UA = "Mozilla/5.0 (PhoenixDX demo research; public pages only)"
MAX = 2 * 1024 * 1024
TYPES = {"image/svg+xml": "svg", "image/png": "png", "image/webp": "webp", "image/jpeg": "jpg"}


def site_host(data: dict) -> str:
    site = (data.get("website") or "").strip()
    if not site:
        raise SystemExit("No customer website in the project yet: set it with dc.py set website \"...\" first.")
    host = urlparse(site if "://" in site else "https://" + site).hostname or ""
    return host.lower().removeprefix("www.")


def same_site(url: str, host: str) -> bool:
    h = (urlparse(url).hostname or "").lower().removeprefix("www.")
    return h == host or h.endswith("." + host)


def get(url: str) -> tuple[bytes, str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        body = r.read(MAX + 1)
        return body, (r.headers.get_content_type() or ""), r.geturl()


def clean_svg(text: str) -> str:
    text = re.sub(r"<script\b.*?</script>", "", text, flags=re.S | re.I)
    text = re.sub(r"<foreignObject\b.*?</foreignObject>", "", text, flags=re.S | re.I)
    text = re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", text, flags=re.I)
    text = re.sub(r"""(xlink:)?href\s*=\s*["'](?!#)[^"']*["']""", "", text, flags=re.I)
    return text


class Finder(HTMLParser):
    """Collects likely logo urls: header images that say logo, then icons, then og:image."""

    def __init__(self) -> None:
        super().__init__()
        self.logos: list[str] = []
        self.icons: list[str] = []
        self.og: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        blob = " ".join(a.values()).lower()
        if tag == "img" and "logo" in blob and a.get("src"):
            self.logos.append(a["src"])
        if tag == "link" and "icon" in a.get("rel", "").lower() and a.get("href"):
            self.icons.append(a["href"])
        if tag == "meta" and a.get("property", "").lower() == "og:image" and a.get("content"):
            self.og.append(a["content"])


def save(root: Path, body: bytes, ctype: str, url: str, page: str) -> Path:
    ext = TYPES.get(ctype) or Path(urlparse(url).path).suffix.lstrip(".").lower()
    if ext not in TYPES.values():
        raise SystemExit(f"That is not a logo picture ({ctype or 'unknown type'}).")
    if len(body) > MAX:
        raise SystemExit("The logo file is over 2 MB; pick a smaller version from their site.")
    folder = root / "01_Research" / "brand"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("logo.*"):
        old.unlink()
    out = folder / f"logo.{ext}"
    if ext == "svg":
        out.write_text(clean_svg(body.decode("utf-8", errors="replace")), encoding="utf-8")
    else:
        out.write_bytes(body)
    (folder / "logo.json").write_text(json.dumps({
        "file": out.name, "url": url, "page": page, "fetchedAt": dcstate.now_iso(),
        "use": "private prototype and client pitch for this customer only; never published",
    }, indent=2) + "\n", encoding="utf-8")
    dcstate.log(root, f"logo fetched from the customer's own site: {url}")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fetch_logo.py", description=__doc__.splitlines()[0])
    ap.add_argument("--url", help="the logo file's url on their own site")
    ap.add_argument("--page", help="the page it was found on (for the record)")
    ap.add_argument("--find", action="store_true", help="look for it on their home page")
    args = ap.parse_args(argv)
    root = dcstate.find_root(Path.cwd()) or Path.cwd()
    data = dcstate.normalise(dcstate.load(root))
    host = site_host(data)
    candidates: list[tuple[str, str]] = []
    if args.url:
        candidates.append((args.url, args.page or args.url))
    if args.find:
        home = "https://" + host
        try:
            html, _, final = get(home)
        except OSError as e:
            raise SystemExit(f"Could not open their home page ({e}).")
        f = Finder()
        f.feed(html.decode("utf-8", errors="replace"))
        for u in f.logos + f.og + f.icons:
            candidates.append((urljoin(final, u), final))
    if not candidates:
        raise SystemExit("Give --url, or --find to look on their home page.")
    for url, page in candidates:
        if not same_site(url, host):
            print(f"Skipped (not on {host}): {url}")
            continue
        try:
            body, ctype, final = get(url)
        except OSError as e:
            print(f"Skipped ({e}): {url}")
            continue
        try:
            out = save(root, body, ctype, final, page)
        except SystemExit as e:
            print(f"Skipped ({e}): {url}")
            continue
        print(f"Logo saved: {out.relative_to(root)} (from {final})")
        return 0
    print("No usable logo found on their own site. Use their name in their brand colours instead.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
