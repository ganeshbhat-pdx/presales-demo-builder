"""The prototype's own CSS, ready to style the Solution Blueprint's live component gallery.

The gallery must look exactly like the screens the customer sees, so it is styled by the
prototype's own <style> blocks: the prototype deliverable when it exists, else the starter
(_tools/prototype/starter.html) with 01_Research/palette.json applied to its tokens.

The CSS is parsed (comments, strings, nested at-rules), then:
  * scoped under one class (SCOPE) so it never touches the blueprint page around it:
    :root, html and body become the scope element, every other selector gains the prefix;
  * tree-shaken to the classes the gallery really uses (keyframes follow the rules kept);
  * motion kept inside docs/DESIGN.md 16.4 (a duration over 900 ms or under 120 ms in a kept
    rule is brought to the nearest bound and counted).
defined_classes() lists every class the CSS knows, for the drift check.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SCOPE = "dcp"
HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent

_SCRIPT_RE = re.compile(r"<script\b[^>]*>.*?</script\s*>", re.I | re.S)
_STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)
_CLASS_RE = re.compile(r"\.(-?[_a-zA-Z][\w-]*)")
_TIME_RE = re.compile(r"(?<![\w.-])(\d*\.?\d+)(ms|s)\b")
_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_TOKEN_DECL_RE = re.compile(r"(--[\w-]+)\s*:\s*([^;]+);")
_REGION_RE = re.compile(r"/\*\s*dc:region tokens\s*\*/(.*?)/\*\s*dc:end tokens\s*\*/", re.S)


# ----------------------------------------------------------------------------- where it comes from
def find_source(root: Path, data: dict | None = None) -> tuple[Path | None, str]:
    """(file, 'prototype' | 'starter') or (None, 'none')."""
    sys.path.insert(0, str(TOOLS))
    try:
        from common import dcstate  # noqa: WPS433
        data = data or dcstate.load(root)
        proto = dcstate.deliverable_path(root, data, "prototype")
        rec = ((data.get("prototype") or {}).get("file"))
        for cand in ([root / rec] if rec else []) + [proto]:
            if cand and Path(cand).is_file():
                return Path(cand), "prototype"
    except Exception:
        pass
    for cand in (root / "_tools" / "prototype" / "starter.html", TOOLS / "prototype" / "starter.html"):
        if cand.is_file():
            return cand, "starter"
    return None, "none"


def styles_of(html_text: str) -> str:
    """Every <style> block, in order, ignoring anything inside a <script>."""
    text = _SCRIPT_RE.sub("", html_text)
    return "\n".join(m.group(1) for m in _STYLE_RE.finditer(text))


def icon_paths(html_text: str) -> dict:
    """The prototype's ICON_PATHS table (name -> SVG inner markup), so gallery icons match."""
    m = re.search(r"const\s+ICON_PATHS\s*=\s*\{(.*?)\n\s*\};", html_text, re.S)
    out = {}
    if m:
        for k, v in re.findall(r"([A-Za-z_]\w*)\s*:\s*'([^']*)'", m.group(1)):
            out[k] = v
    return out


# ----------------------------------------------------------------------------- palette onto tokens
_PALETTE_MAP = {"accent": "accent", "onAccent": "accent-text", "accentText": "accent-ink",
                "ink": "ink", "muted": "muted", "surface": "surface", "subtle": "surface-2"}


def _rgb(h):
    h = h.lstrip("#")
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02X}" for c in rgb)


def mix(a, b, t):
    ra, rb = _rgb(a), _rgb(b)
    return _hex(tuple(x * t + y * (1 - t) for x, y in zip(ra, rb)))


def luminance(h):
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    r, g, b = (f(c) for c in _rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def _fallback_changes(palette: dict, tokens: dict) -> dict:
    """The same mapping as _tools/prototype/tokens.py, used only if that module cannot load."""
    ch = {}
    pool = palette.get("tokens", palette)
    for k, v in pool.items():
        if isinstance(v, str) and _HEX_RE.match(v.strip()):
            name = _PALETTE_MAP.get(k) or (k[2:] if k.startswith("--") else k)
            if name in tokens:
                ch[name] = v.strip().upper()
    if isinstance(pool.get("fontStack"), str) and "url(" not in pool["fontStack"]:
        ch["font"] = ch["font-display"] = pool["fontStack"].strip()
    acc = ch.get("accent")
    if acc:
        ch.setdefault("accent-soft", mix(acc, "#FFFFFF", 0.11))
        ch.setdefault("accent-line", mix(acc, "#FFFFFF", 0.32))
        bar = tokens.get("bar", "#0E1B2C")
        if _HEX_RE.match(bar):
            for i in range(0, 101, 2):
                c = mix("#FFFFFF", acc, i / 100)
                if contrast(c, bar) >= 4.6:
                    ch.setdefault("accent-bright", c)
                    break
    return ch


def apply_palette(raw_css: str, palette: dict) -> tuple[str, dict]:
    """Map palette.json onto the starter's tokens region. Returns (css, changes)."""
    m = _REGION_RE.search(raw_css)
    if m:
        a, b = m.span(1)
    else:
        r = re.search(r":root\s*\{([^}]*)\}", raw_css)
        if not r:
            return raw_css, {}
        a, b = r.span(1)
    block = raw_css[a:b]
    tokens = {k[2:]: v.strip() for k, v in _TOKEN_DECL_RE.findall(block)}
    changes: dict = {}
    try:
        sys.path.insert(0, str(TOOLS / "prototype"))
        sys.path.insert(0, str(TOOLS))
        import tokens as tk  # the prototype's own mapping, so the gallery matches what it would build
        changes = dict(tk.from_palette(palette, tokens))
        for k, v in tk.derive({**tokens, **changes}, set(changes)).items():
            if k in tokens and k not in changes:
                changes[k] = v
    except Exception:
        changes = _fallback_changes(palette, tokens)
    for name, val in changes.items():
        rx = re.compile(r"(--" + re.escape(name) + r"\s*:\s*)([^;]+)(;)")
        block = rx.sub(lambda mm: mm.group(1) + val + mm.group(3), block, count=1)
    return raw_css[:a] + block + raw_css[b:], changes


def root_tokens(css: str) -> dict:
    """Custom properties of the first :root block that holds --accent (the tokens region)."""
    for m in re.finditer(r":root\s*\{([^}]*)\}", css):
        if "--accent" in m.group(1):
            return {k[2:]: v.strip() for k, v in _TOKEN_DECL_RE.findall(m.group(1))}
    return {}


# ----------------------------------------------------------------------------- a small CSS parser
def strip_comments(css: str) -> str:
    out, i, n = [], 0, len(css)
    while i < n:
        c = css[i]
        if c in "\"'":
            j = i + 1
            while j < n and css[j] != c:
                j += 2 if css[j] == "\\" else 1
            out.append(css[i:j + 1])
            i = j + 1
        elif css.startswith("/*", i):
            j = css.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _match_brace(css: str, i: int) -> int:
    """Index of the } closing the { at i."""
    depth, n = 0, len(css)
    while i < n:
        c = css[i]
        if c in "\"'":
            j = i + 1
            while j < n and css[j] != c:
                j += 2 if css[j] == "\\" else 1
            i = j + 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n - 1


_GROUP_AT = ("@media", "@supports", "@container", "@layer", "@document", "@scope")


def parse(css: str) -> list:
    """Nodes: ('rule', selector, body) | ('group', prelude, [nodes]) | ('raw', prelude, body) | ('stmt', text)."""
    nodes, i, n = [], 0, len(css)
    while i < n:
        while i < n and css[i] in " \t\r\n;":
            i += 1
        if i >= n:
            break
        j, paren = i, 0
        while j < n:
            c = css[j]
            if c in "\"'":
                k = j + 1
                while k < n and css[k] != c:
                    k += 2 if css[k] == "\\" else 1
                j = k + 1
                continue
            if c in "([":
                paren += 1
            elif c in ")]":
                paren -= 1
            elif paren <= 0 and c in "{;}":
                break
            j += 1
        prelude = css[i:j].strip()
        if j >= n:
            if prelude:
                nodes.append(("stmt", prelude))
            break
        if css[j] == ";":
            if prelude:
                nodes.append(("stmt", prelude))
            i = j + 1
            continue
        if css[j] == "}":
            i = j + 1
            continue
        end = _match_brace(css, j)
        inner = css[j + 1:end]
        low = prelude.lower()
        if low.startswith(_GROUP_AT):
            nodes.append(("group", prelude, parse(inner)))
        elif low.startswith("@"):
            nodes.append(("raw", prelude, inner))
        else:
            nodes.append(("rule", prelude, inner))
        i = end + 1
    return nodes


def split_top(s: str, sep: str = ",") -> list[str]:
    out, depth, cur, q = [], 0, [], None
    for c in s:
        if q:
            cur.append(c)
            if c == q:
                q = None
            continue
        if c in "\"'":
            q = c
        elif c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
        if c == sep and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(c)
    out.append("".join(cur))
    return [x.strip() for x in out if x.strip()]


def _outside_parens(sel: str) -> str:
    out, depth = [], 0
    for c in sel:
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        elif depth == 0:
            out.append(c)
    return "".join(out)


def _no_attr(sel: str) -> str:
    return re.sub(r"\[[^\]]*\]", "", sel)


def selector_classes(sel: str) -> set[str]:
    """Every class a selector names, including inside :not() and :has()."""
    return set(_CLASS_RE.findall(_no_attr(sel)))


def required_classes(sel: str) -> set[str]:
    """Classes that must be present for the selector to match (outside :not(), :has(), :is())."""
    return set(_CLASS_RE.findall(_no_attr(_outside_parens(sel))))


def walk_rules(nodes):
    for nd in nodes:
        if nd[0] == "rule":
            yield nd
        elif nd[0] == "group":
            yield from walk_rules(nd[2])


def defined_classes(nodes) -> set[str]:
    out: set[str] = set()
    for _, sel, _b in walk_rules(nodes):
        for s in split_top(sel):
            out |= selector_classes(s)
    return out


_ROOT_RE = re.compile(r"^(?::root|html|body)(?![\w-])")


def _scope_selector(sel: str, used: set[str] | None) -> str | None:
    s = sel.strip()
    if s.startswith("::view-transition") or "::view-transition" in s:
        return None
    if used is not None:
        if "#" in _no_attr(_outside_parens(s)):
            return None
        if not required_classes(s) <= used:
            return None
    m = _ROOT_RE.match(s)
    if m:
        rest = s[m.end():]
        return f".{SCOPE}{rest}"
    if s.startswith("*") or s.startswith(":") or s.startswith("[") or s[0].isalpha() or s[0] in ".#":
        return f".{SCOPE} {s}"
    return f".{SCOPE} {s}"


def _clamp(body: str, stats: dict) -> str:
    """Keep transition and animation durations inside 120 to 900 ms (DESIGN 16.4)."""
    parts = split_top(body, ";")
    out = []
    for decl in parts:
        if ":" not in decl:
            out.append(decl)
            continue
        prop, val = decl.split(":", 1)
        p = prop.strip().lower()
        if p in ("transition", "animation", "transition-duration", "animation-duration"):
            items = split_top(val, ",")
            new_items = []
            for it in items:
                if "infinite" in it:
                    new_items.append(it)
                    continue
                m = _TIME_RE.search(it)
                if m:
                    ms = float(m.group(1)) * (1000 if m.group(2) == "s" else 1)
                    fix = None
                    if ms > 900:
                        fix = 900
                    elif 10 < ms < 120:
                        fix = 120
                    if fix is not None:
                        stats["clamped"] = stats.get("clamped", 0) + 1
                        it = it[:m.start()] + f"{fix}ms" + it[m.end():]
                new_items.append(it)
            decl = f"{prop}:{','.join(new_items)}"
        out.append(decl)
    return ";".join(out)


def _root_font_rules(nodes, wrap=()) -> list[str]:
    """html{font-size} rules (with their @media), kept global so rem in the gallery matches the prototype."""
    out = []
    for nd in nodes:
        if nd[0] == "rule" and [x.strip() for x in split_top(nd[1])] == ["html"]:
            m = re.search(r"font-size\s*:\s*([^;]+)", nd[2])
            if m:
                rule = f"html{{font-size:{m.group(1).strip()}}}"
                for w in reversed(wrap):
                    rule = f"{w}{{{rule}}}"
                out.append(rule)
        elif nd[0] == "group" and nd[1].lower().startswith("@media"):
            out.extend(_root_font_rules(nd[2], wrap + (nd[1],)))
    return out


def _emit(nodes, used, stats) -> list[str]:
    out = []
    for nd in nodes:
        if nd[0] == "rule":
            sels = [x for x in (_scope_selector(s, used) for s in split_top(nd[1])) if x]
            if not sels:
                stats["dropped"] = stats.get("dropped", 0) + 1
                continue
            stats["kept"] = stats.get("kept", 0) + 1
            out.append(f"{','.join(sels)}{{{_clamp(nd[2].strip(), stats)}}}")
        elif nd[0] == "group":
            inner = _emit(nd[2], used, stats)
            if inner:
                out.append(f"{nd[1]}{{{''.join(inner)}}}")
    return out


def _raws(nodes):
    for nd in nodes:
        if nd[0] == "raw":
            yield nd
        elif nd[0] == "group":
            yield from _raws(nd[2])


def scoped_css(css: str, used: set[str] | None = None) -> tuple[str, dict]:
    """The prototype CSS scoped under .dcp, tree-shaken to `used` classes (None keeps everything)."""
    nodes = parse(strip_comments(css))
    stats: dict = {}
    body = "".join(_emit(nodes, used, stats))
    kept_raw, seen = [], set()
    for _, prelude, inner in _raws(nodes):
        low = prelude.lower()
        if low.startswith(("@keyframes", "@-webkit-keyframes")):
            name = prelude.split(None, 1)[1].strip() if " " in prelude else ""
            if name and name not in seen and re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", body):
                seen.add(name)
                kept_raw.append(f"{prelude}{{{inner.strip()}}}")
        elif low.startswith("@property"):
            kept_raw.append(f"{prelude}{{{inner.strip()}}}")
        # @font-face is never kept: system font stacks only, nothing fetched
    stats["keyframes"] = len(kept_raw)
    roots = "".join(_root_font_rules(nodes))
    return roots + body + "".join(kept_raw), stats


def load(root: Path, data: dict | None = None) -> dict:
    """Everything the gallery needs from the prototype: css, classes, tokens, icons, where it came from."""
    path, kind = find_source(root, data)
    res = {"path": path, "kind": kind, "css": "", "icons": {}, "tokens": {}, "classes": set(),
           "palette": {}, "version": None}
    if not path:
        return res
    text = path.read_text(encoding="utf-8", errors="replace")
    css = styles_of(text)
    if kind == "starter":
        pal_file = root / "01_Research" / "palette.json"
        if pal_file.is_file():
            try:
                css, res["palette"] = apply_palette(css, json.loads(pal_file.read_text(encoding="utf-8")))
            except Exception as e:  # a damaged palette never stops the build
                res["paletteError"] = str(e)
    m = re.search(r'const DEMO_VERSION = "([^"]*)"', text)
    res["version"] = m.group(1) if m else None
    res["css"] = css
    res["icons"] = icon_paths(text)
    res["tokens"] = root_tokens(css)
    res["classes"] = defined_classes(parse(strip_comments(css)))
    return res
