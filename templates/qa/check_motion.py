"""Motion that feels right (docs/DESIGN.md section 16.4): durations, reading holds, reduced motion.

  python _tools/qa/check_motion.py                     every HTML deliverable in this project
  python _tools/qa/check_motion.py --project <root>    the same for another project folder
  python _tools/qa/check_motion.py <file.html> [...]   just these pages
  python _tools/qa/check_motion.py --json              the same findings as data
  python _tools/qa/check_motion.py --no-browser        read the files only (no reduced-motion run,
                                                       no story beat word counts)
  python _tools/qa/check_motion.py --quiet             failures and the score lines only

The bounds (16.4):
  * every transition, animation and script tween lasts 120 to 900 ms; a zero duration is "no
    motion" and is not judged;
  * number count-ups last 900 to 1400 ms (a script tween that writes a number into the page, or
    CSS marked with a comment "motion: count-up");
  * the story clock is exempt (CSS marked "motion: story-clock"; the story's beats are judged as
    holds instead);
  * an animation that loops forever (a spinner, a pulse) is judged only for flicker (a cycle
    under 120 ms) and for stopping under reduced motion: its cycle is not a transition length;
  * story beats and For PDX briefing chapters stay on screen for reading time: at least
    2.5 s + 230 ms per word of on-screen text (the requirement stops growing at 14 s), and a
    silent story beat never holds longer than 14 s (a narrated chapter runs at the voice's pace);
  * everything respects prefers-reduced-motion: the page must handle it, and in a headless
    browser with reduced motion switched on nothing may still move (a fade of opacity or colour
    is allowed; movement, scaling, drawing and anything that loops is not).

Where the timing comes from:
  * CSS in <style> blocks and style="" attributes, CSS written by scripts (strings such as
    "transition:opacity .45s", el.style.transition = "...", setProperty), with var(--token)
    resolved from the page's own custom properties;
  * script tweens: a number assigned to a "dur..." name or a "duration:" key inside a function that
    uses requestAnimationFrame or element.animate(); element.animate(..., {duration});
  * setInterval and self-repeating setTimeout steps; setTimeout calls that close, hide or advance
    something after a second or more are reading holds;
  * declared holds, read from the running page: window.DC_MOTION.holds when a page publishes it
    ([{id, label, ms, words | text, narrated}]), else the starter's storyBeats() and
    storyBeatHTML() (words of on-screen text, decorative previews marked aria-hidden or inert not
    counted), and the For PDX player's DCBrief.chapters() with the words of each chapter's
    picture from the embedded briefing JSON (or, without a browser, the player's own timing
    constants).
Anything it cannot work out is listed as "could not tell", never guessed.

Prints one block per page ending with a score line, then "Result: PASS" or "Result: FAIL".
Exit 1 when any page fails, 2 when nothing could be checked.
"""
from __future__ import annotations

import argparse
import ast
import html as htmlmod
import json
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate, browser  # noqa: E402

MIN_MS, MAX_MS = 120, 900
COUNT_MIN, COUNT_MAX = 900, 1400
HOLD_BASE, HOLD_PER_WORD, HOLD_CAP = 2500, 230, 14000
OFF_MS = 10          # at or under this a duration is "off" (reduced-motion overrides use .001ms)
TOKENS = {"--dur-micro": 160, "--dur-ui": 240, "--dur-move": 420, "--dur-story": 700}
TOKEN_KINDS = {"prototype", "studio", "expert", "blueprint"}

COUNT_RE = re.compile(r"(?:^|[-_\s])count(?:[-_]?up)?(?:$|[-_\s])|countup|countUp|Count(?:Up)?$")
CLOCK_RE = re.compile(r"story[-_]?clock", re.I)
MARK_RE = re.compile(r"motion\s*:\s*(count-up|story-clock)", re.I)


def required_ms(words: int) -> int:
    return min(HOLD_CAP, HOLD_BASE + HOLD_PER_WORD * max(0, words))


def secs(ms: float) -> str:
    s = ms / 1000.0
    return f"{s:.0f} s" if s >= 20 else f"{s:.1f} s"


def fmt_ms(ms: float) -> str:
    return f"{ms:.0f} ms" if ms < 1000 else secs(ms)


def count_words(text: str) -> int:
    return sum(1 for w in re.split(r"\s+", text or "") if re.search(r"[A-Za-z0-9]", w))


# ---------------------------------------------------------------------------------- HTML parts
SCRIPT_RE = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.I | re.S)
STYLE_RE = re.compile(r"<style\b([^>]*)>(.*?)</style\s*>", re.I | re.S)
ATTR_STYLE_RE = re.compile(r"""\sstyle\s*=\s*(["'])(.*?)\1""", re.I | re.S)
ID_RE = re.compile(r"""\bid\s*=\s*["']?([\w:-]+)""", re.I)
TYPE_RE = re.compile(r"""\btype\s*=\s*["']?([\w/+.-]+)""", re.I)
JS_TYPES = {"", "text/javascript", "application/javascript", "module", "text/ecmascript"}


class Page:
    def __init__(self, path: Path):
        self.path = path
        self.text = path.read_text(encoding="utf-8", errors="replace")
        self._nl = [m.start() for m in re.finditer("\n", self.text)]
        self.scripts, self.styles, self.inline, self.json_blocks = [], [], [], {}
        spans = []
        for m in SCRIPT_RE.finditer(self.text):
            attrs = m.group(1)
            mid, mtype = ID_RE.search(attrs), TYPE_RE.search(attrs)
            sid = mid.group(1) if mid else ""
            stype = mtype.group(1).lower() if mtype else ""
            spans.append((m.start(), m.end()))
            if stype in JS_TYPES:
                self.scripts.append((m.start(2), m.group(2), sid))
            elif "json" in stype and sid:
                self.json_blocks[sid] = m.group(2)
        def inside(i):
            return any(a <= i < b for a, b in spans)
        for m in STYLE_RE.finditer(self.text):
            if inside(m.start()):
                continue
            sid = ID_RE.search(m.group(1)).group(1) if ID_RE.search(m.group(1)) else ""
            self.styles.append((m.start(2), m.group(2), sid))
        for m in ATTR_STYLE_RE.finditer(self.text):
            if inside(m.start()):
                continue
            self.inline.append((m.start(2), htmlmod.unescape(m.group(2))))
        self.kind = self.detect_kind()

    def line(self, offset: int) -> int:
        lo, hi = 0, len(self._nl)
        while lo < hi:
            mid = (lo + hi) // 2
            if self._nl[mid] < offset:
                lo = mid + 1
            else:
                hi = mid
        return lo + 1

    def detect_kind(self) -> str:
        t, p, head = self.text, self.path.as_posix().lower(), self.text[:6000].lower()
        if "/.demo-creator/studio/" in p or "demo studio" in head:
            return "studio"
        if "data-expert-ready" in t or "instant expert" in head and "dc-expert:v1" in t:
            return "expert"
        if "run-sheet" in p or "presenter run-sheet" in head:
            return "runsheet"
        if "data-bp-ready" in head or "solution blueprint" in head and "bp-proto-css" in t:
            return "blueprint"
        if 'id="dc-briefing-data"' in t or "window.DEMO" in t:
            return "prototype"
        return "page"

    def label(self) -> str:
        return {"prototype": "prototype", "studio": "Demo Studio", "expert": "Instant Expert",
                "runsheet": "presenter run-sheet", "blueprint": "Solution Blueprint", "page": "page"}[self.kind]

    def has_player(self) -> bool:
        return any(sid == "dc-briefing-js" and code.strip() for _, code, sid in self.scripts)


def region_of(sid: str, page: Page) -> str:
    return "For PDX player" if sid.startswith("dc-briefing") else page.label()


# ------------------------------------------------------------------------------------ CSS side
def css_blank_comments(css: str) -> tuple[str, list[tuple[int, str]]]:
    marks, out, last = [], [], 0
    for m in re.finditer(r"/\*.*?\*/", css, re.S):
        mm = MARK_RE.search(m.group(0))
        if mm:
            marks.append((m.start(), mm.group(1).lower()))
        out.append(css[last:m.start()])
        out.append(re.sub(r"[^\n]", " ", m.group(0)))
        last = m.end()
    out.append(css[last:])
    return "".join(out), marks


def match_close(s: str, i: int, open_c: str = "{", close_c: str = "}") -> int:
    depth, n, q = 0, len(s), None
    while i < n:
        c = s[i]
        if q:
            if c == "\\":
                i += 2
                continue
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c == open_c:
            depth += 1
        elif c == close_c:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n - 1


def css_rules(css: str):
    """Yield (media tuple, selector, body start, body end, rule start) for every style rule."""
    out, keyframes = [], {}

    def walk(i, end, media):
        while i < end:
            m = re.compile(r"[{};]").search(css, i, end)
            if not m:
                return
            j = m.start()
            prelude = css[i:j].strip()
            if css[j] != "{":
                i = j + 1
                continue
            close = match_close(css, j)
            low = prelude.lower()
            if low.startswith("@"):
                name = low.split(None, 1)[0]
                if name in ("@media", "@supports", "@container", "@layer", "@document", "@scope"):
                    walk(j + 1, close, media + (low,))
                elif name.endswith("keyframes"):
                    keyframes[prelude.split(None, 1)[1].strip() if " " in prelude else ""] = (j, close)
            elif prelude:
                out.append((media, prelude, j + 1, close, i))
            i = close + 1

    walk(0, len(css), ())
    return out, keyframes


def split_top(s: str, sep: str) -> list[str]:
    parts, depth, cur, q = [], 0, [], None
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
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(c)
    parts.append("".join(cur))
    return parts


def declarations(body: str):
    pos = 0
    for part in split_top(body, ";"):
        if ":" in part:
            k, v = part.split(":", 1)
            k = k.strip().lower()
            yield k, re.sub(r"!\s*important\s*$", "", v.strip(), flags=re.I).strip(), pos + len(part) - len(part.lstrip())
        pos += len(part) + 1


def is_reduce_media(media: tuple) -> bool:
    return any("prefers-reduced-motion" in m and "reduce" in m.split("prefers-reduced-motion", 1)[1] and
               "no-preference" not in m for m in media)


def is_safe_media(media: tuple) -> bool:
    return any("prefers-reduced-motion" in m and "no-preference" in m for m in media)


def is_print(media: tuple) -> bool:
    return any(re.search(r"\bprint\b", m) and "screen" not in m for m in media)


TIME_RE = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)(ms|s)$", re.I)
KEYWORDS = {"ease", "linear", "ease-in", "ease-out", "ease-in-out", "step-start", "step-end", "normal",
            "reverse", "alternate", "alternate-reverse", "forwards", "backwards", "both", "none", "running",
            "paused", "infinite", "initial", "inherit", "unset", "revert", "revert-layer", "auto"}


class Tokens:
    """The page's custom properties, read outside reduced-motion and print rules."""

    def __init__(self):
        self.values: dict[str, list[tuple[int, str]]] = {}
        self.keyframes: dict[str, set] = {}

    def add(self, name: str, value: str, rank: int):
        self.values.setdefault(name, []).append((rank, value))

    def get(self, name: str) -> str | None:
        v = self.values.get(name)
        return sorted(v, key=lambda x: x[0])[0][1] if v else None

    def resolve(self, value: str, depth: int = 0) -> tuple[str, list[str]]:
        missing: list[str] = []
        if depth > 6 or "var(" not in value:
            return value, missing
        out, i = [], 0
        while True:
            j = value.find("var(", i)
            if j < 0:
                out.append(value[i:])
                break
            out.append(value[i:j])
            k = match_close(value, j + 3, "(", ")")
            inner = value[j + 4:k]
            parts = split_top(inner, ",")
            name, fb = parts[0].strip(), ",".join(parts[1:]).strip() if len(parts) > 1 else None
            got = self.get(name)
            if got is None:
                got = fb
            if got is None:
                missing.append(name)
                got = f"?{name}"
            sub, miss = self.resolve(got, depth + 1)
            missing += miss
            out.append(sub)
            i = k + 1
        return "".join(out), missing


def time_ms(tok: str) -> float | None:
    t = tok.strip()
    m = TIME_RE.match(t)
    if m:
        v = float(m.group(1))
        return v if m.group(2).lower() == "ms" else v * 1000
    if t.lower().startswith("calc("):
        expr = t[5:-1]
        expr = re.sub(r"([+-]?(?:\d+\.?\d*|\.\d+))(ms|s)\b",
                      lambda mm: str(float(mm.group(1)) * (1 if mm.group(2) == "ms" else 1000)), expr)
        if re.fullmatch(r"[\d\s.+\-*/()]+", expr):
            try:
                return float(safe_eval(expr, {}))
            except Exception:
                return None
    return None


def looks_time(tok: str) -> bool:
    t = tok.strip().lower()
    return bool(TIME_RE.match(t)) or (t.startswith("calc(") and ("ms" in t or re.search(r"\ds\b", t) is not None))


def shorthand_items(prop: str, raw: str, tokens: Tokens):
    """Yield dicts {ms, delay, name, iter, undetermined} for transition / animation values."""
    value, missing = tokens.resolve(raw)
    for item in split_top(value, ","):
        item = item.strip()
        if not item or item.lower() in ("none", "initial", "inherit", "unset", "revert", "all 0s"):
            continue
        toks = split_top(item, " ")
        toks = [t for t in toks if t.strip()]
        times = [t for t in toks if looks_time(t)]
        unknown = [t for t in toks if t.startswith("?")]
        name = next((t for t in toks if re.fullmatch(r"-?[A-Za-z_][\w-]*", t) and t.lower() not in KEYWORDS
                     and not t.startswith("?")), "")
        iters = "infinite" if any(t.lower() == "infinite" for t in toks) else None
        if iters is None and prop.startswith("animation"):
            nums = [t for t in toks if re.fullmatch(r"\d+(\.\d+)?", t)]
            iters = nums[0] if nums else None
        if prop in ("transition-duration", "animation-duration"):
            times, name = ([] if item.startswith("?") else [item]), ""
        if not times:
            if unknown:
                yield {"ms": None, "name": name, "iter": iters,
                       "why": f"its duration comes from {', '.join(sorted(set(missing)))}, which the page never sets"}
            continue
        ms = time_ms(times[0])
        delay = time_ms(times[1]) if len(times) > 1 else 0
        if ms is None:
            yield {"ms": None, "name": name, "iter": iters, "why": f"could not read the duration '{times[0]}'"}
            continue
        yield {"ms": ms, "delay": delay, "name": name, "iter": iters}


# ------------------------------------------------------------------------------------ JS side
def safe_eval(expr: str, names: dict):
    tree = ast.parse(expr.strip(), mode="eval")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            ops = {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b,
                   ast.Div: lambda: a / b, ast.Mod: lambda: a % b}
            if type(n.op) in ops:
                return ops[type(n.op)]()
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = ev(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.Name) and n.id in names:
            return names[n.id]
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("min", "max", "round"):
            args = [ev(a) for a in n.args]
            return {"min": min, "max": max, "round": round}[n.func.id](*args)
        raise ValueError("not a plain number")

    return ev(tree)


NEXT_CODE = re.compile(r"[\"'`/{}]")
NEXT_TPL = re.compile(r"[\\`$]")
REGEX_WORDS = {"return", "typeof", "instanceof", "in", "of", "new", "delete", "void", "throw", "case", "do",
               "else", "yield", "await"}


def _regex_ok(code: str, j: int) -> bool:
    k = j - 1
    while k >= 0 and code[k] in " \t\r\n":
        k -= 1
    if k < 0:
        return True
    c = code[k]
    if c in "(,=:[!&|?{};+-*%<>~^}":
        return True
    if c.isalnum() or c in "_$":
        m = re.search(r"[\w$]+$", code[max(0, k - 12):k + 1])
        return bool(m and m.group(0) in REGEX_WORDS)
    return False


def _scan_regex(code: str, j: int) -> int | None:
    i, n, cls = j + 1, len(code), False
    while i < n:
        c = code[i]
        if c == "\\":
            i += 2
            continue
        if c == "\n":
            return None
        if cls:
            if c == "]":
                cls = False
        elif c == "[":
            cls = True
        elif c == "/":
            i += 1
            while i < n and code[i].isalpha():
                i += 1
            return i
        i += 1
    return None


def _scan_string(code: str, j: int, q: str) -> int:
    pat = re.compile("[\\\\\n" + q + "]")
    i, n = j + 1, len(code)
    while True:
        m = pat.search(code, i)
        if not m:
            return n
        c = m.group(0)
        if c == "\\":
            i = m.start() + 2
            continue
        if c == "\n":
            return m.start()
        return m.start() + 1


def _blank(code: str, spans) -> str:
    out, last = [], 0
    for a, b in sorted(spans):
        a = max(a, last)
        if b <= a:
            continue
        out.append(code[last:a])
        out.append(re.sub(r"[^\n]", " ", code[a:b]))
        last = b
    out.append(code[last:])
    return "".join(out)


def js_views(code: str) -> tuple[str, str]:
    """(code without comments, skeleton without comments or literal contents), same length."""
    comments, lits, stack = [], [], []
    i, n, mode, tpl_start = 0, len(code), "code", 0
    while i < n:
        if mode == "code":
            m = NEXT_CODE.search(code, i)
            if not m:
                break
            j, c = m.start(), m.group(0)
            if c == "/":
                nx = code[j + 1:j + 2]
                if nx == "/":
                    e = code.find("\n", j)
                    e = n if e < 0 else e
                    comments.append((j, e))
                    i = e
                elif nx == "*":
                    e = code.find("*/", j + 2)
                    e = n if e < 0 else e + 2
                    comments.append((j, e))
                    i = e
                elif _regex_ok(code, j):
                    e = _scan_regex(code, j)
                    if e is None:
                        i = j + 1
                    else:
                        lits.append((j + 1, e - 1))
                        i = e
                else:
                    i = j + 1
            elif c in "\"'":
                e = _scan_string(code, j, c)
                lits.append((j + 1, max(j + 1, e - 1)))
                i = e
            elif c == "`":
                mode, tpl_start, i = "tpl", j + 1, j + 1
            elif c == "{":
                if stack:
                    stack[-1] += 1
                i = j + 1
            else:  # }
                if stack:
                    if stack[-1] == 0:
                        stack.pop()
                        mode, tpl_start = "tpl", j + 1
                    else:
                        stack[-1] -= 1
                i = j + 1
        else:
            m = NEXT_TPL.search(code, i)
            if not m:
                lits.append((tpl_start, n))
                break
            j, c = m.start(), m.group(0)
            if c == "\\":
                i = j + 2
            elif c == "`":
                lits.append((tpl_start, j))
                mode, i = "code", j + 1
            elif code[j + 1:j + 2] == "{":
                lits.append((tpl_start, j))
                stack.append(0)
                mode, i = "code", j + 2
            else:
                i = j + 1
    return _blank(code, comments), _blank(code, comments + lits)


def _paren_back(s: str, idx: int) -> int | None:
    depth = 0
    for k in range(idx, -1, -1):
        c = s[k]
        if c == ")":
            depth += 1
        elif c == "(":
            depth -= 1
            if depth == 0:
                return k
    return None


FUNC_KW = re.compile(r"function\s*\*?\s*([\w$]*)\s*$")
NAMED_AT = re.compile(r"(?:(?:const|let|var)\s+([\w$]+)|([\w$]+)\s*:|(?:[\w$]+\.)*([\w$]+)\s*=)\s*(?:async\s*)?$")
CTRL = {"if", "for", "while", "switch", "catch", "with", "function", "return", "else", "do", "try"}


def _assigned_name(before: str) -> str:
    m = NAMED_AT.search(before)
    return next((g for g in m.groups() if g), "") if m else ""


def _func_at(sk: str, p: int) -> str | None:
    pre = sk[max(0, p - 400):p].rstrip()
    if pre.endswith("=>"):
        head = pre[:-2].rstrip()
        if head.endswith(")"):
            o = _paren_back(head, len(head) - 1)
            if o is None:
                return None
            before = head[:o].rstrip()
        else:
            m = re.search(r"[\w$]+$", head)
            if not m:
                return None
            before = head[:m.start()].rstrip()
        return _assigned_name(re.sub(r"async$", "", before).rstrip())
    if pre.endswith(")"):
        o = _paren_back(pre, len(pre) - 1)
        if o is None:
            return None
        before = pre[:o].rstrip()
        m = FUNC_KW.search(before)
        if m:
            return m.group(1) or _assigned_name(before[:m.start()].rstrip())
        m = re.search(r"([\w$]+)$", before)
        if m and m.group(1) not in CTRL and not before[:m.start()].rstrip().endswith("."):
            return m.group(1)
    return None


class Script:
    def __init__(self, offset: int, code: str, sid: str):
        self.offset, self.code, self.sid = offset, code, sid
        self.nc, self.sk = js_views(code)
        self.funcs = []   # (start, end, name)
        stack = []
        for m in re.finditer(r"[{}]", self.sk):
            if m.group(0) == "{":
                stack.append(m.start())
            elif stack:
                p = stack.pop()
                name = _func_at(self.sk, p)
                if name is not None:
                    self.funcs.append((p, m.start(), name))
        self.consts = self._consts()

    def _consts(self) -> dict:
        seen: dict[str, set] = {}
        for m in re.finditer(r"(?<![\w$.])([A-Za-z_$][\w$]*)\s*=\s*(-?\d+(?:\.\d+)?)(?![\w.])", self.sk):
            if self.sk[m.end():m.end() + 1] in ("=",):
                continue
            seen.setdefault(m.group(1), set()).add(float(m.group(2)))
        return {k: list(v)[0] for k, v in seen.items() if len(v) == 1}

    def chain(self, x: int, local: int = 20000):
        fs = [f for f in self.funcs if f[0] < x < f[1] and f[1] - f[0] <= local]
        return sorted(fs, key=lambda f: f[1] - f[0])

    def body(self, f) -> str:
        return self.nc[f[0]:f[1]]

    def args(self, open_paren: int) -> list[tuple[int, int]]:
        close = match_close(self.sk, open_paren, "(", ")")
        spans, depth, start = [], 0, open_paren + 1
        for k in range(open_paren + 1, close):
            c = self.sk[k]
            if c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
            elif c == "," and depth == 0:
                spans.append((start, k))
                start = k + 1
        spans.append((start, close))
        return spans


def reduced_names(scripts: list[Script]) -> set[str]:
    names = set()
    for s in scripts:
        for m in re.finditer(r"prefers-reduced-motion", s.nc):
            pre = s.nc[max(0, m.start() - 260):m.start()]
            for mm in re.finditer(r"(?:const|let|var|function)\s+([\w$]+)|([\w$]+)\s*=(?!=)", pre):
                names.add(mm.group(1) or mm.group(2))
    return {n for n in names if n not in ("window", "w", "m", "q", "matchMedia")}


class JSContext:
    def __init__(self, scripts: list[Script]):
        self.scripts = scripts
        names = reduced_names(scripts)
        alts = [re.escape(n) for n in sorted(names)]
        self.rm = re.compile(r"prefers-reduced-motion" + (r"|(?<![.\w$])(?:" + "|".join(alts) + r")\b" if alts else ""))

    def checks_reduced(self, s: Script, x: int) -> bool:
        chain = s.chain(x)
        for f in chain[:3]:
            if self.rm.search(s.body(f)):
                return True
        named = next((f for f in chain if f[2]), None)
        if not named:
            return False
        call = re.compile(r"(?<![\w$.])" + re.escape(named[2]) + r"\s*\(")
        for sc in self.scripts:
            for m in call.finditer(sc.sk):
                if re.search(r"function\s+$", sc.sk[max(0, m.start() - 12):m.start()]):
                    continue
                line_ctx = sc.nc[m.start():match_close(sc.sk, m.end() - 1, "(", ")") + 1]
                if self.rm.search(line_ctx):
                    return True
                for f in sc.chain(m.start())[:2]:
                    if self.rm.search(sc.body(f)):
                        return True
        return False


def js_value(expr: str, s: Script, ctx: JSContext) -> tuple[float | None, str]:
    e = expr.strip()
    if not e:
        return None, "no delay given"
    # cond ? a : b
    depth, q, colon = 0, -1, -1
    for k, c in enumerate(e):
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif depth == 0 and c == "?" and q < 0 and e[k + 1:k + 2] not in (".", "?"):
            q = k
        elif depth == 0 and c == ":" and q >= 0:
            colon = k
            break
    if q > 0 and colon > q:
        cond, a, b = e[:q], e[q + 1:colon], e[colon + 1:]
        va, _ = js_value(a, s, ctx)
        vb, _ = js_value(b, s, ctx)
        if ctx.rm.search(cond):
            v = va if cond.strip().startswith("!") else vb
            return v, "reduced motion aware" if v is not None else "could not read the value"
        if va is not None and vb is not None:
            return max(va, vb), "the longer of two values"
        return None, f"depends on '{cond.strip()[:40]}'"
    if "||" in e:
        left, right = e.rsplit("||", 1)
        v, _ = js_value(right, s, ctx)
        if v is not None:
            return v, "default value"
    py = e.replace("Math.min", "min").replace("Math.max", "max").replace("Math.round", "round")
    names = {k: v for k, v in s.consts.items()}
    try:
        return float(safe_eval(py, names)), ""
    except Exception:
        return None, f"'{e[:40]}' is worked out while the page runs"


HIDE_RE = re.compile(r"(?:(?<![.\w$])[\w$]*(?:close|dismiss|hide|fadeout|next|advance|rotate|cycle)[\w$]*\s*\(|"
                     r"\.remove\s*\(\s*\)|hidden\s*=\s*true|"
                     r"classList\.(?:add|toggle)\(\s*[\"'](?:out|leave|hide|hidden|gone|closing)[\"']|"
                     r"classList\.remove\(\s*[\"'](?:show|shown|open|in|visible|on)[\"'])", re.I)
ADVANCE_RE = re.compile(r"(?<![.\w$])[\w$]*(?:next|advance|rotate|cycle)[\w$]*\s*\(", re.I)
VISIBLE_RE = re.compile(r"textContent|innerHTML|innerText|insertAdjacent|classList|\.style\b|setAttribute|hidden")
TEXT_RE = re.compile(r"textContent|innerHTML|innerText|insertAdjacent")
CLOCK_FN = re.compile(r"performance\.now|Date\.now|\b(?:tick|clock|timer|elapsed)\w*", re.I)


def fn_label(s: Script, x: int) -> str:
    named = next((f for f in s.chain(x, local=10 ** 9) if f[2]), None)
    return f"{named[2]}()" if named else "the page script"


# ------------------------------------------------------------------------------------ checking
class Report:
    def __init__(self, page: Page):
        self.page = page
        self.timings: list[dict] = []   # every duration found
        self.holds: list[dict] = []
        self.findings: list[dict] = []  # level, check, text, line, region
        self.undetermined: list[dict] = []
        self.reduced = {"handled": False, "how": [], "browser": None, "verdict": "", "moving": []}
        self.runtime_note = ""

    def add(self, level, check, text, line=None, region=None, **extra):
        region = region or self.page.label()
        f = {"level": level, "check": check, "text": text, "line": line, "region": region,
             "owner": owner_of(self.page.kind, region)}
        f.update(extra)
        self.findings.append(f)


TEMPLATE_KINDS = {"studio", "expert", "runsheet", "blueprint"}


def owner_of(kind: str, region: str) -> str:
    """'template' when the motion comes from a page the plugin builds from its own templates (the For PDX
    player, the run-sheet, the Instant Expert, the Solution Blueprint, the Demo Studio): a project edit would be
    undone by the next rebuild. 'project' for the prototype's own screens and any other page."""
    return "template" if kind in TEMPLATE_KINDS or region == "For PDX player" else "project"


def judge_timing(t: dict) -> tuple[str, str]:
    """(status, plain reason) for one timing. status: ok | fast | slow | count | flicker | skip."""
    ms, cat = t["ms"], t["category"]
    if ms is None:
        return "undetermined", t.get("why", "")
    if ms <= 0:
        return "skip", "no motion"
    if cat == "loop":
        return ("flicker", "loops faster than 120 ms, which flickers") if ms < MIN_MS else ("loop", "loops")
    if cat in ("story-clock", "clock"):
        return "skip", "a clock, not a motion"
    if cat == "count-up":
        if COUNT_MIN <= ms <= COUNT_MAX:
            return "ok", ""
        return "count", f"a count-up of {fmt_ms(ms)}; count-ups take 900 to 1400 ms"
    if ms < MIN_MS:
        return "fast", f"{fmt_ms(ms)} is too fast to see (under 120 ms)"
    if ms > MAX_MS:
        return "slow", f"{fmt_ms(ms)} is too slow (over 900 ms)"
    return "ok", ""


def scan_css(page: Page, rep: Report, tokens: Tokens, collect_only: bool = False):
    """Collect custom properties (collect_only) or timings from every CSS source."""
    sources = [(off, css, sid) for off, css, sid in page.styles] + [(off - 9, f"dcinline{{{css}}}", "") for off, css in page.inline]
    rm_rules = []
    for off, raw, sid in sources:
        css, marks = css_blank_comments(raw)
        rules, kfs = css_rules(css)
        if collect_only:
            for kname, (k0, k1) in kfs.items():
                props = set()
                for km in re.finditer(r"\{([^{}]*)\}", css[k0 + 1:k1]):
                    props |= {k for k, _, _ in declarations(km.group(1))}
                tokens.keyframes.setdefault(kname, set()).update(props)
        for media, sel, b0, b1, r0 in rules:
            body = css[b0:b1]
            if collect_only:
                if is_reduce_media(media) or is_print(media):
                    continue
                selnorm = sel.replace(" ", "")
                rank = 0 if selnorm in (":root", "html", ":host", ":root,:host", "html,:host") else 1
                for k, v, _ in declarations(body):
                    if k.startswith("--"):
                        tokens.add(k, v, rank)
                continue
            if is_print(media):
                continue
            rmark = next((mk for p, mk in marks if r0 - 2 <= p <= b1), None)
            if is_reduce_media(media):
                rm_rules.append((sel, body))
                continue
            for k, v, dpos in declarations(body):
                if k not in ("transition", "transition-duration", "animation", "animation-duration"):
                    continue
                kind = "animation" if k.startswith("animation") else "transition"
                iter_long = None
                if kind == "animation":
                    for k2, v2, _ in declarations(body):
                        if k2 == "animation-iteration-count":
                            iter_long = v2.strip().lower()
                for it in shorthand_items(k, v, tokens):
                    loop = (it.get("iter") or iter_long or "") == "infinite"
                    name = it.get("name") or ""
                    cat = ("loop" if loop else
                           rmark if rmark else
                           "count-up" if (kind == "animation" and COUNT_RE.search(name)) else
                           "story-clock" if CLOCK_RE.search(sel + " " + name) else "motion")
                    what = (f'animation "{name}" on {short_sel(sel)}' if kind == "animation" and name
                            else f"{kind}{' of ' + name if name and name != 'all' else ''} on {short_sel(sel)}")
                    rep.timings.append({"ms": it["ms"], "category": cat, "what": what, "source": "CSS",
                                        "line": page.line(off + b0 + dpos), "region": region_of(sid, page),
                                        "safe": is_safe_media(media), "why": it.get("why", ""),
                                        "selector": sel.strip()[:120], "kind": kind,
                                        "fade": is_fade(kind, name, tokens) and not loop})
    if not collect_only:
        rep.rm_rules = rm_rules


FADE_PROPS = re.compile(r"^(opacity|visibility|color|background-color|background|border-color|"
                        r"border-(top|right|bottom|left)-color|outline-color|outline|box-shadow|text-shadow|fill|"
                        r"stroke|fill-opacity|stroke-opacity|text-decoration-color|caret-color|filter|backdrop-filter|"
                        r"-webkit-text-fill-color|column-rule-color|accent-color)$")


def is_fade(kind: str, name: str, tokens: Tokens) -> bool:
    """True when the motion only changes opacity or colour: allowed under reduced motion."""
    if kind == "transition":
        return bool(name) and bool(FADE_PROPS.match(name))
    props = tokens.keyframes.get(name)
    return bool(props) and all(FADE_PROPS.match(p) for p in props)


def short_sel(sel: str) -> str:
    if sel.strip() == "dcinline":
        return "a style attribute"
    s = re.sub(r"\s+", " ", sel.strip())
    parts = [p.strip() for p in s.split(",")]
    first = parts[0][:60]
    return first + (f" (+{len(parts) - 1})" if len(parts) > 1 else "")


CSS_IN_JS = re.compile(r"(?<![\w-])(transition|animation)(-duration)?\s*:\s*([^;\"'`}{]+)")
STYLE_SET = re.compile(r"\.style\.(transition|animation|transitionDuration|animationDuration)\s*=\s*([\"'`])(.*?)\2")
SETPROP = re.compile(r"setProperty\(\s*[\"'](transition|animation)(-duration)?[\"']\s*,\s*([\"'`])(.*?)\3")
DUR_ASSIGN = re.compile(r"(?<![\w$.])([\w$]*[dD]ur(?:ation)?[\w$]*|DURATION)\s*(=|:)\s*(\d+(?:\.\d+)?)(?![\w.])")


def scan_js(page: Page, rep: Report, tokens: Tokens, scripts: list[Script], ctx: JSContext):
    for s in scripts:
        region = region_of(s.sid, page)
        seen = set()
        # CSS written by scripts
        for rx, grp in ((STYLE_SET, 3), (SETPROP, 4), (CSS_IN_JS, 3)):
            for m in rx.finditer(s.nc):
                if any(a <= m.start() < b for a, b in seen):
                    continue
                prop = m.group(1).lower()
                prop = {"transitionduration": "transition-duration", "animationduration": "animation-duration"}.get(prop, prop)
                if rx is not STYLE_SET and m.group(2):
                    prop += "-duration"
                val = m.group(grp).strip()
                if not val or "${" in val and not re.search(r"\d(?:ms|s)\b", val):
                    if "${" in val:
                        rep.timings.append({"ms": None, "category": "motion", "source": "script",
                                            "what": f"{prop} set by {fn_label(s, m.start())}",
                                            "line": page.line(s.offset + m.start()), "region": region,
                                            "why": "its value is built while the page runs"})
                    continue
                seen.add((m.start(), m.end()))
                kind = "animation" if prop.startswith("animation") else "transition"
                for it in shorthand_items(prop, val, tokens):
                    loop = it.get("iter") == "infinite"
                    name = it.get("name") or ""
                    cat = "loop" if loop else ("count-up" if COUNT_RE.search(name) else "motion")
                    rep.timings.append({"ms": it["ms"], "category": cat, "source": "script",
                                        "fade": is_fade(kind, name, tokens) and not loop,
                                        "what": (f'animation "{name}"' if kind == "animation" and name else
                                                 f"{kind}{' of ' + name if name and name != 'all' else ''}")
                                        + f" set by {fn_label(s, m.start())}",
                                        "line": page.line(s.offset + m.start()), "region": region,
                                        "why": it.get("why", ""), "kind": kind,
                                        "reducedChecked": ctx.checks_reduced(s, m.start())})
        # script tweens: a "dur" number used with requestAnimationFrame or element.animate()
        for m in DUR_ASSIGN.finditer(s.sk):
            chain = s.chain(m.start())
            if not chain:
                continue
            scope = s.sk[chain[0][0]:chain[0][1]]
            outer = s.sk[chain[1][0]:chain[1][1]] if len(chain) > 1 else ""
            if not re.search(r"requestAnimationFrame|\.animate\s*\(", scope + outer[:4000]):
                continue
            v = float(m.group(3))
            if v < 20:
                rep.timings.append({"ms": None, "category": "motion", "source": "script",
                                    "what": f"tween '{m.group(1)}' in {fn_label(s, m.start())}",
                                    "line": page.line(s.offset + m.start()), "region": region,
                                    "why": f"'{m.group(1)} = {m.group(3)}' may be seconds or a fraction, not ms"})
                continue
            body = s.nc[chain[0][0]:chain[0][1]]
            names = " ".join(f[2] for f in chain[:3])
            is_count = bool(re.search(r"\bcount|Count", names) or
                            (TEXT_RE.search(body) and re.search(r"toLocaleString|toFixed|Math\.round", body)))
            rep.timings.append({"ms": v, "category": "count-up" if is_count else "motion", "source": "script",
                                "_sid": id(s), "_f0": chain[0][0], "_f1": chain[0][1],
                                "what": f"{'count-up' if is_count else 'tween'} in {fn_label(s, m.start())}",
                                "line": page.line(s.offset + m.start()), "region": region, "kind": "tween",
                                "reducedChecked": ctx.checks_reduced(s, m.start())})
        # timed sequences: a requestAnimationFrame loop on performance.now() with no single duration
        tweens = [(t["_f0"], t["_f1"]) for t in rep.timings if t.get("_sid") == id(s) and "_f0" in t]
        named_done = set()
        for m in re.finditer(r"requestAnimationFrame\s*\(\s*([\w$]+)\s*\)", s.sk):
            loop_name = m.group(1)
            again = re.compile(r"requestAnimationFrame\s*\(\s*" + re.escape(loop_name) + r"\s*\)")
            cands = [f for f in s.funcs if f[2] == loop_name and f[0] <= m.start() and again.search(s.sk, f[0], f[1])]
            lf = max(cands, key=lambda f: f[0]) if cands else None
            if not lf:
                continue   # one frame for layout, not a loop
            chain = s.chain(lf[0] + 1)
            tl = next((g for g in chain[:3] if "performance.now" in s.sk[g[0]:g[1]]), None)
            if not tl or any(a <= tl[0] < b or tl[0] <= a < tl[1] for a, b in tweens):
                continue
            label = f"{tl[2]}()" if tl[2] else fn_label(s, tl[0])
            if label in named_done or re.search(r"story|clock|tick", label + " " + loop_name, re.I):
                continue
            named_done.add(label)
            rep.undetermined.append({"what": f"a timed sequence in {label}", "line": page.line(s.offset + m.start()),
                                     "region": region, "why": "it runs on its own clock with several steps, so it has "
                                                              "no single duration to judge"})
        # element.animate(keyframes, duration | {duration})
        for m in re.finditer(r"\.animate\s*\(", s.sk):
            spans = s.args(m.end() - 1)
            if len(spans) < 2:
                continue
            a, b = spans[1]
            opt = s.nc[a:b].strip()
            mm = re.search(r"duration\s*:\s*([^,}]+)", opt) if opt.startswith("{") else None
            expr = mm.group(1) if mm else (opt if not opt.startswith("{") else "")
            if not expr:
                continue
            v, note = js_value(expr, s, ctx)
            it = re.search(r"iterations\s*:\s*Infinity", opt)
            rep.timings.append({"ms": v, "category": "loop" if it else "motion", "source": "script",
                                "what": f"element.animate() in {fn_label(s, m.start())}",
                                "line": page.line(s.offset + m.start()), "region": region, "why": note,
                                "kind": "tween", "reducedChecked": ctx.checks_reduced(s, m.start())})
        # timers
        for m in re.finditer(r"(?<![\w$.])(?:window\.)?(setTimeout|setInterval)\s*\(", s.sk):
            spans = s.args(m.end() - 1)
            if len(spans) < 2:
                continue
            cb = s.nc[spans[0][0]:spans[0][1]].strip()
            cb_sk = s.sk[spans[0][0]:spans[0][1]].strip()
            delay_expr = s.nc[spans[1][0]:spans[1][1]]
            v, note = js_value(delay_expr, s, ctx)
            line = page.line(s.offset + m.start())
            where = fn_label(s, m.start())
            chain = s.chain(m.start())
            own = next((f[2] for f in chain if f[2]), "")
            recursive = bool(own) and re.fullmatch(r"[\w$.]+", cb) and cb.split(".")[-1] == own
            if m.group(1) == "setInterval" or recursive:
                cb_body = cb_sk
                if re.fullmatch(r"[\w$]+", cb):
                    fdef = re.search(r"function\s+" + re.escape(cb) + r"\s*\(|(?:const|let|var)\s+" + re.escape(cb) + r"\s*=", s.sk)
                    if fdef:
                        f = next((f for f in s.funcs if f[2] == cb and f[0] > fdef.start()), None)
                        cb_body = s.sk[f[0]:f[1]] if f else cb_sk
                if CLOCK_FN.search(cb_sk) or CLOCK_FN.search(cb_body[:3000]) and not TEXT_RE.search(cb_body[:3000]):
                    rep.timings.append({"ms": v, "category": "clock", "source": "script", "line": line, "region": region,
                                        "what": f"{m.group(1)} clock in {where}", "why": note})
                    continue
                if not VISIBLE_RE.search(cb_body[:3000]):
                    continue   # polling, not motion
                if v is None:
                    rep.undetermined.append({"what": f"{m.group(1)} step in {where}", "line": line, "region": region,
                                             "why": note})
                    continue
                if v < MIN_MS:
                    rep.timings.append({"ms": v, "category": "motion", "source": "script", "line": line,
                                        "region": region, "what": f"{m.group(1)} step in {where}", "kind": "step"})
                elif TEXT_RE.search(cb_body[:3000]):
                    rep.holds.append({"kind": "timer", "ms": v, "words": None, "label": f"text that changes every "
                                      f"{secs(v)} ({m.group(1)} in {where})", "line": line, "region": region,
                                      "advance": True})
                continue
            if v is None:
                if HIDE_RE.search(cb):
                    rep.undetermined.append({"what": f"setTimeout in {where} that hides or moves on", "line": line,
                                             "region": region, "why": note})
                continue
            if v >= 1000 and HIDE_RE.search(cb):
                rep.holds.append({"kind": "timer", "ms": v, "words": None, "line": line, "region": region,
                                  "advance": bool(ADVANCE_RE.search(cb)),
                                  "label": f"{'moves on' if ADVANCE_RE.search(cb) else 'goes away'} after {secs(v)} "
                                           f"(setTimeout in {where}{', ' + note if note else ''})"})


def reduced_static(page: Page, rep: Report, scripts: list[Script]):
    css_rm = bool(getattr(rep, "rm_rules", [])) or any(t.get("safe") for t in rep.timings)
    js_rm = any("prefers-reduced-motion" in s.nc for s in scripts)
    how = []
    if css_rm:
        how.append("CSS")
    if js_rm:
        how.append("scripts")
    rep.reduced["handled"] = bool(how)
    rep.reduced["how"] = how
    universal = {"animation": False, "transition": False}
    scoped = []
    for sel, body in getattr(rep, "rm_rules", []):
        decl = {k: v.lower() for k, v, _ in declarations(body)}
        kills = set()
        for k, v in decl.items():
            if k.startswith("animation") and ("none" in v or (k == "animation-duration" and (time_ms(v.split(",")[0]) or 0) <= OFF_MS)):
                kills.add("animation")
            if k.startswith("transition") and ("none" in v or (k == "transition-duration" and (time_ms(v.split(",")[0]) or 0) <= OFF_MS)):
                kills.add("transition")
        for part in [p.strip() for p in sel.split(",")]:
            if re.fullmatch(r"\*(::?[\w-]+)?", part):
                for k in kills:
                    universal[k] = True
            else:
                scoped.append((re.sub(r"\s*\*(::?[\w-]+)?$", "", part).strip(), kills))
    uncovered = 0
    for t in rep.timings:
        st, _ = judge_timing(t)
        if st in ("skip", "undetermined") or t.get("safe") or t.get("fade"):
            t["staticCovered"] = True
            continue
        if t["source"] == "script":
            t["staticCovered"] = bool(t.get("reducedChecked")) or universal.get(t.get("kind", ""), False)
        else:
            kind = t.get("kind", "transition")
            sel = t.get("selector", "")
            t["staticCovered"] = universal[kind] or any(kind in kills and pref and pref in sel for pref, kills in scoped)
        if not t["staticCovered"]:
            uncovered += 1
    rep.reduced["staticUncovered"] = uncovered
    rep.reduced["universal"] = universal


# ------------------------------------------------------------------------------- the browser run
EARLY = """<script id="dc-motion-early">(function(){try{var raf=window.requestAnimationFrame,log=window.__dcmRaf=[];
window.requestAnimationFrame=function(cb){if(log.length<20000)log.push(performance.now());return raf.call(window,cb);};
window.__dcmErr=[];addEventListener('error',function(e){window.__dcmErr.push(String(e.message||e.type).slice(0,160));},true);}catch(e){}})();</script>"""

RUNNER = r"""<script id="dc-motion-runner">(function(){
var MOVE_OK=/^(opacity|visibility|color|background-color|background|border-color|border-(top|right|bottom|left)-color|outline-color|outline|box-shadow|text-shadow|fill|stroke|fill-opacity|stroke-opacity|text-decoration-color|caret-color|filter|backdrop-filter|-webkit-text-fill-color|column-rule-color|accent-color|none)$/;
function ms(v){v=String(v||'').trim();var m=/^(-?[\d.e+-]+)(ms|s)$/.exec(v);if(!m)return 0;return parseFloat(m[1])*(m[2]==='s'?1000:1);}
function list(v){return String(v||'').split(',').map(function(x){return x.trim();});}
function sel(el){if(!el||!el.tagName)return '?';function one(e){var s=e.tagName.toLowerCase();if(e.id)return s+'#'+e.id;var c=(typeof e.className==='string'?e.className:(e.getAttribute&&e.getAttribute('class'))||'').trim().split(/\s+/).filter(Boolean).slice(0,2);return s+(c.length?'.'+c.join('.'):'');}
 var p=el.parentElement;return (p&&p!==document.body&&p!==document.documentElement?one(p)+' > ':'')+one(el);}
function kfProps(){var out={};function walk(rules){for(var i=0;i<rules.length;i++){var r=rules[i];try{
 if(r.type===7){var ps={};for(var j=0;j<r.cssRules.length;j++){var st=r.cssRules[j].style;for(var k=0;k<st.length;k++)ps[st[k]]=1;}out[r.name]=Object.keys(ps);}
 else if(r.cssRules)walk(r.cssRules);}catch(e){}}}
 for(var i=0;i<document.styleSheets.length;i++){try{walk(document.styleSheets[i].cssRules);}catch(e){}}return out;}
function collect(){
 var R={reduced:!!(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches),moving:[],running:[],elements:0,errors:(window.__dcmErr||[]).slice(0,5)};
 var KF=kfProps(),groups={},els=document.querySelectorAll('*'),n=Math.min(els.length,30000);R.elements=n;
 function add(kind,name,dur,el,why,loop){var key=kind+'|'+name+'|'+Math.round(dur)+'|'+why;var g=groups[key];if(!g)g=groups[key]={kind:kind,name:name,ms:Math.round(dur),why:why,loop:!!loop,count:0,sample:sel(el)};g.count++;}
 function look(el,cs,pseudo){
  var tp=list(cs.transitionProperty),td=list(cs.transitionDuration);
  for(var i=0;i<Math.max(tp.length,1);i++){var d=ms(td[i%td.length]);var p=tp[i]||'all';if(d>10&&p!=='none'&&!MOVE_OK.test(p))add('transition',p,d,el,'moves');}
  var an=list(cs.animationName),ad=list(cs.animationDuration),ic=list(cs.animationIterationCount);
  for(var j=0;j<an.length;j++){if(an[j]==='none')continue;var d2=ms(ad[j%ad.length]);if(d2<=10)continue;var it=ic[j%ic.length];
   var props=KF[an[j]];var moves=!props||props.some(function(p){return !MOVE_OK.test(p);});
   if(it==='infinite')add('animation',an[j],d2,el,'loops',true);else if(moves)add('animation',an[j],d2,el,props?'moves':'unknown keyframes');}
 }
 for(var i=0;i<n;i++){var el=els[i];try{look(el,getComputedStyle(el));
  ['::before','::after'].forEach(function(ps){var c=getComputedStyle(el,ps);if(c.content&&c.content!=='none'&&c.content!=='normal')look(el,c,ps);});}catch(e){}}
 R.moving=Object.keys(groups).map(function(k){return groups[k];}).sort(function(a,b){return b.count-a.count;}).slice(0,60);
 try{(document.getAnimations?document.getAnimations():[]).forEach(function(a){var t=a.effect&&a.effect.getComputedTiming?a.effect.getComputedTiming():{};
  if((t.duration||0)>10&&a.playState!=='finished'&&a.playState!=='idle')R.running.push({type:a.constructor&&a.constructor.name,name:a.animationName||a.transitionProperty||a.id||'',ms:Math.round(t.duration),iterations:t.iterations===Infinity?'infinite':t.iterations,target:sel(a.effect&&a.effect.target)});});}catch(e){}
 R.running=R.running.slice(0,30);
 var raf=window.__dcmRaf||[];R.rafLate=raf.filter(function(t){return t>=window.__dcmT0;}).length;R.rafWindowMs=performance.now()-window.__dcmT0;
 /* declared holds */
 try{var M=window.DC_MOTION;if(M&&M.holds){var H=typeof M.holds==='function'?M.holds():M.holds;
  R.declared=(H||[]).map(function(h){var div=document.createElement('div');return {id:String(h.id||''),label:String(h.label||h.title||h.id||''),ms:+h.ms||0,
   words:h.words!=null?+h.words:(h.text!=null?String(h.text).split(/\s+/).filter(function(w){return /[A-Za-z0-9]/.test(w);}).length:null),narrated:!!h.narrated};});}}catch(e){R.declaredError=String(e&&e.message||e);}
 try{if(!R.declared&&typeof storyBeats==='function'){var B=storyBeats();R.beats=B.map(function(b){var w=null,err='';
   try{if(typeof storyBeatHTML==='function'){var d=document.createElement('div');d.innerHTML=storyBeatHTML(b);
     Array.prototype.forEach.call(d.querySelectorAll('[aria-hidden="true"],[inert],script,style,template'),function(x){x.remove();});
     w=(d.textContent||'').split(/\s+/).filter(function(x){return /[A-Za-z0-9]/.test(x);}).length;}else err='storyBeatHTML() is not there';}catch(e){err=String(e&&e.message||e).slice(0,120);}
   return {id:String(b.id||''),label:String(b.title||b.id||''),ms:+b.ms||0,words:w,error:err};});
  try{R.storyMax=typeof STORY_MAX_MS!=='undefined'?STORY_MAX_MS:null;}catch(e){}}}catch(e){R.beatsError=String(e&&e.message||e).slice(0,160);}
 try{var DB=window.DCBrief;if(DB&&DB.present&&typeof DB.chapters==='function'){R.chapters=DB.chapters().map(function(c){return {id:c.id,title:c.title,kind:c.kind,start:c.start,end:c.end,lines:(c.lines||[]).length,voiced:(c.lines||[]).filter(function(l){return l.voiced;}).length};});}}catch(e){R.chaptersError=String(e&&e.message||e).slice(0,160);}
 return R;}
function finish(R){var j;try{j=JSON.stringify(R);}catch(e){j=JSON.stringify({error:String(e)});}
 document.documentElement.innerHTML='<head></head><body><pre id="dc-motion-out"></pre></body>';document.getElementById('dc-motion-out').textContent=j;}
function settle(){var t0=performance.now();(function wait(){var D=window.DEMO;
 if(D&&!D.ready&&performance.now()-t0<8000){setTimeout(wait,100);return;}
 setTimeout(function(){window.__dcmT0=performance.now();setTimeout(function(){var R;try{R=collect();}catch(e){R={error:String(e&&e.message||e)};}finish(R);},1500);},700);})();}
if(document.readyState==='complete')setTimeout(settle,0);else addEventListener('load',function(){setTimeout(settle,0);});
})();</script>"""


def browser_run(page: Page, budget_ms: int = 20000) -> dict:
    text = page.text
    i = text.lower().rfind("</body>")
    text = text[:i] + RUNNER + text[i:] if i >= 0 else text + RUNNER
    head = re.search(r"<head[^>]*>", text, re.I)
    j = head.end() if head else 0
    # the copy lives in a temporary folder (never in the project); <base> keeps relative pictures loading
    base = '<base href="%s">' % htmlmod.escape(page.path.resolve().parent.as_uri() + "/", quote=True)
    text = text[:j] + base + EARLY + text[j:]
    with tempfile.TemporaryDirectory(prefix="dc-motion-") as d:
        copy = Path(d) / "page.html"
        copy.write_text(text, encoding="utf-8", newline="\n")
        dump = browser.dump_dom(browser.file_url(copy), 1440, 900, budget_ms=budget_ms, timeout=110)
    m = re.search(r'<pre id="dc-motion-out">(.*?)</pre>', dump or "", re.S)
    if not m:
        return {"error": "the page did not finish loading in the headless browser"}
    try:
        return json.loads(htmlmod.unescape(m.group(1)))
    except ValueError as e:
        return {"error": f"the browser result was not readable: {e}"}


# --------------------------------------------------------------------------- the For PDX player
SKIP_KEYS = {"hash", "icon", "kind", "image", "pin", "pins", "tone", "id", "selector", "layout", "device", "count",
             "flag", "trend", "at", "of", "tts", "pronounce", "href", "src", "url", "scene", "key", "type", "style",
             "color", "colour", "align", "decimals", "w", "h", "x", "y", "zoom", "frame"}


def visual_words(o, key: str = "") -> int:
    if isinstance(o, str):
        if key in SKIP_KEYS or o.startswith(("data:", "#", "http", "@")) or len(o) > 2000:
            return 0
        return count_words(o)
    if isinstance(o, dict):
        return sum(visual_words(v, k) for k, v in o.items())
    if isinstance(o, list):
        return sum(visual_words(v, key) for v in o)
    return 0


def briefing_static(page: Page, scripts: list[Script]) -> tuple[list[dict], str]:
    raw = page.json_blocks.get("dc-briefing-data", "").strip()
    if not raw or raw == "null":
        return [], ""
    try:
        data = json.loads(raw)
    except ValueError:
        return [], "the embedded briefing data is not readable JSON"
    code = next((s.nc for s in scripts if s.sid == "dc-briefing-js"), "")
    consts = {}
    for name in ("WPM", "GAP", "CH_GAP", "MIN_SPEAK"):
        m = re.search(r"(?<![\w$])" + name + r"\s*=\s*(\d+(?:\.\d+)?)", code)
        if m:
            consts[name] = float(m.group(1))
    out = []
    audio = data.get("audio") if isinstance(data.get("audio"), dict) else {}
    have = len(consts) == 4
    for ci, c in enumerate(data.get("chapters") or []):
        say = [s for s in (c.get("say") or []) if isinstance(s, str) and s.strip()]
        if not say:
            continue
        cid = str(c.get("id") or f"c{ci + 1}")
        words = count_words(str(c.get("title") or "")) + visual_words((c.get("visual") or {}).get("data") or {})
        ms = None
        if have:
            t = 0.0
            for si, txt in enumerate(say):
                a = audio.get(f"{cid}-{si}") if isinstance(audio, dict) else None
                d = float(a["d"]) if isinstance(a, dict) and a.get("b") and float(a.get("d") or 0) > 0 else \
                    max(consts["MIN_SPEAK"], len(txt.split()) * 60 / consts["WPM"])
                t += d + consts["GAP"]
            ms = round((t + consts["CH_GAP"]) * 1000)
        out.append({"id": cid, "label": str(c.get("title") or cid), "ms": ms, "words": words,
                    "kind": (c.get("visual") or {}).get("kind", "")})
    return out, ("" if have else "the player's timing constants (WPM, GAP, CH_GAP, MIN_SPEAK) were not found")


# ----------------------------------------------------------------------------------- one page
def check_page(path: Path, use_browser: bool) -> Report:
    page = Page(path)
    rep = Report(page)
    tokens = Tokens()
    scan_css(page, rep, tokens, collect_only=True)
    scan_css(page, rep, tokens)
    scripts = [Script(off, code, sid) for off, code, sid in page.scripts if code.strip()]
    ctx = JSContext(scripts)
    scan_js(page, rep, tokens, scripts, ctx)
    reduced_static(page, rep, scripts)

    # motion tokens (16.4) where the design asks for them
    if page.kind in TOKEN_KINDS:
        missing = [k for k in TOKENS if tokens.get(k) is None]
        wrong = [(k, tokens.get(k)) for k in TOKENS if tokens.get(k) is not None and time_ms(tokens.get(k)) != TOKENS[k]]
        if missing:
            rep.add("WARN", "tokens", "the shared motion tokens are missing: " + ", ".join(missing))
        for k, v in wrong:
            rep.add("WARN", "tokens", f"{k} is {v}; 16.4 says {TOKENS[k]}ms")

    # durations
    for t in rep.timings:
        st, why = judge_timing(t)
        t["status"] = st
        t["reason"] = why
        if st == "undetermined":
            rep.undetermined.append({"what": t["what"], "line": t["line"], "region": t["region"], "why": t.get("why", "")})
    # holds from the browser, or what can be read without one
    briefing, bnote = briefing_static(page, scripts)
    rt = None
    if use_browser:
        try:
            rt = browser_run(page)
        except Exception as e:   # no browser, timeout
            rt = {"error": str(e)}
        if rt.get("error"):
            rep.runtime_note = rt["error"]
            rt = None
    rep.runtime = rt
    beats_found = "storyBeats" in "".join(s.sk for s in scripts)
    if rt and rt.get("declared"):
        for h in rt["declared"]:
            rep.holds.append({"kind": "declared", "ms": h["ms"], "words": h["words"], "label": h["label"],
                              "narrated": h.get("narrated", False), "id": h["id"]})
    elif rt and rt.get("beats"):
        for b in rt["beats"]:
            rep.holds.append({"kind": "beat", "ms": b["ms"], "words": b["words"], "label": b["label"], "id": b["id"],
                              "why": b.get("error", "")})
    elif beats_found:
        rep.undetermined.append({"what": "story beat holds", "line": None, "region": page.label(),
                                 "why": ("the story's words on screen are only known in a browser"
                                         if not use_browser or not rt else
                                         rt.get("beatsError") or "the page published no beats")})
    if briefing:
        by_id = {c["id"]: c for c in (rt or {}).get("chapters") or []}
        for c in briefing:
            ms = c["ms"]
            if c["id"] in by_id:
                r = by_id[c["id"]]
                ms = round((float(r["end"]) - float(r["start"])) * 1000)
            rep.holds.append({"kind": "chapter", "ms": ms, "words": c["words"], "label": c["label"], "id": c["id"],
                              "narrated": True, "region": "For PDX player"})
        if bnote and not by_id:
            rep.undetermined.append({"what": "briefing chapter holds", "line": None, "region": "For PDX player",
                                     "why": bnote})
    for h in rep.holds:
        judge_hold(h)

    # reduced motion
    judge_reduced(rep, rt, use_browser)
    return rep


def judge_hold(h: dict):
    ms, words = h.get("ms"), h.get("words")
    if ms is None:
        h["status"], h["reason"] = "undetermined", "its length is worked out while the page runs"
        return
    if h["kind"] == "timer":
        if ms < HOLD_BASE:
            h["status"], h["reason"] = "short", f"{secs(ms)} is shorter than the 2.5 s anyone needs to read anything"
        elif h.get("advance") and ms > HOLD_CAP:
            h["status"], h["reason"] = "long", f"{secs(ms)} is over the 14 s a beat may hold"
        else:
            h["status"], h["reason"] = "unknown-words", "could not tell how many words are on screen"
        return
    if words is None:
        h["status"], h["reason"] = "undetermined", h.get("why") or "could not count its words"
        return
    need = required_ms(words)
    h["need"] = need
    if ms + 50 < need:
        h["status"] = "short"
        h["reason"] = f"shows for {secs(ms)}; its {words} words need {secs(need)}"
    elif not h.get("narrated") and ms > HOLD_CAP + 50:
        h["status"] = "long"
        h["reason"] = f"holds {secs(ms)}, over the 14 s cap"
    else:
        h["status"], h["reason"] = "ok", ""


def judge_reduced(rep: Report, rt: dict | None, use_browser: bool):
    moving_timings = [t for t in rep.timings if t["status"] in ("ok", "fast", "slow", "count", "loop", "flicker")]
    red = rep.reduced
    if not moving_timings and not rep.holds:
        red["verdict"] = "nothing moves"
        return
    if not red["handled"]:
        red["verdict"] = "not handled"
        rep.add("FAIL", "reduced", f"the page moves ({len(moving_timings)} animations and transitions) but never "
                                   "checks prefers-reduced-motion")
        return
    if rt is not None:
        red["browser"] = {"elements": rt.get("elements"), "reduced": rt.get("reduced")}
        if not rt.get("reduced"):
            red["verdict"] = "could not test"
            rep.add("WARN", "reduced", "the headless browser did not switch reduced motion on, so it was not tested")
        else:
            moving = rt.get("moving") or []
            red["moving"] = moving
            for g in moving:
                what = ("loops" if g["loop"] else "moves")
                rep.add("FAIL", "reduced", region="For PDX player" if "dcb-" in (g.get("sample") or "") else None,
                        text=f"with reduced motion on, {g['kind']} \"{g['name']}\" ({fmt_ms(g['ms'])}) still {what} on "
                        f"{g['sample']}" + (f" and {g['count'] - 1} more" if g["count"] > 1 else ""))
            for a in (rt.get("running") or [])[:10]:
                if not any(g["name"] == a.get("name") for g in moving):
                    kind = {"CSSAnimation": "animation", "CSSTransition": "transition"}.get(a.get("type"), "script animation")
                    rep.add("FAIL", "reduced", f"with reduced motion on, a {kind}"
                                               + (f" \"{a['name']}\"" if a.get("name") else "")
                                               + f" ({fmt_ms(a.get('ms') or 0)}) is running on {a.get('target')}")
            if (rt.get("rafLate") or 0) >= 30:
                rep.add("WARN", "reduced", f"with reduced motion on, a script still draws every frame "
                                           f"({rt['rafLate']} frames in {secs(rt.get('rafWindowMs') or 0)} after the page settled)")
            red["verdict"] = "respected" if not moving and not rt.get("running") else "not respected"
    else:
        red["verdict"] = "handled (not tested in a browser)"
        if red.get("staticUncovered"):
            rep.add("WARN", "reduced", f"{red['staticUncovered']} animations or transitions are not obviously switched "
                                       "off under reduced motion (only a browser run can confirm)")
    for t in rep.timings:
        if t["source"] == "script" and t.get("kind") in ("tween",) and t["status"] in ("ok", "slow", "fast", "count") \
                and not t.get("reducedChecked"):
            rep.add("WARN", "reduced", f"{t['what']} does not seem to check reduced motion",
                    line=t["line"], region=t["region"])


# ------------------------------------------------------------------------------------- report
def summarise(rep: Report) -> dict:
    judged = [t for t in rep.timings if t["status"] in ("ok", "fast", "slow", "count", "flicker")]
    passed = [t for t in judged if t["status"] == "ok"]
    hj = [h for h in rep.holds if h["status"] in ("ok", "short", "long")]
    hp = [h for h in hj if h["status"] == "ok"]
    for t in judged:
        if t["status"] != "ok":
            rep.add("FAIL", "duration", f"{t['reason']}: {t['what']}", line=t["line"], region=t["region"],
                    ms=t["ms"], category=t["category"])
    for h in rep.holds:
        lab = {"beat": "story beat", "chapter": "briefing chapter", "declared": "hold", "timer": ""}[h["kind"]]
        name = f'{lab} "{h["label"]}"'.strip() if h["kind"] != "timer" else h["label"]
        if h["status"] in ("short", "long") and h["kind"] != "timer":
            rep.add("FAIL", "hold", f"{name} {h['reason']}", line=h.get("line"), region=h.get("region"))
        elif h["status"] in ("short", "long"):
            rep.add("WARN", "hold", f"{name}: {h['reason']}", line=h.get("line"), region=h.get("region"))
        elif h["status"] == "unknown-words":
            rep.undetermined.append({"what": name, "line": h.get("line"), "region": h.get("region"), "why": h["reason"]})
    total = len(judged) + len(hj)
    score = round(100 * (len(passed) + len(hp)) / total) if total else 100
    if any(f["check"] == "error" for f in rep.findings):
        score = None
    fails = [f for f in rep.findings if f["level"] == "FAIL"]
    loops = [t for t in rep.timings if t["status"] == "loop"]
    return {"score": score, "timings": len(judged), "timingsOk": len(passed), "holds": len(hj), "holdsOk": len(hp),
            "loops": len(loops), "verdict": "FAIL" if fails else "PASS", "reduced": rep.reduced["verdict"],
            "projectFails": sum(1 for f in fails if f["owner"] == "project"),
            "templateFails": sum(1 for f in fails if f["owner"] == "template")}


def group_findings(findings: list[dict]) -> list[dict]:
    out, index = [], {}
    for f in findings:
        if f["check"] == "duration":
            key = (f["level"], f["region"], f["text"].split(":", 1)[0], re.sub(r" on .*| set by .*| in .*", "", f["text"].split(": ", 1)[-1]))
        else:
            key = (f["level"], f["region"], f["text"])
        if key in index:
            g = index[key]
            g["more"].append(f)
        else:
            g = dict(f, more=[])
            index[key] = g
            out.append(g)
    return out


def display_name(path: Path) -> str:
    parts = path.parts
    if len(parts) >= 3 and parts[-3] == dcstate.STATE_DIR and parts[-2] == "studio":
        return "/".join(parts[-3:])
    return path.name


def safe_check(path: Path, use_browser: bool) -> Report:
    """check_page, but a page that breaks the checker fails in plain words instead of stopping the run."""
    try:
        return check_page(path, use_browser)
    except Exception as e:   # reported as a FAIL on that page, never hidden
        page = Page.__new__(Page)
        page.path, page.kind, page.scripts = path, "page", []
        rep = Report(page)
        rep.reduced["verdict"] = "not checked"
        rep.add("FAIL", "error", f"the checker could not read this page: {type(e).__name__}: {e}")
        return rep


def plain(rep: Report, s: dict, quiet: bool) -> list[str]:
    p = rep.page
    lines = [f"{display_name(p.path)}  ({p.label()}{' with the For PDX player' if p.has_player() else ''})"]
    bits = [f"{s['timingsOk']} of {s['timings']} timings in range"]
    beats = [h for h in rep.holds if h["kind"] in ("beat", "declared") and h["status"] in ("ok", "short", "long")]
    chs = [h for h in rep.holds if h["kind"] == "chapter" and h["status"] in ("ok", "short", "long")]
    if beats:
        bits.append(f"story beats {sum(h['status'] == 'ok' for h in beats)} of {len(beats)} hold long enough")
    if chs:
        bits.append(f"briefing chapters {sum(h['status'] == 'ok' for h in chs)} of {len(chs)} hold long enough")
    if s["score"] is None:
        lines.append("  Score: not checked.")
    else:
        lines.append(f"  Score {s['score']}%: " + ", ".join(bits) + f". Reduced motion: {s['reduced']}.")
    order = {"FAIL": 0, "WARN": 1}
    groups = sorted(group_findings(rep.findings), key=lambda g: (order.get(g["level"], 2), g["check"]))
    shown = 0
    for g in groups:
        if quiet and g["level"] != "FAIL":
            continue
        where = []
        if g.get("line"):
            where.append(f"line {g['line']}")
        if g["more"]:
            where.append(f"and {len(g['more'])} more")
        if g["region"] == "For PDX player" and p.kind != "page":
            where.append("in the For PDX player")
        lines.append(f"  {g['level']:<4}  {g['text']}" + (f" ({', '.join(where)})" if where else ""))
        shown += 1
    if not quiet:
        if s["loops"]:
            names = sorted({t["what"] for t in rep.timings if t["status"] == "loop"})
            lines.append(f"  NOTE  {s['loops']} looping animations are judged only for flicker and for stopping under "
                         f"reduced motion: " + "; ".join(names[:4]) + (" ..." if len(names) > 4 else ""))
        by_why: dict[str, list[dict]] = {}
        for u in rep.undetermined:
            by_why.setdefault(u.get("why") or "", []).append(u)
        for why, us in list(by_why.items())[:10]:
            whats = []
            for u in us[:4]:
                bits = [u["what"]]
                if u.get("line"):
                    bits.append(f"line {u['line']}")
                if u.get("region") == "For PDX player" and p.kind != "page":
                    bits.append("For PDX player")
                whats.append(bits[0] + (f" ({', '.join(bits[1:])})" if len(bits) > 1 else ""))
            more = f" and {len(us) - 4} more" if len(us) > 4 else ""
            lines.append(f"  NOTE  could not tell: {'; '.join(whats)}{more}" + (f": {why}" if why else ""))
        if len(by_why) > 10:
            lines.append(f"  NOTE  could not tell {len(by_why) - 10} more kinds of thing (see --json)")
        if rep.runtime_note:
            lines.append(f"  NOTE  browser run skipped: {rep.runtime_note}")
    lines.append(f"  {'Fails' if s['verdict'] == 'FAIL' else 'Passes'}: {s['verdict']}")
    return lines


def project_pages(root: Path) -> tuple[list[Path], list[str]]:
    data = dcstate.load(root)
    out, notes = [], []
    proto = (data.get("prototype") or {}).get("file")
    cands = []
    if proto:
        cands.append(root / proto)
    arts = data.get("artefacts") or {}
    for kind in ("prototype", "runSheet", "instantExpert", "solutionBlueprint"):
        if kind == "prototype" and proto or arts.get(kind) is False:
            continue
        if kind == "solutionBlueprint" and not (root / "02_Requirements" / "blueprint.json").is_file() \
                and not dcstate.deliverable_path(root, data, kind).is_file():
            continue   # optional: made only when the plan stage designs the build
        cands.append(dcstate.deliverable_path(root, data, kind))
    cands.append(root / dcstate.STATE_DIR / "studio" / "index.html")
    for p in sorted(root.glob("*.html")):
        cands.append(p)
    seen = set()
    for p in cands:
        key = str(p.resolve()).lower()
        if key in seen:
            continue
        seen.add(key)
        if p.is_file():
            out.append(p)
        elif p.suffix.lower() == ".html" and p.parent == root or p.name == "index.html":
            notes.append(f"not made yet: {p.name if p.name != 'index.html' else 'the Demo Studio'}")
    return out, notes


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Check motion against docs/DESIGN.md section 16.4.")
    ap.add_argument("files", nargs="*", help="HTML pages to check (default: every HTML deliverable of the project)")
    ap.add_argument("--project", help="project root (default: found from the current folder)")
    ap.add_argument("--json", action="store_true", help="print the findings as JSON")
    ap.add_argument("--no-browser", action="store_true", help="read the files only; skip the headless browser run")
    ap.add_argument("--quiet", action="store_true", help="failures and score lines only")
    ap.add_argument("--gate", action="store_true",
                    help="handover gate: fail only on what the project owns (the prototype's own screens); "
                         "findings in pages built from the plugin's templates are listed, not blocking")
    args = ap.parse_args(argv)

    notes, missing = [], []
    if args.files:
        paths = []
        for f in args.files:
            p = Path(f)
            (paths if p.is_file() else missing).append(p)
    else:
        root = Path(args.project).resolve() if args.project else dcstate.require_root()
        if not dcstate.state_path(root).is_file():
            raise SystemExit(f"Not a Demo Creator project: {root}")
        paths, notes = project_pages(root)
    use_browser = not args.no_browser
    if use_browser and not browser.find_browser():
        use_browser = False
        notes.append("no Chrome or Edge found, so reduced motion and story beats were not tested in a browser")
    reports: list[tuple[Report, dict]] = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for rep in pool.map(lambda p: safe_check(p, use_browser), paths):
            reports.append((rep, summarise(rep)))
    failed = [r for r, s in reports if s["verdict"] == "FAIL"] + missing
    project_fails = sum(s["projectFails"] for _, s in reports)
    template_fails = sum(s["templateFails"] for _, s in reports)
    gate_failed = bool(project_fails or missing)
    if args.json:
        out = {"bounds": {"minMs": MIN_MS, "maxMs": MAX_MS, "countUp": [COUNT_MIN, COUNT_MAX],
                          "hold": {"baseMs": HOLD_BASE, "perWordMs": HOLD_PER_WORD, "capMs": HOLD_CAP}},
               "pages": [], "notes": notes, "missing": [str(m) for m in missing],
               "result": "FAIL" if failed else ("PASS" if reports else "NOTHING"),
               "gate": "FAIL" if gate_failed else "PASS", "projectFails": project_fails,
               "templateFails": template_fails}
        for rep, s in reports:
            out["pages"].append({"file": str(rep.page.path), "kind": rep.page.kind, "player": rep.page.has_player(),
                                 **s, "findings": rep.findings, "undetermined": rep.undetermined,
                                 "holds": rep.holds,
                                 "timings": [{k: v for k, v in t.items() if not k.startswith("_")} for t in rep.timings],
                                 "reducedMotion": {k: v for k, v in rep.reduced.items()},
                                 "browserNote": rep.runtime_note,
                                 "browserErrors": (rep.runtime or {}).get("errors") or []})
        print(json.dumps(out, indent=1, default=str))
    else:
        print("Motion check (16.4): 120 to 900 ms (count-ups 900 to 1400 ms); reading holds 2.5 s + 0.23 s a word, "
              "up to 14 s; reduced motion respected.")
        for rep, s in reports:
            print()
            print("\n".join(plain(rep, s, args.quiet)))
        for m in missing:
            print(f"\nFAIL  not found: {m}")
        for n in notes:
            print(f"Note: {n}")
        print()
        if not reports and not missing:
            print("Result: nothing to check (no HTML deliverables yet)")
        else:
            npass = sum(1 for _, s in reports if s["verdict"] == "PASS")
            if args.gate:
                print(f"Project motion: {project_fails} failure(s) in the prototype's own screens"
                      + (f"; {len(missing)} page(s) not found" if missing else "") + ".")
                print(f"Template motion: {template_fails} failure(s) in pages built from the plugin's own templates "
                      "(For PDX player, run-sheet, Instant Expert, Solution Blueprint, Demo Studio): listed for the "
                      "handover notes, not blocking.")
                print(f"Result: {'FAIL' if gate_failed else 'PASS'}")
            else:
                print(f"Result: {'FAIL' if failed else 'PASS'} ({npass} of {len(reports) + len(missing)} pages pass)")
    if not reports and not missing:
        return 2
    if args.gate:
        return 1 if gate_failed else 0
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
