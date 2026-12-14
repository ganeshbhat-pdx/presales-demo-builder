"""Set the prototype's colour tokens and prove they pass WCAG AA contrast.

    python _tools/prototype/tokens.py                                  # show tokens and the contrast table
    python _tools/prototype/tokens.py --from 01_Research/palette.json  # the research stage's palette
    python _tools/prototype/tokens.py --set accent=#00828E --set accent-ink=#006B75
    python _tools/prototype/tokens.py --head sans                      # headings in the UI face
    python _tools/prototype/tokens.py --head serif                     # headings in the display serif (default)

Tokens live in the "tokens" region of the prototype's CSS (--accent, --accent-text,
--accent-ink, --ink, --muted, --surface, --canvas ...).

--from reads the research stage's palette.json (roles accent, onAccent, accentText, ink,
muted, surface, subtle, fontStack) and maps them onto the tokens; it also accepts keys
named after the tokens themselves, at the top level or under "tokens". A file marked
"final": true (02_Requirements/design/chosen.json, the design the salesperson picked) is
applied exactly as it is: every token it names, radii and heading face included, and
nothing derived over it. When the accent or
the ink changes, the tints that depend on them (accent-soft, accent-line, accent-bright,
canvas, bar, glow) are derived again so the page stays in one family. --set always wins.

--head switches the display face used by H1 and the big H2s only (--font-head, with its
tracking and the style of a heading's second line): "serif" (a system serif stack, the
default), "sans" (the UI face), or any font stack you pass. A palette.json may also name
it as "headStack". Card and dialog headings always stay in the UI face.

Nothing is written if a text pair falls below 4.5:1 (3:1 for the board's status marks),
unless --force is given.
The write goes through splice.py: snapshot, then check.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import splice  # noqa: E402

TOKEN_RE = re.compile(r"(--[\w-]+)\s*:\s*([^;]+);")
HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
# A token value from a final design file: a colour, a length, a font stack; never a url, a rule or a block.
SAFE_VALUE_RE = re.compile(r'^(?!.*url\()[^;{}<>]{1,200}$')

# palette.json role -> starter token
PALETTE_MAP = {
    "accent": "accent",          # the fill: primary buttons, active nav, selected chips
    "onAccent": "accent-text",   # text and icons on the fill
    "accentText": "accent-ink",  # the accent as text and links on light surfaces
    "ink": "ink",
    "muted": "muted",
    "surface": "surface",
    "subtle": "surface-2",       # insets, hovers, table headers
}

# (foreground, background, minimum, what it is)
PAIRS = [
    ("accent-text", "accent", 4.5, "text on primary buttons and the active accent"),
    ("accent-ink", "surface", 4.5, "accent links and labels on cards"),
    ("accent-ink", "canvas", 4.5, "accent labels on the page background"),
    ("accent-ink", "accent-soft", 4.5, "active nav item and accent chips"),
    ("ink", "surface", 4.5, "body text on cards"),
    ("ink", "canvas", 4.5, "body text on the page"),
    ("accent-ink", "glow", 4.5, "accent labels over the opening's hero glow"),
    ("ink-2", "surface", 4.5, "secondary text"),
    ("ink-2", "glow", 4.5, "secondary text over the opening's hero glow"),
    ("muted", "surface", 4.5, "captions on cards"),
    ("muted", "canvas", 4.5, "captions on the page"),
    ("muted", "surface-2", 4.5, "captions on insets"),
    ("muted", "accent-soft", 4.5, "captions on a selected row"),
    ("muted", "glow", 4.5, "captions over the opening's hero glow"),
    ("bar-text", "bar", 4.5, "top bar text"),
    ("bar-muted", "bar", 4.5, "top bar secondary text"),
    ("accent-bright", "bar", 4.5, "accent text on the dark bar"),
    ("good", "good-soft", 4.5, "success chips"),
    ("warn", "warn-soft", 4.5, "warning chips"),
    ("bad", "bad-soft", 4.5, "error chips"),
    ("info", "info-soft", 4.5, "information chips"),
    ("ai", "ai-soft", 4.5, "AI option chips"),
    # the board's status marks (a 4 px bar and a 12 px icon) must read at a glance: 3:1 or better
    ("accent-ink", "accent-soft", 3.0, "assigned job: bar, icon and outline on its fill"),
    ("muted", "surface-2", 3.0, "delivered job: bar on its fill"),
    ("info", "info-soft", 3.0, "job on the road: bar and truck on its fill"),
    ("info", "surface", 3.0, "job on the road: bar against the lane"),
    ("warn", "surface", 3.0, "awaiting approval: bar and dashed outline against the lane"),
]

# the display face for H1 and the big H2s, switched with --head
HEADS = {
    "serif": {"font-head": '"Iowan Old Style","Palatino Linotype","Book Antiqua",Palatino,Georgia,serif',
              "head-track": "-.01em", "head-em": "italic"},
    "sans": {"font-head": '"Segoe UI Variable Display","Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,sans-serif',
             "head-track": "-.03em", "head-em": "normal"},
}


def head_tokens(arg: str) -> dict:
    a = (arg or "").strip()
    if a.lower() in HEADS:
        return dict(HEADS[a.lower()])
    if not a or "url(" in a or ";" in a or "{" in a:
        raise splice.SpliceError("--head needs serif, sans or a font stack such as 'Georgia, serif'")
    serif = "serif" in a.lower().replace("sans-serif", "")
    return {"font-head": a, "head-track": "-.01em" if serif else "-.03em", "head-em": "italic" if serif else "normal"}


def to_rgb(hexv: str) -> tuple[float, float, float]:
    h = hexv.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def to_hex(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02X}" for c in rgb)


def mix(a: str, b: str, t: float) -> str:
    """t of a, the rest b."""
    ra, rb = to_rgb(a), to_rgb(b)
    return to_hex(tuple(x * t + y * (1 - t) for x, y in zip(ra, rb)))


def luminance(hexv: str) -> float:
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (f(c) for c in to_rgb(hexv))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a: str, b: str) -> float:
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def lift_until(color: str, bg: str, need: float, toward: str = "#FFFFFF") -> str:
    """Move `color` toward `toward` in small steps until it reaches `need` against `bg`."""
    for i in range(0, 101, 2):
        c = mix(toward, color, i / 100)
        if ratio(c, bg) >= need:
            return c
    return toward


def derive(t: dict, changed: set) -> dict:
    """Tints that follow the accent and the ink, recomputed when either changes."""
    out = {}
    acc, ink = t.get("accent"), t.get("ink")
    if acc and HEX_RE.match(acc) and "accent" in changed:
        out["accent-soft"] = mix(acc, "#FFFFFF", 0.11)
        out["accent-line"] = mix(acc, "#FFFFFF", 0.32)
    if ink and HEX_RE.match(ink) and "ink" in changed:
        out["bar"] = mix(ink, "#000000", 0.82)
        out["bar-2"] = mix(out["bar"], "#FFFFFF", 0.90)
        out["ink-2"] = mix(ink, "#FFFFFF", 0.78)
        out["canvas"] = mix(ink, "#FFFFFF", 0.06)
        out["line"] = mix(ink, "#FFFFFF", 0.11)
        out["line-2"] = mix(ink, "#FFFFFF", 0.22)
    bar = out.get("bar", t.get("bar"))
    if acc and bar and HEX_RE.match(acc) and HEX_RE.match(bar) and changed & {"accent", "ink"}:
        out["accent-bright"] = lift_until(acc, bar, 4.6)
    # The opening's hero glow is 10% of the accent over the page background.
    canvas = out.get("canvas", t.get("canvas"))
    if acc and canvas and HEX_RE.match(acc) and HEX_RE.match(canvas) and changed & {"accent", "ink", "canvas"}:
        out["glow"] = mix(acc, canvas, 0.10)
    # Text colours measured on white can fail on the tinted page, the glow and the chips.
    # Darken them just enough to pass on every background they sit on (the nearest passing variant).
    full = {**t, **out}
    uses = {"accent-ink": ("surface", "canvas", "accent-soft", "surface-2", "glow"),
            "muted": ("surface", "canvas", "surface-2", "accent-soft", "glow"),
            "ink-2": ("surface", "canvas", "surface-2", "accent-soft", "glow")}
    for fg, bgs in uses.items():
        c = full.get(fg)
        if not (c and HEX_RE.match(c)) or not (changed & {"accent", "ink", fg}):
            continue
        backs = [full[b] for b in bgs if HEX_RE.match(full.get(b, ""))]
        worst = min(backs, key=lambda b: ratio(c, b)) if backs else None
        if worst and ratio(c, worst) < 4.6:
            out[fg] = lift_until(c, worst, 4.6, toward="#000000")
    return out


def parse_tokens(block: str) -> dict:
    return {m.group(1)[2:]: m.group(2).strip() for m in TOKEN_RE.finditer(block)}


def set_tokens(block: str, changes: dict) -> str:
    for name, val in changes.items():
        rx = re.compile(r"(--" + re.escape(name) + r"\s*:\s*)([^;]+)(;)")
        if not rx.search(block):
            raise splice.SpliceError(f"no token called --{name} in the tokens region")
        block = rx.sub(lambda m: m.group(1) + val + m.group(3), block, count=1)
    return block


def from_palette(src: dict, tokens: dict) -> dict:
    changes = {}
    pool = src.get("tokens", src) if isinstance(src, dict) else {}
    for k, v in pool.items():
        if not isinstance(v, str):
            continue
        v = v.strip()
        name = PALETTE_MAP.get(k) or (k[2:] if k.startswith("--") else k)
        if name in tokens and HEX_RE.match(v):
            changes[name] = v.upper()
    stack = pool.get("fontStack")
    if isinstance(stack, str) and stack.strip() and "url(" not in stack:
        changes["font"] = stack.strip()
        changes["font-display"] = stack.strip()
    head = pool.get("headStack")
    if isinstance(head, str) and head.strip() and "url(" not in head:
        changes.update(head_tokens(head))
    if isinstance(src, dict) and src.get("final") is True:
        # The picked design (design_options.py --choose): already derived and checked, so taken whole.
        for k, v in pool.items():
            name = k[2:] if k.startswith("--") else k
            if name in tokens and isinstance(v, str) and SAFE_VALUE_RE.match(v.strip()):
                changes[name] = v.strip().upper() if HEX_RE.match(v.strip()) else v.strip()
    return changes


def table(tokens: dict) -> list[tuple]:
    rows = []
    for fg, bg, need, what in PAIRS:
        a, b = tokens.get(fg, ""), tokens.get(bg, "")
        if not (HEX_RE.match(a) and HEX_RE.match(b)):
            continue
        rows.append((fg, bg, ratio(a, b), need, what))
    return rows


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Set colour tokens with a contrast check.")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=#HEX")
    ap.add_argument("--from", dest="from_", help="palette JSON (the research stage's palette.json)")
    ap.add_argument("--force", action="store_true", help="write even if a pair fails")
    ap.add_argument("--head", help="display face for H1 and big H2s: serif, sans, or a font stack")
    ap.add_argument("--project")
    ap.add_argument("--file")
    a = ap.parse_args()
    try:
        root = splice.project_root(a.project)
        proto = splice.prototype_path(root, a.file)
        text = splice.read(proto)
        block = splice.get_region(text, "tokens")
        tokens = parse_tokens(block)
        changes: dict = {}
        explicit = {}
        if a.from_:
            src = json.loads(splice.src_text(root, a.from_))
            changes.update(from_palette(src, tokens))
            if isinstance(src, dict) and src.get("final") is True:
                explicit.update(changes)  # the picked design stands as it is: nothing derived over it
            print(f"From {a.from_}: {', '.join(f'{k} {v}' for k, v in changes.items() if k not in ('font', 'font-display', 'font-head', 'head-track', 'head-em')) or 'no matching colours'}")
        for s in a.set:
            if "=" not in s:
                raise splice.SpliceError(f"--set needs NAME=#HEX, got {s}")
            k, v = s.split("=", 1)
            k = k.strip().lstrip("-")
            if k not in tokens:
                raise splice.SpliceError(f"no token called --{k}")
            if not HEX_RE.match(v.strip()):
                raise splice.SpliceError(f"--{k} needs a hex colour like #0F6E78, got {v}")
            explicit[k] = v.strip().upper()
        changes.update(explicit)
        if a.head:
            ht = head_tokens(a.head)
            missing = [k for k in ht if k not in tokens]
            if missing:
                raise splice.SpliceError(f"this prototype has no --{missing[0]} token; add it to the tokens region first")
            changes.update(ht)
            print(f"Headings: {ht['font-head'].split(',')[0].strip(chr(34))} and the rest of its stack")
        derived = derive({**tokens, **changes}, set(changes))
        for k, v in derived.items():
            if k in tokens and k not in explicit:
                changes[k] = v
        after = {**tokens, **changes}
        rows = table(after)
        bad = [r for r in rows if r[2] < r[3]]
        if derived:
            print("Derived: " + ", ".join(f"{k} {v}" for k, v in derived.items() if k in changes and k not in explicit))
        print(f"{'pair':<34} ratio  need  use")
        for fg, bg, r, need, what in rows:
            flag = "OK  " if r >= need else "FAIL"
            print(f"{flag} {fg + ' on ' + bg:<29} {r:5.2f} {need:4.1f}  {what}")
        if not changes:
            return 1 if bad else 0
        if bad and not a.force:
            print(f"Not changed: {len(bad)} pair(s) below the minimum. Adjust the colours (darker ink, lighter soft) and run again.")
            return 1
        new = splice.set_region(text, "tokens", set_tokens(block, changes))
        ok = splice.commit(root, proto, new, "palette")
        return 0 if ok else 1
    except splice.SpliceError as e:
        print(f"Not changed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
