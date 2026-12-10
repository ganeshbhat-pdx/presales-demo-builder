"""Shared helpers for the For PDX briefing tools.

briefing.json lives at 04_Demo/briefing/briefing.json (docs/DESIGN.md section 10).
Narration clips live in 04_Demo/briefing/tts/ as <chapterId>-<n>.mp3 plus
<chapterId>-<n>.json, where n is the 0-based index into that chapter's "say" list.
Clips are found by chapter id and sentence index, never by line number, and each
clip records a hash of what was spoken so a changed sentence is never paired with
an old recording.
"""
from __future__ import annotations

import bisect
import difflib
import hashlib
import json
import re
from pathlib import Path

BRIEF_DIR = Path("04_Demo") / "briefing"
SCRIPT = Path("04_Demo") / "presenter-script.json"
DEFAULT_VOICE = "en-AU-NatashaNeural"
DEFAULT_RATE = "+6%"
WPM = 165
GAP, CH_GAP, MIN_SPEAK = 0.45, 0.9, 1.4      # the player's pacing (brief.js)
MIN_MINUTES = 12                              # shorter cannot carry a demo a colleague runs alone
KINDS = ("title", "bullets", "screen", "roles", "timeline", "traps", "process", "jargon", "kpi", "steps")
# Icon names brief.js draws (bullets cards and rows, kpi cards, process "who" chips).
ICONS = ("truck", "box", "user", "users", "clock", "shield", "alert", "check", "phone", "chart", "link", "doc", "pin",
         "bell", "camera", "calendar", "flag", "bolt", "search", "route", "star", "list", "monitor", "chat", "speaker",
         "arrow", "target", "lock", "building", "mail", "cog", "trend", "info")
# Lists in 02_Requirements/reqs.json a kpi "count" may name.
COUNTABLE = ("requirements", "roles", "rules", "integrations", "decisions", "areas", "workPackages", "nonFunctional")
# A new build's day, counted from the two tables in 02_Requirements/brief.md section 2 ("How the work
# is done today" and "The day with <App>"): a hand-off is a "yes" cell, a wait any Wait cell but "none".
DAY_COUNTS = ("day.today.steps", "day.today.handoffs", "day.today.waits", "day.app.steps", "day.app.handoffs", "day.app.waits")
REQS = Path("02_Requirements") / "reqs.json"
BRIEF = Path("02_Requirements") / "brief.md"
PROJECT = Path(".demo-builder") / "project.json"
MAX_BYTES = 16_000_000

_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,23}$")
_VOICE = re.compile(r"^[a-z]{2,3}-[A-Z]{2}-[A-Za-z]+Neural$")
_RATE = re.compile(r"^[+-]\d{1,3}%$")
_DASHES = re.compile("[" + "".join(map(chr, (0x2012, 0x2013, 0x2014, 0x2015))) + "]")   # figure, en, em dash, bar
_IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def briefing_dir(root: Path | str) -> Path:
    return Path(root) / BRIEF_DIR


def briefing_path(root: Path | str) -> Path:
    return briefing_dir(root) / "briefing.json"


def tts_dir(root: Path | str) -> Path:
    return briefing_dir(root) / "tts"


def shots_dir(root: Path | str) -> Path:
    return briefing_dir(root) / "shots"


def load_briefing(root: Path | str) -> dict:
    p = briefing_path(root)
    if not p.is_file():
        raise SystemExit("There is no briefing script yet (04_Demo/briefing/briefing.json). Write it first.")
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise SystemExit(f"briefing.json is not valid JSON: line {e.lineno}, column {e.colno}: {e.msg}")


def voice_of(b: dict) -> str:
    return b.get("voice") or DEFAULT_VOICE


def rate_of(b: dict) -> str:
    return b.get("rate") or DEFAULT_RATE


def clip_key(chapter_id: str, n: int) -> str:
    return f"{chapter_id}-{n}"


def sentences(b: dict) -> list[tuple[str, str, int, str]]:
    """(key, chapter id, sentence index, text) for every sentence, in order."""
    out = []
    for ch in b.get("chapters") or []:
        for n, text in enumerate(ch.get("say") or []):
            out.append((clip_key(ch["id"], n), ch["id"], n, text))
    return out


# ---------------------------------------------------------------- spoken text

def _pron_regex(pronounce: dict):
    keys = sorted((k for k in (pronounce or {}) if k and k.strip()), key=len, reverse=True)
    if not keys:
        return None
    return re.compile(r"(?<!\w)(" + "|".join(re.escape(k) for k in keys) + r")(?!\w)")


def speak(text: str, pronounce: dict) -> tuple[str, list[int]]:
    """Apply the pronunciation map to one sentence.

    Returns (spoken text, owner) where owner[i] is the index of the displayed word
    (whitespace token of `text`) that spoken word i came from. The displayed caption
    always keeps the written form; only the voice hears the respelling.
    """
    starts = [m.start() for m in re.finditer(r"\S+", text)]
    rx = _pron_regex(pronounce)
    parts: list[str] = []
    src: list[int] = []
    pos = 0
    if rx:
        for m in rx.finditer(text):
            parts.append(text[pos:m.start()])
            src.extend(range(pos, m.start()))
            rep = str(pronounce[m.group(1)])
            parts.append(rep)
            src.extend([m.start()] * len(rep))
            pos = m.end()
    parts.append(text[pos:])
    src.extend(range(pos, len(text)))
    spoken = "".join(parts)
    owner = []
    for m in re.finditer(r"\S+", spoken):
        owner.append(max(0, bisect.bisect_right(starts, src[m.start()]) - 1))
    return spoken, owner


def clip_hash(spoken: str, voice: str, rate: str) -> str:
    return hashlib.sha256(f"{voice}|{rate}|{spoken}".encode("utf-8")).hexdigest()[:16]


def _norm(s: str) -> str:
    return re.sub(r"[\W_]+", "", s.lower())


def align(text: str, spoken: str, owner: list[int], words: list, end: float) -> list[float]:
    """Start time (seconds) of every displayed word, from the voice's word boundaries.

    `words` is [[start, end, spokenText], ...]. Spoken words are matched to boundaries
    by their letters; displayed words with no match (respelt or split differently)
    are placed by interpolation on character position between their neighbours.
    """
    disp = list(re.finditer(r"\S+", text))
    n = len(disp)
    if not n:
        return []
    times: list[float | None] = [None] * n
    sp = [_norm(t) for t in spoken.split()]
    wb = [_norm(str(w[2])) for w in words]
    sm = difflib.SequenceMatcher(a=sp, b=wb, autojunk=False)
    for a, b2, size in sm.get_matching_blocks():
        for k in range(size):
            d = owner[a + k] if a + k < len(owner) else n - 1
            t = float(words[b2 + k][0])
            if times[d] is None or t < times[d]:
                times[d] = t
    first = float(words[0][0]) if words else 0.0
    last_end = float(words[-1][1]) if words else end
    pos = [m.start() for m in disp] + [len(text)]
    anchors = [(-1, first)] + [(i, t) for i, t in enumerate(times) if t is not None] + [(n, last_end)]
    if times[0] is None:
        times[0] = first
        anchors[0] = (0, first)
    for i in range(n):
        if times[i] is not None:
            continue
        lo = max((a for a in anchors if a[0] < i), key=lambda a: a[0])
        hi = min((a for a in anchors if a[0] > i), key=lambda a: a[0])
        p_lo = pos[max(lo[0], 0)]
        p_hi = pos[min(hi[0], n)]
        frac = (pos[i] - p_lo) / (p_hi - p_lo) if p_hi > p_lo else 0.0
        times[i] = lo[1] + (hi[1] - lo[1]) * frac
    out: list[float] = []
    for t in times:
        out.append(round(max(t, out[-1] if out else 0.0), 3))
    return out


# ---------------------------------------------------------------- MP3 length

_BITRATES = {
    1: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320],   # MPEG-1 layer III
    2: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],      # MPEG-2 and 2.5 layer III
}
_RATES = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000]}


def mp3_duration(data: bytes) -> float:
    """Seconds of audio in an MP3 (layer III), by walking its frames. No extra packages."""
    i, n, secs = 0, len(data), 0.0
    if data[:3] == b"ID3" and n >= 10:
        i = 10 + (((data[6] & 0x7F) << 21) | ((data[7] & 0x7F) << 14) | ((data[8] & 0x7F) << 7) | (data[9] & 0x7F))
    while i + 4 <= n:
        h0, h1, h2 = data[i], data[i + 1], data[i + 2]
        if h0 != 0xFF or (h1 & 0xE0) != 0xE0:
            i += 1
            continue
        ver, layer = (h1 >> 3) & 3, (h1 >> 1) & 3
        bri, sri, pad = (h2 >> 4) & 15, (h2 >> 2) & 3, (h2 >> 1) & 1
        if ver == 1 or layer != 1 or bri in (0, 15) or sri == 3:
            i += 1
            continue
        sr = _RATES[ver][sri]
        br = _BITRATES[1 if ver == 3 else 2][bri] * 1000
        size = (144 if ver == 3 else 72) * br // sr + pad
        if size <= 4:
            i += 1
            continue
        secs += (1152 if ver == 3 else 576) / sr
        i += size
    return round(secs, 3)


# ---------------------------------------------------------------- checks

def private_names(root: Path | str) -> list[str]:
    p = Path(root) / ".demo-builder" / "private-names.txt"
    if not p.is_file():
        return []
    names = []
    for line in p.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            names.append(s)
    return names


def _strings(o, where: str):
    if isinstance(o, str):
        yield where, o
    elif isinstance(o, dict):
        for k, v in o.items():
            if k == "image" and isinstance(v, str) and v.startswith("data:"):
                continue
            yield from _strings(v, f"{where}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _strings(v, f"{where}[{i}]")


def _items_at(items, n_say: int, where: str, errors: list):
    for i, it in enumerate(items):
        if isinstance(it, dict) and "at" in it:
            at = it["at"]
            if not isinstance(at, int) or isinstance(at, bool) or at < 0 or at >= n_say:
                errors.append(f"{where}[{i}].at must be a sentence number from 0 to {n_say - 1}")
        if isinstance(it, dict) and "until" in it:
            u, at = it["until"], it.get("at", 0)
            if not isinstance(u, int) or isinstance(u, bool) or u >= n_say or (isinstance(at, int) and u < at):
                errors.append(f"{where}[{i}].until must be a sentence number from its 'at' to {n_say - 1}")


def parse_count(spec) -> tuple[str, list[tuple[str, str]]] | None:
    """'requirements', 'requirements.class=new' or 'decisions.answer=null&phase=1' as (list, [(field, value)]);
    a new build's 'day.today.steps' (and the other DAY_COUNTS) as ("day", [(which, "")])."""
    if not isinstance(spec, str) or not spec.strip():
        return None
    if spec.strip() in DAY_COUNTS:
        return "day", [(spec.strip(), "")]
    name, _dot, rest = spec.strip().partition(".")
    if name not in COUNTABLE:
        return None
    conds = []
    for part in [x for x in rest.split("&") if x]:
        field, eq, value = part.partition("=")
        if not eq or not field.strip():
            return None
        conds.append((field.strip(), value.strip()))
    return name, conds


def load_reqs(root: Path | str) -> dict | None:
    p = Path(root) / REQS
    if not p.is_file():
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def count_of(reqs: dict, spec: str) -> int:
    """How many entries of a reqs.json list match a count spec (see parse_count)."""
    name, conds = parse_count(spec)
    rows = reqs.get(name) or []

    def match(row) -> bool:
        for field, value in conds:
            v = row.get(field) if isinstance(row, dict) else None
            if value == "null":
                if v is not None:
                    return False
            elif str(v).lower() != value.lower():
                return False
        return True
    return sum(1 for r in rows if match(r))


# ---------------------------------------------------------------- the project, and a new build's day

def project_info(root: Path | str | None) -> dict:
    """.demo-builder/project.json, or {} when it cannot be read."""
    if root is None:
        return {}
    pth = Path(root) / PROJECT
    try:
        with open(pth, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def is_new_build(root: Path | str | None) -> bool:
    return project_info(root).get("projectType") == "new-build"


def _table(lines: list[str]) -> list[dict]:
    """A markdown table (header, rule, rows) as a list of {header: cell}."""
    rows = [ln.strip() for ln in lines if ln.strip().startswith("|")]
    if len(rows) < 2:
        return []
    cells = lambda r: [c.strip().strip("`").strip() for c in r.strip().strip("|").split("|")]   # noqa: E731
    head = cells(rows[0])
    return [dict(zip(head, cells(r))) for r in rows[2:]]


def _section(text: str, title_rx: str) -> list[str]:
    m = re.search(r"^###\s+" + title_rx + r"\s*$", text, re.M | re.I)
    if not m:
        return []
    rest = text[m.end():]
    end = re.search(r"^#{2,3}\s", rest, re.M)
    return (rest[:end.start()] if end else rest).splitlines()


def day_tables(root: Path | str | None) -> dict | None:
    """A new build's day from 02_Requirements/brief.md section 2, as the plan stage wrote it:
    {"today": [rows], "app": [rows], "appName", "line": {"today": (steps, hand-offs, waits), "app": (...)} or None}.
    Each row: {"step", "who", "handoff" (bool), "wait" (text or ""), "wrong", "basis", "scene"}. None without the tables."""
    if root is None:
        return None
    pth = Path(root) / BRIEF
    if not pth.is_file():
        return None
    text = pth.read_text(encoding="utf-8")
    today = _table(_section(text, r"How the work is done today"))
    app_m = re.search(r"^###\s+The day with\s+(.+?)\s*$", text, re.M | re.I)
    app = _table(_section(text, r"The day with\s+.+?")) if app_m else []
    if not today or not app:
        return None

    def norm(rows: list[dict], first: str) -> list[dict]:
        out = []
        for r in rows:
            step = next((v for k, v in r.items() if k.lower().startswith(first)), "")
            wait = (r.get("Wait") or "").strip()
            out.append({"step": step, "who": r.get("Who", ""), "handoff": (r.get("Hand-off") or "").strip().lower() == "yes",
                        "wait": "" if wait.lower() in ("", "none") else wait, "wrong": r.get("What goes wrong", ""),
                        "basis": r.get("Basis", ""), "scene": r.get("Scene", "")})
        return out
    out = {"today": norm(today, "step today"), "app": norm(app, "step with"), "appName": app_m.group(1).strip(), "line": None}
    m = re.search(r"\*\*Before and after:\*\*\s*today\s+(\d+)\s+steps?,\s*(\d+)\s+hand-offs?\s+and\s+(\d+)\s+waits?;\s*with\s+.+?\s+(\d+)\s+steps?,\s*(\d+)\s+hand-offs?\s+and\s+(\d+)\s+waits?",
                  text, re.I)
    if m:
        v = [int(x) for x in m.groups()]
        out["line"] = {"today": tuple(v[:3]), "app": tuple(v[3:])}
    return out


def tally(rows: list[dict]) -> tuple[int, int, int]:
    """(steps, hand-offs, waits) of a day: a hand-off is True, a wait any text but "none"."""
    waits = sum(1 for r in rows if str(r.get("wait") or "").strip() and str(r.get("wait")).strip().lower() != "none")
    return len(rows), sum(1 for r in rows if r.get("handoff") is True), waits


def day_count(root: Path | str | None, spec: str) -> int | None:
    t = day_tables(root)
    if not t:
        return None
    _day, side, what = spec.split(".")
    v = tally(t["today" if side == "today" else "app"])
    return v[("steps", "handoffs", "waits").index(what)]


def day_chapters(b: dict) -> list[dict]:
    """Chapters whose picture is a new build's day (a process with "today" and "withApp")."""
    out = []
    for c in b.get("chapters") or []:
        v = c.get("visual") if isinstance(c, dict) else None
        d = v.get("data") if isinstance(v, dict) else None
        if isinstance(v, dict) and v.get("kind") == "process" and isinstance(d, dict) and isinstance(d.get("today"), dict) and isinstance(d.get("withApp"), dict):
            out.append(c)
    return out


_CLASS_RX = re.compile(r"\b(kept|fixed)\b", re.I)
_NEGATED_RX = re.compile(r"\b(never|not|no|nothing|without)\b(\W+\w+){0,6}\W+$", re.I)


def class_words(b: dict) -> list[str]:
    """Where a new build's briefing uses kept or fixed as a requirement class: a count of kept or fixed,
    a picture label that is the class, or narration that classes something as kept or fixed (a line
    that says never to call anything kept or fixed is fine)."""
    out = []
    for c in b.get("chapters") or []:
        if not isinstance(c, dict):
            continue
        cid = c.get("id", "?")
        for si, s in enumerate(c.get("say") or []):
            for m in _CLASS_RX.finditer(str(s)):
                if not _NEGATED_RX.search(str(s)[:m.start()]):
                    out.append(f"chapter {cid} sentence {si} calls something {m.group(1).lower()} (\"{str(s)[:60]}\")")
                    break
        for where, txt in _strings((c.get("visual") or {}).get("data") or {}, f"chapter {cid} picture"):
            if where.endswith((".count", ".of")) and re.search(r"class=(kept|fixed)", txt, re.I):
                out.append(f"{where} counts the class {txt.split('=')[-1]}")
            elif _CLASS_RX.fullmatch(txt.strip().rstrip(".:")) or re.match(r"^(kept|fixed)\b[\s:,]", txt.strip(), re.I):
                out.append(f"{where} labels something \"{txt.strip()[:40]}\"")
    return out


def new_build_problems(b: dict, root: Path | str | None) -> list[str]:
    """What stops a new build's briefing: kept or fixed used as a class, no day chapter, or a day chapter
    whose steps, hand-offs and waits differ from the brief (the same day the prototype's opening tells)."""
    if not is_new_build(root):
        return []
    out = [f"a new build has no kept or fixed: {w}" for w in class_words(b)]
    t = day_tables(root)
    days = day_chapters(b)
    if t and not days:
        out.append("a new build needs the chapter \"Their day today, and with <App>\": a process picture with \"today\" and "
                   "\"withApp\" steps, copied from the two tables in 02_Requirements/brief.md section 2")
    for c in days:
        d = c["visual"]["data"]
        got = {"today": tally([x for x in d["today"].get("steps") or [] if isinstance(x, dict)]),
               "app": tally([x for x in d["withApp"].get("steps") or [] if isinstance(x, dict)])}
        want = {}
        if t:
            want = {"today": tally(t["today"]), "app": tally(t["app"])}
            if t.get("line") and t["line"] != want:
                out.append(f"brief.md's Before and after line says today {t['line']['today']} and with the app {t['line']['app']}, "
                           f"but its tables count {want['today']} and {want['app']} (steps, hand-offs, waits)")
            want = t.get("line") or want
        for side, name in (("today", "the day today"), ("app", "the day with the app")):
            if want and got[side] != tuple(want[side]):
                s, h, w = want[side]
                out.append(f"chapter {c.get('id')} shows {name} as {got[side][0]} steps, {got[side][1]} hand-offs and {got[side][2]} waits; "
                           f"the brief (and the prototype's opening) has {s}, {h} and {w}")
    return out


def _check_icon(item, where: str, warnings: list) -> None:
    if isinstance(item, dict) and item.get("icon") and item["icon"] not in ICONS:
        warnings.append(f"{where}.icon '{item['icon']}' is not one the player draws; use one of: {', '.join(ICONS)}")


def _check_kpis(items: list, where: str, root, errors: list) -> None:
    """Every number shown must be counted from the data, carry its source, or say it is illustrative."""
    reqs = load_reqs(root) if root is not None else None
    for i, it in enumerate(items):
        w = f"{where}[{i}]"
        if not isinstance(it, dict):
            errors.append(f"{w} must be an object")
            continue
        if not it.get("label"):
            errors.append(f"{w} needs a 'label'")
        has_count = "count" in it
        if has_count:
            pc_ = parse_count(it["count"])
            if pc_ is None:
                errors.append(f"{w}.count '{it['count']}' must name a reqs.json list ({', '.join(COUNTABLE)}), "
                              "optionally filtered, for example 'requirements.class=new', or a new build's day "
                              f"({', '.join(DAY_COUNTS)})")
            elif pc_[0] == "day":
                if root is not None and day_tables(root) is None:
                    errors.append(f"{w}.count '{it['count']}' needs the two day tables in 02_Requirements/brief.md section 2")
            elif root is not None and reqs is None:
                errors.append(f"{w}.count needs 02_Requirements/reqs.json, which was not found")
            if "value" in it:
                errors.append(f"{w} has both 'count' and 'value'; a counted number is never typed by hand")
        elif not isinstance(it.get("value"), (int, float)) or isinstance(it.get("value"), bool):
            errors.append(f"{w}.value must be a number (or use 'count' to count it from reqs.json)")
        if not has_count and not it.get("source") and it.get("illustrative") is not True:
            errors.append(f"{w} shows a number with no 'source' and is not marked as illustrative (\"illustrative\": true)")
        if "bar" in it and not (isinstance(it["bar"], (int, float)) and not isinstance(it["bar"], bool) and 0 <= it["bar"] <= 1):
            errors.append(f"{w}.bar must be a fraction from 0 to 1")
        if "of" in it and (parse_count(it["of"]) is None or parse_count(it["of"])[0] == "day"):
            errors.append(f"{w}.of '{it['of']}' must be a count spec like 'requirements'")
        if "spark" in it and not (isinstance(it["spark"], list) and len(it["spark"]) >= 2
                                  and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in it["spark"])):
            errors.append(f"{w}.spark must be a list of two or more numbers")


def _check_shot(d: dict, where: str, root, errors: list) -> None:
    """A 'hash' deep link and an 'image' ("auto" to capture that hash, or a file) on a screen or a steps picture."""
    h, img = d.get("hash"), d.get("image")
    if "device" in d and d["device"] not in ("desktop", "phone"):
        errors.append(f"{where}.device must be \"desktop\" (1440 x 900, the default) or \"phone\" (390 x 844)")
    if h and not str(h).startswith("#"):
        errors.append(f"{where}.hash must start with #")
    if img == "auto" and not h:
        errors.append(f"{where}: image 'auto' needs a 'hash' to capture")
    if img and img != "auto" and not str(img).startswith("data:") and root is not None:
        if not (Path(root) / img).is_file():
            errors.append(f"{where}: image file not found: {img}")
        elif Path(img).suffix.lower() not in _IMAGE_TYPES:
            errors.append(f"{where}: image must be PNG, JPEG or WebP")


def _check_steps(d: dict, items: list, where: str, root, errors: list) -> None:
    """A demo part: each step says what to click ('do') and may quote the script ('say'), open its
    scene ('hash'), carry its own captured screen ('image': "auto") and light an element on the
    screen it is shown on ('pin', a CSS selector measured at capture)."""
    _check_shot(d, where, root, errors)
    for i, it in enumerate(items):
        w = f"{where}.items[{i}]"
        if not isinstance(it, dict):
            errors.append(f"{w} must be an object with 'do' (what to click)")
            continue
        if not isinstance(it.get("do"), str) or not it["do"].strip():
            errors.append(f"{w} needs 'do': what to click or point at, in a few words")
        for k in ("say", "title"):
            if k in it and (not isinstance(it[k], str) or not it[k].strip()):
                errors.append(f"{w}.{k} must be text")
        _check_shot(it, w, root, errors)
        pin = it.get("pin")
        if pin is not None:
            if not isinstance(pin, str) or not pin.strip():
                errors.append(f"{w}.pin must be a CSS selector, for example '.board .lane'")
            elif it.get("image") != "auto" and d.get("image") != "auto":
                errors.append(f"{w}.pin needs a captured screen: give the step (or the picture) a 'hash' and \"image\": \"auto\"")


def norm_link(h) -> str:
    """A deep link without its screenshot and story switches, its parameters sorted, for comparing."""
    s = str(h or "").strip()
    path, _q, query = s.partition("?")
    keep = sorted(p for p in query.split("&") if p and p.split("=")[0] not in ("shot", "story"))
    return path + ("?" + "&".join(keep) if keep else "")


def links_in(o) -> set:
    out = set()
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "hash" and isinstance(v, str):
                out.add(norm_link(v))
            else:
                out |= links_in(v)
    elif isinstance(o, list):
        for v in o:
            out |= links_in(v)
    return out


def load_script(root: Path | str) -> dict | None:
    p = Path(root) / SCRIPT
    if not p.is_file():
        return None
    try:
        with open(p, encoding="utf-8") as f:
            s = json.load(f)
        return s if isinstance(s, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def running_seconds(b: dict, root: Path | str | None = None) -> float:
    """The briefing's running time at 1x, paced like the player: a current recording's own length
    where there is one, otherwise the caption pace (about 165 words a minute)."""
    voice, rate, pron = voice_of(b), rate_of(b), b.get("pronounce") or {}
    tdir = tts_dir(root) if root is not None else None
    secs = 0.0
    for ch in b.get("chapters") or []:
        for n, s in enumerate(ch.get("say") or []):
            dur = None
            if tdir is not None:
                meta = tdir / f"{clip_key(ch.get('id', ''), n)}.json"
                if meta.is_file() and (tdir / f"{clip_key(ch.get('id', ''), n)}.mp3").is_file():
                    try:
                        m = json.loads(meta.read_text(encoding="utf-8"))
                        if m.get("text") == s and m.get("hash") == clip_hash(speak(s, pron)[0], voice, rate):
                            dur = float(m.get("dur") or 0) or None
                    except (OSError, ValueError, json.JSONDecodeError):
                        dur = None
            secs += (dur if dur else max(MIN_SPEAK, len(str(s).split()) * 60 / WPM)) + GAP
        secs += CH_GAP
    return secs


def readiness_detail(b: dict, root: Path | str | None) -> dict:
    """What stops a briefing being good enough to run the demo from:
    {"minutes": float, "short": message or None, "parts": [message per part without a chapter],
    "notes": [...], "newBuild": [...]}. Short means under MIN_MINUTES. A part of 04_Demo/presenter-script.json is
    covered by a chapter that names it ("part": "p2"), or by one whose deep links include every
    link of that part's steps."""
    out = {"minutes": running_seconds(b, root) / 60, "short": None, "parts": [], "notes": [], "newBuild": new_build_problems(b, root)}
    if out["minutes"] < MIN_MINUTES:
        out["short"] = (f"the briefing runs {int(out['minutes'] * 10) / 10:.1f} minutes; a colleague needs at least {MIN_MINUTES} (aim for 12 to 20) "
                        "to run the demo from it. Give every demo part its own steps chapter that says what to click and what to say")
    chapters = [c for c in b.get("chapters") or [] if isinstance(c, dict)]
    script = load_script(root) if root is not None else None
    if script is None:
        if root is not None:
            out["notes"].append("there is no 04_Demo/presenter-script.json yet, so the demo chapters were not matched to its parts")
        return out
    parts = [p for p in script.get("parts") or [] if isinstance(p, dict) and p.get("id")]
    ids = {str(p["id"]) for p in parts}
    for c in chapters:
        if isinstance(c.get("part"), str) and c["part"] not in ids:
            out["parts"].append(f"chapter {c.get('id')} names part {c['part']!r}, which the presenter script does not have "
                                f"({', '.join(sorted(ids))})")
    for p in parts:
        pid = str(p["id"])
        want = {norm_link(s.get("at")) for s in p.get("steps") or [] if isinstance(s, dict) and s.get("at")}
        named = any(c.get("part") == pid for c in chapters)
        linked = bool(want) and any(want <= links_in(c.get("visual")) for c in chapters)
        if not (named or linked):
            out["parts"].append(f"demo part {pid} ({p.get('title') or 'untitled'}) has no chapter: add a steps chapter with "
                                f"\"part\": \"{pid}\" that walks its steps")
    return out


def readiness(b: dict, root: Path | str | None) -> tuple[list[str], list[str]]:
    """(failures, notes) from readiness_detail, for the tools that refuse an unready briefing."""
    d = readiness_detail(b, root)
    return ([d["short"]] if d["short"] else []) + d["parts"] + d["newBuild"], d["notes"]


def validate(b: dict, root: Path | str | None = None) -> tuple[list[str], list[str]]:
    """(errors, warnings) for a briefing.json. Errors block TTS and embedding."""
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(b, dict):
        return ["briefing.json must hold one object"], warnings
    if not isinstance(b.get("title"), str) or not b["title"].strip():
        errors.append("title is missing")
    if "voice" in b and not _VOICE.match(str(b["voice"])):
        errors.append(f"voice '{b['voice']}' does not look like a neural voice name such as {DEFAULT_VOICE}")
    if "rate" in b and not _RATE.match(str(b["rate"])):
        errors.append(f"rate '{b['rate']}' must look like +6% or -5%")
    pron = b.get("pronounce", {})
    if not isinstance(pron, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in pron.items()):
        errors.append("pronounce must map written words to how they are said, both as text")
    chapters = b.get("chapters")
    if not isinstance(chapters, list) or not chapters:
        errors.append("chapters is missing or empty")
        chapters = []
    seen = set()
    total_words = 0
    for ci, ch in enumerate(chapters):
        w = f"chapters[{ci}]"
        if not isinstance(ch, dict):
            errors.append(f"{w} must be an object")
            continue
        cid = ch.get("id")
        if not isinstance(cid, str) or not _ID.match(cid):
            errors.append(f"{w}.id must be short letters and digits, starting with a letter (for example c01)")
        elif cid in seen:
            errors.append(f"{w}.id '{cid}' is used twice")
        else:
            seen.add(cid)
            w = f"chapter {cid}"
        if not isinstance(ch.get("title"), str) or not ch["title"].strip():
            errors.append(f"{w} has no title")
        say = ch.get("say")
        if not isinstance(say, list) or not say or not all(isinstance(s, str) and s.strip() for s in say):
            errors.append(f"{w}.say must be a list of one or more sentences")
            say = []
        for si, s in enumerate(say):
            nw = len(s.split())
            total_words += nw
            if nw > 40:
                warnings.append(f"{w} sentence {si} has {nw} words; under 30 reads and sounds better")
        if "part" in ch and (not isinstance(ch["part"], str) or not ch["part"].strip()):
            errors.append(f"{w}.part must be the id of a presenter-script part, for example \"p2\"")
        vis = ch.get("visual")
        if vis is None:
            continue
        if not isinstance(vis, dict) or vis.get("kind") not in KINDS:
            errors.append(f"{w}.visual.kind must be one of: {', '.join(KINDS)}")
            continue
        data = vis.get("data") or {}
        if not isinstance(data, dict):
            errors.append(f"{w}.visual.data must be an object")
            continue
        kind, n_say = vis["kind"], max(1, len(say))
        key = {"bullets": "items", "timeline": "items", "traps": "items", "roles": "roles",
               "process": "steps", "jargon": "terms", "kpi": "items", "steps": "items"}.get(kind)
        if kind == "process" and ("today" in data or "withApp" in data):
            key = None
            for lane in ("today", "withApp"):
                lw = f"{w}.visual.data.{lane}"
                ln = data.get(lane)
                steps = ln.get("steps") if isinstance(ln, dict) else None
                if not isinstance(steps, list) or not steps:
                    errors.append(f"{lw}.steps must be a non-empty list: a new build's day needs \"today\" and \"withApp\", each with its steps")
                    continue
                _items_at(steps, n_say, f"{lw}.steps", errors)
                for si, st in enumerate(steps):
                    sw = f"{lw}.steps[{si}]"
                    if not isinstance(st, dict) or not st.get("title"):
                        errors.append(f"{sw} needs a 'title'")
                        continue
                    if "handoff" in st and not isinstance(st["handoff"], bool):
                        errors.append(f"{sw}.handoff must be true or false")
                    if "wait" in st and st["wait"] is not None and not isinstance(st["wait"], str):
                        errors.append(f"{sw}.wait must be text (what the work waits for), or left out")
                    if st.get("hash") and not str(st["hash"]).startswith("#"):
                        errors.append(f"{sw}.hash must start with #")
                    _check_icon(st, sw, warnings)
                if len(steps) > 10:
                    warnings.append(f"{lw} has {len(steps)} steps; more than 10 gets small on screen")
        if key:
            items = data.get(key)
            if not isinstance(items, list) or not items:
                errors.append(f"{w}.visual.data.{key} must be a non-empty list for a {kind} visual")
            else:
                _items_at(items, n_say, f"{w}.visual.data.{key}", errors)
                if kind == "traps" and not all(isinstance(it, dict) and it.get("if") and it.get("then") for it in items):
                    errors.append(f"{w}.visual.data.items: every trap needs 'if' and 'then'")
                if kind == "timeline" and not all(isinstance(it, dict) and it.get("title") for it in items):
                    errors.append(f"{w}.visual.data.items: every timeline step needs a 'title'")
                if kind == "roles" and not all(isinstance(it, dict) and it.get("name") for it in items):
                    errors.append(f"{w}.visual.data.roles: every role needs a 'name'")
                if kind == "process" and not all(isinstance(it, dict) and it.get("title") for it in items):
                    errors.append(f"{w}.visual.data.steps: every step needs a 'title'")
                if kind == "jargon" and not all(isinstance(it, dict) and it.get("term") and it.get("means") for it in items):
                    errors.append(f"{w}.visual.data.terms: every term needs 'term' and 'means'")
                if kind == "kpi":
                    _check_kpis(items, f"{w}.visual.data.items", root, errors)
                if kind == "steps":
                    _check_steps(data, items, f"{w}.visual.data", root, errors)
                for ii, it in enumerate(items):
                    _check_icon(it, f"{w}.visual.data.{key}[{ii}]", warnings)
                    h = it.get("hash") if isinstance(it, dict) else None
                    if h and not str(h).startswith("#"):
                        errors.append(f"{w}.visual.data.{key}[{ii}].hash must start with #")
                limit = {"process": 10, "steps": 6}.get(kind, 8)
                phone = {"kpi": 5, "jargon": 6, "process": 6}.get(kind)
                if len(items) > limit:
                    warnings.append(f"{w} shows {len(items)} items; more than {limit} gets small on screen")
                elif phone and len(items) > phone:
                    warnings.append(f"{w} shows {len(items)} {kind} items; on a phone more than {phone} drops under 9 px, so split it")
        if kind == "process" and data.get("branch") is not None:
            br = data["branch"]
            steps = data.get("steps") if isinstance(data.get("steps"), list) else []
            frm = br.get("from", 0) if isinstance(br, dict) else None
            if not isinstance(br, dict) or not br.get("title"):
                errors.append(f"{w}.visual.data.branch needs a 'title'")
            elif not isinstance(frm, int) or isinstance(frm, bool) or not 0 <= frm < max(1, len(steps)):
                errors.append(f"{w}.visual.data.branch.from must be a step number from 0 to {max(0, len(steps) - 1)}")
            else:
                _items_at([br], n_say, f"{w}.visual.data.branch", errors)
                if br.get("hash") and not str(br["hash"]).startswith("#"):
                    errors.append(f"{w}.visual.data.branch.hash must start with #")
                if len(steps) > 6:
                    warnings.append(f"{w}: a branch shows only on a process of 6 steps or fewer, so it is left out")
        if kind == "screen":
            h = data.get("hash")
            img = data.get("image")
            if not h and not img:
                errors.append(f"{w}: a screen visual needs a 'hash' (deep link) or an 'image'")
            _check_shot(data, f"{w}.visual.data", root, errors)
            _items_at(data.get("pins") or [], n_say, f"{w}.visual.data.pins", errors)
            for pi, pin in enumerate(data.get("pins") or []):
                pw = f"{w}.visual.data.pins[{pi}]"
                if not isinstance(pin, dict) or not pin.get("label"):
                    errors.append(f"{pw} needs a 'label'")
                    continue
                has_xy = all(isinstance(pin.get(k), (int, float)) and not isinstance(pin.get(k), bool) for k in ("x", "y"))
                sel = pin.get("selector")
                if sel is not None and (not isinstance(sel, str) or not sel.strip()):
                    errors.append(f"{pw}.selector must be a CSS selector, for example '.board .lane'")
                elif not sel and not has_xy:
                    errors.append(f"{pw} needs a 'selector' (measured when the picture is captured) or 'x' and 'y' in per cent")
                elif sel and img != "auto" and not has_xy:
                    errors.append(f"{pw}: a selector is measured only on an 'auto' picture; give 'x' and 'y' for this one")
    if "rehearse" in b and b["rehearse"] not in seen:
        errors.append("rehearse must be the id of a chapter (where 'Rehearse the demo chapters' starts)")
    for where, s in _strings(b, "briefing"):
        if _DASHES.search(s):
            errors.append(f"{where} contains an em or en dash; use a hyphen, a comma or two sentences")
    if root is not None:
        names = private_names(root)
        if names:
            for where, s in _strings(b, "briefing"):
                for li, name in enumerate(names, 1):
                    if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", s, re.I):
                        errors.append(f"{where} names a real person (line {li} of the private names list); describe them by role")
    if total_words:
        mins = estimate_minutes(b)
        if mins > 25:
            warnings.append(f"about {mins:.0f} minutes of narration; aim for 12 to 20")
    return errors, warnings


def estimate_minutes(b: dict, root: Path | str | None = None) -> float:
    """Running time at 1x, paced like the player (brief.js); with a project root, current
    recordings count at their own length."""
    return running_seconds(b, root) / 60


def minutes_text(mins: float) -> str:
    if mins < 1:
        return "under a minute"
    m = round(mins)
    return f"about {m} minute" + ("" if m == 1 else "s")


def image_data_uri(path: Path) -> str:
    import base64
    mime = _IMAGE_TYPES.get(path.suffix.lower(), "application/octet-stream")
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")
