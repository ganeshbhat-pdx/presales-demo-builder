#!/usr/bin/env python3
"""Check the client pitch before anyone sees it.

    python _tools/pitch/check_pitch.py            prints OK, or one line per problem (exit 1)

The pitch is customer-facing, so it carries the same promises as the prototype: prepared by
PhoenixDX, fictional demo data marked as such, no real person's name, no contact details, no
outside web addresses or fetched assets, no customer revenue or headcount quoted back to them,
no em or en dashes, and a single self-contained file under 16 MB.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

MAX_BYTES = 16 * 1024 * 1024
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\d)(?:\+?61|0)[2-478](?:[ -]?\d){8}(?!\d)")
REMOTE = re.compile(r"""(?:src|href)\s*=\s*["'](?:https?:)?//""", re.I)
CSS_REMOTE = re.compile(r"""url\(\s*["']?(?:https?:)?//|@import""", re.I)
MONEY = re.compile(r"(?:A?\$|AUD\s?)\s?\d[\d,.]*\s?(?:m|bn|b|million|billion)\b", re.I)
STAFF = re.compile(r"\b\d[\d,]*\s+(?:employees|staff|people work)\b", re.I)


def visible_text(html: str) -> str:
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
    return re.sub(r"<[^>]+>", " ", html)


def names(root: Path) -> list[str]:
    path = root / dcstate.STATE_DIR / "private-names.txt"
    if not path.is_file():
        return []
    return [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#") and len(ln.strip()) > 2]


def main() -> int:
    root = dcstate.find_root(Path.cwd()) or Path.cwd()
    data = dcstate.normalise(dcstate.load(root))
    path = dcstate.deliverable_path(root, data, "clientPitch")
    problems: list[str] = []
    if not path.is_file():
        print(f"Client pitch not found: {path.name}")
        return 1
    raw = path.read_bytes()
    if len(raw) > MAX_BYTES:
        problems.append(f"the file is {len(raw) // (1024 * 1024)} MB; keep it under 16 MB (smaller screenshots)")
    html = raw.decode("utf-8", errors="replace")
    text = visible_text(html)
    if "Prepared by PhoenixDX" not in text:
        problems.append('missing the credit line "Prepared by PhoenixDX for <customer>"')
    if not re.search(r"fictional", text, re.I):
        problems.append('missing a line that the demo data is fictional')
    if re.search("[–—]", text):
        problems.append("an em or en dash in the text: use a colon or a comma")
    if REMOTE.search(html) or CSS_REMOTE.search(html):
        problems.append("loads something from the web: inline every picture, font and script")
    if EMAIL.search(text) or PHONE.search(text):
        problems.append("contact details in the text: remove them")
    if MONEY.search(text):
        problems.append("a dollar figure in the text: the pitch never quotes money (theirs or ours)")
    if STAFF.search(text):
        problems.append("a headcount in the text: describe scale in words instead")
    for name in names(root):
        if re.search(rf"\b{re.escape(name)}\b", text, re.I):
            problems.append(f"a real person's name from the customer's files appears ({name[:1]}...)")
            break
    logos = [m for m in re.findall(r"<img[^>]+(?:logo|brand\s*mark)[^>]*>", html, re.I) if "customer-logo" not in m]
    if logos:
        problems.append("an image named like a logo that was not embedded with embed_logo.py (data-customer-logo)")
    if not re.search(r"concept", text, re.I):
        problems.append('missing a "concept" label (for example "A PhoenixDX concept for <customer>")')
    if problems:
        for p in problems:
            print(f"Pitch: {p}")
        return 1
    print(f"Pitch OK: {path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
