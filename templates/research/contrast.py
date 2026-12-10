"""WCAG contrast for brand colours, and the accessible palette the prototype uses.

Usage, from the project root:
  python _tools/research/contrast.py ratio "#00828E" "#FFFFFF"
  python _tools/research/contrast.py propose "#FFCC08" "#00828E" "#39A8AF"
  python _tools/research/contrast.py palette --brand "#FFCC08" "#00828E" --ink "#181C1F" \
        --font "Mark Pro" --source "Measured on the customer's home page CSS"
  python _tools/research/contrast.py palette --neutral --source "Web research switched off"
  python _tools/research/contrast.py check            # re-measure 01_Research/palette.json
  python _tools/research/contrast.py table            # markdown table of palette.json for research.md

Bars (WCAG 2.2 AA): 4.5:1 for text, 3:1 for large text and UI parts (borders, focus rings,
icons). Ratios are compared unrounded, so 4.49 fails. "Nearest variant" keeps the colour's
hue and chroma (OKLCH) and moves only its lightness until the bar is met.

palette.json roles (every text role is checked on every background role):
  accent      the brand colour as a fill: buttons, active tab, highlights (about 5% of the screen)
  onAccent    text and icons on an accent fill
  accentText  links and coloured text on surface or subtle
  accentUi    borders, focus rings, icons and large text on surface or subtle (3:1)
  ink         body text            muted   secondary text
  surface     page and cards       subtle  light tinted fill for bands, hovers and chips
  fontStack   system fonts only (the prototype is offline: no webfonts)
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True                                  # keep _tools free of __pycache__
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

TEXT = 4.5
UI = 3.0
WHITE = "#FFFFFF"
NEUTRAL_ACCENT = "#2F5D8A"      # calm slate blue for projects without web research
SUBTLE_L, SUBTLE_C = 0.97, 0.014  # OKLCH lightness and chroma of the tinted band (visible, quiet)

# --------------------------------------------------------------------------- colour maths

_HEX = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})([0-9a-fA-F]{2})?$")


def norm_hex(h: str) -> str:
    m = _HEX.match(h.strip())
    if not m:
        raise SystemExit(f"Not a hex colour: {h!r} (use #RRGGBB or #RGB)")
    v = m.group(1)
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    return "#" + v.upper()


def to_rgb(h: str) -> tuple[int, int, int]:
    h = norm_hex(h)
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def to_hex(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c))):02X}" for c in rgb)


def _lin(c: float) -> float:
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _unlin(c: float) -> float:
    c = c * 12.92 if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055
    return c * 255.0


def luminance(h: str) -> float:
    r, g, b = (_lin(c) for c in to_rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def r2(x: float) -> float:
    """Two decimals, rounded DOWN, so a printed 4.50 really is 4.5 or more."""
    return math.floor(x * 100) / 100


def to_oklch(h: str) -> tuple[float, float, float]:
    r, g, b = (_lin(c) for c in to_rgb(h))
    l_ = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m_ = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s_ = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = (math.copysign(abs(v) ** (1 / 3), v) for v in (l_, m_, s_))
    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    A = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    B = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return L, math.hypot(A, B), math.atan2(B, A)


def _oklch_to_linear(L: float, C: float, H: float) -> tuple[float, float, float]:
    A, B = C * math.cos(H), C * math.sin(H)
    l_ = L + 0.3963377774 * A + 0.2158037573 * B
    m_ = L - 0.1055613458 * A - 0.0638541728 * B
    s_ = L - 0.0894841775 * A - 1.2914855480 * B
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def from_oklch(L: float, C: float, H: float) -> str:
    """OKLCH to hex, reducing chroma until the colour fits in sRGB."""
    lo, hi = 0.0, C
    rgb = _oklch_to_linear(L, 0.0, H)
    if all(-1e-6 <= v <= 1 + 1e-6 for v in _oklch_to_linear(L, C, H)):
        rgb = _oklch_to_linear(L, C, H)
    else:
        for _ in range(30):
            mid = (lo + hi) / 2
            cand = _oklch_to_linear(L, mid, H)
            if all(-1e-6 <= v <= 1 + 1e-6 for v in cand):
                lo, rgb = mid, cand
            else:
                hi = mid
    return to_hex(_unlin(min(1.0, max(0.0, v))) for v in rgb)


def delta_e(a: str, b: str) -> float:
    """OKLab distance x 100 (about 2 is just noticeable side by side)."""
    La, Ca, Ha = to_oklch(a)
    Lb, Cb, Hb = to_oklch(b)
    ax, ay = Ca * math.cos(Ha), Ca * math.sin(Ha)
    bx, by = Cb * math.cos(Hb), Cb * math.sin(Hb)
    return round(100 * math.sqrt((La - Lb) ** 2 + (ax - bx) ** 2 + (ay - by) ** 2), 1)


def nearest(h: str, bgs: list[str], need: float) -> str:
    """Closest colour to h (same hue and chroma, lightness moved) meeting `need` on every bg."""
    h = norm_hex(h)
    if all(ratio(h, bg) >= need for bg in bgs):
        return h
    L0, C0, H0 = to_oklch(h)
    darken = sum(luminance(bg) for bg in bgs) / len(bgs) > 0.18
    lo, hi = (0.0, L0) if darken else (L0, 1.0)
    best = from_oklch(0.0 if darken else 1.0, C0, H0)
    for _ in range(40):
        mid = (lo + hi) / 2
        cand = from_oklch(mid, C0, H0)
        ok = all(ratio(cand, bg) >= need for bg in bgs)
        if ok:
            best = cand
            if darken:
                lo = mid
            else:
                hi = mid
        elif darken:
            hi = mid
        else:
            lo = mid
    return best


def is_chromatic(h: str) -> bool:
    return to_oklch(h)[1] >= 0.04


# --------------------------------------------------------------------------- fonts

# Brand font -> (system stack family, free look-alike noted for reference only).
FONT_FAMILIES = {
    "geometric": ("Avenir, \"Avenir Next\", Corbel, \"Segoe UI\", system-ui, -apple-system, sans-serif",
                  "geometric sans"),
    "grotesque": ("system-ui, -apple-system, \"Segoe UI\", Roboto, \"Helvetica Neue\", Arial, sans-serif",
                  "neo-grotesque sans"),
    "humanist": ("Seravek, \"Gill Sans Nova\", Calibri, \"Segoe UI\", system-ui, -apple-system, sans-serif",
                 "humanist sans"),
    "serif": ("Charter, \"Bitstream Charter\", \"Sitka Text\", Cambria, Georgia, serif", "transitional serif"),
    "didone": ("Didot, \"Bodoni MT\", \"Noto Serif Display\", Georgia, serif", "didone serif"),
    "rounded": ("ui-rounded, \"Arial Rounded MT\", \"Arial Rounded MT Bold\", Calibri, system-ui, sans-serif",
                "rounded sans"),
}
FONTS = {
    "mark": ("geometric", "Figtree"), "gotham": ("geometric", "Montserrat"),
    "proxima nova": ("geometric", "Figtree"), "futura": ("geometric", "Jost"),
    "avenir": ("geometric", "Nunito Sans"), "circular": ("geometric", "DM Sans"),
    "brandon": ("geometric", "Josefin Sans"), "montserrat": ("geometric", None),
    "poppins": ("geometric", None), "figtree": ("geometric", None), "dm sans": ("geometric", None),
    "helvetica": ("grotesque", "Inter"), "neue haas": ("grotesque", "Inter"), "arial": ("grotesque", None),
    "akzidenz": ("grotesque", "Inter"), "univers": ("grotesque", "Inter"), "graphik": ("grotesque", "Inter"),
    "inter": ("grotesque", None), "roboto": ("grotesque", None), "sf pro": ("grotesque", None),
    "aktiv grotesk": ("grotesque", "Inter"), "national": ("grotesque", "Inter"),
    "frutiger": ("humanist", "Noto Sans"), "myriad": ("humanist", "Source Sans 3"),
    "open sans": ("humanist", None), "source sans": ("humanist", None), "fira": ("humanist", None),
    "calibri": ("humanist", None), "segoe": ("humanist", None), "gill sans": ("humanist", None),
    "lato": ("humanist", None), "noto sans": ("humanist", None), "verdana": ("humanist", None),
    "tahoma": ("humanist", None), "trebuchet": ("humanist", None), "museo sans": ("humanist", "Nunito Sans"),
    "garamond": ("serif", "EB Garamond"), "georgia": ("serif", None), "times": ("serif", None),
    "baskerville": ("serif", "Libre Baskerville"), "caslon": ("serif", "Libre Caslon Text"),
    "tiempos": ("serif", "Source Serif 4"), "minion": ("serif", "Crimson Pro"), "merriweather": ("serif", None),
    "lora": ("serif", None), "source serif": ("serif", None), "playfair": ("didone", None),
    "bodoni": ("didone", "Playfair Display"), "didot": ("didone", "Playfair Display"),
    "vag rounded": ("rounded", "Nunito"), "nunito": ("rounded", None), "quicksand": ("rounded", None),
    "arial rounded": ("rounded", None), "varela round": ("rounded", None),
}


def font_choice(brand_font: str | None) -> tuple[str, str]:
    """(CSS font-family stack, plain note). Only system fonts go in the stack."""
    if not brand_font:
        stack, label = FONT_FAMILIES["grotesque"]
        return stack, "No brand font recorded; using the standard system sans stack."
    key = brand_font.lower().strip()
    hit = None
    for name in sorted(FONTS, key=len, reverse=True):
        if name in key:
            hit = (name, *FONTS[name])
            break
    if not hit:
        stack, label = FONT_FAMILIES["grotesque"]
        return stack, (f"Brand font {brand_font} is not in our list; using the standard system sans stack. "
                       "Check the look by eye.")
    _, family, free = hit
    stack, label = FONT_FAMILIES[family]
    note = f"Brand font {brand_font} is a {label}. The prototype is offline, so it uses the nearest system fonts"
    note += f"; nearest free look-alike for reference only: {free}." if free else \
        f"; {brand_font} itself is a free font but is not embedded (no webfonts)."
    return stack, note


# --------------------------------------------------------------------------- palette

def brand_row(h: str) -> dict:
    h = norm_hex(h)
    text = nearest(h, [WHITE], TEXT)
    ui = nearest(h, [WHITE], UI)
    on_white = ratio(h, WHITE)
    if on_white >= TEXT:
        note = "Passes as text on white."
    elif on_white >= UI:
        note = "Passes for large text and UI parts only; use the text variant for small text."
    else:
        note = "Fails on white as text and as a UI colour; use it only as a fill with dark text on it."
    return {"hex": h, "onWhite": r2(on_white), "onBlack": r2(ratio(h, "#000000")),
            "chromatic": is_chromatic(h),
            "textVariant": {"hex": text, "onWhite": r2(ratio(text, WHITE)), "deltaE": delta_e(h, text)},
            "uiVariant": {"hex": ui, "onWhite": r2(ratio(ui, WHITE)), "deltaE": delta_e(h, ui)},
            "note": note}


def pick(brand: list[str], bgs: list[str], need: float) -> tuple[str, str]:
    """Brand colour (or its nearest variant) that meets `need` with the least change.
    Earlier colours win ties: each later position costs 2 delta-E units."""
    best = None
    for i, h in enumerate(brand):
        if not is_chromatic(h) and len(brand) > 1:
            continue
        v = nearest(h, bgs, need)
        score = delta_e(h, v) + 2 * i
        if best is None or score < best[0]:
            best = (score, v, h)
    if best is None:
        v = nearest(brand[0], bgs, need)
        return v, brand[0]
    return best[1], best[2]


def build_palette(brand: list[str], ink: str | None, brand_font: str | None, source: str,
                  neutral: bool = False) -> dict:
    brand = [norm_hex(h) for h in brand]
    brand = list(dict.fromkeys(brand))
    accent = brand[0]
    _, _, hue = to_oklch(accent)
    surface = WHITE
    ink = norm_hex(ink) if ink else from_oklch(0.23, 0.015, hue)
    if ratio(ink, surface) < 12:
        ink = nearest(ink, [surface], 12)
    # subtle: a visible pale tint of the accent hue for bands, hovers and chips. Every text
    # colour must pass on it as well as on white, so text colours are chosen against both.
    subtle = from_oklch(SUBTLE_L, SUBTLE_C, hue)
    bgs = [surface, subtle]
    acc_text, text_from = pick(brand, bgs, TEXT)
    acc_ui, ui_from = pick(brand, bgs, UI)
    muted = nearest(from_oklch(0.62, 0.02, hue), bgs, 4.6)
    on_accent = max((ink, WHITE), key=lambda c: ratio(c, accent))
    pairs = [
        ("accentText on surface", acc_text, surface, TEXT, "links and coloured text"),
        ("accentText on subtle", acc_text, subtle, TEXT, "links inside tinted bands"),
        ("accentUi on surface", acc_ui, surface, UI, "borders, focus rings, icons, large text"),
        ("accentUi on subtle", acc_ui, subtle, UI, "borders and icons inside tinted bands"),
        ("onAccent on accent", on_accent, accent, TEXT, "button and chip labels on the accent fill"),
        ("ink on surface", ink, surface, TEXT, "body text"),
        ("ink on subtle", ink, subtle, TEXT, "body text inside tinted bands"),
        ("muted on surface", muted, surface, TEXT, "secondary text"),
        ("muted on subtle", muted, subtle, TEXT, "secondary text inside tinted bands"),
    ]
    contrast = [{"pair": p, "fg": f, "bg": b, "ratio": r2(ratio(f, b)), "need": n,
                 "pass": ratio(f, b) >= n, "use": u} for p, f, b, n, u in pairs]
    if not is_chromatic(accent) or ratio(accent, surface) < UI:
        contrast.append({"pair": "accent on surface (fill edge)", "fg": accent, "bg": surface,
                         "ratio": r2(ratio(accent, surface)), "need": UI, "pass": ratio(accent, surface) >= UI,
                         "use": "an accent-filled button needs no border to be seen only if this passes; "
                                "otherwise give it an accentUi border",
                         "advisory": True})
    stack, font_note = font_choice(brand_font)
    now = datetime.now().astimezone()
    return {
        "schema": 1,
        "accent": accent,
        "onAccent": on_accent,
        "accentText": acc_text,
        "accentUi": acc_ui,
        "ink": ink,
        "muted": muted,
        "surface": surface,
        "subtle": subtle,
        "fontStack": stack,
        "fontNote": font_note,
        "brandFont": brand_font,
        "source": source,
        "neutral": neutral,
        "measuredOn": f"{now.day:02d} {now.strftime('%B')} {now.year}",
        "derivedFrom": {"accentText": text_from, "accentUi": ui_from},
        "brand": [brand_row(h) for h in brand],
        "contrast": contrast,
        "usage": {
            "accent": "Fills only: primary button, active tab or nav item, selected chip, key highlight. "
                      "Keep it to about 5% of the screen. Labels on it use onAccent.",
            "accentText": "Links and short coloured text on surface or subtle.",
            "accentUi": "Borders, focus rings, icons, chart lines, large headings in colour.",
            "ink": "Body text and headings.",
            "muted": "Secondary text: hints, timestamps, captions. Never for anything the user must read to act.",
            "surface": "Page and card background.",
            "subtle": "Tinted bands, hover rows, chip backgrounds.",
            "logo": "Never use the customer's logo. The palette is customer-inspired, not a brand replica.",
        },
    }


def markdown_table(p: dict) -> str:
    """The palette table for research.md, straight from palette.json (never typed by hand)."""
    by = {c["pair"]: c for c in p["contrast"]}

    def r(pair: str) -> str:
        return f"{by[pair]['ratio']}:1" if pair in by else ""

    rows = [
        ("Accent (fill)", p["accent"], f"{p['onAccent']} on it: {r('onAccent on accent')}",
         "primary buttons, active tab, highlights, about 5% of the screen"),
        ("Text colour", p["accentText"], f"{r('accentText on surface')} on {p['surface']}, "
                                         f"{r('accentText on subtle')} on {p['subtle']}", "links, coloured text"),
        ("UI colour", p["accentUi"], f"{r('accentUi on surface')} on {p['surface']}", "borders, focus rings, icons"),
        ("Body text", p["ink"], f"{r('ink on surface')} on {p['surface']}", "text"),
        ("Secondary text", p["muted"], f"{r('muted on surface')} on {p['surface']}", "hints, captions"),
        ("Tinted band", p["subtle"], "", "bands, hovers, chips"),
    ]
    out = ["| Role | Colour | Measured contrast | Use |", "|---|---|---|---|"]
    out += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in rows]
    lines = []
    for b in p.get("brand", []):
        h = b["hex"]
        uses = [u for u, key in (("the fill accent", "accent"), ("coloured text", "accentText"),
                                 ("borders and icons", "accentUi")) if p.get(key) == h]
        if b["onWhite"] >= TEXT and len(uses) == 3:
            continue
        said = f"- {h} is {b['onWhite']}:1 on white"
        said += f" and is used as {', '.join(uses)}." if uses else " and is not used as is."
        if p["accentText"] != h and p["derivedFrom"].get("accentText") == h:
            said += f" Coloured text uses {p['accentText']}, its nearest shade that passes on every background."
        elif "coloured text" not in uses and b["onWhite"] < TEXT:
            said += f" Too light for text; coloured text uses {p['accentText']}."
        lines.append(said)
    if lines:
        out += [""] + lines
    return "\n".join(out)


def all_pass(p: dict) -> bool:
    return all(c["pass"] for c in p["contrast"] if not c.get("advisory"))


def recheck(p: dict) -> list[str]:
    """Re-measure every pair from the hexes in the file (catches hand edits)."""
    bad = []
    for c in p.get("contrast", []):
        r = ratio(c["fg"], c["bg"])
        if not c.get("advisory") and r < c["need"]:
            bad.append(f"{c['pair']}: {c['fg']} on {c['bg']} is {r2(r)}:1, needs {c['need']}:1")
    roles = {k: p.get(k) for k in ("accent", "onAccent", "accentText", "accentUi", "ink", "muted", "surface", "subtle")}
    missing = [k for k, v in roles.items() if not v]
    if missing:
        bad.append("Missing roles: " + ", ".join(missing))
    for fg, need in (("accentText", TEXT), ("ink", TEXT), ("muted", TEXT), ("accentUi", UI)):
        for bg in ("surface", "subtle"):
            if roles.get(fg) and roles.get(bg) and ratio(roles[fg], roles[bg]) < need:
                bad.append(f"{fg} on {bg}: {r2(ratio(roles[fg], roles[bg]))}:1, needs {need}:1")
    if roles.get("onAccent") and roles.get("accent") and ratio(roles["onAccent"], roles["accent"]) < TEXT:
        bad.append(f"onAccent on accent: {r2(ratio(roles['onAccent'], roles['accent']))}:1, needs {TEXT}:1")
    stack = p.get("fontStack", "")
    if re.search(r"url\(|@import|googleapis|typekit|fonts\.", stack, re.I):
        bad.append("fontStack must name system fonts only")
    return list(dict.fromkeys(bad))


# --------------------------------------------------------------------------- CLI

def _root(arg: str | None) -> Path:
    return Path(arg).resolve() if arg else dcstate.require_root()


def _table(rows: list[list[str]]) -> str:
    widths = [max(len(str(r[i])) for r in rows) for i in range(len(rows[0]))]
    return "\n".join("  ".join(str(c).ljust(w) for c, w in zip(r, widths)).rstrip() for r in rows)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description="WCAG contrast and the accessible prototype palette.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("ratio", help="contrast ratio of two colours")
    a.add_argument("fg")
    a.add_argument("bg", nargs="?", default=WHITE)
    b = sub.add_parser("propose", help="accessible variants of brand colours on white")
    b.add_argument("hex", nargs="+")
    b.add_argument("--json", action="store_true")
    c = sub.add_parser("palette", help="write 01_Research/palette.json")
    c.add_argument("--brand", nargs="+", help="brand colours, most important first")
    c.add_argument("--neutral", action="store_true", help="neutral palette (no web research)")
    c.add_argument("--ink", help="brand's own dark text colour, if it has one")
    c.add_argument("--font", help="brand font name, if known (recorded; never embedded)")
    c.add_argument("--source", default="", help="where the colours came from, in plain words")
    c.add_argument("--out", help="output path (default 01_Research/palette.json in the project)")
    c.add_argument("--project")
    d = sub.add_parser("check", help="re-measure a palette.json; exit 1 if any pair fails")
    d.add_argument("path", nargs="?")
    d.add_argument("--project")
    e = sub.add_parser("table", help="print palette.json as the markdown table for research.md")
    e.add_argument("path", nargs="?")
    e.add_argument("--project")
    args = ap.parse_args(argv)

    if args.cmd == "ratio":
        r = ratio(args.fg, args.bg)
        verdict = "passes AA text (4.5)" if r >= TEXT else ("passes large text and UI only (3.0)" if r >= UI else "fails")
        print(f"{norm_hex(args.fg)} on {norm_hex(args.bg)}: {r2(r)}:1, {verdict}")
        return 0

    if args.cmd == "propose":
        rows = [brand_row(h) for h in args.hex]
        if args.json:
            print(json.dumps(rows, indent=2))
            return 0
        table = [["colour", "on white", "text 4.5 variant", "change", "UI 3.0 variant", "change", "verdict"]]
        for r in rows:
            table.append([r["hex"], f"{r['onWhite']}:1",
                          f"{r['textVariant']['hex']} ({r['textVariant']['onWhite']}:1)", f"dE {r['textVariant']['deltaE']}",
                          f"{r['uiVariant']['hex']} ({r['uiVariant']['onWhite']}:1)", f"dE {r['uiVariant']['deltaE']}",
                          r["note"]])
        print(_table(table))
        return 0

    if args.cmd == "palette":
        if not args.neutral and not args.brand:
            raise SystemExit("Give --brand colours, or --neutral.")
        brand = [NEUTRAL_ACCENT] if args.neutral else args.brand
        source = args.source or ("Neutral palette: no customer colours were researched." if args.neutral
                                 else "Brand colours supplied to the tool.")
        p = build_palette(brand, args.ink, args.font, source, neutral=args.neutral)
        out = Path(args.out) if args.out else _root(args.project) / "01_Research" / "palette.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(p, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        table = [["role", "colour", "checked against", "ratio", "need", "result"]]
        for c in p["contrast"]:
            table.append([c["pair"].split(" on ")[0], c["fg"], c["bg"], f"{c['ratio']}:1", f"{c['need']}:1",
                          "pass" if c["pass"] else ("advisory" if c.get("advisory") else "FAIL")])
        print(_table(table))
        print(f"accent {p['accent']} | accentText {p['accentText']} (from {p['derivedFrom']['accentText']}) | "
              f"accentUi {p['accentUi']} (from {p['derivedFrom']['accentUi']}) | subtle {p['subtle']}")
        print(f"fonts: {p['fontNote']}")
        print(f"Wrote {out}")
        if not args.project and not args.out:
            try:
                dcstate.log(_root(None), f"contrast.py palette: accent {p['accent']}, accentText {p['accentText']}")
            except SystemExit:
                pass
        return 0 if all_pass(p) else 1

    if args.cmd == "table":
        path = Path(args.path) if args.path else _root(args.project) / "01_Research" / "palette.json"
        print(markdown_table(json.loads(path.read_text(encoding="utf-8"))))
        return 0

    if args.cmd == "check":
        path = Path(args.path) if args.path else _root(args.project) / "01_Research" / "palette.json"
        p = json.loads(path.read_text(encoding="utf-8"))
        bad = recheck(p)
        if bad:
            print("Palette problems:")
            for b in bad:
                print(f"  - {b}")
            return 1
        print(f"Palette OK: {sum(1 for c in p['contrast'] if not c.get('advisory'))} pairs pass ({path.name}).")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
