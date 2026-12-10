#!/usr/bin/env python3
"""Put the customer's logo (01_Research/brand/logo.*) into the prototype or the client pitch.

    python _tools/prototype/embed_logo.py --file "<prototype or pitch html>"

It writes one marked block before </head>: window.CUSTOMER_LOGO = "data:...". The prototype's
mark() shows it wherever the brand mark sits; the pitch uses it on the cover and footer. Running
it again replaces the block, so it is safe after every rebuild. No logo saved: it removes the
block and the neutral mark comes back.
"""
from __future__ import annotations

import argparse
import base64
import re
import sys
from pathlib import Path

MIME = {"svg": "image/svg+xml", "png": "image/png", "webp": "image/webp", "jpg": "image/jpeg"}
START, END = "<!-- customer-logo:start -->", "<!-- customer-logo:end -->"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="embed_logo.py")
    ap.add_argument("--file", required=True)
    ap.add_argument("--project", default=".")
    args = ap.parse_args(argv)
    target = Path(args.file)
    html = target.read_text(encoding="utf-8")
    html = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", "", html, flags=re.S)
    logos = sorted((Path(args.project) / "01_Research" / "brand").glob("logo.*"))
    logos = [p for p in logos if p.suffix.lstrip(".") in MIME]
    if not logos:
        target.write_text(html, encoding="utf-8")
        print("No logo saved for this customer: the neutral mark is used.")
        return 0
    logo = logos[0]
    url = f"data:{MIME[logo.suffix.lstrip('.')]};base64," + base64.b64encode(logo.read_bytes()).decode()
    block = f'{START}\n<script>window.CUSTOMER_LOGO="{url}";</script>\n{END}\n'
    if "</head>" not in html:
        raise SystemExit("No </head> in that file.")
    html = html.replace("</head>", block + "</head>", 1)
    target.write_text(html, encoding="utf-8")
    print(f"Logo embedded in {target.name}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
