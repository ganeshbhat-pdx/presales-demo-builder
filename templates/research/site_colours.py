"""Measure the colours a customer's public home page really uses.

Usage, from the project root:
  python _tools/research/site_colours.py https://www.example.com.au
  python _tools/research/site_colours.py https://www.example.com.au --painted

Fetches the home page and its stylesheets (public pages only), counts every hex, rgb() and
hsl() colour in the CSS, reads theme-color and brand-named custom properties, and with
--painted also screenshots the first screen in a headless browser and measures the share of
painted pixels per colour (the screenshot is deleted straight away). It never logs in, never
submits anything and never downloads images, so the logo is never saved or reused.

Writes 01_Research/site-colours.json. Feed its "candidates" to contrast.py palette --brand.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True     # keep _tools free of __pycache__ when importing contrast.py

import argparse  # noqa: E402
import gzip  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import tempfile
import urllib.error
import urllib.request
import zlib
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
sys.path.insert(0, str(Path(__file__).resolve().parent))       # this folder, for contrast.py
from common import dcstate  # noqa: E402
import contrast as cx  # noqa: E402

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36 DemoBuilderColourCheck/1")
MAX_BYTES = 4 * 1024 * 1024
BRANDISH = re.compile(r"brand|primary|accent|secondary|theme|main|highlight|corporate", re.I)
HEX = re.compile(r"(?<!url\()(?<![\w&])#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![0-9a-zA-Z_-])")
FUNC = re.compile(r"\b(rgba?|hsla?)\(\s*([^)]*)\)", re.I)
COLOUR_PROPS = re.compile(r"color|background|border|fill|stroke|outline|shadow|accent|caret|decoration", re.I)


def fetch(url: str, timeout: int = 20) -> tuple[str, int, str, str]:
    """(final url, status, content type, text). Raises urllib errors to the caller."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-AU,en;q=0.8",
                                               "Accept": "text/html,text/css,*/*;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(MAX_BYTES)
        enc = (r.headers.get("Content-Encoding") or "").lower()
        if enc == "gzip":
            data = gzip.decompress(data)
        elif enc == "deflate":
            data = zlib.decompress(data, -zlib.MAX_WBITS)
        ctype = r.headers.get("Content-Type") or ""
        m = re.search(r"charset=([\w-]+)", ctype, re.I)
        try:
            text = data.decode(m.group(1) if m else "utf-8", errors="replace")
        except LookupError:
            text = data.decode("utf-8", errors="replace")
        return r.geturl(), r.status, ctype, text


def _num(tok: str, scale: float) -> float:
    tok = tok.strip()
    if tok.endswith("%"):
        return float(tok[:-1]) / 100 * scale
    return float(tok)


def parse_colour(s: str) -> tuple[str, float] | None:
    """('#RRGGBB', alpha) from a hex or rgb()/hsl() token, else None."""
    s = s.strip()
    if s.startswith("#"):
        v = s[1:]
        if len(v) in (3, 4):
            v = "".join(c * 2 for c in v)
        alpha = int(v[6:8], 16) / 255 if len(v) == 8 else 1.0
        return "#" + v[:6].upper(), alpha
    m = FUNC.match(s)
    if not m:
        return None
    parts = [p for p in re.split(r"[\s,/]+", m.group(2).strip()) if p and p.lower() != "none"]
    if len(parts) < 3 or any(p.startswith("var(") for p in parts[:3]):
        return None
    try:
        alpha = _num(parts[3], 1.0) if len(parts) > 3 else 1.0
        if m.group(1).lower().startswith("rgb"):
            rgb = [_num(p, 255) for p in parts[:3]]
        else:
            h = float(re.sub(r"deg$", "", parts[0])) % 360
            sat, lig = _num(parts[1], 1.0), _num(parts[2], 1.0)
            if sat > 1:
                sat /= 100
            if lig > 1:
                lig /= 100
            c = (1 - abs(2 * lig - 1)) * sat
            x = c * (1 - abs((h / 60) % 2 - 1))
            m0 = lig - c / 2
            r, g, b = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][int(h // 60) % 6]
            rgb = [(r + m0) * 255, (g + m0) * 255, (b + m0) * 255]
    except (ValueError, IndexError):
        return None
    return cx.to_hex(rgb), alpha


def colours_in(value: str) -> list[tuple[str, float]]:
    out = []
    for m in HEX.finditer(value):
        c = parse_colour("#" + m.group(1))
        if c:
            out.append(c)
    for m in FUNC.finditer(value):
        c = parse_colour(m.group(0))
        if c:
            out.append(c)
    return out


class Tally:
    def __init__(self):
        self.counts: dict[str, int] = {}
        self.custom: dict[str, str] = {}

    def add(self, hexv: str, alpha: float, n: int = 1) -> None:
        if alpha < 0.5:
            return          # overlays and shadows say little about the brand
        self.counts[hexv] = self.counts.get(hexv, 0) + n

    def css(self, text: str) -> list[str]:
        """Count colours in declaration values only (never selectors). Returns @import URLs."""
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        imports = re.findall(r"@import\s+(?:url\()?\s*['\"]?([^'\")\s;]+)", text)
        for block in re.findall(r"\{([^{}]*)\}", text):
            for decl in block.split(";"):
                if ":" not in decl:
                    continue
                prop, value = decl.split(":", 1)
                prop = prop.strip()
                found = colours_in(value)
                if prop.startswith("--"):
                    if len(found) == 1 and re.fullmatch(r"\s*(#[0-9a-fA-F]{3,8}|(rgba?|hsla?)\([^)]*\))\s*(!important)?\s*", value):
                        self.custom.setdefault(prop, found[0][0])
                    for h, a in found:
                        self.add(h, a)
                elif COLOUR_PROPS.search(prop):
                    for h, a in found:
                        self.add(h, a)
        return imports


def cluster(counts: dict[str, int], radius: float = 3.0) -> list[dict]:
    """Merge near-identical colours (delta-E under radius) into the most used one."""
    reps: list[dict] = []
    for h, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        for r in reps:
            if cx.delta_e(h, r["hex"]) < radius:
                r["count"] += n
                r["variants"].append(h)
                break
        else:
            reps.append({"hex": h, "count": n, "variants": [h]})
    return reps


def painted_shares(url: str) -> list[dict]:
    """Share of painted pixels per colour on the first 1440x900 screen. Screenshot deleted after."""
    from PIL import Image
    from common import browser
    with tempfile.TemporaryDirectory(prefix="dc-colours-") as tmp:
        shot = browser.screenshot(url, Path(tmp) / "home.png", 1440, 900, scale=1, budget_ms=9000)
        with Image.open(shot) as im:
            small = im.convert("RGB").resize((480, 300))
        q = small.quantize(colors=32, method=Image.Quantize.MEDIANCUT)
        pal = q.getpalette() or []
        total = small.width * small.height
        out = []
        for n, idx in sorted(q.getcolors() or [], reverse=True):
            h = cx.to_hex(pal[idx * 3: idx * 3 + 3])
            out.append({"hex": h, "share": round(100 * n / total, 2), "chromatic": cx.is_chromatic(h)})
        return out


def measure(url: str, max_css: int = 12, painted: bool = False) -> dict:
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    now = datetime.now().astimezone()
    result: dict = {"url": url, "measuredOn": f"{now.day:02d} {now.strftime('%B')} {now.year}",
                    "pages": [], "css": [], "themeColor": None, "customProperties": [],
                    "chromatic": [], "neutrals": [], "painted": None, "candidates": [], "notes": []}
    tally = Tally()
    try:
        final, status, _, page = fetch(url)
    except urllib.error.HTTPError as e:
        result["notes"].append(f"The home page answered {e.code}. Try the built-in browser (read only) instead.")
        return result
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        result["notes"].append(f"Could not reach the home page ({getattr(e, 'reason', e)}).")
        return result
    result["pages"].append({"url": final, "status": status, "bytes": len(page)})
    metas = re.findall(r"<meta\b[^>]*>", page, re.I)
    for tag in metas:
        attrs = {k.lower(): (v1 or v2 or v3) for k, _, v1, v2, v3 in
                 re.findall(r"([\w:-]+)\s*=\s*(\"([^\"]*)\"|'([^']*)'|([^\s>]+))", tag)}
        if attrs.get("name", "").lower() in ("theme-color", "msapplication-tilecolor") and attrs.get("content"):
            c = parse_colour(attrs["content"])
            if c and not result["themeColor"]:
                result["themeColor"] = c[0]
    sheets: list[str] = []
    for tag in re.findall(r"<link\b[^>]*>", page, re.I):
        rel = re.search(r"\brel\s*=\s*[\"']?([^\"'>]+)", tag, re.I)
        href = re.search(r"\bhref\s*=\s*[\"']?([^\"'\s>]+)", tag, re.I)
        as_style = re.search(r"\bas\s*=\s*[\"']?style", tag, re.I)
        if href and rel and ("stylesheet" in rel.group(1).lower() or as_style):
            sheets.append(urljoin(final, href.group(1).replace("&amp;", "&")))
    for block in re.findall(r"<style\b[^>]*>(.*?)</style>", page, re.I | re.S):
        sheets += [urljoin(final, u) for u in tally.css(block)]
    for v1, v2 in re.findall(r"\sstyle\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", page, re.I):
        tally.css("{" + (v1 or v2) + "}")
    for attr in re.findall(r"\s(?:fill|stroke|color|bgcolor)\s*=\s*[\"']([^\"']+)[\"']", page, re.I):
        for h, a in colours_in(attr):
            tally.add(h, a)
    host = urlparse(final).netloc
    sheets = list(dict.fromkeys(sheets))
    sheets.sort(key=lambda u: urlparse(u).netloc != host)        # the site's own CSS first
    done = 0
    while sheets and done < max_css:
        u = sheets.pop(0)
        if u.startswith("data:"):
            continue
        done += 1
        try:
            _, st, _, css = fetch(u)
            result["css"].append({"url": u, "status": st, "bytes": len(css)})
            for imp in tally.css(css):
                full = urljoin(u, imp)
                if full not in sheets and all(full != c["url"] for c in result["css"]):
                    sheets.append(full)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            result["css"].append({"url": u, "status": getattr(e, "code", None), "error": str(getattr(e, "reason", e))[:120]})
    if sheets:
        result["notes"].append(f"Stopped after {max_css} stylesheets; {len(sheets)} more were not read.")

    reps = cluster(tally.counts)
    for r in reps:
        r["onWhite"] = cx.r2(cx.ratio(r["hex"], cx.WHITE))
        (result["chromatic"] if cx.is_chromatic(r["hex"]) else result["neutrals"]).append(r)
    result["chromatic"] = result["chromatic"][:20]
    result["neutrals"] = result["neutrals"][:12]
    result["customProperties"] = [{"name": k, "hex": v, "brandish": bool(BRANDISH.search(k))}
                                  for k, v in tally.custom.items()][:60]
    if painted:
        try:
            result["painted"] = painted_shares(final)[:16]
        except Exception as e:  # no browser, or the page would not render headless
            result["notes"].append(f"Painted measurement skipped ({type(e).__name__}: {e}).")

    # Candidates, strongest signal first: theme-color, brand-named custom properties,
    # colours that are both declared and painted, then the most used declared colours.
    ordered: list[str] = []
    if result["themeColor"] and cx.is_chromatic(result["themeColor"]):
        ordered.append(result["themeColor"])
    ordered += [c["hex"] for c in result["customProperties"] if c["brandish"] and cx.is_chromatic(c["hex"])]
    if result["painted"]:
        for p in result["painted"]:
            if p["chromatic"] and p["share"] >= 0.5:
                near = min(result["chromatic"], key=lambda r: cx.delta_e(r["hex"], p["hex"]), default=None)
                if near and cx.delta_e(near["hex"], p["hex"]) < 8:
                    ordered.append(near["hex"])
    ordered += [r["hex"] for r in result["chromatic"]]
    cands: list[str] = []
    for h in ordered:
        if all(cx.delta_e(h, c) >= 3 for c in cands):
            cands.append(h)
    result["candidates"] = cands[:6]
    if not result["chromatic"] and not result["painted"]:
        result["notes"].append("No brand colours found in the CSS (the site may build its styles in "
                               "JavaScript). Run again with --painted, or use the built-in browser read only.")
    return result


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description="Measure the colours on a public home page.")
    ap.add_argument("url")
    ap.add_argument("--painted", action="store_true", help="also measure painted pixels in a headless browser")
    ap.add_argument("--max-css", type=int, default=12)
    ap.add_argument("--out", help="default: 01_Research/site-colours.json in the project")
    ap.add_argument("--project")
    a = ap.parse_args(argv)
    r = measure(a.url, a.max_css, a.painted)
    root = Path(a.project).resolve() if a.project else (dcstate.find_root() or Path.cwd())
    out = Path(a.out) if a.out else root / "01_Research" / "site-colours.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    ok = [c for c in r["css"] if not c.get("error")]
    print(f"Home page: {r['url']} ({'read' if r['pages'] else 'NOT read'}); stylesheets read: {len(ok)} of {len(r['css'])}.")
    if r["themeColor"]:
        print(f"theme-color: {r['themeColor']}")
    named = [c for c in r["customProperties"] if c["brandish"]]
    if named:
        print("Brand-named CSS variables: " + ", ".join(f"{c['name']} {c['hex']}" for c in named[:8]))
    if r["chromatic"]:
        print("Most used colours in the CSS (uses, contrast on white):")
        for c in r["chromatic"][:8]:
            print(f"  {c['hex']}  {c['count']:>5}  {c['onWhite']}:1")
    if r["painted"]:
        print("Painted on the first screen: " + ", ".join(f"{p['hex']} {p['share']}%" for p in r["painted"]
                                                        if p["chromatic"])[:300])
    print("Candidates (strongest first): " + (", ".join(r["candidates"]) or "none"))
    for n in r["notes"]:
        print("Note: " + n)
    print(f"Wrote {out}")
    if dcstate.find_root(root):
        dcstate.log(root, f"site_colours.py: {r['url']} candidates {', '.join(r['candidates']) or 'none'}")
    return 0 if r["pages"] else 1


if __name__ == "__main__":
    sys.exit(main())
