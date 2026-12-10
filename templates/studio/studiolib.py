"""What the Demo Studio and the chat cards know about a project, read from the project's own files.

Shared by build_studio.py and card.py. Every reader returns None (or an empty list) when its data
does not exist yet, so a section can show an invitation instead. A file that exists but cannot be
read (bad JSON, say) is reported in model["warnings"] and treated as missing; nothing is invented.

Sources (docs/DESIGN.md and docs/DESIGN-v2.md):
  .demo-builder/project.json, feedback.md, log.md        header (engagement chip), stages, feedback, activity
  02_Requirements/counts.json, reqs.json, plan.md, brief.md   metrics, map, decisions, journeys, personas
  01_Research/palette.json, research.md                   swatches and verdicts, highlights
  01_Research/board.json + board.jsonl                    the research wall (live while research runs)
  04_Demo/expert/expert.json + the Instant Expert file    the pack and its readiness score
  02_Requirements/blueprint.json + qa/blueprint-1440.png  the Solution Blueprint (how we would build it)
  03_Prototype/qa/hashes.json + matrix/<WxH>/*.png        prototype gallery (deep links)
  05_BRD/qa/page-NN.png                                   BRD page thumbnails
  the deliverables at the project root                    Open links and freshness
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import hashlib
import html
import json
import os
import re
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote, parse_qs

TOOLS = Path(__file__).resolve().parents[1]          # the _tools (or templates) folder
HERE = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
from common import dcstate  # noqa: E402

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DASHES = re.compile("[\u2012\u2013\u2014\u2015\u2212]")

# What each stage does, in a salesperson's words (dc.py NEXT_TEXT wins when it has the stage).
NEXT_TEXT = {
    "setup": "I get this folder and the helper tools ready.",
    "intake": "I read the customer's files.",
    "research": "I research the customer, their brand and their users.",
    "expert": "I build your Instant Expert pack: their industry, words and processes.",
    "plan": "I plan what the prototype shows, then ask you to approve the direction.",
    "prototype": "I build the clickable prototype, then ask you to look at it.",
    "verify": "I test every screen at common screen sizes and fix what turns up.",
    "script": "I write the demo script and the presenter run-sheet for you to review.",
    "briefing": "I make the narrated For PDX briefing for the PhoenixDX team.",
    "brd": "I freeze the prototype (once you confirm), take screenshots and write the BRD.",
    "sizing": "I build the sizing workbook for the architects.",
    "handover": "I run the final checks and open every deliverable for a last look.",
}

# (kind, artefact toggle, stage, label, file type, audience note)
DELIVERABLES = [
    ("prototype", "prototype", "prototype", "Prototype", "HTML", "Safe to show the customer"),
    ("demoScript", "demoScript", "script", "Demo script", "Markdown", "For you"),
    ("runSheet", "runSheet", "script", "Presenter run-sheet", "HTML", "For you, on a second screen"),
    ("instantExpert", "instantExpert", "expert", "Instant Expert", "HTML", "Internal preparation"),
    # No toggle: made inside the plan stage once the direction is approved (DESIGN.md 17.1).
    ("solutionBlueprint", None, "plan", "Solution Blueprint", "HTML", "Internal: how we would build it"),
    ("brd", "brd", "brd", "Business Requirements Document", "PDF", "For the customer"),
    ("sizingWorkbook", "sizingWorkbook", "sizing", "Sizing workbook", "Excel", "For the architects"),
]
CLASSES = ("kept", "fixed", "new")
# What each stage makes, in three or four words (the timeline shows it before the stage starts).
STAGE_MAKES = {
    "setup": "Folder and helpers", "intake": "Reads the customer's files", "research": "Brand, users and industry",
    "expert": "Their world, words and processes", "plan": "What the demo shows", "prototype": "The clickable prototype",
    "verify": "Every screen, every size", "script": "Script and run-sheet", "briefing": "Narrated, for the PDX team",
    "brd": "The requirements document", "sizing": "The sizing workbook", "handover": "Final checks and handover",
}
STATUS_WORD = {"done": "Done", "doing": "In progress", "todo": "To do", "skipped": "Not chosen",
               "blocked": "Waiting on you"}


# ---------------------------------------------------------------- files

def xp(p) -> Path:
    """Windows refuses paths over 260 characters unless they carry the extended prefix."""
    s = str(Path(p).absolute())
    pre = chr(92) * 2 + "?" + chr(92)
    if os.name == "nt" and len(s) > 240 and not s.startswith(pre):
        return Path(pre + s)
    return Path(p)


def mtime(p) -> float | None:
    try:
        return xp(p).stat().st_mtime
    except OSError:
        return None


def size(p) -> int | None:
    try:
        return xp(p).stat().st_size
    except OSError:
        return None


def is_file(p) -> bool:
    try:
        return xp(p).is_file()
    except OSError:
        return False


def read_text(p) -> str | None:
    try:
        return xp(p).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def read_json(p, warnings: list, label: str | None = None,
              then: str = "its section shows as not ready"):
    text = read_text(p)
    if text is None:
        return None
    try:
        return json.loads(text.lstrip("\ufeff"))
    except json.JSONDecodeError as e:
        warnings.append(f"{label or Path(p).name} could not be read (line {e.lineno}: {e.msg}); {then}.")
        return None


def rel_href(from_dir: Path, target: Path) -> str:
    """Relative URL of `target` as seen from a page in `from_dir` (each path segment URL-encoded)."""
    try:
        rel = Path(os.path.relpath(Path(target).absolute(), Path(from_dir).absolute())).as_posix()
    except ValueError:  # another drive on Windows: no relative path exists
        return Path(target).absolute().as_uri()
    return "/".join(p if p == ".." else quote(p) for p in rel.split("/"))


def file_href(p: Path) -> str:
    return Path(p).absolute().as_uri()


# ---------------------------------------------------------------- text

def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def clean(s) -> str:
    """No em or en dashes on screen, ever (they become hyphens), and single spaces."""
    return " ".join(DASHES.sub("-", "" if s is None else str(s)).split())


def fmt_date(d) -> str:
    return f"{d.day:02d} {MONTHS[d.month - 1]} {d.year}"


def fmt_long_date(d) -> str:
    return f"{DAYS[d.weekday()]} {fmt_date(d)}"


def fmt_time(d: datetime) -> str:
    hour = d.hour % 12 or 12
    return f"{hour}:{d.minute:02d} {'am' if d.hour < 12 else 'pm'}"


def fmt_when(ts: float | datetime | None, today: date | None = None, short: bool = False) -> str:
    """'today, 6:31 pm', 'yesterday, 9:05 am', '06 October 2026, 4:10 pm' ('06 October, 4:10 pm' when short)."""
    if ts is None:
        return ""
    d = ts if isinstance(ts, datetime) else datetime.fromtimestamp(ts)
    if d.tzinfo is not None:
        d = d.astimezone().replace(tzinfo=None)
    today = today or date.today()
    if d.date() == today:
        return f"today, {fmt_time(d)}"
    if (today - d.date()).days == 1:
        return f"yesterday, {fmt_time(d)}"
    if short and d.year == today.year:
        return f"{d.day:02d} {MONTHS[d.month - 1]}, {fmt_time(d)}"
    return f"{fmt_date(d)}, {fmt_time(d)}"


def parse_iso(text) -> datetime | None:
    if not text:
        return None
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None


def fmt_size(n: int | None) -> str:
    if n is None:
        return ""
    if n < 1024:
        return f"{n} bytes"
    if n < 1024 * 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n / 1024 / 1024:.1f} MB"


def initials(name: str) -> str:
    parts = [p for p in re.split(r"[\s_-]+", clean(name)) if p and p[0].isalnum()]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


# ---------------------------------------------------------------- readers

def stages_view(data: dict) -> tuple[list[dict], dict | None]:
    out = []
    current = None
    for i, s in enumerate(dcstate.STAGES):
        st = (data.get("stages") or {}).get(s["id"]) or {"status": "todo"}
        item = {"index": i + 1, "id": s["id"], "label": s["label"], "status": st.get("status", "todo"),
                "note": clean(st.get("note") or ""), "updatedAt": parse_iso(st.get("updatedAt")),
                "optional": s.get("optional")}
        out.append(item)
        if current is None and item["status"] not in ("done", "skipped"):
            current = item
    return out, current


def next_text(stage_id: str | None, data: dict) -> str:
    if not stage_id:
        return "Everything is made. Open any file below for a last look."
    try:
        sys.path.insert(0, str(TOOLS / "scaffold"))
        import dc  # noqa: F401  (core's own wording, when it covers the stage)
        text = getattr(dc, "NEXT_TEXT", {})
        if stage_id == "research" and not (data.get("consents") or {}).get("webResearch", True):
            stage_id_key = "research-offline"
        else:
            stage_id_key = stage_id
        if stage_id_key in text:
            return text[stage_id_key]
    except ImportError:
        pass
    return NEXT_TEXT.get(stage_id, "")


def demo_countdown(data: dict, today: date | None = None) -> dict | None:
    raw = data.get("demoDate")
    if not raw:
        return None
    try:
        d = datetime.strptime(str(raw)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None
    today = today or date.today()
    return {"date": d, "iso": d.isoformat(), "days": (d - today).days, "long": fmt_long_date(d)}


def countdown_words(days: int) -> tuple[str, str]:
    """(big, small) words for the header."""
    if days > 1:
        return str(days), "days to the demo"
    if days == 1:
        return "1", "day to the demo"
    if days == 0:
        return "Today", "is demo day"
    if days == -1:
        return "1", "day since the demo"
    return str(-days), "days since the demo"


def read_reqs(root: Path, warnings: list) -> tuple[dict | None, dict | None, bool]:
    reqs = read_json(root / "02_Requirements" / "reqs.json", warnings, "reqs.json")
    counts = read_json(root / "02_Requirements" / "counts.json", warnings, "counts.json")
    if not isinstance(reqs, dict):
        reqs = None
    if not isinstance(counts, dict):
        counts = None
    fresh = False
    if counts and is_file(root / "02_Requirements" / "reqs.json"):
        raw = xp(root / "02_Requirements" / "reqs.json").read_bytes()
        fresh = counts.get("reqsSha256") == hashlib.sha256(raw).hexdigest()
    return reqs, counts, fresh


def open_decisions(reqs: dict | None) -> list[dict]:
    out = []
    for d in (reqs or {}).get("decisions") or []:
        if not isinstance(d, dict) or str(d.get("answer") or "").strip():
            continue
        out.append({"id": clean(d.get("id")), "question": clean(d.get("question")),
                    "options": [clean(o) for o in d.get("options") or [] if str(o).strip()],
                    "recommendation": clean(d.get("recommendation") or ""),
                    "owner": clean(d.get("owner") or "")})
    return out


def classes_for(data: dict, reqs: dict | None = None) -> tuple:
    """The requirement classes worth drawing: kept, fixed and new for a modernisation; only new for a
    new build (reqs_check.py fails a new build that classes anything kept or fixed), unless the
    register still carries some, which are then shown rather than hidden."""
    if data.get("projectType") == "modernisation":
        return CLASSES
    used = {q.get("class") for q in (reqs or {}).get("requirements") or [] if isinstance(q, dict)}
    return tuple(c for c in CLASSES if c == "new" or c in used)


def requirements_map(reqs: dict | None) -> list[dict] | None:
    """One row per area: requirements by class, each with phase and moscow, in register order."""
    if not reqs or not reqs.get("requirements"):
        return None
    rows = []
    names = {a.get("prefix"): clean(a.get("name")) for a in reqs.get("areas") or [] if isinstance(a, dict)}
    order = list(names)
    for q in reqs["requirements"]:
        if isinstance(q, dict) and q.get("area") not in order:
            order.append(q.get("area"))
    for prefix in order:
        items = [q for q in reqs["requirements"] if isinstance(q, dict) and q.get("area") == prefix]
        if not items:
            continue
        row = {"prefix": prefix, "name": names.get(prefix) or prefix, "total": len(items),
               "cells": {c: [] for c in CLASSES}, "phases": {}}
        for q in items:
            cls = q.get("class") if q.get("class") in CLASSES else "new"
            ph = q.get("phase") if isinstance(q.get("phase"), int) else 1
            row["cells"][cls].append({"id": clean(q.get("id")), "title": clean(q.get("title")), "phase": ph,
                                      "moscow": q.get("moscow"), "scene": q.get("scene")})
            row["phases"][ph] = row["phases"].get(ph, 0) + 1
        rows.append(row)
    return rows


def read_palette(root: Path, warnings: list) -> dict | None:
    pal = read_json(root / "01_Research" / "palette.json", warnings, "palette.json")
    if not isinstance(pal, dict) or not pal.get("accent"):
        return None
    hexre = re.compile(r"^#[0-9A-Fa-f]{6}$")
    for k in ("accent", "onAccent", "accentText", "accentUi", "ink", "muted", "surface", "subtle"):
        v = pal.get(k)
        if v is not None and not (isinstance(v, str) and hexre.match(v)):
            warnings.append(f"palette.json: {k} is not a #RRGGBB colour; the palette shows as not ready.")
            return None
    pairs = [p for p in pal.get("contrast") or [] if isinstance(p, dict) and "ratio" in p]
    pal["_pairs"] = pairs
    pal["_passing"] = sum(1 for p in pairs if p.get("pass"))
    return pal


def read_research(root: Path) -> dict | None:
    path = root / "01_Research" / "research.md"
    text = read_text(path)
    if not text:
        return None
    sections: dict[str, list[str]] = {}
    cur = None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            cur = m.group(1).strip().lower()
            sections[cur] = []
        elif cur is not None:
            sections[cur].append(line)
    sources = {}
    for line in sections.get("sources", []):
        m = re.match(r"^\s*\[(\d+)\]\s*(.+)$", line)
        if m:
            parts = [p.strip() for p in re.sub(r"https?://\S+", "", m.group(2)).split(",")]
            parts = [p for p in parts if p and not p.lower().startswith("accessed")]
            sources[int(m.group(1))] = clean(", ".join(parts[:2]))
    highlights = []
    for line in sections.get("in short", []):
        m = re.match(r"^\s*[-*]\s+(.+)$", line)
        if not m:
            continue
        refs = [int(n) for n in re.findall(r"\[(\d+)\]", m.group(1))]
        body = clean(re.sub(r"\s*\[\d+\]", "", m.group(1)))
        if body and "<" not in body[:1]:
            highlights.append({"text": body, "refs": refs})
    gaps = [clean(re.sub(r"^\s*[-*]\s+", "", l)) for l in sections.get("gaps", []) if re.match(r"^\s*[-*]\s+", l)]
    if not highlights and not sources:
        return None
    return {"highlights": highlights[:6], "sources": sources, "gaps": gaps, "path": path}


# ---------------------------------------------------------------- the research board (DESIGN 16.1)

# id, label (board.json's own label wins), the short word on a chip
LENSES = [
    ("customer", "The customer", "Customer"),
    ("users", "Their customers and users", "Users"),
    ("industry", "The industry", "Industry"),
    ("processes", "Core processes", "Processes"),
    ("peers", "Peers and alternatives", "Peers"),
    ("technology", "Technology landscape", "Technology"),
    ("ux", "Best UX for this kind of app", "UX"),
    ("brand", "Brand and accessibility", "Brand"),
    ("inputs", "Their own files", "Their files"),
]
LENS_IDS = [x[0] for x in LENSES]
LENS_LABEL = {x[0]: x[1] for x in LENSES}
LENS_SHORT = {x[0]: x[2] for x in LENSES}
LENS_MINIMUM = 5
KIND_WORD = {"source": "Source", "fact": "Fact", "quote": "Quote", "term": "Word", "process": "Process",
             "kpi": "Measure", "colour": "Colour", "persona": "Persona", "question": "Question", "theme": "Theme"}
URL_RE = re.compile(r"(?:https?://|www\.)[^\s)\]>\"']+", re.I)
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_MON = "|".join(MONTHS)
_D_FULL = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MON})\s+((?:19|20)\d\d)\b", re.I)
_D_MONTH = re.compile(rf"\b({_MON})\s+((?:19|20)\d\d)\b", re.I)
_D_ISO = re.compile(r"\b((?:19|20)\d\d)-(\d\d)(?:-(\d\d))?\b")
_D_YEAR = re.compile(r"(?<![\w/.#-])((?:19|20)\d\d)(?![\w/.-])")
_STEP_SPLIT = re.compile(r"\s*(?:>|->|→|⇒|;|\|)\s*")


def host_of(url: str) -> str:
    from urllib.parse import urlparse
    u = url if "://" in url else "http://" + url
    try:
        h = (urlparse(u).hostname or "").lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def no_urls(s) -> str:
    """Board text for the screen: dashes become hyphens, a web address becomes its site name
    (the Studio is offline and links nowhere outside the project)."""
    return clean(URL_RE.sub(lambda mm: host_of(mm.group(0)), "" if s is None else str(s)))


def readable_on(hexv: str) -> str:
    """Navy or white, whichever reads better on a colour (WCAG relative luminance)."""
    try:
        rgb = [int(hexv[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    except (ValueError, TypeError):
        return "#051327"
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    lum = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    return "#051327" if lum > 0.22 else "#FFFFFF"


def dot_join(*parts: str) -> str:
    return " · ".join(p for p in parts if p)


def _int(v, default: int = 0) -> int:
    if isinstance(v, bool):
        return default
    if isinstance(v, (int, float)):
        return int(v)
    if isinstance(v, str) and v.strip().isdigit():
        return int(v.strip())
    return default


def nice_date(text) -> str:
    """The first publication date in `text`, as 'DD Month YYYY', 'Month YYYY' or 'YYYY'; '' when none."""
    s = URL_RE.sub(" ", "" if text is None else str(text))
    m = _D_FULL.search(s)
    if m:
        mon = next(x for x in MONTHS if x.lower() == m.group(2).lower())
        return f"{int(m.group(1)):02d} {mon} {m.group(3)}"
    m = _D_ISO.search(s)
    if m and 1 <= int(m.group(2)) <= 12:
        mon = MONTHS[int(m.group(2)) - 1]
        return f"{int(m.group(3)):02d} {mon} {m.group(1)}" if m.group(3) else f"{mon} {m.group(1)}"
    m = _D_MONTH.search(s)
    if m:
        mon = next(x for x in MONTHS if x.lower() == m.group(1).lower())
        return f"{mon} {m.group(2)}"
    m = _D_YEAR.search(s)
    return m.group(1) if m else ""


def _read_jsonl(path: Path, warnings: list) -> list[dict]:
    text = read_text(path)
    if text is None:
        return []
    rows = [r.strip() for r in text.lstrip("﻿").splitlines()]
    rows = [r for r in rows if r]
    out, bad = [], 0
    for i, raw in enumerate(rows):
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            # The last line may be half written while the research skill appends: not an error.
            if not (i == len(rows) - 1 and not text.endswith("\n")):
                bad += 1
            continue
        if isinstance(obj, dict) and obj.get("kind"):
            out.append(obj)
        else:
            bad += 1
    if bad:
        warnings.append(f"01_Research/board.jsonl: {plural(bad, 'line')} could not be read and "
                        f"{'was' if bad == 1 else 'were'} skipped.")
    return out


def _text_pair(item, title_keys=("title", "term", "name", "question", "text"),
               detail_keys=("detail", "plain", "meaning", "definition", "why", "description")) -> tuple[str, str]:
    if isinstance(item, str):
        return no_urls(item), ""
    if isinstance(item, dict):
        return no_urls(_first(item, title_keys) or ""), no_urls(_first(item, detail_keys) or "")
    return "", ""


def _source_view(x: dict) -> dict | None:
    title = no_urls(_first(x, ("title", "name")) or "")
    where = str(_first(x, ("url", "detail", "href", "path")) or "").strip()
    if not title and not where:
        return None
    web = bool(re.match(r"^(?:https?://|www\.)", where, re.I))
    local = bool(where) and not web
    publisher = no_urls(_first(x, ("publisher", "site", "org", "organisation", "organization", "outlet")) or "")
    if not publisher:
        publisher = "Their own files" if local else (host_of(where) if web else "")
    date = ""
    for k in ("date", "published", "publishedAt", "publicationDate", "year"):
        if x.get(k):
            date = nice_date(x[k]) or clean(str(x[k]))[:24]
            break
    if not date:
        date = nice_date(title) or ("" if web else nice_date(where))
    if not title:
        title = Path(where).name if local else publisher
    return {"id": clean(x.get("sourceId") or x.get("id") or ""), "title": title, "publisher": publisher,
            "date": date, "lens": clean(x.get("lens") or "").lower(), "local": local,
            "confidence": clean(x.get("confidence") or "")}


def _steps(detail: str) -> list[str]:
    parts = [p.strip(" .") for p in _STEP_SPLIT.split(detail or "") if p.strip(" .")]
    return parts if len(parts) >= 2 else []


def _clip(s: str, n: int = 90) -> str:
    s = clean(s)
    if len(s) <= n:
        return s
    cut = s[:n - 1].rsplit(" ", 1)[0].rstrip(" ,.;:")
    return cut + "…"


def read_board(root: Path, data: dict, warnings: list) -> dict | None:
    """The live research board: 01_Research/board.json (collated by research/board.py) plus the raw
    board.jsonl lines for what the collation leaves out (the sources list and the personas). When
    board.json is missing or damaged, a plain collation of board.jsonl stands in. None when neither
    file exists."""
    jpath = root / "01_Research" / "board.json"
    lpath = root / "01_Research" / "board.jsonl"
    has_json, has_lines = is_file(jpath), is_file(lpath)
    if not has_json and not has_lines:
        return None
    board = None
    if has_json:
        board = read_json(jpath, warnings, "01_Research/board.json",
                          "the research wall is collated from board.jsonl instead" if has_lines
                          else "the research wall shows as not ready")
    board = board if isinstance(board, dict) else {}
    lines = _read_jsonl(lpath, warnings) if has_lines else []
    if not board and not lines:
        return None
    stage = ((data.get("stages") or {}).get("research") or {}).get("status", "todo")
    by_kind: dict[str, list[dict]] = {}
    for ln in lines:
        by_kind.setdefault(clean(ln.get("kind")).lower(), []).append(ln)

    # sources: board.json's own list when it has one, else the 'source' lines (one per sourceId)
    sources, seen = [], set()
    raw_sources = board.get("sources") if isinstance(board.get("sources"), list) else by_kind.get("source", [])
    for x in raw_sources:
        sv = _source_view(x) if isinstance(x, dict) else None
        if not sv:
            continue
        key = sv["id"] or (sv["title"].lower(), sv["publisher"].lower())
        if key in seen:
            continue
        seen.add(key)
        sources.append(sv)
    src_by_id = {s["id"]: s for s in sources if s["id"]}

    # lenses
    lenses = []
    if isinstance(board.get("lenses"), list) and board["lenses"]:
        for x in board["lenses"]:
            if not isinstance(x, dict) or not x.get("id"):
                continue
            lid = clean(x["id"]).lower()
            st = x.get("status") if x.get("status") in ("waiting", "running", "done") else "waiting"
            lenses.append({"id": lid, "label": clean(x.get("label") or LENS_LABEL.get(lid, lid.title())),
                           "short": LENS_SHORT.get(lid, clean(x.get("label") or lid.title())),
                           "sources": _int(x.get("sources")), "minimum": max(0, _int(x.get("minimum"), LENS_MINIMUM)),
                           "facts": _int(x.get("facts")), "status": st})
    else:
        web = (data.get("consents") or {}).get("webResearch", True)
        ids = set(LENS_IDS if web else ["inputs"]) | {clean(ln.get("lens")).lower() for ln in lines}
        order = {k: i for i, k in enumerate(LENS_IDS)}
        for lid in sorted((i for i in ids if i), key=lambda k: (order.get(k, 99), k)):
            mine = [ln for ln in lines if clean(ln.get("lens")).lower() == lid]
            n_src = sum(1 for ln in mine if ln.get("kind") == "source")
            n_fact = sum(1 for ln in mine if ln.get("kind") not in ("source", "theme"))
            st = "done" if stage == "done" else ("running" if mine else "waiting")
            lenses.append({"id": lid, "label": LENS_LABEL.get(lid, lid.title()), "short": LENS_SHORT.get(lid, lid.title()),
                           "sources": n_src, "minimum": 1 if lid == "inputs" else LENS_MINIMUM,
                           "facts": n_fact, "status": st})
    if stage == "done":   # the stage is finished, whatever the last collation said
        for x in lenses:
            if x["status"] == "running":
                x["status"] = "done"

    # counts: board.json's, filled in from the lines where it says nothing
    line_counts = {"sources": len(sources), "facts": len(by_kind.get("fact", [])) + len(by_kind.get("quote", [])),
                   "terms": len(by_kind.get("term", [])), "processes": len(by_kind.get("process", [])),
                   "kpis": len(by_kind.get("kpi", [])), "personas": len(by_kind.get("persona", [])),
                   "questions": len(by_kind.get("question", [])), "themes": len(by_kind.get("theme", []))}
    bc = board.get("counts") if isinstance(board.get("counts"), dict) else {}
    counts = {k: (_int(bc.get(k), v) if k in bc else v) for k, v in line_counts.items()}

    # themes
    themes = []
    raw_themes = board.get("themes") if isinstance(board.get("themes"), list) else [
        {"title": t.get("title"), "detail": t.get("detail"), "lenses": [t.get("lens")], "sourceIds": [t.get("sourceId")]}
        for t in by_kind.get("theme", [])]
    for t in raw_themes:
        title, detail = _text_pair(t)
        if not title:
            continue
        ls = t.get("lenses") if isinstance(t, dict) and isinstance(t.get("lenses"), list) else []
        ls = [clean(x).lower() for x in ls if isinstance(x, str) and clean(x)]
        sids = t.get("sourceIds") if isinstance(t, dict) and isinstance(t.get("sourceIds"), list) else []
        sids = list(dict.fromkeys(clean(s) for s in sids if isinstance(s, str) and clean(s)))
        named = [src_by_id[s]["title"] for s in sids if s in src_by_id]
        themes.append({"title": title, "detail": detail, "lenses": list(dict.fromkeys(ls)), "sources": len(sids),
                       "sourceTitles": named})

    def items(key: str, kind: str) -> list[dict]:
        raw = board.get(key) if isinstance(board.get(key), list) else by_kind.get(kind, [])
        out = []
        for x in raw:
            title, detail = _text_pair(x)
            if title:
                lens = clean(x.get("lens")).lower() if isinstance(x, dict) and x.get("lens") else ""
                conf = clean(x.get("confidence")) if isinstance(x, dict) else ""
                out.append({"title": title, "detail": detail, "lens": lens, "confidence": conf})
        return out

    terms = items("terms", "term")
    questions = items("questions", "question")
    personas = items("personas", "persona")
    kpis = items("kpis", "kpi")
    processes = items("processes", "process")
    for p in processes:
        p["steps"] = _steps(p["detail"])

    palette = []
    raw_pal = board.get("palette") if isinstance(board.get("palette"), list) else [
        ln.get("title") if HEX_RE.match(str(ln.get("title") or "").strip()) else ln.get("detail")
        for ln in by_kind.get("colour", [])]
    for h in raw_pal:
        h = h.get("hex") if isinstance(h, dict) else h
        if isinstance(h, str) and HEX_RE.match(h.strip()) and h.strip().upper() not in palette:
            palette.append(h.strip().upper())

    latest = []
    raw_latest = board.get("latest") if isinstance(board.get("latest"), list) else lines[-12:]
    for x in raw_latest:
        if not isinstance(x, dict):
            continue
        kind = clean(x.get("kind")).lower()
        if kind == "source":
            sv = _source_view(x) or {}
            title, detail = sv.get("title", ""), dot_join(sv.get("publisher", ""), sv.get("date", ""))
        else:
            title, detail = _text_pair(x)
        if not title:
            continue
        latest.append({"ts": parse_iso(x.get("ts")), "kind": kind, "lens": clean(x.get("lens")).lower(),
                       "title": title, "detail": detail, "confidence": clean(x.get("confidence"))})
    latest.sort(key=lambda r: r["ts"].timestamp() if r["ts"] else 0, reverse=True)

    insights = [_clip(no_urls(s)) for s in board.get("insights") or [] if isinstance(s, str) and clean(s)]
    if not insights:
        insights = [_clip(f"Word: {t['title']}: {t['detail']}" if t["detail"] else f"Word: {t['title']}") for t in terms[:4]]
        insights += [_clip(f"Theme: {t['title']}") for t in themes[:3]]

    updated = parse_iso(board.get("updatedAt"))
    if updated is None and lines:
        updated = max((d for d in (parse_iso(ln.get("ts")) for ln in lines) if d), default=None)
    if updated is None:
        t = mtime(jpath) or mtime(lpath)
        updated = datetime.fromtimestamp(t) if t else None
    rmd = root / "01_Research" / "research.md"
    return {"lenses": lenses, "counts": counts, "themes": themes, "sources": sources, "personas": personas,
            "processes": processes, "terms": terms, "questions": questions, "kpis": kpis, "palette": palette,
            "latest": latest[:12], "insights": insights[:12], "updatedAt": updated,
            "live": stage == "doing", "stage": stage, "collated": bool(board), "starting": False,
            "web": (data.get("consents") or {}).get("webResearch", True),
            "researchMd": rmd if is_file(rmd) else None}


def research_starting(data: dict) -> dict | None:
    """The research stage is under way but nothing has reached the board yet: the lenses about to run."""
    stage = ((data.get("stages") or {}).get("research") or {}).get("status", "todo")
    if stage != "doing":
        return None
    web = (data.get("consents") or {}).get("webResearch", True)
    ids = LENS_IDS if web else ["inputs"]
    return {"lenses": [{"id": i, "label": LENS_LABEL[i], "short": LENS_SHORT[i], "sources": 0,
                        "minimum": 1 if i == "inputs" else LENS_MINIMUM, "facts": 0, "status": "waiting"} for i in ids],
            "counts": {}, "themes": [], "sources": [], "personas": [], "processes": [], "terms": [], "questions": [],
            "kpis": [], "palette": [], "latest": [], "insights": [], "updatedAt": None, "live": True, "stage": stage,
            "collated": False, "starting": True, "web": web, "researchMd": None}


def _first(d: dict, keys: tuple):
    for k in keys:
        if isinstance(d, dict) and d.get(k) not in (None, "", [], {}):
            return d[k]
    return None


def _count(v) -> int:
    if isinstance(v, list):
        return len(v)
    if isinstance(v, dict):
        for k in ("items", "questions", "terms", "list"):
            if isinstance(v.get(k), list):
                return len(v[k])
        return len(v)
    return 0


def readiness_percent(ex: dict) -> dict | None:
    """The self-test result written into expert.json, as a percentage. None when never taken."""
    r = _first(ex, ("readiness", "readinessScore"))
    if r is None and isinstance(ex.get("quiz"), dict):
        r = _first(ex["quiz"], ("readiness", "score"))
    if r is None:
        return None
    at = None
    if isinstance(r, dict):
        at = parse_iso(r.get("at") or r.get("date") or r.get("takenAt"))
        score = _first(r, ("score", "correct", "value", "percent"))
        top = _first(r, ("max", "of", "total", "outOf"))
        if isinstance(score, (int, float)) and isinstance(top, (int, float)) and top > 0:
            return {"percent": round(100 * score / top), "label": f"{score:g} of {top:g}", "at": at}
        r = score if score is not None else r.get("percent")
    if isinstance(r, bool) or not isinstance(r, (int, float)):
        return None
    pct = r * 100 if 0 <= r <= 1 and isinstance(r, float) else r
    if not 0 <= pct <= 100:
        return None
    return {"percent": round(pct), "label": f"{round(pct)}%", "at": at}


def read_expert(root: Path, data: dict, warnings: list) -> dict | None:
    jpath = root / "04_Demo" / "expert" / "expert.json"
    ex = read_json(jpath, warnings, "expert.json")
    html_path = dcstate.deliverable_path(root, data, "instantExpert")
    has_html = is_file(html_path)
    if not isinstance(ex, dict) and not has_html:
        return None
    ex = ex if isinstance(ex, dict) else {}
    # summary.json is written by the expert component's build: counts and the browser storage key
    # under which the page keeps the reader's readiness (the Studio reads it live, same origin).
    summ = read_json(root / "04_Demo" / "expert" / "summary.json", warnings, "04_Demo/expert/summary.json")
    summ = summ if isinstance(summ, dict) else {}
    sc = summ.get("counts") if isinstance(summ.get("counts"), dict) else {}
    counts = []
    for label_one, label_many, keys, skey in (
            ("core process", "core processes", ("processes", "coreProcesses"), "processes"),
            ("word decoded", "words decoded", ("jargon", "terms", "glossary", "jargonDecoder"), "jargon"),
            ("measure", "measures", ("measures", "kpis", "measuresThatMatter"), "kpis"),
            ("tough question", "tough questions", ("toughQuestions", "objections", "tough"), "tough"),
            ("quiz question", "quiz questions", ("quiz", "selfTest"), "quiz")):
        n = sc.get(skey) if isinstance(sc.get(skey), int) else _count(_first(ex, keys))
        if n:
            counts.append({"n": n, "label": label_one if n == 1 else label_many})
    stale = bool(has_html and mtime(jpath) and mtime(jpath) > (mtime(html_path) or 0))
    key = summ.get("storageKey") if isinstance(summ.get("storageKey"), str) else None
    ready = readiness_percent(ex) or readiness_percent(summ)
    quiz = summ.get("quiz") if isinstance(summ.get("quiz"), dict) else {}
    if ready and not ready.get("at") and quiz.get("at"):   # the chat quiz (quiz-me) dates its rounds
        ready["at"] = parse_iso(quiz.get("at"))
    return {"title": clean(ex.get("title") or "Instant Expert"), "counts": counts,
            "readiness": ready, "storageKey": key,
            "html": html_path if has_html else None,
            "json": jpath if ex else None, "stale": stale,
            "terms": _names(_first(ex, ("jargon", "terms", "glossary", "jargonDecoder")), ("term", "word", "name", "title")),
            "processes": _names(_first(ex, ("processes", "coreProcesses")), ("name", "title", "process"))}


def read_engagement(data: dict) -> dict | None:
    """What kind of engagement this is and the likely stack (DESIGN.md section 18), for the header chip.
    None until intake (or the onboarding answer) gives a type. 'confirmed' only once the person said so."""
    eng = data.get("engagement") if isinstance(data.get("engagement"), dict) else {}
    etype = eng.get("type")
    if not etype:
        return None
    known = getattr(dcstate, "ENGAGEMENT_TYPES", {}).get(etype) or {}
    label = clean(eng.get("label") or known.get("label") or str(etype))
    stack = [clean(s) for s in (eng.get("stack") or known.get("stack") or []) if isinstance(s, str) and clean(s)]
    evidence = [e for e in eng.get("evidence") or [] if isinstance(e, dict) and e.get("doc")]
    return {"type": etype, "label": label, "stack": stack[:6], "confirmed": bool(eng.get("confirmed")),
            "confirmedAt": parse_iso(eng.get("confirmedAt")), "confidence": clean(eng.get("confidence") or ""),
            "evidence": [clean(e.get("doc")) for e in evidence][:4], "agentic": etype in ("outsystems-agentic", "ai-first")}


PLATFORM_NAMES = {"odc": "OutSystems Developer Cloud", "o11": "OutSystems 11",
                  "agentic": "Agentic OutSystems (AI agents on ODC)", "ai-first": "AI-first agentic solution"}
FIT_WORDS = {"good": "good fit", "workable": "workable", "risk": "risk", "open": "to confirm"}


def read_blueprint(root: Path, data: dict, warnings: list, stale: list | None = None) -> dict | None:
    """The Solution Blueprint (DESIGN.md 17.1): 02_Requirements/blueprint.json, its page at the root and
    the cover picture build_blueprint.py --shots saves to 02_Requirements/qa/. None until either exists."""
    jpath = root / "02_Requirements" / "blueprint.json"
    html_path = dcstate.deliverable_path(root, data, "solutionBlueprint")
    has_json, has_html = is_file(jpath), is_file(html_path)
    if not has_json and not has_html:
        return None
    bp = read_json(jpath, warnings, "blueprint.json") if has_json else None
    bp = bp if isinstance(bp, dict) else {}
    pl = bp.get("platform") if isinstance(bp.get("platform"), dict) else {}
    target = str(pl.get("target") or "").lower()
    platform = clean(pl.get("name") or PLATFORM_NAMES.get(target) or "")
    comps = [c for c in bp.get("components") or [] if isinstance(c, dict)]
    ar = bp.get("architecture") if isinstance(bp.get("architecture"), dict) else {}
    ba = bp.get("buildApproach") if isinstance(bp.get("buildApproach"), dict) else {}
    ov = bp.get("overview") if isinstance(bp.get("overview"), dict) else {}
    counts = []
    for n, one, many in ((len(comps), "component", "components"),
                         (sum(len(c.get("states") or []) for c in comps), "state", "states"),
                         (len(bp.get("screenMap") or []), "screen mapped", "screens mapped"),
                         (len(ar.get("apps") or []), "app", "apps"),
                         (len(ar.get("integrations") or []), "integration", "integrations"),
                         (len(ar.get("entities") or []), "data entity", "data entities"),
                         (len(ba.get("workPackages") or []), "work package", "work packages")):
        if n:
            counts.append({"n": n, "label": one if n == 1 else many})
    fit = {}
    for f in pl.get("fit") or []:
        if isinstance(f, dict) and f.get("verdict") in FIT_WORDS:
            fit[f["verdict"]] = fit.get(f["verdict"], 0) + 1
    qa = root / "02_Requirements" / "qa"
    cover = qa / "blueprint-1440.png"
    phone = qa / "blueprint-375.png"
    return {"json": jpath if has_json else None, "html": html_path if has_html else None,
            "platform": platform, "target": target, "summary": clean(ov.get("summary") or ""),
            "what": [clean(w) for w in ov.get("what") or [] if isinstance(w, str) and clean(w)][:5],
            "counts": counts, "fit": [{"verdict": k, "n": fit[k], "label": FIT_WORDS[k]} for k in FIT_WORDS if fit.get(k)],
            "components": [clean(c.get("name") or c.get("id") or "") for c in comps if clean(c.get("name") or c.get("id") or "")],
            "cover": cover if is_file(cover) else None, "phone": phone if is_file(phone) else None,
            "preparedAt": nice_date(bp.get("preparedAt")) if bp.get("preparedAt") else "",
            "research": bp.get("research"), "stale": list(stale or []) if has_html else []}


def _names(v, keys: tuple) -> list[str]:
    """Display names from a list of strings or of objects carrying one of `keys`."""
    if isinstance(v, dict):
        v = next((v[k] for k in ("items", "terms", "list") if isinstance(v.get(k), list)), list(v.keys()))
    out = []
    for item in v if isinstance(v, list) else []:
        name = item if isinstance(item, str) else _first(item, keys) if isinstance(item, dict) else None
        if isinstance(name, str) and clean(name):
            out.append(clean(name))
    return out


def _persona_split(cell: str) -> tuple[str, str]:
    cell = clean(cell.replace("`", ""))
    if "," in cell:
        name, job = cell.split(",", 1)
        return name.strip(), job.strip()
    return cell, ""


def personas_from_brief(root: Path) -> dict:
    text = read_text(root / "02_Requirements" / "brief.md") or ""
    out: dict[str, dict] = {}
    header = None
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            header = None if not line.strip() else header
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        low = [c.lower() for c in cells]
        if any("persona" in c for c in low) and any(c.startswith("role id") or c == "id" for c in low):
            header = low
            continue
        if header is None or set("".join(cells)) <= set("-: "):
            continue
        row = dict(zip(header, cells))
        rid = clean(row.get(next((h for h in header if h.startswith("role id") or h == "id"), ""), "")).strip("`")
        pcell = row.get(next((h for h in header if "persona" in h), ""), "")
        if not rid or "{{" in rid or "{{" in pcell:
            continue
        name, job = _persona_split(pcell)
        lands = clean(row.get(next((h for h in header if h.startswith("lands")), ""), "")).strip("`")
        m = re.match(r"^#/([A-Za-z][\w-]*)", lands)
        out[rid] = {"persona": name, "job": job, "home": m.group(1) if m else None,
                    "inDemo": clean(row.get(next((h for h in header if "in the demo" in h), ""), ""))}
    return out


_ROLE_RE = re.compile(
    r"""\bid\s*:\s*["']([A-Za-z][\w-]*)["']\s*,\s*name\s*:\s*["']([^"']+)["']\s*,\s*persona\s*:\s*["']([^"']+)["']"""
    r"""(?:\s*,\s*initials\s*:\s*["']([^"']*)["'])?(?:\s*,\s*home\s*:\s*["']([^"']*)["'])?""")


def personas_from_prototype(proto: Path | None) -> dict:
    if not proto:
        return {}
    text = read_text(proto) or ""
    out = {}
    for m in _ROLE_RE.finditer(text):
        out.setdefault(m.group(1), {"persona": clean(m.group(3)), "initials": m.group(4) or None,
                                    "home": m.group(5) or None})
    return out


def prototype_path(root: Path, data: dict) -> Path | None:
    f = (data.get("prototype") or {}).get("file")
    if f and is_file(root / f):
        return root / f
    p = dcstate.deliverable_path(root, data, "prototype")
    return p if is_file(p) else None


def read_roles(root: Path, reqs: dict | None, counts: dict | None, proto: Path | None) -> list[dict] | None:
    base = [r for r in (reqs or {}).get("roles") or [] if isinstance(r, dict) and r.get("id")]
    brief = personas_from_brief(root)
    protos = personas_from_prototype(proto)
    if not base:
        base = [{"id": k, "name": k.title()} for k in (brief or protos)]
    if not base:
        return None
    by_role = (counts or {}).get("byRole") or {}
    out = []
    for r in base:
        rid = r["id"]
        b, p = brief.get(rid, {}), protos.get(rid, {})
        persona = clean(r.get("persona") or b.get("persona") or p.get("persona") or "")
        home = b.get("home") or p.get("home")
        out.append({"id": rid, "name": clean(r.get("name") or rid), "persona": persona,
                    "job": b.get("job") or "", "initials": p.get("initials") or initials(persona or r.get("name") or rid),
                    "home": home, "reqs": by_role.get(rid), "source": clean(str(r.get("source") or "")),
                    "inDemo": b.get("inDemo") or "",
                    "link": (f"#/{home}?role={quote(rid)}" if home else None)})
    return out


def _scene_role(h: str) -> str | None:
    m = re.match(r"^#/[^?]*\?(.*)$", h or "")
    if not m:
        return None
    return (parse_qs(m.group(1)).get("role") or [None])[0]


def read_journeys(root: Path, reqs: dict | None, roles: list[dict] | None) -> dict | None:
    """Hero journeys from plan.md; before the plan exists, one row per area that has scenes."""
    role_ids = [r["id"] for r in roles or []]
    by_name = {r["name"].lower(): r["id"] for r in roles or []}
    text = read_text(root / "02_Requirements" / "plan.md") or ""
    sec = re.search(r"^##\s+Hero journeys\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    journeys = []
    if sec:
        for line in sec.group(1).splitlines():
            m = re.match(r"^\s*\d+\.\s+\*\*(.+?)\*\*\s*(?:\((?:as\s+)?([^)]*)\))?\s*:?\s*(.*)$", line)
            if not m or "{{" in line:
                continue
            scenes = re.findall(r"`(#/[^`]+)`", line)
            rs = []
            lead = by_name.get(clean(m.group(2) or "").lower().replace("(proposed)", "").strip())
            if lead:
                rs.append(lead)
            for h in scenes:
                r = _scene_role(h)
                if r and r not in rs:
                    rs.append(r)
            what = clean(re.sub(r"Scenes?:.*$", "", m.group(3))).rstrip(".")
            journeys.append({"title": clean(m.group(1)), "lead": lead, "roles": rs, "scenes": scenes, "what": what})
    derived = False
    if not journeys and reqs and reqs.get("requirements"):
        derived = True
        names = {a.get("prefix"): clean(a.get("name")) for a in reqs.get("areas") or [] if isinstance(a, dict)}
        for prefix, name in names.items():
            scenes = [q["scene"] for q in reqs["requirements"]
                      if isinstance(q, dict) and q.get("area") == prefix and q.get("scene")]
            if not scenes:
                continue
            rs = []
            for h in scenes:
                r = _scene_role(h)
                if r and r not in rs:
                    rs.append(r)
            journeys.append({"title": name, "lead": rs[0] if rs else None, "roles": rs, "scenes": scenes, "what": ""})
    if not journeys:
        return None
    for j in journeys:
        for r in j["roles"]:
            if r not in role_ids:
                role_ids.append(r)
    return {"journeys": journeys, "roles": role_ids, "derived": derived}


VP_RE = re.compile(r"^(\d{3,4})x(\d{3,4})$")


def _safe_id(s: str) -> str:
    """The file name shots.py gives a page (same rule as its safe_id)."""
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", str(s)).strip("-")
    return s or "shot"


def _words(s: str) -> str:
    s = clean(re.sub(r"[-_]+", " ", s))
    return s[:1].upper() + s[1:]


def read_gallery(root: Path, proto: Path | None, warnings: list, role_ids: list | None = None) -> dict | None:
    qa = root / "03_Prototype" / "qa"
    mdir = qa / "matrix"
    try:
        vps = [d.name for d in xp(mdir).iterdir() if d.is_dir() and VP_RE.match(d.name)]
    except OSError:
        return None
    if not vps:
        return None

    def pick(prefs, test):
        for p in prefs:
            if p in vps:
                return p
        cands = [v for v in vps if test(int(VP_RE.match(v).group(1)))]
        return sorted(cands)[0] if cands else None

    desk = pick(("1440x900", "1366x768", "1920x1080", "2560x1440"), lambda w: w >= 1000)
    phone = pick(("375x812", "390x844", "360x800"), lambda w: w < 600)
    hashes = read_json(qa / "hashes.json", warnings, "03_Prototype/qa/hashes.json",
                       "screen names come from the picture file names instead")
    entries = []
    if isinstance(hashes, dict):
        hashes = hashes.get("hashes") or hashes.get("targets")
    for i, h in enumerate(hashes if isinstance(hashes, list) else []):
        if isinstance(h, str):
            h = {"hash": h}
        if isinstance(h, dict) and (h.get("id") or h.get("hash")):
            if not h.get("id"):
                base = re.sub(r"^#/?", "", h["hash"]).replace("?", "-").replace("&", "-").replace("=", "-")
                h = {**h, "id": _safe_id(base or f"page-{i + 1}")}
            entries.append(h)
    known = {e["id"] for e in entries}
    proto_t = mtime(proto) if proto else None

    def shots(vp):
        if not vp:
            return []
        folder = mdir / vp
        try:
            files = {f.stem: f for f in xp(folder).iterdir() if f.suffix.lower() in (".png", ".jpg", ".jpeg")}
        except OSError:
            return []
        items = []
        for e in entries:
            f = files.get(e["id"])
            if f:
                items.append(_shot(e, f))
        for stem in sorted(set(files) - known):
            items.append(_shot(_guess(stem), files[stem]))
        return items

    def _guess(stem: str) -> dict:
        """A shot with no hashes.json entry: read role and screen from its name, as shots.py names them."""
        if stem == "opening":
            return {"id": stem, "kind": "opening", "hash": "#/"}
        if stem.startswith("scene-"):
            return {"id": stem, "kind": "scene", "title": _words(stem[6:])}
        for r in sorted(role_ids or [], key=len, reverse=True):
            if stem.lower().startswith(r.lower() + "-"):
                screen = stem[len(r) + 1:]
                return {"id": stem, "kind": "screen", "role": r, "screen": screen, "title": _words(screen),
                        "hash": f"#/{screen}?role={quote(r)}"}
        return {"id": stem, "title": _words(stem)}

    def _shot(e, f):
        kind = e.get("kind") or ("scene" if e["id"].startswith("scene-") else "opening" if e["id"] == "opening" else "screen")
        title = clean(e.get("title") or ("Opening page" if kind == "opening" else e.get("screen") or e["id"]))
        hsh = re.sub(r"([?&])shot=[^&]*&?", r"\1", e.get("hash") or "").rstrip("?&")
        return {"id": e["id"], "kind": kind, "title": title, "role": e.get("role"), "hash": hsh or None,
                "screen": e.get("screen"),
                "file": Path(str(f).replace(chr(92) * 2 + "?" + chr(92), "")), "mtime": mtime(f)}

    desk_items, phone_items = shots(desk), shots(phone)
    if not desk_items and not phone_items:
        return None
    times = [i["mtime"] for i in desk_items + phone_items if i["mtime"]]
    stale = bool(proto_t and times and max(times) < proto_t)
    return {"desktop": desk, "phone": phone, "items": desk_items, "phoneItems": phone_items,
            "stale": stale, "takenAt": max(times) if times else None, "proto": proto}


def read_brd_pages(root: Path, data: dict) -> dict | None:
    qa = root / "05_BRD" / "qa"
    try:
        pages = sorted((f for f in xp(qa).iterdir() if re.match(r"^page-\d+\.png$", f.name, re.I)),
                       key=lambda f: int(re.findall(r"\d+", f.name)[0]))
    except OSError:
        pages = []
    pdf = dcstate.deliverable_path(root, data, "brd")
    has_pdf = is_file(pdf)
    if not pages:
        return None
    pages = [Path(str(p).replace(chr(92) * 2 + "?" + chr(92), "")) for p in pages]
    stale = bool(has_pdf and mtime(pdf) and mtime(pages[-1]) and mtime(pages[-1]) < mtime(pdf) - 120)
    return {"pages": pages, "count": len(pages), "pdf": pdf if has_pdf else None, "stale": stale}


def freshness_problems(root: Path, data: dict, warnings: list) -> dict[str, list[str]]:
    """Stale flags from the QA component's own check (qa/freshness.py), by deliverable kind."""
    try:
        sys.path.insert(0, str(TOOLS / "qa"))
        import freshness  # noqa: E402
    except ImportError:
        return {}
    try:
        problems, _notes = freshness.check(root, data, False)
    except Exception as e:  # the Studio still builds; the reason is printed and shown
        warnings.append(f"Freshness could not be checked ({type(e).__name__}: {e}).")
        return {}
    out: dict[str, list[str]] = {}
    for p in problems:
        if p.get("what") == "stale":
            out.setdefault(p.get("kind"), []).append(clean(p.get("detail")))
    return out


def read_deliverables(root: Path, data: dict, stale: dict, expert: dict | None, proto: Path | None) -> list[dict]:
    arts = data.get("artefacts") or {}
    stages = data.get("stages") or {}
    out = []
    for kind, toggle, stage, label, ftype, note in DELIVERABLES:
        st = (stages.get(stage) or {}).get("status", "todo")
        path = proto if (kind == "prototype" and proto) else dcstate.deliverable_path(root, data, kind)
        exists = is_file(path)
        if toggle is None:
            # The Solution Blueprint: on its way until the plan is done; after that it was either made
            # (blueprint.json or the page exists) or the salesperson said "not now".
            chosen = exists or is_file(root / "02_Requirements" / "blueprint.json") or st not in ("done", "skipped")
        else:
            chosen = bool(arts.get(toggle, True)) and st != "skipped"
        why = list(stale.get(kind, []))
        if kind == "brd" and stale.get("shots"):
            why += stale["shots"]
        if kind == "instantExpert" and expert and expert.get("stale"):
            why.append("expert.json changed after the Instant Expert page was built")
        out.append({"kind": kind, "label": label, "type": ftype, "note": note, "stage": stage, "chosen": chosen,
                    "path": path, "name": path.name, "exists": exists, "mtime": mtime(path) if exists else None,
                    "size": size(path) if exists else None, "stale": why if exists else [],
                    "stageStatus": st})
    # The For PDX briefing lives inside the prototype (the launcher bottom-left), not as its own file.
    st = (stages.get("briefing") or {}).get("status", "todo")
    chosen = bool(arts.get("forPdxBriefing", True)) and st != "skipped"
    out.insert(1, {"kind": "briefing", "label": "For PDX briefing", "type": "Inside the prototype",
                   "note": "Internal: close it before sharing your screen", "stage": "briefing", "chosen": chosen,
                   "path": proto, "name": proto.name if proto else "", "exists": bool(proto and st == "done"),
                   "mtime": mtime(proto) if (proto and st == "done") else None, "size": None,
                   "stale": stale.get("briefing", []) if st == "done" else [], "stageStatus": st})
    return out


FEED_RE = re.compile(r"^-\s+(\d{1,2} [A-Z][a-z]+ \d{4} at \d{1,2}:\d{2} [ap]m):\s*(.+)$")


def read_feedback(root: Path, n: int = 5) -> list[dict]:
    text = read_text(root / dcstate.STATE_DIR / "feedback.md") or ""
    out = []
    for line in text.splitlines():
        m = FEED_RE.match(line.strip())
        if m:
            out.append({"when": m.group(1), "text": clean(m.group(2))})
        elif line.startswith("- ") and len(line) > 3:
            out.append({"when": "", "text": clean(line[2:])})
    return list(reversed(out[-n:]))


LOG_RE = re.compile(r"^-\s+(\d{4}-\d{2}-\d{2}T[\d:]+(?:\.\d+)?(?:[+-]\d{2}:\d{2}|Z)?)\s+(.+)$")


TOOL_WORDS = {"reqs_check": "Requirements checked", "scaffold": "Project folder", "shots": "Screenshots",
              "contrast": "Colours measured", "freshness": "Freshness checked", "sweep": "Final sweep"}


def friendly_log(text: str) -> str:
    labels = {s["id"]: s["label"] for s in dcstate.STAGES}
    m = re.match(r"^([a-z][a-z0-9_]*)(?:\.py)?:\s*(.*)$", text)
    if m and not text.startswith(("stage ", "feedback recorded")):
        tool, rest = m.group(1), m.group(2)
        if tool == "scaffold":
            return "Project folder set up" if "created" in rest else "Project folder checked"
        if tool == "reqs_check":
            n = re.search(r"requirements (\d+)", rest)
            bad = re.search(r"errors (\d+)", rest)
            if bad and bad.group(1) != "0":
                return f"Requirements checked: {bad.group(1)} problems to fix"
            return "Requirements checked" + (f": {n.group(1)} requirements" if n else "")
        word = TOOL_WORDS.get(tool, tool.replace("_", " ").capitalize())
        return f"{word}: {rest}" if rest else word
    m = re.match(r"^stage (\w+) -> (\w+)(?::\s*(.*))?$", text)
    if m:
        verb = {"done": "done", "doing": "started", "todo": "set to do", "skipped": "not chosen",
                "blocked": "waiting on you"}.get(m.group(2), m.group(2))
        out = f"{labels.get(m.group(1), m.group(1))} {verb}"
        return out + (f": {m.group(3)}" if m.group(3) else "")
    m = re.match(r"^feedback recorded:\s*(.*)$", text)
    if m:
        return f"Correction remembered: {m.group(1)}"
    return text[:1].upper() + text[1:]


def read_log(root: Path, n: int = 10) -> list[dict]:
    text = read_text(root / dcstate.STATE_DIR / "log.md") or ""
    out = []
    for line in text.splitlines():
        m = LOG_RE.match(line.strip())
        if m:
            out.append({"at": parse_iso(m.group(1)), "text": clean(friendly_log(m.group(2)))})
    return list(reversed(out[-n:]))


# ---------------------------------------------------------------- the model

def gather(root: Path | str) -> dict:
    root = Path(root).resolve()
    warnings: list[str] = []
    data = dcstate.normalise(dcstate.load(root))
    stages, current = stages_view(data)
    active = [s for s in stages if s["status"] != "skipped"]
    done = [s for s in active if s["status"] == "done"]
    reqs, counts, counts_fresh = read_reqs(root, warnings)
    proto = prototype_path(root, data)
    roles = read_roles(root, reqs, counts, proto)
    expert = read_expert(root, data, warnings)
    stale = freshness_problems(root, data, warnings)
    blocked = [s for s in stages if s["status"] == "blocked"]
    model = {
        "root": root, "data": data, "now": datetime.now(),
        "customer": clean(data.get("customer") or "Customer"),
        "project": clean(data.get("project") or "Project"),
        "app": clean(data.get("appName") or ""),
        "website": clean(data.get("website") or ""),
        "audience": clean(data.get("audience") or ""),
        "projectType": data.get("projectType"), "releaseModel": data.get("releaseModel"),
        "stages": stages, "current": current, "doneCount": len(done), "activeCount": len(active),
        "blocked": blocked,
        "next": next_text(current["id"] if current else None, data),
        "demo": demo_countdown(data),
        "reqs": reqs, "counts": counts, "countsFresh": counts_fresh,
        "decisions": open_decisions(reqs),
        "map": requirements_map(reqs),
        "palette": read_palette(root, warnings),
        "research": read_research(root),
        "board": read_board(root, data, warnings) or research_starting(data),
        "expert": expert,
        "blueprint": read_blueprint(root, data, warnings, stale.get("solutionBlueprint")),
        # A new build has nothing to keep or fix (DESIGN.md 16.3): its pictures show one class.
        "classes": classes_for(data, reqs),
        "existingSystem": clean(data.get("existingSystem") or "") if data.get("projectType") != "modernisation" else "",
        "engagement": read_engagement(data),
        "roles": roles,
        "journeys": read_journeys(root, reqs, roles),
        "proto": proto,
        "gallery": read_gallery(root, proto, warnings, [r["id"] for r in roles or []]),
        "brd": read_brd_pages(root, data),
        "deliverables": read_deliverables(root, data, stale, expert, proto),
        "feedback": read_feedback(root),
        "log": read_log(root),
        "port": (data.get("preview") or {}).get("port"),
        "frozen": (data.get("prototype") or {}).get("frozenAt"),
        "protoVersion": (data.get("prototype") or {}).get("version"),
        "warnings": warnings,
    }
    return model


def who(model: dict) -> str:
    app = model["app"]
    if app and not app.lower().startswith(model["customer"].lower()):
        return f"{model['customer']} {app}"
    return app or model["customer"]
