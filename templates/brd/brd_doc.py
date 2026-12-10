"""BRD content model and HTML renderer.

Loads the project, the requirement register (02_Requirements/reqs.json) and the
prose Claude writes (05_BRD/brd.json, documented in skills/brd/references/brd-json.md),
checks every cross reference, and renders brd.html.

Every number in the document is computed here from the register. Prose in
brd.json can ask for numbers and cross references with tokens:
  {n:requirements} {nw:openDecisions}  a count as digits or words ({Nw:..} capitalised)
  {sec:rules} {Sec:rules}              "section 9" / "Section 9" (appendices: "Appendix A")
  {screen:board} {Screen:board}        "section 8.2"
  {fig:fig-03} {Fig:fig-03}            "Figure 3"
and **bold**. Nothing else is interpreted; everything is HTML-escaped.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"

# Long dashes are banned everywhere. Built from code points so this file holds none.
DASHES = re.compile("[" + "".join(chr(c) for c in (0x2012, 0x2013, 0x2014, 0x2015, 0x2212)) + "]")
TOKEN = re.compile(r"\{(sec|Sec|screen|Screen|fig|Fig|n|nw|Nw|date):([A-Za-z0-9_.\-]+)\}")
# a date the prose ties to the demonstration ("will be demonstrated on 20 October 2026"): it must be demoDate
DEMO_ON_DATE = re.compile(r"\bdemonstrat\w*\b[^.;]{0,40}?\b(\d{1,2} (?:January|February|March|April|May|June|July|"
                          r"August|September|October|November|December) \d{4})\b", re.I)
BOLD = re.compile(r"\*\*(.+?)\*\*")
# a sub-heading, an optional intro paragraph and a short ("keep") table: never split across pages
KEEP_BLOCK = re.compile(r'<h3>(?:(?!</h3>).)*</h3>\s*(?:<p>(?:(?!</p>).)*</p>\s*)?'
                        r'<table class="[^"]*\bkeep\b[^"]*">(?:(?!</table>).)*</table>', re.S)
SIZING_WORDS = re.compile(
    r"\$\s?\d|\b\d+(\.\d+)?\s*(person[ -])?(days?|weeks?|months?|sprints?|hours?)\b|\bAUD\b|\bdollars?\b",
    re.I)
# A business rule's own limit is not an estimate: "the 10 hour limit", "10 hours a day", "10 hours of driving".
RULE_LIMIT = re.compile(r"\b\d+(\.\d+)?\s*-?\s*(hours?|days?|weeks?)\s+(limit|cap|rule|threshold|maximum|a day|per day|"
                        r"in a day|a week|per week|in a week|of driving|of rest)\b", re.I)

# Outline tick (brand: outline icons only), drawn as vector so no symbol font is embedded. The SVG is hidden
# from the tag tree; a visually hidden Arial "Yes" or "No" beside it is what a screen reader hears.
TICK = ('<svg class="tick" viewBox="0 0 16 16" width="9" height="9" aria-hidden="true"><path d="M3 8.5l3.2 3.2L13 4.8" '
        'fill="none" stroke="#051327" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>')
YES = TICK + '<span class="vh">Yes</span>'
NO = '<span class="dot" aria-hidden="true"></span><span class="vh">No</span>'
# Register identifiers in free text become linked chips (DESIGN.md section 11 pattern; decisions use one letter).
REG_ID = re.compile(r"(?<![\w-])([A-Z][A-Z0-9]{0,5}-\d{2,3})(?![\w-])")
WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
         "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
         "eighteen", "nineteen", "twenty"]
MOSCOW = {"must": "Must", "should": "Should", "could": "Could", "wont": "Won't"}
CLASS_LABEL = {"kept": "Kept", "fixed": "Fixed", "new": "New"}
DIRECTION = {"in": "Inbound", "out": "Outbound", "both": "Both ways"}
PATTERN_WORD = {"rest": "REST", "event": "Events", "file": "File exchange", "connector": "Connector"}
# Chart colours (brd.css carries the same values). Classes use green, amber and blue, each at least 3:1 on
# white and apart in lightness for colour-blind readers; brand red stays for section numbers, markers and
# figure labels. Ordinal data (priority, phase) uses a navy ramp.
CLASS_COLOUR = {"kept": "#2C8C6A", "fixed": "#C47A00", "new": "#3574E3"}
RAMP = ["#051327", "#3F4F67", "#7D8BA0", "#B4BECC"]
SIZE_WORD = {"S": "Small", "M": "Medium", "L": "Large"}
SIZE_WEIGHT = {"S": 1, "M": 2, "L": 3}
# A section that normally opens a new page flows on instead when the page before it is less full than this.
FLOW_BELOW = 0.7
FLOW_SCREEN_BELOW = 0.5     # the same for a screen specification
FIT_SHARE = 0.75            # a figure may shrink into a gap that holds this share of its natural height
MORE_FIG_MM = 96.0          # natural height of a screen's further wide figures (two fit on a page)
CAPTION_MM = 24.0           # room a figure's caption and margins take below the image
# Storyboard thumbnails: two cards a row, each thumbnail THUMB_MM wide, cut from the screenshot around where
# the step's scene asks the eye to look, at twice the scale of a full-width figure (1.3 times when the region
# is wider), so a toast, a refusal or a dialog's text reads at 100 percent zoom.
THUMB_MM = 84.0
THUMB_RATIO = 1.6
FULL_MM = 174.0             # printed width of a full-width figure
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")
# an overlay a journey step may name, so its storyboard detail shows that overlay (build_brd.REGION_KINDS)
STEP_KINDS = [("toast", re.compile(r"\b(toast|snackbar)s?\b", re.I)),
              ("dialog", re.compile(r"\b(dialog|pop-?up|modal)s?\b", re.I)),
              ("notice", re.compile(r"\b(notice|banner)s?\b", re.I))]
# a capture size stated in prose ("1440 by 900", "390 x 844")
SIZE_PAIR = re.compile(r"\b(\d{3,4})\s*(?:by|x|\u00d7)\s*(\d{3,4})\b")
# a phone width stated in the register or prose ("Works at 375 px wide"): some figure that proves it must be
# captured at that width (wider screens are fit claims, not a capture size)
PX_WIDTH = re.compile(r"\b(\d{3})\s*(?:px|pixels?)\b", re.I)
PHONE_WIDTHS = range(300, 768)
# a capture width stated in words: "captured at 375 px", "screenshots at 390 pixels", "375 pixels wide"
CAPTURE_PX = re.compile(r"\b(?:captur\w*|screenshots?|screen\s*shots?|shots?|taken|shown|printed|drawn)\b[^.;:]{0,60}?"
                        r"\b(\d{3,4})\s*(?:px|pixels?)\b|\b(\d{3,4})\s*(?:px|pixels?)[\s-]+wide\b", re.I)
RATING = {"low": 1, "medium": 2, "high": 3}
# first names that are also everyday words: never replaced on their own
COMMON_WORD_NAMES = {"will", "may", "june", "april", "august", "grace", "hope", "faith", "joy", "bill", "mark", "rose",
                     "max", "sky", "jack", "pat", "sue", "ray", "dawn", "summer", "victor", "frank", "drew", "chase"}
# overlay types that are dialogs (a scene captured with one open must name one opened from its screen)
DIALOG_TYPES = {"modal", "dialog", "drawer", "sheet", "bottom sheet", "popover", "full screen", "confirmation"}
# the prototype's demonstration, told in the past or the future: a BRD dated before the demo date says the
# prototype will be demonstrated; one dated after it may say it was
PAST_DEMO = re.compile(r"\b(?:has|have|had)\s+been\s+(?:demonstrated|demoed|presented|walked\s+through)\b|"
                       r"\b(?:was|were)\s+(?:demonstrated|demoed|presented|walked\s+through)\b|"
                       r"\bwe\s+(?:demonstrated|demoed|presented)\b|\bsince\s+the\s+(?:demonstration|demo)\b|"
                       r"\bthe\s+(?:demonstration|demo)\s+(?:told|showed|covered|walked|ran|went)\b|"
                       r"(?<!be )\bdemonstrated\s+(?:on|to|at|in)\b", re.I)
FUTURE_DEMO = re.compile(r"\bwill\s+be\s+(?:demonstrated|demoed|presented|walked\s+through)\b|"
                         r"\bthe\s+(?:demonstration|demo)\s+will\s+(?:tell|show|cover|walk)\b|"
                         r"\b(?:before|at)\s+the\s+(?:coming|upcoming)\s+(?:demonstration|demo)\b", re.I)
# a new build has no kept or fixed class: these words used as a class in brd.json prose are flagged
CLASS_WORDS = re.compile(r"\b(?:Kept|Fixed)\b|\b[Kk]ept\b[^.]{0,24}\b[Ff]ixed\b")

# Every top-level field brd.json may carry (skills/brd/references/brd-json.md). A misspelt field
# would silently drop content, so anything else is an error.
BRD_FIELDS = {
    "schema", "version", "date", "status", "coverTitle", "coverSubtitle", "history", "confirming", "readers",
    "notThis", "sources", "purpose", "background", "objectives", "rolesIntro", "roleNotes", "capabilities",
    "currentState", "workToday", "journeysIntro", "journeys", "areaNotes", "screensIntro", "screens", "overlays",
    "figureText", "rulesIntro", "ruleNotes", "integrationNotes", "nfrNotes", "data", "scaffolding",
    "workPackageNotes", "licensing", "customerEffort", "accelerators", "assumptions", "dependencies",
    "decisionNotes", "nextSteps", "closingNextStep", "glossary", "risks", "components",
}
SCREEN_FIELDS = {"id", "title", "route", "purpose", "roles", "intro", "figures", "onScreen", "states", "opens",
                 "enforces", "rules", "size", "complexity", "considerations", "parts"}
OVERLAY_FIELDS = {"name", "type", "from", "shell", "behaviour", "figures"}
WORK_TODAY_FIELDS = {"paragraphs", "process", "source", "steps", "withApp", "existingProduct"}

# key, title, starts a new page
SECTION_DEFS = [
    ("purpose", "Purpose and scope", True),
    ("background", "Background", True),
    ("objectives", "Objectives and success measures", False),
    ("roles", "Roles", True),
    ("current", "Current state", True),
    ("today", "How the work is done today", True),
    ("journeys", "Journeys", True),
    ("requirements", "Functional requirements", True),
    ("screens", "Screen specifications", True),
    ("components", "Reusable components", True),
    ("rules", "Business rules", True),
    ("integrations", "Integrations", False),
    ("nfr", "Non-functional requirements", False),
    ("data", "Data", True),
    ("scaffolding", "Prototype scaffolding, not part of the build", False),
    ("workpackages", "Work packages", True),
    ("accelerators", "PhoenixDX accelerators to evaluate", False),
    ("assumptions", "Assumptions and dependencies", True),
    ("decisions", "Open decisions", False),
    ("nextsteps", "Next steps", False),
]
APPENDIX_DEFS = [("traceability", "A", "Requirement traceability"), ("glossary", "B", "Glossary")]


def words(n: int, cap: bool = False) -> str:
    w = WORDS[n] if 0 <= n < len(WORDS) else str(n)
    return w[0].upper() + w[1:] if cap else w


def plural(n: int, word: str, many: str | None = None, spelt: bool = False) -> str:
    """'1 screen', '2 screens', 'two screens'."""
    num = words(n) if spelt else str(n)
    return f"{num} {word if n == 1 else (many or word + 's')}"


def hash_role(hash_: str) -> str | None:
    """'#/board?role=dispatcher&scene=x' -> 'dispatcher'."""
    from urllib.parse import parse_qs
    q = (hash_ or "").split("?", 1)[1] if "?" in (hash_ or "") else ""
    return (parse_qs(q).get("role") or [None])[0]


def fmt_date(v) -> str:
    """DD Month YYYY. Accepts YYYY-MM-DD, an ISO datetime, a date, or None (today)."""
    if v is None or v == "":
        d = date.today()
    elif isinstance(v, (date, datetime)):
        d = v if isinstance(v, date) else v.date()
    else:
        s = str(v)
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00")).date()
        except ValueError:
            return s
    return d.strftime("%d %B %Y")


def _iso(v):
    """A YYYY-MM-DD (or ISO datetime) value as a date, else None."""
    if isinstance(v, (date, datetime)):
        return v if isinstance(v, date) else v.date()
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).date()
    except ValueError:
        return None


def issue_date(brd: dict):
    """The BRD's one date, as written in brd.json: the current version's history row, else brd.json date.
    None when neither gives one. The build, the sizing workbook and every page use this, never the build day."""
    brd = brd or {}
    ver = str(brd.get("version") or "1.0")
    row = next((x for x in (brd.get("history") or []) if isinstance(x, dict) and str(x.get("version")) == ver), {})
    return row.get("date") or brd.get("date") or None


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def nospace(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def split_ref(s: str):
    """'00_Inputs/brief.pdf p3' -> ('00_Inputs/brief.pdf', 'p3'). A plain path has no ref."""
    m = re.match(r"^(.*?\.[A-Za-z0-9]{1,5})(?:\s+(.+))?$", (s or "").strip())
    return (m.group(1), m.group(2) or "") if m else ((s or "").strip(), "")


def route_of(hash_: str) -> str:
    """'#/board?role=x&scene=y' -> 'board'."""
    h = (hash_ or "").lstrip("#").lstrip("/")
    return h.split("?", 1)[0].strip("/")


def hash_key(hash_: str) -> tuple:
    """'#/board?scene=y&role=x&shot=1' -> ('board', (('role', 'x'), ('scene', 'y'))), for matching links."""
    from urllib.parse import parse_qsl
    h = (hash_ or "").strip().lstrip("#").lstrip("/")
    route, _, q = h.partition("?")
    return route.strip("/"), tuple(sorted((k, v) for k, v in parse_qsl(q) if k != "shot"))


def and_join(items, last="and") -> str:
    items = [str(x) for x in items if x]
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + f" {last} " + items[-1]


SOFT_SUFFIX = re.compile(r"(?<=[a-z]{4})(ments?|tions?|ings?|ness|ances?|ences?|ities|ity|ables?)$")


def soft_hyphens(escaped: str) -> str:
    """Already escaped text with a soft hyphen before a common suffix of every word of ten letters or more
    ("appoint-ments", "Excep-tions"), so a narrow matrix heading breaks inside the word instead of running into
    the next column."""
    return re.sub(r"[A-Za-z]{10,}", lambda m: SOFT_SUFFIX.sub(lambda n: "&shy;" + n.group(0), m.group(0)), escaped)


def lower_first(s: str) -> str:
    """'Approve overtime' -> 'approve overtime', but 'DG check' stays."""
    s = str(s or "")
    return s[0].lower() + s[1:] if len(s) > 1 and s[1].islower() else s


def is_answered(d: dict) -> bool:
    return bool(str(d.get("answer") or "").strip())


def _strings(obj, path):
    """(json path, text) for every string in a JSON value."""
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _strings(v, f"{path}[{i}]")


def size_claims(text: str, sizes: set) -> list:
    """Capture sizes a text states that no figure was captured at, as (the words, the size named): "N by M" pairs,
    a width named near capture wording ("captured at 375 px", "screenshots at 390 pixels") and any phone width
    "N px wide" or "N pixels wide" (a phone width the document names must be one its figures show). sizes:
    {(w, h)} of the figures. Empty when everything agrees or there are no figures."""
    if not sizes:
        return []
    widths = {w for w, _ in sizes}
    out = []
    for m in SIZE_PAIR.finditer(text):
        pair = (int(m.group(1)), int(m.group(2)))
        if pair not in sizes:
            out.append((m.group(0), f"{pair[0]} by {pair[1]}"))
    for m in CAPTURE_PX.finditer(text):
        w = int(m.group(1) or m.group(2))
        if w not in widths and (m.group(1) or w in PHONE_WIDTHS):
            a = max(0, text.rfind(".", 0, m.start()) + 1)
            b = text.find(".", m.end())
            out.append((" ".join(text[a:b if b > 0 else len(text)].split())[:140], f"{w} px"))
    return out


def brief_day(root: Path) -> dict | None:
    """The day today and the day with the app as the plan stage wrote them in 02_Requirements/brief.md section 2
    (### How the work is done today, ### The day with <App>: one table row per step), in brd.json workToday's
    shape. A new build whose brd.json has no workToday still gets its section from them. None without both."""
    p = Path(root) / "02_Requirements" / "brief.md"
    if not p.is_file():
        return None
    text = p.read_text(encoding="utf-8", errors="replace")

    def table(head_rx):
        m = re.search(head_rx, text, re.M)
        if not m:
            return []
        rows = []
        for line in text[m.end():].splitlines():
            t = line.strip()
            if t.startswith("#") and rows:
                break
            if not t.startswith("|"):
                if rows and t:
                    break
                continue
            cells = [c.strip().strip("`").strip() for c in t.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            rows.append(cells)
        if len(rows) < 2:
            return []
        head = [h.lower() for h in rows[0]]
        return [dict(zip(head, r)) for r in rows[1:]]

    def col(row, *names):
        for k, v in row.items():
            if any(k.startswith(n) for n in names):
                return v
        return ""

    def yes(v):
        return str(v).strip().lower() in ("yes", "y", "true")

    def wait(v):
        return "" if str(v).strip().lower() in ("", "none", "no", "-") else str(v).strip()

    today = table(r"^###\s+How the work is done today\s*$")
    withs = table(r"^###\s+The day with\b.*$")
    if not today or not withs:
        return None
    m = re.search(r"\*\*The process:\*\*\s*([^,.\n]+)", text)
    steps = []
    for r in today:
        basis = col(r, "basis")
        st = {"step": col(r, "step"), "who": col(r, "who"), "handoff": yes(col(r, "hand")), "wait": wait(col(r, "wait")),
              "wrong": col(r, "what goes wrong", "wrong"), "basis": basis}
        if basis.strip().lower() == "illustrative":
            st["illustrative"] = True
        if "wait is illustrative" in basis.lower():
            st["waitIllustrative"] = True
        steps.append(st)
    after = []
    for r in withs:
        scene = col(r, "scene")
        screen = re.match(r"#/([\w-]+)", scene) or re.match(r"([\w-]+)\.", scene)
        after.append({"step": col(r, "step"), "who": col(r, "who"), "handoff": yes(col(r, "hand")),
                      "wait": wait(col(r, "wait")), "screen": screen.group(1) if screen else "",
                      "reqs": REG_ID.findall(col(r, "requirements", "reqs"))})
    proc = m.group(1).strip() if m else ""
    return {"process": proc[:1].upper() + proc[1:], "steps": steps, "withApp": after}


def load_blueprint(root: Path) -> tuple:
    """(02_Requirements/blueprint.json as a dict, or None; a warning or None). The solution-design skill writes it
    (skills/solution-design/references/blueprint-json.md); a project without one builds exactly as before."""
    p = Path(root) / "02_Requirements" / "blueprint.json"
    if not p.is_file():
        return None, None
    try:
        bp = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        return None, f"02_Requirements/blueprint.json could not be read ({e}); the BRD is built without it."
    return (bp, None) if isinstance(bp, dict) else (None, "02_Requirements/blueprint.json is not one JSON object; "
                                                          "the BRD is built without it.")


def overlay_map(brd: dict) -> tuple:
    """({screen id: [overlays it opens]}, {screen id: [app shell overlays on it]}) from brd.json overlays[].from: the
    one source of what each screen opens. An overlay marked "shell" opens from every screen in its from (every screen
    when from is empty) and is never counted as a screen's own."""
    overlays = [o for o in (brd or {}).get("overlays") or [] if isinstance(o, dict)]
    sids = [s.get("id") for s in (brd or {}).get("screens") or [] if isinstance(s, dict)]
    own = {sid: [o for o in overlays if not o.get("shell") and sid in as_list(o.get("from"))] for sid in sids}
    shell = {sid: [o for o in overlays if o.get("shell") and (not as_list(o.get("from")) or sid in as_list(o.get("from")))]
             for sid in sids}
    return own, shell


def _state_names(c) -> list:
    out = []
    for st in as_list(c.get("states")):
        if isinstance(st, str):
            out.append(st)
        elif isinstance(st, dict):
            out.append(str(st.get("label") or st.get("name") or st.get("id") or "").strip())
    return [x for x in out if x]


def blueprint_components(bp: dict | None, screen_ids) -> list:
    """blueprint.json components in the BRD's shape: name, purpose, the screens that use them (its usedOn and the
    screen map), its states as what makes it more than a widget, and its relative size. Never an estimate: the
    blueprint carries S, M or L only. Empty without a blueprint."""
    bp = bp or {}
    comps = [c for c in as_list(bp.get("components")) if isinstance(c, dict) and c.get("name")]
    on_map = {}
    for row in as_list(bp.get("screenMap")):
        if isinstance(row, dict):
            for cid in as_list(row.get("components")):
                on_map.setdefault(cid, []).append(row.get("screen"))
    scr = set(screen_ids)
    out = []
    for c in comps:
        used = list(dict.fromkeys([x for x in as_list(c.get("usedOn")) + on_map.get(c.get("id"), []) if x in scr]))
        states = _state_names(c)
        note = str(c.get("buildNote") or c.get("complexity") or "").strip()
        if states:
            note = (f"{words(len(states), True)} state{'s' if len(states) != 1 else ''}: "
                    f"{and_join([lower_first(x) for x in states])}." + (f" {note}" if note else ""))
        out.append({"component": c.get("name"), "what": c.get("purpose") or c.get("what") or "",
                    "usedBy": used, "buildNote": note, "size": c.get("size"), "id": c.get("id"), "fromBlueprint": True})
    return out


def compute_counts(reqs: dict) -> dict:
    R = reqs.get("requirements") or []
    c = {
        "requirements": len(R),
        "areas": len(reqs.get("areas") or []),
        "roles": len(reqs.get("roles") or []),
        "rules": len(reqs.get("rules") or []),
        "integrations": len(reqs.get("integrations") or []),
        "nfr": len(reqs.get("nonFunctional") or []),
        "workPackages": len(reqs.get("workPackages") or []),
        "decisions": len(reqs.get("decisions") or []),
        "openDecisions": sum(1 for d in reqs.get("decisions") or [] if not is_answered(d)),
        "answeredDecisions": sum(1 for d in reqs.get("decisions") or [] if is_answered(d)),
        "openQuestions": sum(1 for r in R if r.get("openQuestion")),
        "withScene": sum(1 for r in R if r.get("scene")),
    }
    cls = Counter(r.get("class") for r in R)
    for k in ("kept", "fixed", "new"):
        c[k] = cls.get(k, 0)
    mos = Counter(r.get("moscow") for r in R)
    for k in MOSCOW:
        c[k] = mos.get(k, 0)
    ph = Counter(int(r.get("phase") or 1) for r in R)
    for p in sorted(ph):
        c[f"phase{p}"] = ph[p]
    c["phases"] = len(ph)
    sz = Counter(r.get("size") for r in R)
    for k in ("S", "M", "L"):
        c[f"size{k}"] = sz.get(k, 0)
    return c


class Doc:
    """Everything the renderer needs, plus the problems it found."""

    def __init__(self, root: Path, proj: dict, reqs: dict, brd: dict, figures: list,
                 shots_dir: Path, build_dir: Path, draft: bool = False):
        self.root = Path(root)
        self.proj = proj
        self.reqs = reqs
        self.brd = brd or {}
        self.figs_in = figures or []
        self.shots_dir = Path(shots_dir)
        self.build_dir = Path(build_dir)
        self.draft = draft
        self.errors: list[str] = []
        self.warnings: list[str] = []

        self.R = reqs.get("requirements") or []
        self.req = {r["id"]: r for r in self.R if r.get("id")}
        self.areas = reqs.get("areas") or []
        self.area = {a["prefix"]: a for a in self.areas}
        self.roles = reqs.get("roles") or []
        self.role = {r["id"]: r for r in self.roles}
        self.rule = {r["id"]: r for r in reqs.get("rules") or []}
        self.integ = {r["id"]: r for r in reqs.get("integrations") or []}
        self.nfr = {r["id"]: r for r in reqs.get("nonFunctional") or []}
        self.wps = reqs.get("workPackages") or []
        self.wp = {w["id"]: w for w in self.wps}
        self.decs = reqs.get("decisions") or []
        self.dec = {d["id"]: d for d in self.decs}
        self.screens = self.brd.get("screens") or []
        self.screen = {s.get("id"): s for s in self.screens}
        # reqs.json may carry an optional screens list mirroring DEMO.screens
        self.reg_screens = {s.get("id"): s for s in reqs.get("screens") or [] if isinstance(s, dict)}
        # the prototype's own screen list (written by figures_from_scenes.py): who can really open each screen
        self.demo_screens, self.demo_roles, self.lens, self.scene_notes = {}, {}, {}, {}
        self.scene_look = {}             # (screen, scene) -> the CSS selector the scene asks the eye to look at
        self.scene_looktext = {}         # (screen, scene) -> what the scene says is there to see (its lookText)
        self.scene_dialogs = {}          # a scene's link (hash_key) -> labels of the dialogs open in it, as replayed
        self.today = None                # the prototype's pinned sample day (DATA.today), YYYY-MM-DD
        # the prototype's opening page as it really is (DATA.opening: how many of each beat), so the scaffolding
        # list names only what is there; opening_read is False when demo-model.json predates the export
        self.opening, self.opening_read = None, False
        self.devices = None              # role -> {"kind": "phone"|"tablet"|"desktop", "w", "h"} as the prototype renders it
        self.names = []                  # (fictional name, how the BRD says it): personas by role, seed people by kind
        dm = self.build_dir / "demo-model.json"
        if dm.is_file():
            try:
                model = json.loads(dm.read_text(encoding="utf-8"))
                self.demo_screens = {s.get("id"): s for s in model.get("screens") or [] if isinstance(s, dict)}
                self.demo_roles = {r.get("id"): r for r in model.get("roles") or [] if isinstance(r, dict)}
                self.lens = model.get("lens") if isinstance(model.get("lens"), dict) else {}
                self.today = model.get("today") if _iso(model.get("today") or "") else None
                if "opening" in model:
                    self.opening_read = True
                    self.opening = model["opening"] if isinstance(model.get("opening"), dict) else None
                for sc in model.get("scenes") or []:
                    if not isinstance(sc, dict) or not sc.get("hash"):
                        continue
                    k = hash_key(sc["hash"])
                    scene = dict(k[1]).get("scene")
                    if not scene:
                        continue
                    if sc.get("lookText"):
                        self.scene_looktext[(k[0], scene)] = str(sc["lookText"])
                    if sc.get("dialog"):
                        self.scene_dialogs[k] = [str((x or {}).get("label") or "") for x in as_list(sc["dialog"])]
                if isinstance(model.get("devices"), dict):
                    self.devices = {k: v for k, v in model["devices"].items() if isinstance(v, dict)}
                seen = set()
                reg_roles = {x.get("id"): x for x in reqs.get("roles") or [] if isinstance(x, dict)}
                for r in model.get("roles") or []:
                    if not isinstance(r, dict):
                        continue
                    nm = str(r.get("persona") or "").strip()
                    role = reg_roles.get(r.get("id")) or r
                    if nm and nm not in seen:
                        seen.add(nm)
                        self.names.append((nm, f"the {role.get('name') or r.get('name') or r.get('id')}"))
                for x in model.get("people") or []:
                    nm = str((x or {}).get("name") or "").strip()
                    if nm and nm not in seen:
                        seen.add(nm)
                        kind = str(x.get("kind") or "person").strip().lower() or "person"
                        self.names.append((nm, f"{'an' if kind[:1] in 'aeiou' else 'a'} {kind}"))
                self.names.sort(key=lambda kv: -len(kv[0]))
                for sc in model.get("scenes") or []:
                    if isinstance(sc, dict) and sc.get("hash") and sc.get("look"):
                        k = hash_key(sc["hash"])
                        scene = dict(k[1]).get("scene")
                        if scene:
                            self.scene_look[(k[0], scene)] = sc["look"]
                # scene notes say what state a screenshot shows: keyed by the full link, and by screen and
                # scene alone so a figure taken as another role still finds them
                for sc in model.get("scenes") or []:
                    if isinstance(sc, dict) and sc.get("hash") and sc.get("notes"):
                        k = hash_key(sc["hash"])
                        self.scene_notes[k] = sc["notes"]
                        scene = dict(k[1]).get("scene")
                        if scene:
                            self.scene_notes.setdefault((k[0], scene), sc["notes"])
            except (json.JSONDecodeError, OSError) as e:
                self.warn(f"05_BRD/build/demo-model.json could not be read ({e}); screen users come from the requirements.")
        # the solution blueprint (02_Requirements/blueprint.json, written by the solution-design skill), when there
        # is one, is the source for the components, the integration patterns, the data entities and what each work
        # package builds; its absence changes nothing
        self.blueprint, bp_err = load_blueprint(self.root)
        if bp_err:
            self.warn(bp_err)
        self.bp_components = self._blueprint_components()
        self.components = self.bp_components if self.bp_components else (self.brd.get("components") or [])
        if self.bp_components and self.brd.get("components"):
            self.warn("brd.json components is ignored: 02_Requirements/blueprint.json holds the components, so the BRD "
                      "and the sizing workbook print the blueprint's. Remove components from brd.json.")
        self.risks = self.brd.get("risks") or []
        self.new_build = self.proj.get("projectType") == "new-build"
        # a new build whose brd.json has no workToday takes the day from the brief's two tables (the plan stage's)
        self.work_today_from_brief = False
        if self.new_build and not self.brd.get("workToday"):
            bd = brief_day(self.root)
            if bd:
                self.brd = dict(self.brd, workToday=bd)
                self.work_today_from_brief = True
        self.flow_keys: set = set()      # sections told to flow on (set by build_brd.py from measured page fill)
        self.page_keys: set = set()      # follow-on sections told to open a page, to share a thin last page
        self.parts_first: set = set()    # screens whose named parts print above a main figure that did not fit
        self.fig_fit: dict = {}          # figure number -> image height in mm, to close a gap before it
        self.push_heads: set = set()     # heading text found alone at the foot of a page: starts a page instead
        self.scr_newpage: set = set()    # flowed screens whose header was stranded at a page foot: open a page again
        self.tight_toc = False           # the contents ran a few lines onto a page of their own: set them closer
        self.glance_level = 0            # At a glance ran onto a second page: each level sets it tighter (0 to 3)
        # where each figure's scene asks the eye to look, measured in the prototype (build_brd.locate_regions):
        # {figure id: {"vw", "vh", "rects": {selector: [x, y, w, h] in CSS px}}}
        self.regions: dict = {}
        self.regions_fresh = False       # set by build_brd.py once the regions are measured for this prototype
        rp = self.build_dir / "regions.json"
        if rp.is_file():
            try:
                self.regions = (json.loads(rp.read_text(encoding="utf-8")) or {}).get("figures") or {}
            except (json.JSONDecodeError, OSError):
                self.regions = {}
        self._print: dict = {}
        self._print_bytes = 0
        self._date = None
        self._crops: dict = {}
        self.faded_steps: dict = {}      # storyboard details whose edges had to fade over text (build report)
        self.trimmed_steps: dict = {}    # storyboard details that left out a word an edge would cut (build report)
        # overlays: overlays[].from is the one source of what each screen opens. An overlay marked "shell" belongs
        # to the app shell (a command palette, a persona menu): it opens from every screen in its from (every
        # screen when from is empty) and is left out of each screen's own count.
        self.overlays = [o for o in self.brd.get("overlays") or [] if isinstance(o, dict)]
        self.shell_overlays = [o for o in self.overlays if o.get("shell")]
        self.screen_overlays, self.shell_for = overlay_map(self.brd)
        self.counts = compute_counts(reqs)
        self.counts["screens"] = len(self.screens)
        self.counts["overlays"] = len(self.overlays)
        self.counts["shellOverlays"] = len(self.shell_overlays)
        self.counts["screenOverlays"] = len(self.overlays) - len(self.shell_overlays)
        self.counts["components"] = len(self.components)
        self.counts["risks"] = len(self.risks)
        # where each kind of register id is anchored, for linked chips in free text
        self.id_anchor = {}
        for prefix, ids in (("req", self.req), ("rule", self.rule), ("int", self.integ), ("nfr", self.nfr),
                            ("wp", self.wp), ("dec", self.dec)):
            for i in ids:
                self.id_anchor.setdefault(i, f"{prefix}-{i}")

        self._check_register()
        self._plan_sections()
        self._plan_figures()
        self.counts["figures"] = len(self.figures)
        self._check_overlays()
        self._check_claims()
        self._check_new_build()
        self._ctx = ""

    # ------------------------------------------------------------------ problems
    def err(self, msg: str):
        self.errors.append(msg)

    def warn(self, msg: str):
        self.warnings.append(msg)

    # ------------------------------------------------------------------ the solution blueprint, when there is one
    def _blueprint_components(self) -> list:
        return blueprint_components(self.blueprint, [x.get("id") for x in self.screens])

    def bp_integration(self, iid) -> dict:
        bp = self.blueprint or {}
        return next((x for x in as_list((bp.get("architecture") or {}).get("integrations"))
                     if isinstance(x, dict) and x.get("id") == iid), {})

    def bp_wp_components(self, wid) -> list:
        """The component names a work package builds, from blueprint.json buildApproach.workPackages."""
        bp = self.blueprint or {}
        names = {c.get("id"): c.get("name") for c in as_list(bp.get("components")) if isinstance(c, dict)}
        for w in as_list((bp.get("buildApproach") or {}).get("workPackages")):
            if isinstance(w, dict) and w.get("id") == wid:
                return [names.get(x, x) for x in as_list(w.get("components"))]
        return []

    def bp_entities(self) -> list:
        """blueprint.json architecture.entities as the BRD's data entities (name, purpose, key fields, phase)."""
        bp = self.blueprint or {}
        out = []
        for e in as_list((bp.get("architecture") or {}).get("entities")):
            if isinstance(e, dict) and e.get("name"):
                kf = e.get("keyFields")
                out.append({"name": e["name"], "purpose": e.get("purpose") or e.get("notes") or e.get("what") or "",
                            "fields": ", ".join(str(x) for x in kf) if isinstance(kf, list) else str(kf or ""),
                            "phase": e.get("phase") or 1})
        return out

    def bp_accelerators(self) -> list:
        """blueprint.json buildApproach.accelerators ({name, what, for, status}) in the BRD's shape. Each is to
        evaluate, never promised, so the status is not printed as a commitment."""
        bp = self.blueprint or {}
        out = []
        for a in as_list((bp.get("buildApproach") or {}).get("accelerators")):
            if isinstance(a, dict) and a.get("name"):
                wps = as_list(a.get("for")) + as_list(a.get("appliesTo")) + as_list(a.get("workPackages"))
                out.append({"name": a["name"],
                            "application": a.get("what") or a.get("application") or a.get("why") or a.get("note") or "",
                            "appliesTo": [x for x in dict.fromkeys(wps) if x in self.wp]})
        return out

    # ------------------------------------------------------------------ overlays: one source
    def opens_of(self, sid) -> list:
        """The overlays a screen opens, from overlays[].from (app shell overlays are not counted here)."""
        return self.screen_overlays.get(sid) or []

    @staticmethod
    def _words_of(s) -> set:
        stop = {"with", "from", "that", "this", "your", "their", "over", "into", "only", "about", "what", "when"}
        return {w for w in re.findall(r"[a-z]{4,}", str(s or "").lower()) if w not in stop}

    def overlay_for_dialog(self, sid, label, fid=None):
        """The overlay a dialog captured on a screen is: the dialog-type overlay opened from that screen (or the app
        shell) that names the figure in its `figures`, else one sharing a word with the dialog's title, else the
        screen's only dialog-type overlay of its own (an app shell overlay is matched by name only)."""
        own = [o for o in self.opens_of(sid) if str(o.get("type") or "").lower() in DIALOG_TYPES]
        cands = own + [o for o in self.shell_for.get(sid, []) if str(o.get("type") or "").lower() in DIALOG_TYPES]
        if fid:
            pick = [o for o in cands if fid in as_list(o.get("figures"))]
            if pick:
                return pick[0], cands
        lw = self._words_of(label)
        named = [o for o in cands if lw & self._words_of(o.get("name")) and not as_list(o.get("figures"))]
        return (named or (own if len(own) == 1 else []) or [None])[0], cands

    def dialog_figures(self) -> list:
        """(figure, dialog label) for every figure whose scene was captured with a dialog open: from the scene
        replay figures_from_scenes.py records, and from the regions the build measures at each figure's link."""
        out = []
        for f in self.figures:
            if f["kind"] != "screen":
                continue
            # the replay was at the scene's own link: a figure of the same scene as another role is measured instead
            labels = [x for x in self.scene_dialogs.get(hash_key(f.get("hash") or ""), []) if x is not None]
            if not labels and ((self.regions.get(f["id"]) or {}).get("kinds") or {}).get("dialog") and self.regions_fresh:
                labels = [(self.regions[f["id"]].get("dialogLabel") or "")]
            for lab in labels:
                out.append((f, lab))
        return out

    def _check_overlays(self):
        """overlays[].from is the one source of what each screen opens: screens[].opens, when given, must agree with
        it, and every dialog a figure was captured with must be an overlay opened from that screen."""
        names = {}
        for i, o in enumerate(self.overlays, 1):
            where = f"brd.json overlays[{i}] '{o.get('name', '?')}'"
            for k in o:
                if k not in OVERLAY_FIELDS:
                    self.err(f"{where} has an unknown field '{k}' ({', '.join(sorted(OVERLAY_FIELDS))}).")
            if not o.get("name") or not o.get("type"):
                self.err(f"{where} needs a name and a type (Modal, Drawer, Popover, Toast, Full screen, Menu).")
            key = str(o.get("name", "")).lower()
            if key in names:
                self.err(f"{where}: the name is used twice; each overlay is listed once with every screen it opens from.")
            names[key] = o
            if not o.get("shell") and not as_list(o.get("from")):
                self.err(f"{where} has no from: list the screens that open it, or mark it \"shell\": true when the "
                         "app shell opens it from every screen.")
            for x in as_list(o.get("from")):
                if x not in self.screen:
                    self.err(f"{where}: unknown screen '{x}' in from.")
        for s in self.screens:
            sid = s.get("id")
            if "opens" not in s:
                continue
            given = {str(x).lower() for x in as_list(s.get("opens"))}
            shell = {str(o.get("name", "")).lower() for o in self.shell_overlays}
            own = {str(o.get("name", "")).lower() for o in self.opens_of(sid)}
            if given & shell:
                self.err(f"brd.json screens.{sid}.opens names the app shell's {and_join(sorted(given & shell))}: leave "
                         "shell overlays out of a screen's opens (the specification lists them apart).")
            if given - shell != own:
                miss, extra = sorted(own - given), sorted(given - shell - own)
                self.err(f"brd.json screens.{sid}.opens disagrees with overlays[].from"
                         + (f": from also opens {and_join(miss)} here" if miss else "")
                         + (f"{';' if miss else ':'} {and_join(extra)} is not opened from '{sid}' in overlays[].from"
                            if extra else "")
                         + ". Remove opens (the build reads overlays[].from) or make the two agree.")
        for f, label in self.dialog_figures():
            o, cands = self.overlay_for_dialog(f["screen"], label, f["id"])
            if o is None:
                self.err(f"Figure {f['n']} ({f['id']}) was captured with the dialog '{label or 'untitled'}' open on "
                         f"'{f['screen']}', but no overlay in brd.json opened from that screen is it"
                         + (f" (by name, the dialogs opened there are {and_join([str(c.get('name')) for c in cands])})"
                            if cands else "")
                         + f". Add it to overlays with from [\"{f['screen']}\"], or name {f['id']} in the right "
                         "overlay's figures.")
        for o in self.overlays:
            for fid in as_list(o.get("figures")):
                g = next((x for x in self.figures if x["id"] == fid), None)
                if g is None:
                    self.err(f"brd.json overlay '{o.get('name')}': figures names {fid}, which is not a figure.")
                elif g["screen"] not in as_list(o.get("from")) and not o.get("shell"):
                    self.err(f"brd.json overlay '{o.get('name')}': {fid} is on '{g['screen']}', which is not in its from.")

    def _check_look_in_view(self):
        """A figure whose scene asks the eye to look at a small element (a proof card, a notice) that runs off the
        foot of the screenshot shows only part of what it is there to prove. A large region that carries on below
        (a list, a grid) is normal and is not reported."""
        for f in self.figures:
            reg = self.regions.get(f["id"]) or {}
            look, vh = reg.get("look"), reg.get("vh")
            box = ((reg.get("boxes") or {}).get(look) or (reg.get("rects") or {}).get(look)) if look else None
            if box and vh and box[3] < 0.25 * vh and box[1] < vh - 1 <= box[1] + box[3]:
                self.warn(f"Figure {f['n']} ({f['id']}): what its scene asks the eye to look at ({look}) runs off the "
                          f"foot of the {reg.get('vw')} by {vh} screenshot, so the figure shows only part of it. The "
                          "prototype's scene should bring it into view in screenshot mode (tell the prototype's "
                          "owner); until then the caption should not claim what is cut off.")

    def overlay_figures(self, o) -> list:
        """The figures that show an overlay open: dialogs captured on its screens and matched to it by name, and
        toasts measured in the figures of its screens."""
        out = []
        typ = str(o.get("type") or "").lower()
        frm = set(as_list(o.get("from"))) if not o.get("shell") or as_list(o.get("from")) else set(self.screen)
        for f, label in self.dialog_figures():
            if f["screen"] in frm and typ in DIALOG_TYPES and self.overlay_for_dialog(f["screen"], label, f["id"])[0] is o:
                out.append(f)
        if typ == "toast":
            out += [f for f in self.figures if f["screen"] in frm and self._shows_kind(f, "toast")]
        return list({f["n"]: f for f in out}.values())

    # ------------------------------------------------------------------ claims that must agree with the evidence
    def _check_claims(self):
        """A phone width a requirement, a non-functional need or the prose names must be one some proving figure
        was captured at; the prototype's demonstration is told in the tense the document date allows."""
        widths = lambda figs: {int(f.get("width") or 1440) for f in figs}  # noqa: E731
        for r in self.R:
            blob = " ".join([str(r.get("statement") or "")] + [str(x) for x in as_list(r.get("acceptance"))])
            figs = [f for f in self.figs_in if r["id"] in as_list(f.get("reqs"))]
            for m in PX_WIDTH.finditer(blob):
                w = int(m.group(1))
                if w in PHONE_WIDTHS and figs and w not in widths(figs):
                    shown = and_join([f"Figure {self.fignum.get(f['id'], '?')}" for f in figs])
                    self.warn(f"{r['id']} names {m.group(0)}, but {shown}, which prove{'s' if len(figs) == 1 else ''} it, "
                              f"{'was' if len(figs) == 1 else 'were'} captured {and_join(sorted(map(str, widths(figs))))} "
                              f"wide. Run figures_from_scenes.py (it captures phone screens at the width the register "
                              "names), then shots.py.")
        for n in self.nfr.values():
            for m in PX_WIDTH.finditer(str(n.get("statement") or "")):
                w = int(m.group(1))
                if w in PHONE_WIDTHS and self.figs_in and w not in widths(self.figs_in):
                    self.warn(f"{n.get('id')} names {m.group(0)}, but no figure was captured at that width.")
        # tense: a document dated before the demo date says the prototype will be demonstrated, never that it was
        demo, docd = _iso(self.proj.get("demoDate") or ""), _iso(issue_date(self.brd) or "")
        if demo and docd:
            rx, when = (PAST_DEMO, "before") if demo > docd else (FUTURE_DEMO, "after")
            for path, text in _strings(self.brd, "brd.json"):
                for m in rx.finditer(text):
                    a = max(0, text.rfind(".", 0, m.start()) + 1)
                    b = text.find(".", m.end())
                    self.warn(f"{path} says \"{text[a:b if b > 0 else len(text)].strip()}\", but the document is dated "
                              f"{fmt_date(docd)}, {when} the demonstration on {fmt_date(demo)} (project.json demoDate). "
                              + ("Say it will be demonstrated." if when == "before" else "Say it was demonstrated."))
        # a date the prose gives the demonstration is project.json demoDate ({date:demo} prints it)
        for path, text in _strings(self.brd, "brd.json"):
            for m in DEMO_ON_DATE.finditer(text):
                said = _iso(datetime.strptime(m.group(1).title(), "%d %B %Y").date().isoformat())
                if demo is None or said != demo:
                    self.err(f"{path} says \"{m.group(0)}\", but project.json demoDate is "
                             f"{fmt_date(demo) if demo else 'not set'}. Write {{date:demo}} so the date comes from "
                             "project.json.")

    def _check_new_build(self):
        """A new build has no current system to show and no kept or fixed requirement: it gets "How the work is
        done today" from workToday instead."""
        wt = self.brd.get("workToday")
        if wt is not None:
            if not isinstance(wt, dict):
                self.err("brd.json workToday must be an object (paragraphs, process, steps, withApp, existingProduct).")
            else:
                for k in wt:
                    if k not in WORK_TODAY_FIELDS:
                        self.err(f"brd.json workToday has an unknown field '{k}' ({', '.join(sorted(WORK_TODAY_FIELDS))}).")
                for i, st in enumerate(as_list(wt.get("steps")), 1):
                    if not isinstance(st, dict) or not st.get("step") or not st.get("who"):
                        self.err(f"brd.json workToday.steps[{i}] needs step and who.")
                for i, st in enumerate(as_list(wt.get("withApp")), 1):
                    if not isinstance(st, dict) or not st.get("step") or not st.get("who"):
                        self.err(f"brd.json workToday.withApp[{i}] needs step and who.")
                        continue
                    if st.get("screen") and st["screen"] not in self.screen:
                        self.err(f"brd.json workToday.withApp[{i}]: unknown screen '{st['screen']}'.")
                    for rid in as_list(st.get("reqs")):
                        if rid not in self.id_anchor:
                            self.err(f"brd.json workToday.withApp[{i}]: {rid} is not in the register.")
                    for k in as_list(st.get("replaces")):
                        if not isinstance(k, int) or not 1 <= k <= len(as_list(wt.get("steps"))):
                            self.err(f"brd.json workToday.withApp[{i}].replaces: {k} is not a step number of steps.")
                self._check_brief_counts(wt)
        if not self.new_build:
            return
        cs = self.brd.get("currentState") or {}
        if cs.get("legacy") or cs.get("figures"):
            self.err("This is a new build, but brd.json currentState carries legacy screens or figures. A new build has "
                     "no current system to show: describe the work today in workToday and remove currentState.")
        for r in self.R:
            if r.get("class") in ("kept", "fixed"):
                self.err(f"{r['id']} is classed {r['class']}, but this is a new build: everything in it is new.")
        if not isinstance(wt, dict) or not wt.get("steps"):
            self.warn("This is a new build but neither brd.json workToday nor 02_Requirements/brief.md section 2 holds "
                      "the day today: the BRD has no \"How the work is done today\" section. Add workToday.")
        for path, text in _strings(self.brd, "brd.json"):
            m = CLASS_WORDS.search(text)
            if m:
                self.warn(f"{path} says \"{m.group(0)}\": a new build has no kept or fixed requirements. Say what is new.")

    def _check_brief_counts(self, wt):
        """The before and after counts are computed from workToday; when the brief states them, they must agree."""
        bp = self.root / "02_Requirements" / "brief.md"
        if not bp.is_file():
            return
        m = re.search(r"Before and after:\**\s*today (\d+) steps?, (\d+) hand-offs? and (\d+) waits?; with .+? "
                      r"(\d+) steps?, (\d+) hand-offs? and (\d+) waits?", bp.read_text(encoding="utf-8", errors="replace"))
        if not m:
            return
        want = tuple(int(x) for x in m.groups())
        have = self.day_counts(as_list(wt.get("steps"))) + self.day_counts(as_list(wt.get("withApp")))
        if want != have:
            self.err(f"brd.json workToday counts {have[0]} steps, {have[1]} hand-offs and {have[2]} waits today and "
                     f"{have[3]}, {have[4]} and {have[5]} with the app, but 02_Requirements/brief.md says "
                     f"{want[0]}, {want[1]} and {want[2]} against {want[3]}, {want[4]} and {want[5]}. Copy the brief's two "
                     "tables again.")

    @staticmethod
    def day_counts(steps) -> tuple:
        """(steps, hand-offs, waits) of a day: a hand-off is a step marked handoff, a wait any step with a wait."""
        steps = [s for s in steps if isinstance(s, dict)]
        hand = sum(1 for s in steps if s.get("handoff") in (True, "yes", "Yes"))
        wait = sum(1 for s in steps if str(s.get("wait") or "").strip().lower() not in ("", "none", "no"))
        return len(steps), hand, wait

    def _check_register(self):
        if not self.R:
            self.err("The requirement register has no requirements.")
        for r in self.R:
            rid = r.get("id", "?")
            if r.get("area") and r["area"] not in self.area:
                self.err(f"{rid}: area '{r['area']}' is not in the register's areas.")
            for ro in as_list(r.get("roles")):
                if ro not in self.role:
                    self.err(f"{rid}: role '{ro}' is not in the register's roles.")
            if r.get("workPackage") and r["workPackage"] not in self.wp:
                self.err(f"{rid}: work package '{r['workPackage']}' is not in the register.")
            for sid in as_list(r.get("screens")):
                if sid not in self.screen:
                    self.err(f"{rid} names screen '{sid}', which has no entry in brd.json screens.")
        for sid in self.reg_screens:
            if sid not in self.screen:
                self.err(f"The register lists screen '{sid}', which has no entry in brd.json screens.")
        for s in self.screens:
            if not s.get("id"):
                self.err("brd.json screens has an entry without an id.")
            demo = set(as_list((self.demo_screens.get(s.get("id")) or {}).get("roles")))
            if s.get("roles") and demo and set(as_list(s["roles"])) != demo:
                self.warn(f"brd.json screens.{s.get('id')}.roles {sorted(as_list(s['roles']))} differ from who can open it "
                          f"in the prototype {sorted(demo)}.")
            for k in s:
                if k not in SCREEN_FIELDS:
                    self.err(f"brd.json screens.{s.get('id')} has an unknown field '{k}'. Check brd-json.md.")
            for i, p in enumerate(as_list(s.get("parts")), 1):
                where = f"brd.json screens.{s.get('id')}.parts[{i}]"
                if not isinstance(p, dict) or not p.get("title"):
                    self.err(f"{where} needs a title.")
                    continue
                for k in p:
                    if k not in ("title", "paragraphs", "table", "figures"):
                        self.err(f"{where} has an unknown field '{k}' (title, paragraphs, table, figures).")
                tb = p.get("table")
                if tb is not None:
                    head = as_list((tb or {}).get("head")) if isinstance(tb, dict) else []
                    rows = (tb or {}).get("rows") if isinstance(tb, dict) else None
                    if not head or not isinstance(rows, list) or not rows:
                        self.err(f"{where}.table needs head (a list) and rows (a list of lists).")
                    else:
                        for j, r in enumerate(rows, 1):
                            if not isinstance(r, list) or len(r) != len(head):
                                self.err(f"{where}.table row {j} has {len(r) if isinstance(r, list) else 0} cells; "
                                         f"the head has {len(head)}.")
        scr_ids = {s.get("id") for s in self.screens}
        for i, c in enumerate(self.components, 1):
            where = f"brd.json components[{i}] '{c.get('component', '?')}'"
            if not c.get("component") or not c.get("what"):
                self.err(f"{where} needs component and what.")
            for x in as_list(c.get("usedBy")):
                if x not in scr_ids:
                    self.err(f"{where}: usedBy names screen '{x}', which has no entry in brd.json screens.")
            if c.get("size") and c["size"] not in ("S", "M", "L"):
                self.err(f"{where}: size must be S, M or L.")
        for i, r in enumerate(self.risks, 1):
            where = f"brd.json risks[{i}]"
            if not r.get("risk") or not r.get("mitigation"):
                self.err(f"{where} needs risk and mitigation.")
            for k in ("likelihood", "impact"):
                if str(r.get(k) or "").lower() not in RATING:
                    self.err(f"{where}.{k} must be Low, Medium or High.")
        for k in self.brd:
            if k not in BRD_FIELDS:
                self.err(f"brd.json has an unknown field '{k}'. Check the spelling against brd-json.md.")
        # long dashes anywhere in the register end up in the PDF
        self._dash_scan(self.reqs, "reqs.json")
        self._dash_scan(self.brd, "brd.json")
        if self.blueprint:
            self._dash_scan(self.blueprint, "blueprint.json")
        # people by role (DESIGN.md section 6, rule 13): the prototype's fictional personas and seed people too
        blob = json.dumps(self.brd, ensure_ascii=False)
        for nm, say in self.names:
            if re.search(r"(?<![\w])" + re.escape(nm) + r"(?![\w])", blob):
                self.warn(f"brd.json names '{nm}', a fictional person in the prototype. The BRD describes people by "
                          f"role: write '{say}' instead.")

    def _dash_scan(self, obj, where):
        if isinstance(obj, str):
            m = DASHES.search(obj)
            if m:
                self.err(f"{where}: long dash in \"...{obj[max(0, m.start() - 40):m.end() + 20]}...\". "
                         "Use a hyphen or rephrase.")
        elif isinstance(obj, dict):
            for k, v in obj.items():
                self._dash_scan(v, f"{where} {k}")
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                self._dash_scan(v, f"{where}[{i}]")

    # ------------------------------------------------------------------ planning
    def section_enabled(self, key: str) -> bool:
        if key == "current":
            # a new build has no current system to show, whatever brd.json carries
            return not self.new_build and (self.proj.get("projectType") == "modernisation"
                                           or bool(self.brd.get("currentState")))
        if key == "today":
            wt = self.brd.get("workToday")
            return self.new_build and isinstance(wt, dict) and bool(as_list(wt.get("steps")))
        if key == "journeys":
            return bool(self.brd.get("journeys"))
        if key == "data":
            return bool(self.brd.get("data")) or bool(self.bp_entities())
        if key == "components":
            return bool(self.components)
        return True

    def _plan_sections(self):
        self.sections = []  # (key, num, title, newpage, appendix)
        n = 0
        for key, title, newpage in SECTION_DEFS:
            if not self.section_enabled(key):
                if key == "data":
                    self.warn("brd.json has no data section; the BRD will not describe entities or volumes.")
                if key == "components":
                    self.warn("brd.json has no components; the BRD will not list the reusable components that "
                              "the screens share, which is what the sizing reads first.")
                continue
            if key == "assumptions" and self.risks:
                title = "Assumptions, dependencies and risks"
            n += 1
            self.sections.append((key, str(n), title, newpage, False))
        for key, letter, title in APPENDIX_DEFS:
            self.sections.append((key, letter, title, True, True))
        self.secnum = {k: num for k, num, _, _, _ in self.sections}
        self.secapp = {k: app for k, _, _, _, app in self.sections}
        sn = self.secnum["screens"]
        self.scrnum = {s.get("id"): f"{sn}.{i}" for i, s in enumerate(self.screens, 1)}

    def _shot_for(self, fid: str):
        for ext in (".jpg", ".jpeg", ".png"):
            p = self.shots_dir / f"{fid}{ext}"
            if p.is_file():
                return p
        return None

    def _plan_figures(self):
        """Number figures in document order: legacy screenshots, then screens in order."""
        self.figures = []
        self.fignum = {}
        by_id = {}
        for f in self.figs_in:
            if not f.get("id"):
                self.err("figures.json has an entry without an id.")
                continue
            if f["id"] in by_id:
                self.err(f"figures.json lists {f['id']} twice.")
            by_id[f["id"]] = f
            for rid in as_list(f.get("reqs")):
                if rid not in self.req:
                    self.err(f"figures.json {f['id']}: requirement {rid} is not in the register.")
        cur = {} if self.new_build else (self.brd.get("currentState") or {})
        for i, lf in enumerate(cur.get("figures") or [], 1):
            fid = lf.get("id") or f"legacy-{i:02d}"
            p = (self.root / lf.get("file", "")) if lf.get("file") else None
            if not p or not p.is_file():
                self.err(f"currentState figure {fid}: file '{lf.get('file')}' not found.")
                p = None
            self._number(self._make_fig(fid, lf.get("caption") or "Current screen", lf.get("text"), [], p, "current", None))

        placed = set()
        self.screen_rows = {}   # screen id -> {"main": row, "parts": [rows per part], "more": [rows]}
        explicit = {fid for s in self.screens for fid in as_list(s.get("figures"))}
        explicit |= {fid for s in self.screens for p in as_list(s.get("parts")) if isinstance(p, dict)
                     for fid in as_list(p.get("figures"))}
        ftext = self.brd.get("figureText") or {}
        for s in self.screens:
            sid = s.get("id")
            parts = [p for p in as_list(s.get("parts")) if isinstance(p, dict)]
            in_parts = [fid for p in parts for fid in as_list(p.get("figures"))]
            ids = list(as_list(s.get("figures"))) + [x for x in in_parts if x not in as_list(s.get("figures"))]
            for f in self.figs_in:
                if f.get("id") not in explicit and route_of(f.get("hash", "")) == sid and f.get("id") not in ids:
                    ids.append(f["id"])
            cands = []
            for fid in ids:
                f = by_id.get(fid)
                if not f:
                    self.err(f"Screen '{sid}' lists figure {fid}, which is not in figures.json.")
                    continue
                if fid in placed:
                    self.err(f"Figure {fid} is placed on more than one screen.")
                    continue
                placed.add(fid)
                fig = self._make_fig(fid, f.get("caption") or s.get("title"), ftext.get(fid), as_list(f.get("reqs")),
                                     self._shot_for(fid), "screen", sid, f.get("hash"))
                fig["pairWith"] = f.get("pairWith")
                fig["variant"] = f.get("variant")
                if fig["src"] is None and f.get("width") and f.get("height"):
                    fig["tall"] = int(f["height"]) > int(f["width"]) * 1.05
                cands.append(fig)
            if not cands:
                self.screen_rows[sid] = {"main": [], "parts": [[] for _ in parts], "more": []}
                continue
            part_set = set(in_parts)
            rows = self._rows([c for c in cands if c["id"] not in part_set], hero=True)
            prows = [self._rows([c for fid in as_list(p.get("figures")) for c in cands if c["id"] == fid], hero=False)
                     for p in parts]
            self.screen_rows[sid] = {"main": rows[0] if rows else [], "parts": prows, "more": rows[1:]}
            for row in ([rows[0]] if rows else []) + [r for pr in prows for r in pr] + rows[1:]:
                for fig in row:
                    fig["two"] = len(row) == 2 and not fig["tall"]
                    self._number(fig)
            for fig in self.figures:
                if fig["screen"] == sid and fig.get("pairWith") and fig["pairWith"] not in {c["id"] for c in cands}:
                    self.warn(f"Figure {fig['id']} pairs with {fig['pairWith']}, which is not on screen '{sid}'.")
        for f in self.figs_in:
            if f.get("id") and f["id"] not in placed:
                self.err(f"Figure {f['id']} ({f.get('hash')}) belongs to no screen in brd.json. "
                         "Add it to a screen's figures, or remove it from figures.json.")
        # every requirement with a scene needs a figure that shows it
        shown = {rid for f in self.figs_in for rid in as_list(f.get("reqs"))}
        for r in self.R:
            if r.get("scene") and r["id"] not in shown:
                self.err(f"{r['id']} has a scene in the prototype but no figure in figures.json shows it.")
        # and every figure proves something: a requirement, or (a role figure) the difference from its partner
        for f in self.figs_in:
            if f.get("id") and not as_list(f.get("reqs")) and not f.get("pairWith"):
                self.warn(f"Figure {f['id']} '{f.get('caption') or f.get('hash')}' shows no requirement. Add the "
                          "requirement it shows to its reqs in figures.json, or remove the figure.")
        # a screen only phone roles open is captured at the phone's size, not as a phone drawn on a desktop page
        if self.devices:
            for fig in self.figures:
                if fig["kind"] != "screen" or fig["src"] is None or fig["tall"]:
                    continue
                roles = self.demo_screens.get(fig["screen"], {}).get("roles") or []
                if roles and all((self.devices.get(r) or {}).get("kind") == "phone" for r in roles):
                    d = self.devices.get(roles[0]) or {}
                    self.err(f"Figure {fig['id']} shows '{fig['screen']}', which only phone roles open, but it was "
                             f"captured wide. Run _tools/brd/figures_from_scenes.py (it sets {d.get('w', 390)} x "
                             f"{d.get('h', 844)}), then capture the screenshots again.")
        # a capture size stated in brd.json prose ("phone screens at 390 by 844", "captured at 375 px", "375 pixels
        # wide") must be one a figure was taken at: two sizes in one document contradict each other, so it stops the
        # build (the printed PDF is scanned the same way once it is built)
        sizes = self.capture_sizes()
        for path, text in _strings(self.brd, "brd.json"):
            for said, size in size_claims(text, sizes):
                self.err(f"{path} says \"{said}\", but no figure was captured at {size} (figures: "
                         + ", ".join(f"{w} by {h}" for w, h in sorted(sizes)) + "). Name the size the figures show, "
                         "or run figures_from_scenes.py and shots.py so they show the size the prose names.")
        # the prose may only call the prototype frozen once project.json records the freeze
        if not (self.proj.get("prototype") or {}).get("frozenAt"):
            m = re.search(r"[^.\"]{0,60}\bfrozen\b[^.\"]{0,40}", json.dumps(self.brd, ensure_ascii=False), re.I)
            if m:
                self.warn(f"brd.json says \"{m.group(0).strip()}\", but the prototype has not been frozen (project.json "
                          "prototype.frozenAt is empty). Freeze it first (dc.py freeze), or say which version it is.")
        # freshness: no screenshot older than the prototype
        proto = self.prototype_path()
        if proto and proto.is_file():
            pm = proto.stat().st_mtime
            for fig in self.figures:
                p = fig["src"]
                if fig["kind"] == "screen" and p and p.stat().st_mtime + 1 < pm:
                    msg = f"Screenshot {fig['id']} is older than the prototype. Capture the screenshots again."
                    (self.warn if self.draft else self.err)(msg)
        for fig in self.figures:
            if fig["src"] is None and fig["kind"] == "screen":
                msg = f"No screenshot for {fig['id']} in 05_BRD/shots. Run the screenshot step."
                (self.warn if self.draft else self.err)(msg)

    def _make_fig(self, fid, title, text, reqs, src, kind, screen, hash_=None) -> dict:
        tall = False
        if src is not None:
            try:
                from PIL import Image
                with Image.open(src) as im:
                    tall = im.height > im.width * 1.05
            except Exception as e:  # unreadable image is a real problem, report it
                self.err(f"Figure {fid}: cannot read {src.name} ({e}).")
                src = None
        role = hash_role(hash_ or "")
        key = hash_key(hash_ or "")
        scene = dict(key[1]).get("scene")
        notes = self.scene_notes.get(key) or (self.scene_notes.get((key[0], scene)) if scene else None)
        return {"id": fid, "n": 0, "title": title or fid, "text": text, "reqs": reqs, "src": src, "kind": kind,
                "screen": screen, "tall": tall, "hash": hash_, "role": role, "scene": scene,
                "notes": self.unname(notes) if notes else notes, "pairWith": None, "variant": None}

    def _number(self, fig: dict):
        fig["n"] = len(self.figures) + 1
        self.figures.append(fig)
        self.fignum[fig["id"]] = fig["n"]

    @staticmethod
    def _rows(figs: list, hero: bool = True) -> list:
        """Figures in print rows, in the order they print.

        A wide screenshot always prints full width, one to a row, so the text inside it stays as legible as
        every other figure's (two wide screenshots side by side are 84 mm each and unreadable). A role figure
        prints directly below the figure it pairs with. Phone screens sit side by side, three to a row at the
        same printed size (a run of four prints as two pairs, so no phone is left alone on a row): a phone and
        its role partner, or phone states in a row."""
        if not figs:
            return []
        ids = {f["id"] for f in figs}
        partners = {}
        for f in figs:
            p = f.get("pairWith")
            if p and p in ids and p != f["id"]:
                partners.setdefault(p, []).append(f)
        order, placed = [], set()

        def place(f):
            if f["id"] in placed:
                return
            placed.add(f["id"])
            order.append(f)
            for g in partners.get(f["id"], []):
                place(g)
        for f in figs:
            p = f.get("pairWith")
            if p and p in ids and p != f["id"] and p not in placed:
                continue        # printed after its partner
            place(f)
        for f in figs:          # anything left over (a pairing loop)
            place(f)
        rows, i = [], 0
        while i < len(order):
            run = 0
            while i + run < len(order) and order[i + run]["tall"]:
                run += 1
            if run < 2:
                rows.append([order[i]])
                i += 1
                continue
            take = 2 if run in (2, 4) else 3
            rows.append(order[i:i + take])
            i += take
        return rows

    # ------------------------------------------------------------------ names
    def customer(self) -> str:
        return self.proj.get("customer") or "Customer"

    def project(self) -> str:
        return self.proj.get("project") or "Project"

    def prototype_name(self) -> str:
        from common import dcstate
        return (self.proj.get("prototype") or {}).get("file") or dcstate.deliverable_name(self.proj, "prototype")

    def prototype_path(self):
        name = self.prototype_name()
        return self.root / name if name else None

    def version(self) -> str:
        return str(self.brd.get("version") or "1.0")

    def history(self) -> list:
        """The version history, oldest first; a missing history is one row for the current version."""
        h = [x for x in as_list(self.brd.get("history")) if isinstance(x, dict)]
        return h or [{"version": self.version(), "date": self.brd.get("date"), "change": "First issue for review."}]

    def doc_date(self) -> str:
        """The document's one date: the current version's row in the version history (brd.json date only fills
        in when that row has none). It never falls back to the day of the build, so rebuilding the same version
        tomorrow prints the same date on the cover, the document control page and the closing page."""
        if self._date is None:
            row = next((x for x in self.history() if str(x.get("version")) == self.version()), {})
            hd, bd = row.get("date"), self.brd.get("date")
            v = hd or bd
            if hd and bd and _iso(hd) != _iso(bd):
                self.err(f"brd.json date ({bd}) differs from the version {self.version()} row of history ({hd}). "
                         "The document has one date: make them the same, or remove date and keep the history row.")
            if not v:
                self.err(f"brd.json history row for version {self.version()} has no date. Add the issue date as "
                         "YYYY-MM-DD; the build never uses the day it runs.")
            elif not _iso(v):
                self.err(f"brd.json history date '{v}' for version {self.version()} is not a date (YYYY-MM-DD).")
            for x in self.history():
                if x.get("date") and not _iso(x["date"]) and str(x.get("version")) != self.version():
                    self.err(f"brd.json history date '{x['date']}' (version {x.get('version')}) is not a date (YYYY-MM-DD).")
            self._date = fmt_date(v) if v and _iso(v) else "Date to confirm"
        return self._date

    def multi_phase(self) -> bool:
        return self.counts.get("phases", 1) > 1

    def phase_label(self, p) -> str:
        p = int(p or 1)
        if self.proj.get("releaseModel") == "single":
            return "This release" if p == 1 else "Later"
        return f"Phase {p}"

    def class_split(self) -> str:
        """'2 kept, 2 fixed and 7 new', or 'all new'. Classes with no requirements are left out."""
        c = self.counts
        parts = [f"{c[k]} {k}" for k in ("kept", "fixed", "new") if c.get(k)]
        if len(parts) == 1:
            return "all " + parts[0].split(" ", 1)[1]
        return ", ".join(parts[:-1]) + " and " + parts[-1] if parts else "none yet"

    def phase_short(self, p) -> str:
        """Table cell: the phase number, or Now / Later for a single release."""
        p = int(p or 1)
        if self.proj.get("releaseModel") == "single":
            first = min((int(r.get("phase") or 1) for r in self.R), default=1)
            return "Now" if p == first else "Later"
        return str(p)

    def role_name(self, rid) -> str:
        r = self.role.get(rid)
        if not r:
            self.err(f"{self._ctx}: role '{rid}' is not in the register.")
            return esc(rid)
        return esc(r.get("name") or rid)

    def screen_title(self, sid) -> str:
        s = self.screen.get(sid) or {}
        return esc(s.get("title") or (self.reg_screens.get(sid) or {}).get("title")
                   or (self.demo_screens.get(sid) or {}).get("title") or sid)

    def screen_link(self, sid) -> str:
        return f'<a class="x" href="#scr-{esc(sid)}">{self.screen_title(sid)}</a>' if sid in self.screen else self.screen_title(sid)

    def screen_roles(self, s) -> list:
        """Who can open the screen: brd.json, then the register, then the prototype itself, then the
        roles of the requirements it shows (the weakest evidence, so it comes last)."""
        sid = s.get("id")
        rs = self.reqs_on_screen(sid)
        demo = [r for r in as_list((self.demo_screens.get(sid) or {}).get("roles")) if r in self.role]
        return (as_list(s.get("roles")) or as_list((self.reg_screens.get(sid) or {}).get("roles")) or demo
                or list(dict.fromkeys(ro for r in rs for ro in as_list(r.get("roles")))))

    def req_chip(self, rid) -> str:
        return f'<a class="chip req" href="#req-{esc(rid)}">{esc(rid)}</a>' if rid in self.req else f'<span class="chip req">{esc(rid)}</span>'

    def figs_for_req(self, rid) -> list:
        return [f for f in self.figures if rid in f["reqs"]]

    def bullets(self, text, ctx) -> str:
        """Free text as a scannable list: one bullet per sentence, the words before a colon in bold."""
        if not text:
            return ""
        parts = [p.strip() for p in SENTENCE.split(str(text).strip()) if p.strip()]
        if len(parts) < 2:
            return self.t(text, ctx)
        items = []
        for p in parts:
            lead, sep, rest = p.partition(": ")
            if sep and 2 < len(lead) <= 48 and "(" not in lead:
                items.append(f"<li><b>{self.t(lead, ctx)}</b>: {self.t(rest, ctx)}</li>")
            else:
                items.append(f"<li>{self.t(p, ctx)}</li>")
        return "<ul>" + "".join(items) + "</ul>"

    def unname(self, text) -> str:
        """Prototype text (scene notes, role notes) with every fictional name said by role: a persona becomes
        "the Driver", a seed person "a driver", possessives kept, a sentence start capitalised."""
        s = str(text or "")
        # a full name first, then a first name on its own when only one fictional person has it ("held for Lena")
        firsts = Counter(nm.split()[0] for nm, _ in self.names if " " in nm)
        pairs = list(self.names) + [(nm.split()[0], say) for nm, say in self.names
                                    if " " in nm and firsts[nm.split()[0]] == 1 and len(nm.split()[0]) >= 3
                                    and nm.split()[0].lower() not in COMMON_WORD_NAMES]
        for nm, say in pairs:
            def sub(m, say=say):
                start = m.start() == 0 or bool(re.search(r"[.!?]\s+$", s[:m.start()][-3:]))
                rep = say + (m.group(1) or "")
                return rep[0].upper() + rep[1:] if start else rep
            s = re.sub(r"(?<![\w])" + re.escape(nm) + r"('s|’s)?(?![\w])", sub, s)
        return s

    # ------------------------------------------------------------------ text
    def t(self, s, ctx: str = "") -> str:
        """Escape, then **bold** and tokens."""
        if s is None:
            return ""
        if isinstance(s, list):
            return " ".join(self.t(x, ctx) for x in s)
        if ctx:
            self._ctx = ctx if ctx.startswith("brd.json") else f"brd.json {ctx}"
        out = self._link_ids(html.escape(str(s), quote=False))
        out = BOLD.sub(r"<b>\1</b>", out)
        return TOKEN.sub(self._token, out)

    def id_chip(self, i, hug: str = "") -> str:
        """A register id as a linked chip that never breaks at its hyphen. hug: 'l' after an opening bracket,
        'r' before closing punctuation, 'lr' both: the chip drops its padding on that side so the punctuation
        sits against it ("(BR-01 hours", "early in WP-01.")."""
        a = self.id_anchor.get(i)
        if not a:
            return f'<span class="nw">{esc(i)}</span>'
        kind = "req" if a.startswith("req-") else "ref"
        cls = f"chip {kind}" + (" hl" if "l" in hug else "") + (" hr" if "r" in hug else "")
        return f'<a class="{cls}" href="#{esc(a)}">{esc(i)}</a>'

    def id_link(self, i) -> str:
        """A register id inside a sentence: a link set in bold at the sentence's own size, underlined, with
        no pill and no padding, so brackets and commas sit against it exactly as they would against a word."""
        a = self.id_anchor.get(i)
        return f'<a class="rid" href="#{esc(a)}">{esc(i)}</a>' if a else esc(i)

    def _link_ids(self, escaped: str) -> str:
        """Known register ids in already escaped text become inline links; other id-like codes stay unbroken."""
        def sub(m):
            pre, i, post = m.group(1), m.group(2), m.group(3)
            core = self.id_link(i) if i in self.id_anchor else i
            # an opening bracket before the id and the punctuation after it stay on the same line as the id
            return f'<span class="nw">{pre}{core}{post}</span>' if (pre or post or i not in self.id_anchor) else core
        return re.sub(r"(\(?)(?<![\w-])([A-Z][A-Z0-9]{0,5}-\d{2,})(?![\w-])([).,;:]*)", sub, escaped)

    def rt(self, s) -> str:
        """Register text (statements, questions, options): escaped, with ids linked. No tokens or bold."""
        return self._link_ids(esc(s)) if s else ""

    def _token(self, m) -> str:
        kind, key = m.group(1), m.group(2)
        low = kind.lower()
        cap = kind[0].isupper()
        if low == "sec":
            if key not in self.secnum:
                self.err(f"{self._ctx}: unknown section '{key}' in {{{kind}:{key}}}.")
                return "[?]"
            if self.secapp.get(key):
                return f'<a class="x" href="#s-{key}">Appendix {self.secnum[key]}</a>'
            return f'<a class="x" href="#s-{key}">{"Section" if cap else "section"} {self.secnum[key]}</a>'
        if low == "screen":
            if key not in self.scrnum:
                self.err(f"{self._ctx}: unknown screen '{key}' in {{{kind}:{key}}}.")
                return "[?]"
            return f'<a class="x" href="#scr-{esc(key)}">{"Section" if cap else "section"} {self.scrnum[key]}</a>'
        if low == "fig":
            if key not in self.fignum:
                self.err(f"{self._ctx}: unknown figure '{key}' in {{{kind}:{key}}}.")
                return "[?]"
            return f'<a class="x" href="#fig-{self.fignum[key]}">Figure {self.fignum[key]}</a>'
        if low == "date":
            # {date:demo} project.json demoDate, {date:sample} the prototype's pinned day, {date:issue} this version
            val = {"demo": fmt_date(self.proj.get("demoDate")) if self.proj.get("demoDate") else "",
                   "sample": self.sample_day(),
                   "issue": fmt_date(issue_date(self.brd)) if issue_date(self.brd) else ""}.get(key)
            if not val:
                self.err(f"{self._ctx}: {{date:{key}}} has no value (known: demo from project.json demoDate, sample "
                         "from the prototype's DATA.today, issue from the version history).")
                return "[?]"
            return esc(val)
        if key not in self.counts:
            self.err(f"{self._ctx}: unknown count '{key}' in {{{kind}:{key}}}. "
                     f"Known: {', '.join(sorted(self.counts))}.")
            return "[?]"
        v = int(self.counts[key])
        return str(v) if kind == "n" else words(v, cap=kind == "Nw")

    def paras(self, v, ctx="") -> str:
        return "".join(f"<p>{self.t(p, ctx)}</p>" for p in as_list(v) if p)

    def ul(self, items, ctx="") -> str:
        items = [i for i in as_list(items) if i]
        return "<ul>" + "".join(f"<li>{self.t(i, ctx)}</li>" for i in items) + "</ul>" if items else ""

    @staticmethod
    def table(head, rows, widths=None, cls="") -> str:
        text = len(re.sub(r"<[^>]+>", "", "".join("".join(r) for r in rows)))
        if len(rows) <= 6 and text < 900 and "keep" not in cls.split():
            cls = (cls + " keep").strip()   # short tables never split across pages
        h = f'<table class="{cls}">' if cls else "<table>"
        if widths:
            h += "<colgroup>" + "".join(f'<col style="width:{w}">' for w in widths) + "</colgroup>"
        if head:
            h += "<thead><tr>" + "".join(x if x.startswith("<th") else f"<th>{x}</th>" for x in head) + "</tr></thead>"
        def tr(r):
            return "<tr>" + "".join(c if c.startswith(("<td", "<th")) else f"<td>{c}</td>" for c in r) + "</tr>"
        if "keep" in cls.split() or len(rows) < 6:
            return h + "<tbody>" + "".join(tr(r) for r in rows) + "</tbody></table>"
        # a long table may split across pages, but never leaves one row alone at a page's foot or head: its first
        # two rows and its last two (or three, so every group starts on an odd row and the zebra stripes hold)
        # are row groups that do not break
        last = 2 if (len(rows) - 4) % 2 == 0 else 3
        groups = [("pair", rows[:2]), ("", rows[2:len(rows) - last]), ("pair", rows[len(rows) - last:])]
        return h + "".join(f'<tbody{" class=" + chr(34) + c + chr(34) if c else ""}>' + "".join(tr(r) for r in g)
                           + "</tbody>" for c, g in groups if g) + "</table>"

    def url(self, path: Path) -> str:
        """Relative URL from the build folder, so the HTML can be opened and printed in place."""
        path = Path(path).resolve()
        try:
            rel = os.path.relpath(path, self.build_dir.resolve())
            return quote(rel.replace(os.sep, "/"))
        except ValueError:  # another drive on Windows
            return path.as_uri()

    # ------------------------------------------------------------------ chips
    @staticmethod
    def class_chip(c) -> str:
        return f'<span class="chip {esc(c)}">{CLASS_LABEL.get(c, esc(c))}</span>' if c else ""

    def phase_chip(self, p) -> str:
        p = int(p or 1)
        return f'<span class="chip ph">{self.phase_label(p)}</span>' if p > 1 else ""

    @staticmethod
    def size_chip(s) -> str:
        return f'<span class="chip size">{esc(s)}</span>' if s else ""

    # ------------------------------------------------------------------ lookups
    def reqs_on_screen(self, sid):
        return [r for r in self.R if sid in as_list(r.get("screens"))]

    def reqs_in_wp(self, wid):
        return [r for r in self.R if r.get("workPackage") == wid]

    def wp_phase(self, wid) -> int:
        note = (self.brd.get("workPackageNotes") or {}).get(wid) or {}
        if note.get("phase"):
            return int(note["phase"])
        ph = [int(r.get("phase") or 1) for r in self.reqs_in_wp(wid)]
        return min(ph) if ph else 1

    def decision_reqs(self, did) -> list:
        note = (self.brd.get("decisionNotes") or {}).get(did) or {}
        d = self.dec.get(did) or {}
        return as_list(note.get("reqs")) or as_list(d.get("reqs")) or as_list(d.get("requirement"))

    def decisions_for_req(self, rid) -> list:
        return [d["id"] for d in self.decs if rid in self.decision_reqs(d["id"])]

    def source_label(self, doc: str) -> str:
        for s in self.brd.get("sources") or []:
            if s.get("doc") and Path(s["doc"]).as_posix() == Path(doc).as_posix():
                return s.get("short") or s.get("source") or Path(doc).name
        return Path(doc).name

    def sources_text(self, srcs) -> str:
        out = []
        for s in as_list(srcs):
            if isinstance(s, dict):
                lab = self.source_label(s.get("doc", ""))
                out.append(esc(lab + (f", {s['ref']}" if s.get("ref") else "")))
            elif s:
                out.append(esc(s))
        return "; ".join(out)

    def ids_text(self, ids) -> str:
        return " ".join(self.id_chip(i) for i in ids) if ids else "-"

    def secref(self, key, cap=False) -> str:
        if self.secapp.get(key):
            return f'<a class="x" href="#s-{key}">Appendix {self.secnum[key]}</a>'
        return f'<a class="x" href="#s-{key}">{"Section" if cap else "section"} {self.secnum[key]}</a>'

    # ================================================================== render
    def render(self, pages: dict, css: str) -> str:
        self.pages = pages or {}
        if self.regions_fresh:
            self._check_overlays()
            self._check_look_in_view()
        body = [self.cover(), self.front(), self.contents(), self.glance()]
        for key, num, title, newpage, app in self.sections:
            self._ctx = f"brd.json {key}"
            newpage = (newpage and key not in self.flow_keys) or key in self.page_keys
            head = self.h1(key, num, title, newpage, app)
            content = KEEP_BLOCK.sub(lambda m: f'<div class="keep">{m.group(0)}</div>', getattr(self, f"sec_{key}")())
            blocks = ('class="journey"', 'class="rolegrid"', 'class="diagram', 'class="fig ', 'class="riskmap')
            if (not newpage and content.count("<tr") <= 14 and not any(x in content for x in blocks)
                    and f"unkeep:{key}" not in self.flow_keys):
                # a short section that follows on: keep it in one piece rather than orphan its last rows
                body.append(f'<div class="keep">{head}{content}</div>')
            else:
                body.append(head + content)
        body.append(self.closing())
        css = css.replace("ICON_URL", self.url(ASSETS / "pdx-icon.png"))
        if self.push_heads:
            body = [self._push(x) for x in body]
        title = f"{self.customer()} {self.project()} - Business Requirements Document"
        return ("<!doctype html><html lang=\"en-AU\"><head><meta charset=\"utf-8\">"
                f"<title>{esc(title)}</title><style>{css}</style></head><body>"
                + "\n".join(body) + "</body></html>")

    def _push(self, chunk: str) -> str:
        """Start a page at any heading that a previous pass found alone at the foot of a page."""
        def norm(x):
            return re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", "", x)))
        want = {norm(t) for t in self.push_heads if norm(t)}

        def fix(m):
            if any(norm(m.group(3)).endswith(w) for w in want):
                return f'<{m.group(1)}{m.group(2)} style="break-before:page">{m.group(3)}</{m.group(1)}>'
            return m.group(0)
        return re.sub(r"<(h[2-4])((?: [^>]*)?)>(.*?)</\1>", fix, chunk, flags=re.S)

    def h1(self, key, num, title, newpage, app) -> str:
        cls = "sec newpage" if newpage else "sec flow"
        label = f"Appendix {num}" if app else num
        return f'<h1 id="s-{key}" class="{cls}"><span class="n">{label}</span>{esc(title)}</h1>'

    def flow_candidates(self, found: dict, fills: list) -> set:
        """Sections that open a new page although the page before them is mostly empty.

        build_brd.py measures each printed page and passes the fill (0 to 1) here. A section whose
        previous page is less than FLOW_BELOW full flows on in the next pass instead; one that flowed but was
        kept whole and still opened a page ("unkeep:<key>") may then split. A screen flows on below
        FLOW_SCREEN_BELOW. The set only ever grows, so the layout settles. The first section and the first
        appendix always open a page; a later appendix (the glossary) follows on after a page under half full, so
        a few rows of a table that ran over never sit alone, yet a glossary is not split to fill a fuller one."""
        out = set()
        first = self.sections[0][0] if self.sections else None
        first_app = next((s[0] for s in self.sections if s[4]), None)
        for key, _, _, newpage, app in self.sections:
            if (not newpage or (app and key == first_app) or key == first or f"unkeep:{key}" in self.flow_keys
                    or key in self.page_keys):
                continue
            p = found.get(f"s:{key}")
            if not p or p < 3 or p - 2 >= len(fills):
                continue
            if fills[p - 2] < (FLOW_SCREEN_BELOW if app else FLOW_BELOW):
                # a short section that flowed on but still did not fit whole is let split across the page
                out.add(f"unkeep:{key}" if key in self.flow_keys else key)
        # a screen specification flows on too when the page before it is under half full
        for s in self.screens:
            key = f"scr:{s.get('id')}"
            p = found.get(key)
            if key in self.flow_keys or not p or p < 3 or p - 2 >= len(fills):
                continue
            if fills[p - 2] < FLOW_SCREEN_BELOW:
                out.add(key)
        return out

    def fit_candidates(self, found: dict, fills: list) -> dict:
        """Screenshots that open a page after a gap left on the page before, within the same screen.

        Returns {figure number: image height in mm} that would let the figure close the gap. A figure is
        only ever made smaller, never below a floor that keeps it legible, so the layout settles."""
        body = 257.0           # A4 height less the 20 mm top and bottom margins
        out = {}
        for f in self.figures:
            if f["kind"] != "screen" or f["src"] is None or f.get("two"):
                continue
            n, p = f["n"], found.get(f"f:{f['n']}")
            start = found.get(f"scr:{f['screen']}")
            if not p or not start or p - 1 < start or p - 2 >= len(fills):
                continue
            if any(found.get(f"f:{g['n']}") == p for g in self.figures if g["n"] < n):
                continue    # not the first figure on its page
            # the gap the figure left behind: shrink it into that space when the space holds at least FIT_SHARE
            # of its height (its caption needs about CAPTION_MM); a figure already shrunk that still
            # did not move up is shrunk a little more, never below the floor
            gap = (1 - fills[p - 2]) * body
            floor, natural = self._fig_heights(f)
            cur = self.fig_fit.get(n, natural)
            want = round(min(gap - CAPTION_MM, cur - 6.0 if n in self.fig_fit else cur), 1)
            if fills[p - 2] < 0.62 and want >= floor and want < cur:
                out[n] = want
        # a screen whose last page holds only a sliver: shrink the figures on the page before just enough
        starts = sorted([p for k, p in found.items() if k.startswith(("scr:", "s:"))] + [len(fills)])
        for sc in self.screens:
            a = found.get(f"scr:{sc.get('id')}")
            if not a:
                continue
            e = min((p for p in starts if p > a), default=len(fills)) - 1
            if e <= a or e - 1 >= len(fills) or fills[e - 1] >= 0.25:
                continue
            need = (fills[e - 1] - (1 - fills[e - 2])) * body + 8.0
            figs = [f for f in self.figures if f["screen"] == sc.get("id") and found.get(f"f:{f['n']}") == e - 1
                    and f["src"] is not None and not f.get("two")]
            stacks = len([f for f in figs if not f["tall"]]) + (1 if any(f["tall"] for f in figs) else 0)
            if not figs or need <= 0:
                continue
            for f in figs:
                floor, natural = self._fig_heights(f)
                want = round(self.fig_fit.get(f["n"], natural) - need / stacks, 1)
                if want >= floor:
                    out[f["n"]] = min(want, out.get(f["n"], want))
        return out

    def _fig_heights(self, f) -> tuple:
        """(smallest it may shrink to, natural) printed image height in mm for a figure. A figure may shrink to
        three quarters of its natural height to close a gap (a wide screenshot keeps at least 72 mm, about 115 mm
        wide, so its words stay legible at 100 percent zoom); the main figure of a screen keeps at least 72 mm."""
        if f["tall"]:
            return round(116.0 * FIT_SHARE, 1), 116.0
        more = any(g["screen"] == f["screen"] and g["n"] < f["n"] for g in self.figures)
        natural = MORE_FIG_MM if more else 108.0
        return (round(natural * FIT_SHARE, 1) if more else 72.0), natural

    def parts_candidates(self, found: dict, fills: list) -> set:
        """Screens whose main screenshot opens a page after a gap it could not shrink into, below a header on
        the page before: their named parts (or, with no parts, their specification) print above the screenshot
        instead, so the gap fills with text."""
        out = set()
        for s in self.screens:
            sid = s.get("id")
            row = (self.screen_rows.get(sid) or {}).get("main") or []
            parts = [p for p in as_list(s.get("parts")) if isinstance(p, dict) and (p.get("table") or p.get("paragraphs"))]
            if sid in self.parts_first or not row or any(p.get("figures") for p in parts):
                continue    # (parts with figures of their own keep their place, so figure numbers stay in order)
            f = row[0]
            p, start = found.get(f"f:{f['n']}"), found.get(f"scr:{sid}")
            if not p or not start or p != start + 1 or p - 2 >= len(fills):
                continue
            floor, _ = self._fig_heights(f)
            gap = (1 - fills[p - 2]) * 257.0
            # a gap the screenshot cannot shrink into but text can fill (from about a sixth of the page): the
            # specification, or the named parts, go first and the screenshot follows
            if gap >= 45.0 and gap - CAPTION_MM < floor:
                out.add(sid)
        return out

    def strand_candidates(self, found: dict, fills: list, anchors: dict) -> set:
        """Screens that flowed on from the page before but whose header and facts landed in the last third of a page,
        with the main screenshot on the next: the header opens that next page instead of being stranded at a foot."""
        out = set()
        for s in self.screens:
            sid = s.get("id")
            if f"scr:{sid}" not in self.flow_keys or sid in self.scr_newpage or sid in self.parts_first:
                continue
            row = (self.screen_rows.get(sid) or {}).get("main") or []
            a, top = found.get(f"scr:{sid}"), (anchors.get(f"scr-{sid}") or (None, None))[1]
            if not row or not a or top is None:
                continue
            if found.get(f"f:{row[0]['n']}") == a + 1 and top > 20.0 + 257.0 * 0.62:
                out.add(sid)
        return out

    def toc_candidate(self, found: dict, fills: list) -> bool:
        """The contents (with the List of Figures) ran onto a page of their own by a few lines: the page before At a
        glance holds under a quarter of a page."""
        p = found.get("s:glance")
        return bool(p and p >= 5 and p - 2 < len(fills) and fills[p - 2] < 0.25)

    GLANCE_LEVELS = 3

    def glance_candidate(self, found: dict) -> bool:
        """At a glance is one page: when the first section opens two or more pages after it, the glance ran over
        (three open decisions with long questions push the screen mosaic onto a page of its own), and the next
        pass sets it one level closer (glance_level: tighter spacing and a shorter mosaic, then the decisions
        without their recommendation, then the first two decisions only, the rest named in a line)."""
        p = found.get("s:glance")
        first = self.sections[0][0] if self.sections else None
        q = found.get(f"s:{first}") if first else None
        return bool(p and q and q - p >= 2)

    def balance_candidates(self, found: dict, fills: list, anchors: dict) -> set:
        """A follow-on section that was pushed whole onto a page of its own and leaves that page under 40
        percent full: the follow-on section before it opens that page too when it fits there, so the two
        pages share the space instead of one being nearly empty ('Open decisions' joins 'Next steps').
        anchors: {"s-key": (page, top in mm)} from the PDF's named destinations."""
        out = set()
        secs = [s for s in self.sections if not s[4]]
        starts = sorted(v for k, v in found.items() if k.startswith(("s:", "scr:")))
        for (tk, _, _, tnew, _), (sk, _, _, snew, _) in zip(secs, secs[1:]):
            if tk in self.page_keys or sk in self.page_keys:
                continue
            follow = lambda k, new: (not new) or k in self.flow_keys  # noqa: E731
            if not (follow(tk, tnew) and follow(sk, snew)):
                continue
            p, q = found.get(f"s:{sk}"), found.get(f"s:{tk}")
            a = anchors.get(f"s-{tk}")
            if not p or not q or q != p - 1 or not a or p - 1 >= len(fills):
                continue
            nxt = min((v for v in starts if v > p), default=len(fills) + 1)
            if nxt != p + 1 or fills[p - 1] >= 0.4:
                continue    # the follow-on section runs past this page, or the page is full enough
            t_height = (20.0 + fills[p - 2] * 257.0) - a[1]
            if t_height + 12.0 <= (1 - fills[p - 1]) * 257.0:
                out.add(tk)
        return out

    def toc_targets(self) -> list:
        """(page key, heading text as printed) for the contents finder."""
        out = [("s:glance", "At a glance")]
        for key, num, title, _, app in self.sections:
            out.append((f"s:{key}", (f"Appendix {num}" if app else num) + title))
            if key == "screens":
                for s in self.screens:
                    out.append((f"scr:{s.get('id')}", self.scrnum[s.get("id")] + html.unescape(self.screen_title(s.get("id")))))
        return out

    # ------------------------------------------------------------------ cover
    def cover(self) -> str:
        lines = as_list(self.brd.get("coverTitle")) or [self.customer(), self.project()]
        title = "<br>".join(esc(x) for x in lines[:3])
        ext = self.proj.get("existingSystem")
        sub = self.brd.get("coverSubtitle") or (
            (f"A new build that extends {ext}: what" if ext else "A new build: what") if self.new_build else "What")
        if not self.brd.get("coverSubtitle"):
            sub += " we are building, the requirements behind it, and the work packages it is sized against."
        meta = (f"<span>Version {esc(self.version())}</span><span>{esc(self.doc_date())}</span>"
                f"<span>Prepared by PhoenixDX for {esc(self.customer())}</span>")
        c = self.counts
        stats = [(c["requirements"], "requirements"), (c["screens"], "screens specified"),
                 (c["figures"], "figures from the prototype"), (c["openDecisions"], "decisions open")]
        stats_html = "".join(f'<div><b>{n}</b><span>{esc(lab)}</span></div>' for n, lab in stats)
        devices = self.cover_devices()
        foot = '<div class="cfoot"><span>1&#160;&#160;&#160;&#160;Confidential</span><span>PhoenixDX&#174;</span></div>'
        return (f'<section class="navypage cover{" withshots" if devices else ""}">'
                f'<img class="logo" src="{self.url(ASSETS / "PhoenixDX_logo_negative.png")}" alt="PhoenixDX">'
                f'<div class="k">Business Requirements Document</div>'
                f'<div class="t">{title}<div class="rule"></div><div class="s">{self.t(sub, "coverSubtitle")}</div>'
                f'<div class="m">{meta}</div>' + ("" if devices else f'<div class="stats">{stats_html}</div>') + '</div>'
                f'<div class="band"><img src="{self.url(ASSETS / "cover.jpg")}" alt=""></div>'
                + (devices + f'<div class="stats low">{stats_html}</div>' if devices else "")
                + foot + '</section>')

    def cover_devices(self) -> str:
        """The working prototype on the cover: the first wide screenshot in a browser frame, the first phone
        screenshot in a phone frame beside it. Empty when no screenshot exists yet."""
        shots = [f for f in self.figures if f["kind"] == "screen" and f["src"] is not None]
        wide = next((f for f in shots if not f["tall"]), None)
        phone = next((f for f in shots if f["tall"]), None)
        if not wide and not phone:
            return ""
        app = esc(self.proj.get("appName") or self.project())
        h = ['<div class="devices' + ("" if wide and phone else " one") + '">']
        if wide:
            h.append(f'<div class="browser"><div class="bar"><i></i><i></i><i></i><span>{app}</span></div>'
                     f'<img src="{self.url(self.print_src(wide["id"], wide["src"]))}" alt="{esc(self.alt_text(wide))}"></div>')
        if phone:
            h.append(f'<div class="phone"><img src="{self.url(self.print_src(phone["id"], phone["src"]))}" '
                     f'alt="{esc(self.alt_text(phone))}"></div>')
        return "".join(h) + "</div>"

    def closing(self) -> str:
        nxt = self.brd.get("closingNextStep")
        if not nxt:
            od = self.counts["openDecisions"]
            if od:
                nxt = (f"Confirm the {words(od)} open decision{'s' if od != 1 else ''} in "
                       f"section {self.secnum['decisions']}. Each one can move the size of a work package.")
            elif self.brd.get("nextSteps"):
                nxt = self.brd["nextSteps"][0].get("step")
            else:
                nxt = "Review this document beside the prototype and confirm the scope."
        return (f'<section class="navypage close"><img class="logo" src="{self.url(ASSETS / "PhoenixDX_logo_negative.png")}" alt="PhoenixDX">'
                f'<div class="body"><div class="lnk">Access <a href="https://phoenix-dx.com">phoenix-dx.com</a> and discover more.</div>'
                f'<div class="ty">Thank you.</div>'
                f'<div class="blk"><div class="h">NEXT STEP</div><div class="b">{self.t(nxt, "closingNextStep")}</div></div>'
                f'<div class="blk"><div class="h">PHOENIXDX</div><div class="b">Solution architecture and delivery<br>'
                f'<a href="https://phoenix-dx.com">phoenix-dx.com</a></div></div>'
                f'<div class="blk"><div class="h">THIS DOCUMENT</div><div class="b">Business Requirements Document for '
                f'{esc(self.customer())}, version {esc(self.version())}, {esc(self.doc_date())}</div></div></div>'
                f'<div class="band"><img src="{self.url(ASSETS / "close.jpg")}" alt=""></div></section>')

    # ------------------------------------------------------------------ front matter
    def front(self) -> str:
        from common import dcstate
        b = self.brd
        c = self.counts
        proto = self.proj.get("prototype") or {}
        h = ['<section class="front">',
             f'<div class="doctitle"><div class="k">Business Requirements Document</div>'
             f'<div class="t">{esc(self.customer())} {esc(self.project())}</div></div>',
             '<h1 class="front first">Document control</h1>']
        comp = esc(self.prototype_name())
        bits = []
        if proto.get("version"):
            bits.append(f"prototype version {esc(proto['version'])}")
        if proto.get("frozenAt"):
            bits.append(f"frozen {fmt_date(proto['frozenAt'])}")
        if bits:
            comp += f' <span class="muted">({", ".join(bits)})</span>'
        rows = [["Document", "Business Requirements Document"],
                ["Customer", esc(self.customer())],
                ["Project", esc(self.project())]]
        if self.proj.get("appName"):
            rows.append(["Application", esc(self.proj["appName"])])
        rows += [["Version", esc(self.version())],
                 ["Date", esc(self.doc_date())],
                 ["Status", self.t(b.get("status") or "Draft for review", "status")],
                 ["Prepared by", "PhoenixDX"],
                 ["Prepared for", esc(self.customer())],
                 ["Companion file", comp + "<br><span class=\"small muted\">The working prototype. Every screen in "
                  f"section {self.secnum['screens']} is a screenshot of it.</span>"]]
        if (self.proj.get("artefacts") or {}).get("sizingWorkbook"):
            rows.append(["Companion file", esc(dcstate.deliverable_name(self.proj, "sizingWorkbook"))
                         + "<br><span class=\"small muted\">Blank sizing workbook built from the same register.</span>"])
        h.append(self.table(None, rows, ["26%", "74%"], "kv"))
        hist = self.history()
        if not any(str(x.get("version")) == self.version() for x in hist):
            self.err(f"brd.json history has no row for version {self.version()}. Add one saying what changed.")
        h.append("<h3>Version history</h3>")
        # the current version's row carries the document date itself, so the two can never differ
        h.append(self.table(["Version", "Date", "Change"],
                            [[esc(x.get("version")),
                              esc(self.doc_date() if str(x.get("version")) == self.version()
                                  else (fmt_date(x.get("date")) if x.get("date") else "-")),
                              self.t(x.get("change"), "history")]
                             for x in hist], ["14%", "22%", "64%"]))
        # what you are confirming
        conf = b.get("confirming")
        if not conf:
            conf = [
                {"title": "The scope.", "detail": "What is in, what is out, and what is named for later.",
                 "section": "purpose"},
                {"title": "The requirements.",
                 "detail": (f"{c['requirements']} requirements, all new, each traced to its source and, "
                            if self.new_build else f"{c['requirements']} requirements: {self.class_split()}, each traced to "
                            "its source and, ") + "where the prototype shows it, to a screen.", "section": "requirements"},
                {"title": "The rules.",
                 "detail": f"{words(c['rules'], True)} business rule{'s' if c['rules'] != 1 else ''} the system "
                           "enforces. These are business decisions, not technical ones.", "section": "rules"},
                {"title": "The integration position.",
                 "detail": f"{words(c['integrations'], True)} integration{'s' if c['integrations'] != 1 else ''}, "
                           "each with its direction and purpose.", "section": "integrations"},
                {"title": "The decisions still open.",
                 "detail": f"{words(c['openDecisions'], True)} open. Each one can move the size of a work package.",
                 "section": "decisions"},
            ]
        items = []
        for x in conf:
            sec = x.get("section")
            where = ""
            if sec:
                if sec in self.secnum:
                    where = f' <span class="where">({self.secref(sec, True)})</span>'
                else:
                    self.err(f"brd.json confirming: unknown section '{sec}'.")
            items.append(f'<li><span class="hl">{self.t(x.get("title"), "confirming")}</span> '
                         f'{self.t(x.get("detail"), "confirming")}{where}</li>')
        h.append(f'<div class="card navy"><h4>What you are confirming</h4><p>Signing off this document means agreeing '
                 f'to {words(len(conf))} things. Everything else in it follows from them.</p>'
                 f'<ul>{"".join(items)}</ul></div>')
        # how to read it
        S = self.secnum
        readers = b.get("readers")
        if not readers:
            wb = (self.proj.get("artefacts") or {}).get("sizingWorkbook")
            readers = [
                {"reader": f"A business stakeholder at {self.customer()}",
                 "read": f"Sections {S['purpose']} to {S['roles']} for what the system is for and who uses it, "
                         f"section {S['rules']} for the rules it enforces, and section {S['decisions']} for what "
                         "you need to decide."},
                {"reader": "A solution architect sizing the build",
                 "read": f"Section {S['screens']} screen by screen for the surface area, section {S['requirements']} "
                         f"for the requirement detail, sections {S['integrations']} and {S.get('data', S['nfr'])} for "
                         f"integrations and data, and section {S['workpackages']} for the work packages"
                         + (", with the sizing workbook beside it." if wb else ".")},
                {"reader": "A delivery lead",
                 "read": f"Section {S['workpackages']} for the packages and their dependencies, and sections "
                         f"{S['assumptions']} to {S['nextsteps']} for assumptions, decisions and next steps."},
                {"reader": "Anyone checking this against the prototype",
                 "read": f"Section {S['screens']}, and Appendix {S['traceability']}, which traces every requirement "
                         "to its source, screen, figure and work package."},
            ]
        h.append('<h1 class="front">How to read it</h1>')
        h.append(self.table(["If you are", "Read"],
                            [[f"<b>{self.t(r.get('reader'), 'readers')}</b>", self.t(r.get("read"), "readers")]
                             for r in readers], ["30%", "70%"]))
        nt = b.get("notThis") or [
            "It is not a technical design. It names screens, rules, integrations and data so they can be sized, "
            "but it does not specify how they are built.",
            "It is not a test plan. Acceptance is stated against each requirement; test cases are a separate piece of work.",
            "It does not estimate the work in days or dollars. Each work package carries a relative size (S, M or L) "
            "so the people who estimate start from a complete picture.",
        ]
        h.append('<h1 class="front">What this document is not</h1>')
        h.append(self.ul(nt, "notThis"))
        # source material
        srcs = list(b.get("sources") or [])
        known = {Path(s["doc"]).as_posix() for s in srcs if s.get("doc")}
        cited = []
        for r in self.R + list(self.rule.values()):
            for s in as_list(r.get("source")):
                if isinstance(s, dict) and s.get("doc"):
                    cited.append(Path(s["doc"]).as_posix())
        for ro in self.roles:
            if isinstance(ro.get("source"), str) and ro["source"]:
                cited.append(Path(split_ref(ro["source"])[0]).as_posix())
        for d in dict.fromkeys(cited):
            if d not in known:
                known.add(d)
                srcs.append({"source": Path(d).name, "contributes": "Requirements cited from this document."})
                self.warn(f"Source '{d}' is cited in the register but not described in brd.json sources.")
        proto_row = {"source": f"Working prototype (version {proto.get('version') or 1})",
                     "contributes": "The behaviour of every screen, state and overlay, and every figure in this document."}
        h.append('<h1 class="front">Source material</h1>')
        h.append("<p>The requirements consolidate these sources. Where they disagree, the difference is recorded "
                 f"in section {S['decisions']} rather than silently resolved.</p>")
        h.append(self.table(["Source", "What it contributes"],
                            [[f"<b>{self.t(s.get('source'), 'sources')}</b>", self.t(s.get("contributes"), "sources")]
                             for s in srcs + [proto_row]], ["38%", "62%"]))
        if not b.get("sources"):
            self.err("brd.json has no sources. List every input document and what it contributes.")
        h.append("</section>")
        return "".join(h)

    def contents(self) -> str:
        P = self.pages
        rows = [f'<tr><td class="tn"></td><td class="tt"><a href="#s-glance">At a glance</a></td>'
                f'<td class="tp">{P.get("s:glance", "")}</td></tr>']
        for key, num, title, _, app in self.sections:
            rows.append(f'<tr><td class="tn">{esc(num)}</td><td class="tt"><a href="#s-{key}">'
                        f'{esc(("Appendix " + num + ": ") if app else "")}{esc(title)}</a></td>'
                        f'<td class="tp">{P.get("s:" + key, "")}</td></tr>')
            if key == "screens":
                for s in self.screens:
                    sid = s.get("id")
                    rows.append(f'<tr class="sub"><td class="tn">{self.scrnum[sid]}</td><td class="tt">'
                                f'<a href="#scr-{esc(sid)}">{self.screen_title(sid)}</a></td>'
                                f'<td class="tp">{P.get("scr:" + sid, "")}</td></tr>')
        tight = " tight" if self.tight_toc else ""
        h = [f'<h1 class="contents">Contents</h1><table class="toc{tight}"><colgroup><col style="width:44pt"><col>'
             '<col style="width:30pt"></colgroup><tbody>' + "".join(rows) + "</tbody></table>"]
        if self.figures:
            h.append(f'<h3 class="figs{tight}">Figures</h3><p class="small muted">Every figure in section '
                     f'{self.secnum["screens"]} is a screenshot of {self.capture_note()}.</p>')
            h.append(f'<div class="figlist{tight}">' + "".join(
                f'<div class="fi"><span class="n">{f["n"]}</span><span class="t"><a href="#fig-{f["n"]}">'
                f'{esc(str(f["title"]).rstrip(". "))}</a></span><span class="p">{P.get("f:" + str(f["n"]), "")}</span></div>'
                for f in self.figures) + "</div>")
        return "".join(h)

    def capture_sizes(self) -> set:
        """{(width, height)} of every screenshot figure, as captured."""
        return {(int(f.get("width") or 1440), int(f.get("height") or 900)) for f in self.figs_in}

    def capture_note(self) -> str:
        """What the figures were captured from, counted: 'working prototype version 1 (16 at 1440 by 900, 2 at
        390 by 844 on a phone), frozen 09 October 2026'. Only says frozen when project.json says so."""
        proto = self.proj.get("prototype") or {}
        sizes = Counter((int(f.get("width") or 1440), int(f.get("height") or 900)) for f in self.figs_in)
        parts = [f"{n} at {w} by {h}" + (" on a phone" if h > w else "") for (w, h), n in
                 sorted(sizes.items(), key=lambda kv: -kv[1])]
        out = f"working prototype version {esc(proto.get('version') or 1)}"
        if parts:
            out += f" ({and_join(parts)})"
        if proto.get("frozenAt"):
            out += f", captured after it was frozen on {fmt_date(proto['frozenAt'])}"
        if self.sample_day():
            out += f", on its pinned sample day of {self.sample_day()}"
        return out

    # ------------------------------------------------------------------ figures
    def print_src(self, fid: str, src: Path) -> Path:
        """The sharpest copy of a screenshot that keeps the PDF small.

        shots.py writes a full-resolution PNG and a 1500 px JPEG. When the PNG is there it becomes a
        quality 90 JPEG with full colour resolution (no chroma subsampling, so small coloured text stays
        crisp), cached in 05_BRD/build/fig. Past a 9 MB budget the shot's own JPEG is used as it is."""
        if fid in self._print:
            return self._print[fid]
        out = src
        png = src.with_suffix(".png")
        if png.is_file() and self._print_bytes < 9 * 1024 * 1024:
            dst = self.build_dir / "fig" / f"{fid}.jpg"
            try:
                if not dst.is_file() or dst.stat().st_mtime < png.stat().st_mtime:
                    from PIL import Image
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    with Image.open(png) as im:
                        im.convert("RGB").save(dst, "JPEG", quality=90, subsampling=0, optimize=True)
                out = dst
            except OSError as e:
                self.warn(f"Figure {fid}: could not prepare a print copy ({e}); using the screenshot as captured.")
        self._print_bytes += out.stat().st_size if out.is_file() else 0
        self._print[fid] = out
        return out

    def role_lens(self, sid, role) -> dict | None:
        e = (self.lens.get(sid) or {}).get(role) if role else None
        return e if isinstance(e, dict) else None

    def base_role(self, f) -> str | None:
        """The role a role figure is compared with: its partner's, else the screen's first figure's."""
        if f.get("pairWith") and f["pairWith"] in self.fignum:
            return next((g.get("role") for g in self.figures if g["id"] == f["pairWith"]), None)
        first = next((g for g in self.figures if g["screen"] == f["screen"]), None)
        return first.get("role") if first else None

    def role_difference(self, f) -> str | None:
        """One or two sentences on what this role sees and can do on the screen, against the base role,
        read from the prototype's lens. None when the prototype exports no lens for it."""
        sid, role, base = f["screen"], f.get("role"), self.base_role(f)
        e, b = self.role_lens(sid, role), self.role_lens(sid, base)
        if not e or role == base:
            return None
        bn = (self.role.get(base) or {}).get("name") or base
        can, cant = as_list(e.get("can")), as_list(e.get("cant"))
        gain = [x for x in can if not b or x not in as_list(b.get("can"))] or can
        s = (f"Can {and_join([lower_first(x) for x in gain])}" if gain else "Reads only")   # the title names the role
        s += (f"; cannot {and_join([lower_first(x) for x in cant], 'or')}." if cant else ".")
        if b:
            other = [x for x in as_list(b.get("can")) if x not in can]
            if other:
                s += f" The {bn}, by contrast, can {and_join([lower_first(x) for x in other])}."
        note = self.unname(" ".join(x for x in (e.get("t"), e.get("scope")) if x))
        if note:
            s += f" The role note reads “{note}”"
        return s

    def alt_text(self, f) -> str:
        """What a screenshot shows: the screen, the role signed in and the state it is in (the scene notes),
        not a repeat of the caption."""
        if f["kind"] != "screen":
            return f"Screenshot of the current system: {str(f['title']).rstrip('.')}." + (
                f" {html.unescape(re.sub('<[^>]+>', '', self.t(f['text'])))}" if f.get("text") else "")
        scr = html.unescape(self.screen_title(f["screen"]))
        role = self.role.get(f.get("role") or "")
        alt = f"The prototype's {scr} screen" + (f", signed in as the {role.get('name')}" if role else "") + "."
        state = f.get("notes") or (html.unescape(re.sub("<[^>]+>", "", self.t(f["text"]))) if f.get("text") else "")
        if state:
            alt += " " + state.rstrip(".") + "."
        e = self.role_lens(f["screen"], f.get("role"))
        if e and e.get("t"):
            alt += f" The role note at the top reads: {self.unname(e['t'])}"
            if as_list(e.get("can")):
                alt += f" Marked as allowed: {and_join(as_list(e['can']))}."
        return alt

    def _diff_box(self, f, base):
        """Where figure f's screenshot differs from base's (same size), in the prototype's CSS px, cached."""
        if base is None or base["src"] is None or f["src"] is None:
            return None
        from PIL import Image
        src = f["src"].with_suffix(".png") if f["src"].with_suffix(".png").is_file() else f["src"]
        bsrc = base["src"].with_suffix(".png") if base["src"].with_suffix(".png").is_file() else base["src"]
        cache_p = self.build_dir / "thumb" / "novel.json"
        if not hasattr(self, "_novel_cache"):
            try:
                self._novel_cache = json.loads(cache_p.read_text(encoding="utf-8")) if cache_p.is_file() else {}
            except (json.JSONDecodeError, OSError):
                self._novel_cache = {}
        key = f"diff:{f['id']}:{base['id']}:{int(src.stat().st_mtime)}:{int(bsrc.stat().st_mtime)}"
        if key in self._novel_cache:
            return self._novel_cache[key]
        box = None
        try:
            with Image.open(src) as im, Image.open(bsrc) as bm:
                im, bm = im.convert("RGB"), bm.convert("RGB")
                if im.size == bm.size:
                    W, H = im.size
                    vw = int(round(W / 1.5)) if W > 1000 or f["tall"] else W
                    vh = int(round(H * vw / W))
                    nb = self._novel_box(im, bm, f["tall"])
                    if nb:
                        kx, ky = vw / W, vh / H
                        box = [nb[0] * kx, nb[1] * ky, (nb[2] - nb[0]) * kx, (nb[3] - nb[1]) * ky, vw, vh]
        except OSError:
            box = None
        self._novel_cache[key] = box
        try:
            cache_p.parent.mkdir(parents=True, exist_ok=True)
            cache_p.write_text(json.dumps(self._novel_cache), encoding="utf-8")
        except OSError:
            pass
        return box

    def callout(self, f):
        """A numbered ring on what a figure is there to show, so near-identical states of one screen read apart at
        100 percent: the box of the scene's `look` selector as measured in the prototype (its first element when
        the matches spread over most of the screen), else for a role figure where it differs from its partner, else
        what changed from the screen's first state. None for a screen's first figure, when nothing was measured, or
        when the region covers most of the shot. Returns ((x, y, w, h) as fractions of the image, legend)."""
        if f["kind"] != "screen" or f["src"] is None:
            return None
        first = next((g for g in self.figures if g["screen"] == f["screen"] and g["src"] is not None), None)
        if first is None or first["n"] == f["n"]:
            return None
        reg = self.regions.get(f["id"]) or {}
        box, vw, vh, legend = None, int(reg.get("vw") or 0), int(reg.get("vh") or 0), None
        if f.get("variant") == "role":
            partner = next((g for g in self.figures if g["id"] == f.get("pairWith")), None)
            # only the same moment seen by another role is compared; a different state would ring the wrong thing
            d = self._diff_box(f, partner) if partner and partner.get("scene") == f.get("scene") else None
            if d:
                box, vw, vh = d[:4], d[4], d[5]
                me_, them = (self.role.get(f.get("role") or "") or {}).get("name"), \
                    (self.role.get((partner or {}).get("role") or "") or {}).get("name")
                legend = (f"Where the {me_}'s screen differs most from the {them}'s in Figure {partner['n']}."
                          if me_ and them else None)
        else:
            look = reg.get("look")
            whole = (reg.get("boxes") or {}).get(look) or (reg.get("rects") or {}).get(look) if look else None
            parts = (reg.get("parts") or {}).get(look) or [] if look else []
            if whole and vw and vh:
                compact = (whole[2] * whole[3] <= 0.22 * vw * vh and whole[2] <= 0.75 * vw and whole[3] <= 0.7 * vh)
                box = whole if compact or not parts else parts[0]
                lt = self.scene_looktext.get((f["screen"], f.get("scene")))
                legend = self.unname(lt).strip() if lt else None
            else:
                base = next((g for g in self.figures if g["screen"] == f["screen"] and g["src"] is not None
                             and g["tall"] == f["tall"] and g.get("role") == f.get("role") and g["n"] < f["n"]), None)
                d = self._diff_box(f, base)
                if d:
                    box, vw, vh = d[:4], d[4], d[5]
                    legend = f"What changed from Figure {base['n']}."
        if not box or not vw or not vh:
            return None
        # a ring never cuts through a word or a line: grow it to every word it touches, and along a line it covers
        # part of, word by word, until a gap wider than a word space (measured in the prototype)
        # (words dimmed behind an open dialog are the page under it, never part of what is ringed)
        words_ = [w for w in reg.get("words") or [] if not (len(w) > 4 and w[4])]
        if words_ and int(reg.get("vw") or 0) == int(vw):
            bx0, by0, bx1, by1 = box[0], box[1], box[0] + box[2], box[1] + box[3]
            for _ in range(60):
                grown = False
                for w in words_:
                    wx0, wy0, wx1, wy1 = w[0], w[1], w[0] + w[2], w[1] + w[3]
                    if wx0 >= bx0 and wy0 >= by0 and wx1 <= bx1 and wy1 <= by1:
                        continue
                    vo = min(wy1, by1) - max(wy0, by0)
                    touch = wx1 > bx0 and wx0 < bx1 and wy1 > by0 and wy0 < by1
                    beside = vo > 0.5 * (wy1 - wy0) and (0 <= wx0 - bx1 < 14 or 0 <= bx0 - wx1 < 14)
                    if touch or beside:
                        bx0, by0, bx1, by1 = min(bx0, wx0), min(by0, wy0), max(bx1, wx1), max(by1, wy1)
                        grown = True
                if not grown:
                    break
            box = [bx0, by0, bx1 - bx0, by1 - by0]
        pad = 8.0
        x0, y0 = max(0.0, box[0] - pad), max(0.0, box[1] - pad)
        x1, y1 = min(float(vw), box[0] + box[2] + pad), min(float(vh), box[1] + box[3] + pad)
        if (x1 - x0) * (y1 - y0) > 0.55 * vw * vh or x1 - x0 < 12 or y1 - y0 < 10:
            return None
        if legend and not legend.endswith((".", "!", "?")):
            legend += "."
        return (x0 / vw, y0 / vh, (x1 - x0) / vw, (y1 - y0) / vh), legend

    def figure(self, f, more: bool = False) -> str:
        n = f["n"]
        reqs = f["reqs"]
        title = str(f["title"]).rstrip(".")
        meta = []
        role = self.role.get(f.get("role") or "")
        if role:
            meta.append(f"As the {esc(role.get('name'))}")
        first = min((int(r.get("phase") or 1) for r in self.R), default=1)

        def opt_chip(r):
            ph = int((self.req.get(r) or {}).get("phase") or first)
            return (f'<span class="nw"><a class="chip req hr" href="#req-{esc(r)}">{esc(r)}</a>'
                    f'<span class="opt">, {esc(self.phase_label(ph).lower())} option</span></span>')
        if reqs:
            # a later-phase requirement on screen is a marked option, and the caption says so
            bits = []
            for r in reqs:
                ph = int((self.req.get(r) or {}).get("phase") or first)
                if ph != first and r in self.req:
                    bits.append(opt_chip(r))
                else:
                    bits.append(self.req_chip(r))
            meta.append("Shows " + " ".join(bits))
        # a role figure taken at its partner's scene shows the same marked options its partner does
        if f.get("variant") == "role" and f.get("pairWith"):
            partner = next((g for g in self.figures if g["id"] == f["pairWith"]), None)
            if partner and partner.get("scene") == f.get("scene"):
                inh = [r for r in partner["reqs"] if r in self.req and r not in reqs
                       and int(self.req[r].get("phase") or first) != first]
                if inh:
                    meta.append("Also shows " + " ".join(opt_chip(r) for r in inh))
        # the figure shows one answer to a question that is still open
        opn = [d["id"] for d in self.decs if not is_answered(d) and set(self.decision_reqs(d["id"])) & set(reqs)]
        dec = (" ".join(f'<a class="chip dec" href="#dec-{esc(d)}">One option while {esc(d)} is open</a>' for d in opn)
               if opn else "")
        text = f.get("text")
        if text:
            body = self.t(text, "figureText")
        else:
            auto = ((self.role_difference(f) if f.get("variant") == "role" else None) or f.get("notes") or "").strip()
            if auto and not auto.endswith((".", "!", "?", "”")):
                auto += "."
            body = self._link_ids(esc(auto)) if auto else ""
        co = self.callout(f) if self.regions else None
        ringcap = (f'<span class="ringl"><span class="rn" aria-hidden="true">1</span>{self._link_ids(esc(co[1]))}</span>'
                   if co and co[1] else "")
        cap = (f'<div class="figcap"><span class="fg">Figure {n}</span><b>{self.t(title + ".", "figures")}</b>'
               + (f" {body}" if body else "") + ringcap
               + (f'<span class="meta">{"".join(f"<span class=mi>{m}</span>" for m in meta)}'
                  + (f'<span class="mi dec">{dec}</span>' if dec else "") + "</span>" if meta or dec else "")
               + "</div>")
        if f["src"] is None:
            return (f'<div id="fig-{n}" class="fig missing"><div class="frame">Screenshot not captured yet</div>{cap}</div>')
        cls = "tall" if f["tall"] else "wide"
        fit = self.fig_fit.get(n)
        style = f' style="max-height:{fit}mm;width:auto;max-width:100%"' if fit else ""
        src = self.print_src(f["id"], f["src"]) if f["kind"] == "screen" else f["src"]
        if co:
            src = self.ringed(f, src, co[0])
        alt = self.alt_text(f) + (f" A ring numbered 1 marks: {co[1]}" if co and co[1] else "")
        return (f'<div id="fig-{n}" class="fig {cls}"{" data-more" if more else ""}><div class="frame">'
                f'<img src="{self.url(src)}"{style} alt="{esc(alt)}"></div>{cap}</div>')

    def ringed(self, f, src: Path, box) -> Path:
        """The print copy of a screenshot with a numbered ring drawn on the region it is there to show: a red
        rounded outline with a white halo, and a red disc numbered 1 on one of its corners (the caption's legend
        carries the same disc): the corner where the disc covers the least text measured in the prototype, top
        left first, so the disc never hides a word. Drawn at the screenshot's full resolution; about half a
        millimetre of line in print."""
        # drawn on the full-resolution capture when the print copy came from it, else on the copy itself (past the
        # size budget the print copy is the smaller JPEG, and so is this)
        full = f["src"].with_suffix(".png")
        png = full if full.is_file() and Path(src).parent == self.build_dir / "fig" else Path(src)
        tag = hashlib.sha1(f"{png.name}:{png.stat().st_mtime_ns}:{[round(x, 4) for x in box]}:disc3".encode()).hexdigest()[:10]
        out = self.build_dir / "fig" / f"{f['id']}-ring-{tag}.jpg"
        if out.is_file():
            return out
        try:
            from PIL import Image, ImageDraw, ImageFont
            with Image.open(png) as im:
                im = im.convert("RGB")
            W, H = im.size
            printed_mm = (116.0 * W / H) if f["tall"] else FULL_MM
            mm = W / printed_mm                                   # image pixels per printed millimetre
            x0, y0 = box[0] * W, box[1] * H
            x1, y1 = (box[0] + box[2]) * W, (box[1] + box[3]) * H
            d = ImageDraw.Draw(im)
            lw = max(3, round(0.5 * mm))
            rad = round(1.6 * mm)
            d.rounded_rectangle([x0 - lw, y0 - lw, x1 + lw, y1 + lw], radius=rad + lw, outline=(255, 255, 255), width=lw * 3)
            d.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=(216, 31, 38), width=lw)
            r = round(1.9 * mm)
            # the word boxes measured in the prototype, in this image's pixels
            reg = self.regions.get(f["id"]) or {}
            k = W / float(reg.get("vw") or W)
            wbox = [(w[0] * k, w[1] * k, (w[0] + w[2]) * k, (w[1] + w[3]) * k) for w in reg.get("words") or []
                    if not (len(w) > 4 and w[4])]

            def covered(cx, cy):
                a0, b0, a1, b1 = cx - r - lw, cy - r - lw, cx + r + lw, cy + r + lw
                return sum(max(0.0, min(a1, q[2]) - max(a0, q[0])) * max(0.0, min(b1, q[3]) - max(b0, q[1])) for q in wbox)

            o = 0.45 * r                                          # a little outside the corner
            spots = [(x0 - o, y0 - o), (x1 + o, y0 - o), (x0 - o, y1 + o), (x1 + o, y1 + o), (x0 - r - lw * 2, (y0 + y1) / 2)]
            spots = [(min(max(cx, r + lw + 2), W - r - lw - 2), min(max(cy, r + lw + 2), H - r - lw - 2)) for cx, cy in spots]
            # a spot that touches no word wins (top left first), else the one that covers the least
            cx, cy = min(spots, key=lambda c: (covered(*c) > 4.0, covered(*c), spots.index(c)))
            d.ellipse([cx - r - lw, cy - r - lw, cx + r + lw, cy + r + lw], fill=(255, 255, 255))
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(216, 31, 38))
            try:
                font = ImageFont.truetype("arialbd.ttf", round(2.5 * mm))
            except OSError:
                font = ImageFont.load_default()
            d.text((cx, cy), "1", fill=(255, 255, 255), font=font, anchor="mm")
            out.parent.mkdir(parents=True, exist_ok=True)
            im.save(out, "JPEG", quality=90, subsampling=0, optimize=True)
            return out
        except (OSError, ValueError) as e:
            self.warn(f"Figure {f['id']}: could not draw its ring ({e}); printed without it.")
            return src

    def fig_row(self, row, more: bool = False) -> str:
        if len(row) == 1:
            return self.figure(row[0], more)
        kind = "tall" if all(f["tall"] for f in row) else "two"
        if kind == "tall" and len(row) == 3:
            kind += " three"
        return f'<div class="figrow {kind}">' + "".join(self.figure(f, more) for f in row) + "</div>"

    # ================================================================== sections
    def sec_purpose(self) -> str:
        p = self.brd.get("purpose") or {}
        if not p.get("paragraphs"):
            self.err("brd.json purpose.paragraphs is empty: say what the system is for and why now.")
        h = [self.paras(p.get("paragraphs"), "purpose")]
        first = min((int(r.get("phase") or 1) for r in self.R), default=1)
        now = [r for r in self.R if int(r.get("phase") or 1) == first]
        later = [r for r in self.R if int(r.get("phase") or 1) != first]
        single = self.proj.get("releaseModel") == "single"
        h.append(f"<h3>In scope{'' if single else ': ' + self.phase_label(first)}</h3>")
        h.append(f"<p>{len(now)} requirement{'s' if len(now) != 1 else ''} across "
                 f"{words(len({r.get('area') for r in now}))} area{'s' if len({r.get('area') for r in now}) != 1 else ''}. "
                 f"Section {self.secnum['requirements']} lists them and section {self.secnum['screens']} shows each one on screen.</p>")
        rows = []
        for a in self.areas:
            rs = [r for r in now if r.get("area") == a["prefix"]]
            if rs:
                rows.append([f"<b>{esc(a['name'])}</b>", "; ".join(f"{esc(r['id'])} {esc(r.get('title'))}" for r in rs),
                             f'<td class="c">{len(rs)}</td>'])
        h.append(self.table(["Area", "Requirements", '<th class="c">Count</th>'], rows, ["24%", "66%", "10%"]))
        h.append(self.ul(p.get("inScope"), "purpose.inScope"))
        if later:
            notes = p.get("later") or {}
            for k in notes:
                if k not in self.req:
                    self.err(f"brd.json purpose.later: {k} is not in the register.")
            h.append("<h3>Named for later, not in this release</h3>" if single else "<h3>Later phases</h3>")
            h.append("<p>Options to confirm and size separately. They are not a commitment.</p>")
            h.append(self.table(["Phase" if not single else "When", "Requirement", "Priority", "Condition or note"],
                                [[esc(self.phase_label(r.get("phase"))), f"<b>{esc(r['id'])}</b> {esc(r.get('title'))}",
                                  MOSCOW.get(r.get("moscow"), esc(r.get("moscow"))), self.t(notes.get(r["id"], ""), "purpose.later")]
                                 for r in later], ["13%", "45%", "11%", "31%"]))
        oos = p.get("outOfScope") or []
        if oos:
            h.append("<h3>Out of scope</h3>")
            h.append(self.table(["Item", "Reason"], [[f"<b>{self.t(x.get('item'), 'outOfScope')}</b>",
                                                      self.t(x.get("reason"), "outOfScope")] for x in oos], ["34%", "66%"]))
        else:
            self.warn("brd.json purpose.outOfScope is empty.")
        return "".join(h)

    def sec_background(self) -> str:
        b = self.brd.get("background") or {}
        if not b.get("paragraphs"):
            self.err("brd.json background.paragraphs is empty.")
        h = [self.paras(b.get("paragraphs"), "background")]
        if b.get("problems"):
            h.append("<h3>What prompts the change</h3>")
            h.append(self.table(["What happens today", "The effect", "What changes"],
                                [[f"<b>{self.t(x.get('problem'), 'background')}</b>", self.t(x.get("consequence"), "background"),
                                  self.t(x.get("change"), "background")] for x in b["problems"]], ["28%", "36%", "36%"]))
        if b.get("note"):
            n = b["note"]
            h.append(f'<div class="card"><h4>{self.t(n.get("title"), "background.note")}</h4>'
                     f'<p>{self.t(n.get("text"), "background.note")}</p></div>')
        return "".join(h)

    def sec_objectives(self) -> str:
        obj = self.brd.get("objectives") or []
        if not obj:
            self.err("brd.json objectives is empty: give each objective a measure of success.")
        h = ""
        lead = obj[0] if obj and isinstance(obj[0], dict) else {}
        if lead.get("measure"):
            # the first objective is the one the rest serve: said once, large, before the table
            h = ('<div class="mtm"><div class="k">The measure that matters</div>'
                 f'<div class="big">{self.t(lead.get("measure"), "objectives")}</div>'
                 f'<div class="why"><b>{self.t(lead.get("objective"), "objectives")}.</b>'
                 + (f' Source: {self.t(lead.get("source"), "objectives")}.' if lead.get("source") else "")
                 + (f' {words(len(obj) - 1, True)} more objective{"s" if len(obj) != 2 else ""} below.'
                    if len(obj) > 1 else "") + '</div></div>')
        return h + self.table(["Objective", "Measure of success", "Source"],
                          [[f"<b>{self.t(o.get('objective'), 'objectives')}</b>", self.t(o.get("measure"), "objectives"),
                            self.t(o.get("source"), "objectives")] for o in obj], ["30%", "46%", "24%"])

    def sec_roles(self) -> str:
        notes = self.brd.get("roleNotes") or {}
        for k in notes:
            if k not in self.role:
                self.err(f"brd.json roleNotes: role '{k}' is not in the register.")
        h = [self.paras(self.brd.get("rolesIntro") or
                        f"{words(len(self.roles), True)} roles. Each sees only what it can do, in its own context. "
                        "In the prototype one fictional persona stands for each role.", "rolesIntro")]
        cards = []
        homes = {}
        for ro in self.roles:
            n = notes.get(ro["id"]) or {}
            if not n.get("does"):
                self.warn(f"brd.json roleNotes.{ro['id']}.does is empty.")
            home = (self.demo_roles.get(ro["id"]) or {}).get("home")
            lands = n.get("landsOn") or (home if home in self.screen else None)
            if lands and lands not in self.screen:
                self.err(f"brd.json roleNotes.{ro['id']}.landsOn: unknown screen '{lands}'.")
            if lands and home and home in self.screen and lands != home:
                self.warn(f"brd.json roleNotes.{ro['id']}.landsOn is '{lands}' but the prototype lands {ro.get('name')} on '{home}'.")
            homes[ro["id"]] = lands
            cnt = sum(1 for r in self.R if ro["id"] in as_list(r.get("roles")))
            src = ro.get("source")
            if isinstance(src, str) and src:
                doc, ref = split_ref(src)
                src_txt = esc(self.source_label(doc) + (f", {ref}" if ref else ""))
            else:
                src_txt = self.sources_text(src) or "-"
            # the same two-line footer on every card: where the role lands and how much it touches, then its source
            line1 = ([f'Lands on <b>{self.screen_link(lands)}</b>'] if lands else []) + [
                f"<b>{cnt}</b> requirement{'s' if cnt != 1 else ''}"]
            dev = self.role_device(ro["id"])
            if dev:
                line1.append(dev[0].upper() + dev[1:])
            cards.append(f'<div class="rolecard"><div class="rn">{esc(ro.get("name"))}</div>'
                         f'<div class="does">{self.t(n.get("does"), "roleNotes") or "&nbsp;"}</div>'
                         f'<div class="meta"><div class="l1">{"".join(f"<span>{m}</span>" for m in line1)}</div>'
                         f'<div class="l2">Source: {src_txt}</div></div></div>')
        h.append(f'<div class="rolegrid">{"".join(cards)}</div>')
        # who reaches which screen, from the screen access the prototype enforces
        if self.screens and len(self.roles) <= 8:
            rows = []
            for s in self.screens:
                sid = s.get("id")
                reach = self.screen_roles(s)
                cells = []
                for ro in self.roles:
                    if homes.get(ro["id"]) == sid:
                        cells.append('<td class="c"><span class="home">Home</span><span class="vh">, yes</span></td>')
                    elif ro["id"] in reach:
                        cells.append(f'<td class="c yes">{YES}</td>')
                    else:
                        cells.append(f'<td class="c no">{NO}</td>')
                rows.append([f"<b>{self.screen_link(sid)}</b>"] + cells)
            w = max(9, int(56 / max(1, len(self.roles))))
            block = ("<h3>Where each role works</h3><p>Every screen and the roles that can open it, as the prototype "
                     "enforces it. <b>Home</b> is where the role lands after signing in.</p>"
                     + self.table(["Screen"] + [esc(r.get("name")) for r in self.roles], rows,
                                  [f"{100 - w * len(self.roles)}%"] + [f"{w}%"] * len(self.roles), "matrix keep"))
            h.append(f'<div class="keep">{block}</div>')
        caps = self.brd.get("capabilities") or []
        if caps:
            h.append("<h3>What each role can do</h3>")
            head = ["Capability"] + [esc(r.get("name")) for r in self.roles]
            rows = []
            for cap in caps:
                have = as_list(cap.get("roles"))
                for x in have:
                    if x not in self.role:
                        self.err(f"brd.json capabilities: role '{x}' is not in the register.")
                rows.append([self.t(cap.get("capability"), "capabilities")] +
                            [f'<td class="c yes">{YES}</td>' if r["id"] in have else f'<td class="c no">{NO}</td>'
                             for r in self.roles])
            w = max(8, int(48 / max(1, len(self.roles))))
            h.append(self.table(head, rows, [f"{100 - w * len(self.roles)}%"] + [f"{w}%"] * len(self.roles), "matrix"))
        return "".join(h)

    def sec_current(self) -> str:
        cs = self.brd.get("currentState") or {}
        if not cs:
            self.err("This is a modernisation project but brd.json has no currentState section.")
        h = [self.paras(cs.get("paragraphs"), "currentState")]
        if cs.get("legacy"):
            rows = "".join(
                '<div class="ft"><div class="from">'
                f'<b>{self.t(x.get("screen"), "currentState")}</b>'
                + (f'<span>{self.t(x.get("characteristic"), "currentState")}</span>' if x.get("characteristic") else "")
                + (f'<small>Evidence: {self.t(x.get("evidence"), "currentState")}</small>' if x.get("evidence") else "")
                + '</div><div class="arrow"></div>'
                f'<div class="to"><small>Becomes</small><b>{self.t(x.get("rebuiltAs"), "currentState") or "-"}</b></div></div>'
                for x in cs["legacy"])
            h.append(f'<h3>From the current system to the new one</h3><div class="fromto">{rows}</div>')
        for f in self.figures:
            if f["kind"] == "current":
                h.append(self.figure(f))
        return "".join(h)

    # ------------------------------------------------------------------ a new build: how the work is done today
    def who_name(self, who) -> str:
        """A step's who: a register role's name when it is a role id, else the words as written."""
        r = self.role.get(str(who or ""))
        return esc(r.get("name")) if r else self.t(who, "workToday")

    @staticmethod
    def is_yes(v) -> bool:
        return v is True or str(v or "").strip().lower() in ("yes", "y", "true")

    @staticmethod
    def has_wait(st) -> bool:
        return str(st.get("wait") or "").strip().lower() not in ("", "none", "no")

    def basis_text(self, st) -> str:
        """Where a step of the day today comes from, as a BRD source: the customer's file and place, the research,
        or an illustrative step, said as general practice to confirm."""
        b = str(st.get("basis") or "").strip()
        if self.is_yes(st.get("illustrative")) or b.lower() in ("illustrative", ""):
            return "Illustrative: general practice, to confirm with you"
        m = re.match(r"^(\S.*?\.[A-Za-z0-9]{1,5})(?:,\s*|\s+)?(.*)$", b)
        if m and "/" in m.group(1):
            rest = m.group(2).strip()
            return esc(self.source_label(m.group(1)) + (f", {rest}" if rest else ""))
        return self.t(b, "workToday")

    def wait_illustrative(self, st) -> bool:
        return self.is_yes(st.get("waitIllustrative")) or "wait is illustrative" in str(st.get("basis") or "").lower()

    def sec_today(self) -> str:
        """How the work is done today (a new build): the customer's own day as numbered steps with who does each,
        where it waits, where it hands off and what goes wrong, then the same day with the app, each step linked to
        its screen specification, and the before and after counted from the two lists, never typed."""
        wt = self.brd.get("workToday") or {}
        app = esc(self.proj.get("appName") or self.project())
        today = [s for s in as_list(wt.get("steps")) if isinstance(s, dict)]
        withapp = [s for s in as_list(wt.get("withApp")) if isinstance(s, dict)]
        a, b = self.day_counts(today), self.day_counts(withapp)
        proc0 = str(wt.get("process") or "").strip()
        h = [self.paras(wt.get("paragraphs") or [
            "There is no system today to rebuild, so this section describes the work instead: "
            + (f"how {lower_first(proc0)} runs today" if proc0 else "how the work runs today")
            + f", step by step, with who does each step, where it hands off, where it waits and what goes wrong; then "
              f"the same day with {self.proj.get('appName') or self.project()}."], "workToday")]

        def nums(c):
            return (f'<span><b>{c[0]}</b> step{"s" if c[0] != 1 else ""}</span><span><b>{c[1]}</b> hand-off'
                    f'{"s" if c[1] != 1 else ""}</span><span><b>{c[2]}</b> wait{"s" if c[2] != 1 else ""}</span>')
        diff = []
        for k, (x, y) in enumerate(zip(a, b)):
            word = ("step", "hand-off", "wait")[k]
            if y < x:
                diff.append(f"{words(x - y)} fewer {word}{'s' if x - y != 1 else ''}")
        proc = self.t(wt.get("process"), "workToday") if wt.get("process") else ""
        h.append('<div class="daycmp keep"><div class="dc today"><span class="k">Today</span>'
                 f'<div class="nums">{nums(a)}</div></div><div class="arrow"></div>'
                 f'<div class="dc with"><span class="k">With {app}</span><div class="nums">{nums(b)}</div></div></div>'
                 f'<p class="src">Counted from the two lists below{": " + and_join(diff) if diff else ""}'
                 f'{"; the process is " + lower_first(proc) if proc else ""}.</p>')

        def card(i, st, mine):
            who = self.who_name(st.get("who"))
            ho = ('<span class="ho">Hands off</span>' if self.is_yes(st.get("handoff")) else "")
            ill = self.is_yes(st.get("illustrative"))
            top = (f'<span class="numrow"><span class="num">{i}</span><span class="who">{who}</span>{ho}</span>'
                   f'<span class="what">{self.t(st.get("step"), "workToday")}'
                   + (' <span class="chip ill">Illustrative</span>' if ill else "") + "</span>")
            wait = ""
            if self.has_wait(st):
                wait = (f'<span class="wait"><b>Waits</b> {self.t(st.get("wait"), "workToday")}'
                        + (' <span class="chip ill">Illustrative</span>' if self.wait_illustrative(st) else "")
                        + "</span>")
            if mine:
                wrong = str(st.get("wrong") or "").strip()
                bad = wrong and wrong.lower().rstrip(".") not in ("runs smoothly", "none", "-")
                tail = (f'<span class="wrong">{self.t(wrong, "workToday")}</span>' if bad else
                        '<span class="ok">Runs smoothly</span>' if wrong else "")
            else:
                sid = st.get("screen")
                # which steps of the day today this one takes the place of, so the two lists read side by side
                reps = [k for k in as_list(st.get("replaces")) if isinstance(k, int) and 1 <= k <= len(today)]
                if reps:
                    wait += (f'<span class="rep">In place of step{"s" if len(reps) > 1 else ""} '
                             f'{and_join([str(k) for k in reps])} today</span>')
                tail = ((f'<span class="scr">{self.screen_link(sid)} <a class="x sec" href="#scr-{esc(sid)}">'
                         f'{self.scrnum.get(sid, "")}</a></span>' if sid in self.screen else "")
                        + (f'<span class="chips">{"".join(self.id_chip(r) for r in as_list(st.get("reqs")))}</span>'
                           if as_list(st.get("reqs")) else ""))
            cls = "ds" + (" handoff" if self.is_yes(st.get("handoff")) else "") + (" waits" if self.has_wait(st) else "")
            return f'<li class="{cls}">{top}{wait}{tail}</li>'

        # one row when it fits (up to five cards), else rows of three or four that come out even
        cols = lambda n: max(1, n) if n <= 5 else (3 if n in (6, 9) else 4)  # noqa: E731
        h.append(f'<h3>The day today{": " + proc if proc else ""}</h3>')
        h.append(f'<ol class="day c{cols(len(today))}" style="grid-template-columns:repeat({cols(len(today))},1fr)">'
                 + "".join(card(i, st, True) for i, st in enumerate(today, 1)) + "</ol>")
        if withapp:
            h.append(f'<h3>The same day with {app}</h3>')
            h.append(f'<ol class="day with c{cols(len(withapp))}" style="grid-template-columns:repeat({cols(len(withapp))},1fr)">'
                     + "".join(card(i, st, False) for i, st in enumerate(withapp, 1)) + "</ol>")
        if wt.get("existingProduct"):
            h.append(f'<div class="card"><h4>The existing product</h4><p>{self.t(wt["existingProduct"], "workToday")} '
                     f'It stays as it is; {app} exchanges data with it.</p></div>')
        # each step's basis, printed as its source (a customer file by its human name, or illustrative), numbered
        # like the cards above: two columns, so it sits under the cards instead of taking a page of its own
        lead = f'<p class="src">{self.t(wt["source"], "workToday")}</p>' if wt.get("source") else ""
        h.append(f'<div class="keep srcs"><h3>Where each step comes from</h3>{lead}<ol class="srclist">' + "".join(
            f'<li><span class="num">{i}</span><span class="b">{self.basis_text(st)}'
            + (' <span class="chip ill">Illustrative</span>' if self.is_yes(st.get("illustrative")) else "")
            + "</span></li>" for i, st in enumerate(today, 1)) + "</ol></div>")
        return "".join(h)

    def step_figure(self, st, role=None):
        """The figure that shows a journey step: brd.json may name it; otherwise a figure on the step's screen
        that proves one of its requirements (the journey's own role first, role figures last), else the
        screen's first figure."""
        fid = st.get("figure")
        if fid:
            f = next((g for g in self.figures if g["id"] == fid), None)
            if not f:
                self.err(f"brd.json journey step '{str(st.get('step'))[:40]}': unknown figure {fid}.")
            return f
        on = [g for g in self.figures if g["screen"] and g["screen"] == st.get("screen") and g["src"] is not None]
        ids = set(as_list(st.get("reqs")))
        hit = [g for g in on if ids & set(g["reqs"])]
        hit.sort(key=lambda g: (g.get("variant") == "role", g.get("role") != role, g["n"]))
        return (hit or on or [None])[0]

    def step_kind(self, text):
        """The overlay a journey step's text names, if any: 'toast', 'dialog' or 'notice'."""
        for kind, rx in STEP_KINDS:
            if rx.search(str(text or "")):
                return kind
        return None

    def _shows_kind(self, f, kind) -> bool:
        """Whether the prototype, measured at this figure's scene, showed an overlay of this kind."""
        return bool(((self.regions.get(f["id"]) or {}).get("kinds") or {}).get(kind))

    @staticmethod
    def _novel_box(new, base, tall):
        """Where a state differs from the screen's first state, in full-size pixels, or None.

        A dialog that dims the page is found as the bright box on the dimmed page. Otherwise each narrow
        band of the screenshot is compared row by row with the first state, allowing for content that only
        moved up or down (a list that lost a card, a panel pushed down by a notice), so what is left is what
        is genuinely new: a toast, a refusal notice, greyed lanes, a delivered card. The largest such region
        wins; a change confined to the page header (a count) counts for less."""
        W, H = new.size
        sw = 90 if tall else 180
        sh = max(8, round(H * sw / W))
        pa = new.resize((sw, sh)).convert("L").tobytes()
        pb = base.resize((sw, sh)).convert("L").tobytes()
        if sum(1 for x, y in zip(pa, pb) if x < y - 8) / len(pa) > 0.45:
            gw, gh = sw, sh
            cells = [1 if x >= 248 else 0 for x in pa]
        else:
            bw = 6
            gw, gh = sw // bw, sh
            shift = max(4, sh // 8)
            cells = [0] * (gw * gh)
            for band in range(gw):
                x0 = band * bw
                ra_ = [pa[y * sw + x0:y * sw + x0 + bw] for y in range(sh)]
                rb_ = [pb[y * sw + x0:y * sw + x0 + bw] for y in range(sh)]
                for y in range(sh):
                    ra, best = ra_[y], 1 << 30
                    for yy in range(max(0, y - shift), min(sh, y + shift + 1)):
                        d = sum(abs(p - q) for p, q in zip(ra, rb_[yy]))
                        if d < best:
                            best = d
                            if best <= bw * 6:
                                break
                    if best > bw * 14:
                        cells[y * gw + band] = 1
        seen, clusters = [False] * len(cells), []
        for i, v in enumerate(cells):
            if not v or seen[i]:
                continue
            stack, comp = [i], []
            seen[i] = True
            while stack:
                j = stack.pop()
                comp.append(j)
                cx, cy = j % gw, j // gw
                for dx in (-2, -1, 0, 1, 2):
                    for dy in (-3, -2, -1, 0, 1, 2, 3):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < gw and 0 <= ny < gh:
                            k = ny * gw + nx
                            if cells[k] and not seen[k]:
                                seen[k] = True
                                stack.append(k)
            clusters.append(comp)
        if not clusters:
            return None

        def weight(c):
            ys = [j // gw for j in c]
            return len(c) * (0.3 if max(ys) / gh < 0.16 else 1.0)
        best = max(clusters, key=weight)
        if len(best) < 3:
            return None
        xs, ys = [j % gw for j in best], [j // gw for j in best]
        kx, ky = W / gw, H / gh
        return min(xs) * kx, min(ys) * ky, (max(xs) + 1) * kx, (max(ys) + 1) * ky

    def focus_rect(self, f, sel=None, kind=None):
        """Where to look in a figure, in the prototype's CSS px [x, y, w, h], with the figure's viewport size and
        what it is: the step's own `focus` selector when brd.json names one, else the overlay the step's text names
        (a toast, a dialog, a notice) when the figure shows one, else the scene's `look` selector. Each is the
        whole box of the matching elements (the ink box when an older measurement has no element boxes), as
        measured in the prototype by build_brd.locate_regions. None when nothing was measured."""
        reg = self.regions.get(f["id"]) if f else None
        if not reg:
            return None
        rects, boxes, kinds = reg.get("rects") or {}, reg.get("boxes") or {}, reg.get("kinds") or {}
        look = reg.get("look")
        order = ([("focus", boxes.get(sel) or rects.get(sel))] if sel else []) + \
                ([("kind", kinds.get(kind))] if kind else []) + \
                [("look", (boxes.get(look) or rects.get(look)) if look else None)]
        for what, r in order:
            if r and r[2] > 2 and r[3] > 2:
                return r, int(reg.get("vw") or 0), int(reg.get("vh") or 0), what
        return None

    @staticmethod
    def snap_crop(crop, focus, vw, vh, words, pics):
        """Move and, only when it must, grow a crop (x, y, w, h in CSS px, its ratio kept) so that no edge runs
        through a word and no edge leaves a sliver of a picture, while it still holds the focus box.

        Each candidate is scored: 10 for every word an edge cuts (2.5 for a word dimmed behind an open dialog),
        4 for a picture cut to under 40 percent of it, less for a picture mostly in, 8 for a heading left in the
        last fifth of the crop with its content cut away below the edge and 12 for a heading in the lower half over a
        picture the edge cuts through (a detail never ends on a title over a sliver of a map or chart); plus a
        little for moving away from the focus and for growing (less magnification: growing 40 percent costs about
        one word).
        Positions are searched one axis at a time, each scored with all four edges. Sizes are tried smallest
        first and the search stops at the first with no cut; the cheapest wins.
        Returns (x, y, w, h, words cut)."""
        x0, y0, cw, ch = crop
        fx, fy, fw, fh = focus
        M = 2.5            # an edge keeps this far from any word
        items = []         # (x0, y0, x1, y1, kind): "w" word, "d" dimmed word, "p" picture
        for box in words:
            bx, by, bw, bh = box[:4]
            items.append((bx, by, bx + bw, by + bh, "d" if len(box) > 4 and box[4] else "w"))
        for box in pics:
            bx, by, bw, bh = box[:4]
            items.append((bx, by, bx + bw, by + bh, "p"))
        heads = []         # bold lines (headings and labels), measured as bold in the prototype: (x0, y0, x1, y1)
        for box in sorted([b for b in words if len(b) > 5 and b[5]], key=lambda b: (b[1], b[0])):
            bx, by, bw, bh = box[:4]
            if heads and abs(heads[-1][1] - by) < 3 and bx - heads[-1][2] < 40:
                h0 = heads[-1]
                heads[-1] = (h0[0], min(h0[1], by), max(h0[2], bx + bw), max(h0[3], by + bh))
            else:
                heads.append((bx, by, bx + bw, by + bh))

        def orphan(x, y, W, H):
            """A title in the lower half of the crop whose picture (a map, a chart, a photo) is cut away by the
            bottom edge: the detail would end on a heading over a sliver of what it introduces. A title in the last
            fifth whose picture starts at or below the edge costs the same."""
            c = 0.0
            for hx0, hy0, hx1, hy1 in heads:
                if hx1 <= x + 1 or hx0 >= x + W - 1 or hy0 < y or hy1 > y + H or hy1 < y + H * 0.5:
                    continue
                below = [(iy0, k, ix1 - ix0, iy1 - iy0) for ix0, iy0, ix1, iy1, k in items
                         if hy1 + 1 <= iy0 <= hy1 + 90 and ix1 > hx0 - 40 and ix0 < hx1 + 200]
                if below:
                    top, kind, bw, bh = min(below)
                    # a picture of substance (a map, a chart, a photo), not an icon in the next row
                    if kind != "p" or bw < 120 or bh < 60:
                        continue
                    if top >= y + H - 3 and hy1 >= y + H * 0.8:
                        c += 8.0
                    elif top < y + H - 3 and (y + H - 3 < top + bh - 3 or top + bh >= vh - 1):
                        # the picture starts inside but runs on past the edge (or past the screen's own foot, where
                        # its measured box stops): the title would sit over a sliver of it
                        c += 12.0
            return c

        def cut_cost(e, side, a_, b_, kind, length):
            """(cost, words cut) of an edge at e across an item spanning a_ to b_ on the edge's axis."""
            if kind in ("w", "d"):
                if a_ - M < e < b_ + M:
                    return (10.0, 1) if kind == "w" else (2.5, 0)
                return 0.0, 0
            if a_ < e < b_:
                if b_ - a_ > length * 0.9:
                    return 0.25, 0
                frac = ((b_ - e) if side == 0 else (e - a_)) / max(1.0, b_ - a_)
                return (4.0 if frac < 0.4 else (1.2 if frac < 0.92 else 0.6)), 0
            return 0.0, 0

        def score(x, y, W, H):
            c, n = orphan(x, y, W, H), 0
            for ix0, iy0, ix1, iy1, k in items:
                if ix1 > x + 1 and ix0 < x + W - 1:            # spans the crop across: the top and bottom edges
                    for e, side in ((y, 0), (y + H, 1)):
                        cc, nn = cut_cost(e, side, iy0, iy1, k, H)
                        c, n = c + cc, n + nn
                if iy1 > y + 1 and iy0 < y + H - 1:            # spans it down: the left and right edges
                    for e, side in ((x, 0), (x + W, 1)):
                        cc, nn = cut_cost(e, side, ix0, ix1, k, W)
                        c, n = c + cc, n + nn
            return c, n

        def best_on_axis(axis, fixed, L_fixed, L, lo, hi, pref):
            """The position along one axis, with the other fixed, that scores best over all four edges."""
            own, other = [], []
            for ix0, iy0, ix1, iy1, k in items:
                a_, b_, o0, o1 = (iy0, iy1, ix0, ix1) if axis == "y" else (ix0, ix1, iy0, iy1)
                if o1 > fixed + 1 and o0 < fixed + L_fixed - 1:
                    own.append((a_, b_, k))
                # cut by the fixed edges whatever the position: counts when the crop spans it along this axis
                cc = cut_cost(fixed, 0, o0, o1, k, L_fixed)[0] + cut_cost(fixed + L_fixed, 1, o0, o1, k, L_fixed)[0]
                if cc:
                    other.append((a_, b_, cc))
            if hi - lo < 0.5:
                cands = [lo]
            else:
                xs = {lo, hi, min(max(pref, lo), hi)}
                step, v = max(1.0, (hi - lo) / 90.0), lo
                while v < hi:
                    xs.add(v)
                    v += step
                for a_, b_, _ in own:                     # just outside an item, for the near edge and the far one
                    for e in (a_ - M - 0.6, b_ + M + 0.6):
                        for v in (e, e - L):
                            if lo <= v <= hi:
                                xs.add(v)
                cands = sorted(xs)

            def f(v):
                c = sum(cut_cost(v, 0, a_, b_, k, L)[0] + cut_cost(v + L, 1, a_, b_, k, L)[0] for a_, b_, k in own)
                c += sum(cc for a_, b_, cc in other if b_ > v + 1 and a_ < v + L - 1)
                c += orphan(fixed, v, L_fixed, L) if axis == "y" else orphan(v, fixed, L, L_fixed)
                return c + 0.8 * abs(v - pref) / L
            return min(cands, key=f)

        def window(f0, fl, L, V):
            lo, hi, m = 0.0, max(0.0, V - L), 6.0
            if fl + 2 * m <= L:                     # the focus fits: keep all of it in
                lo, hi = max(lo, f0 + fl + m - L), min(hi, f0 - m)
            else:                                    # it does not: start where its reading starts
                lo, hi = max(lo, f0 - m - L * 0.12), min(hi, f0 + 2.0)
            if lo > hi:
                lo = hi = min(max(f0 - m, 0.0), max(0.0, V - L))
            return lo, hi

        best = None
        for s in (1.0, 1.06, 1.12, 1.2, 1.3, 1.42, 1.56):
            if s > 1.0 and (cw * s > vw + 0.5 or ch * s > vh + 0.5):
                break
            W, H = min(cw * s, vw), min(ch * s, vh)
            px, py = x0 + cw / 2 - W / 2, y0 + ch / 2 - H / 2
            xlo, xhi = window(fx, fw, W, vw)
            ylo, yhi = window(fy, fh, H, vh)
            cx, cy = min(max(px, xlo), xhi), min(max(py, ylo), yhi)
            for _ in range(3):
                ny = best_on_axis("y", cx, W, H, ylo, yhi, py)
                nx = best_on_axis("x", ny, H, W, xlo, xhi, px)
                if (nx, ny) == (cx, cy):
                    break
                cx, cy = nx, ny
            c, n = score(cx, cy, W, H)
            # growing 40 percent (less magnification) is worth about one cut word, which would fade instead
            total = c + (s - 1.0) * 20.0 + 0.8 * (abs(cx - px) / W + abs(cy - py) / H)
            if best is None or total < best[0]:
                best = (total, cx, cy, W, H, n)
            if c < 0.5:
                break
        _, cx, cy, W, H, n = best
        return cx, cy, W, H, n

    @staticmethod
    def cut_edges(crop, words) -> str:
        """Which edges of a crop ('l', 't', 'r', 'b') still run through a word, dimmed or not."""
        x, y, W, H = crop
        M, out = 2.5, ""
        for e, edge in ((x, "l"), (x + W, "r")):
            if any(w[0] - M < e < w[0] + w[2] + M and w[1] + w[3] > y + 1 and w[1] < y + H - 1
                   for w in words):
                out += edge
        for e, edge in ((y, "t"), (y + H, "b")):
            if any(w[1] - M < e < w[1] + w[3] + M and w[0] + w[2] > x + 1 and w[0] < x + W - 1 for w in words):
                out += edge
        return out

    @staticmethod
    def fade(im, edges: str):
        """Fade each edge that still runs through text into that edge's own background (the median colour of the
        strip), so a cut word reads as the screen continuing rather than as a slice; a dimmed page behind a
        dialog fades into its own dark scrim, a light page into its light canvas."""
        from PIL import Image, ImageStat
        if not edges:
            return im
        W, H = im.size
        ramp = Image.linear_gradient("L")                       # 0 at the top, 255 at the bottom
        fw, fh = max(8, round(W * 0.07)), max(8, round(H * 0.08))
        for edge in edges:
            box = {"l": (0, 0, fw, H), "r": (W - fw, 0, W, H), "t": (0, 0, W, fh), "b": (0, H - fh, W, H)}[edge]
            colour = tuple(int(v) for v in ImageStat.Stat(im.crop(box)).median)
            mask = Image.new("L", (W, H), 255)
            if edge in "tb":
                g = ramp.resize((W, fh))
                mask.paste(g if edge == "t" else g.transpose(Image.FLIP_TOP_BOTTOM), (0, 0 if edge == "t" else H - fh))
            else:
                g = ramp.rotate(90, expand=True).resize((fw, H))
                mask.paste(g if edge == "l" else g.transpose(Image.FLIP_LEFT_RIGHT), (0 if edge == "l" else W - fw, 0))
            im = Image.composite(im, Image.new("RGB", (W, H), colour), mask)
        return im

    @staticmethod
    def trim_rects(crop, words, pics, occluders=()) -> list:
        """The parts of a detail to leave out because an edge runs through them, in CSS px (x, y, w, h, kind): each
        word an edge cuts, from its far side to that edge (a word cut at the right edge is blanked from where it
        starts), the rest of its phrase on that line, and a small icon just before or after a blanked word (the
        word's own icon). A word wholly inside the crop is never touched. A word dimmed behind an open dialog is
        blanked only where it shows, never over the dialog (occluders: the dialog's box). Used only when no crop of
        the detail's shape avoids the text, so every storyboard card keeps one shape and no half word shows."""
        x, y, W, H = crop
        X1, Y1 = x + W, y + H
        M = 2.5
        out = []

        def outside(r, occ):
            """r minus each occluding box: the pieces of r that show (left, right, above, below the box)."""
            pieces = [r]
            for ox, oy, ow, oh in occ:
                nxt = []
                for px_, py_, pw_, ph_ in pieces:
                    if px_ >= ox + ow or px_ + pw_ <= ox or py_ >= oy + oh or py_ + ph_ <= oy:
                        nxt.append((px_, py_, pw_, ph_))
                        continue
                    if px_ < ox:
                        nxt.append((px_, py_, ox - px_, ph_))
                    if px_ + pw_ > ox + ow:
                        nxt.append((ox + ow, py_, px_ + pw_ - (ox + ow), ph_))
                    mx0, mx1 = max(px_, ox), min(px_ + pw_, ox + ow)
                    if py_ < oy:
                        nxt.append((mx0, py_, mx1 - mx0, oy - py_))
                    if py_ + ph_ > oy + oh:
                        nxt.append((mx0, oy + oh, mx1 - mx0, py_ + ph_ - (oy + oh)))
                pieces = nxt
            return [p for p in pieces if p[2] > 0.5 and p[3] > 0.5]

        for w in words:
            a0, b0, a1, b1 = w[0], w[1], w[0] + w[2], w[1] + w[3]
            dim = len(w) > 4 and bool(w[4])
            if a1 <= x or a0 >= X1 or b1 <= y or b0 >= Y1:
                continue
            across = b1 > y + 1 and b0 < Y1 - 1          # the word's line runs into the crop
            down = a1 > x + 1 and a0 < X1 - 1
            r = None
            if across and a0 - M < x < a1 + M:
                r = (x, b0 - 1.5, a1 + M - x, (b1 - b0) + 3)
            elif across and a0 - M < X1 < a1 + M:
                r = (a0 - M, b0 - 1.5, X1 - (a0 - M), (b1 - b0) + 3)
            elif down and b0 - M < y < b1 + M:
                r = (a0 - 1.5, y, (a1 - a0) + 3, b1 + M - y)
            elif down and b0 - M < Y1 < b1 + M:
                r = (a0 - 1.5, b0 - M, (a1 - a0) + 3, Y1 - (b0 - M))
            if not r:
                continue
            if dim:
                # behind the dialog: only the part that shows, and not counted as a word left out
                out += [p + ("d",) for p in outside(r, occluders)]
                continue
            out.append(tuple(r) + ("w",))
            # the rest of its phrase goes too ("Optimise routes" cut at "ro" leaves no lone "Optimise"): words on the
            # same line, a word space apart, walking away from the edge
            if across and (a0 - M < x < a1 + M or a0 - M < X1 < a1 + M):
                right = a0 - M < X1 < a1 + M
                edge_x = a0 if right else a1
                for _ in range(12):
                    nxt = [v for v in words if not (len(v) > 4 and v[4])
                           and min(v[1] + v[3], b1) - max(v[1], b0) > 0.5 * min(v[3], b1 - b0)
                           and v[0] >= x and v[0] + v[2] <= X1
                           and (0 <= edge_x - (v[0] + v[2]) < 9 if right else 0 <= v[0] - edge_x < 9)]
                    if not nxt:
                        break
                    v = nxt[0]
                    out.append((v[0] - 1.5, v[1] - 1.5, v[2] + 3, v[3] + 3, "w"))
                    edge_x = v[0] if right else v[0] + v[2]
        # a small icon right beside a blanked word on the same line goes with it
        for p in pics:
            a0, b0, a1, b1 = p[0], p[1], p[0] + p[2], p[1] + p[3]
            if p[2] > 40 or p[3] > 40 or a1 <= x or a0 >= X1 or b1 <= y or b0 >= Y1:
                continue
            for rx, ry, rw, rh, _ in [t for t in out if t[4] == "w"]:
                same_line = min(b1, ry + rh) - max(b0, ry) > 0.5 * min(p[3], rh)
                if same_line and (0 <= rx - a1 < 22 or 0 <= a0 - (rx + rw) < 22):
                    out.append((a0 - 1.5, b0 - 1.5, p[2] + 3, p[3] + 3, "p"))
                    break
        return [(max(x, r[0]), max(y, r[1]), min(X1, r[0] + r[2]) - max(x, r[0]), min(Y1, r[1] + r[3]) - max(y, r[1]), r[4])
                for r in out if min(X1, r[0] + r[2]) > max(x, r[0]) and min(Y1, r[1] + r[3]) > max(y, r[1])]

    @staticmethod
    def blank(im, rects, keep=()):
        """Set each rectangle (image px, relative to im) in the colour around it: the median of a thin ring just
        outside it, leaving out any pixel inside a keep box (an open dialog), so a left-out word reads as the
        screen's own background, a chip's or a dimmed page's included."""
        from PIL import ImageDraw
        W, H = im.size
        src = im.load()
        d = ImageDraw.Draw(im)
        filled = []
        for rx, ry, rw, rh in rects:
            x0, y0 = max(0, int(rx)), max(0, int(ry))
            x1, y1 = min(W, int(round(rx + rw + 0.5))), min(H, int(round(ry + rh + 0.5)))
            if x1 <= x0 or y1 <= y0:
                continue
            g = 3
            px = []
            for yy in range(max(0, y0 - g), min(H, y1 + g)):
                for xx in range(max(0, x0 - g), min(W, x1 + g)):
                    if x0 <= xx < x1 and y0 <= yy < y1:
                        continue
                    if any(kx <= xx < kx + kw and ky <= yy < ky + kh for kx, ky, kw, kh in keep):
                        continue
                    if any(fx0 <= xx < fx1 and fy0 <= yy < fy1 for fx0, fy0, fx1, fy1 in filled):
                        continue
                    px.append(src[xx, yy])
            if px:
                colour = tuple(sorted(c[i] for c in px)[len(px) // 2] for i in range(3))
            else:
                colour = (255, 255, 255)
            d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=colour)
            filled.append((x0, y0, x1, y1))
        return im

    @staticmethod
    def reading_box(box, words, limit):
        """A focus box wider than a crop can hold reads from its first group of words: the words inside it,
        grouped where a gap of more than 60 px opens across them (a notice's text, then its Dismiss button far
        right), and the first group's box is the focus. The box is returned unchanged when it fits or holds
        no gap."""
        bx, by, bw, bh = box
        if bw <= limit:
            return box
        inside = [w for w in words if w[0] >= bx - 1 and w[1] >= by - 1 and w[0] + w[2] <= bx + bw + 1
                  and w[1] + w[3] <= by + bh + 1]
        if not inside:
            return box
        inside.sort(key=lambda w: w[0])
        x0, x1 = inside[0][0], inside[0][0] + inside[0][2]
        group = [inside[0]]
        for w in inside[1:]:
            if w[0] > x1 + 60:
                break
            x1 = max(x1, w[0] + w[2])
            group.append(w)
        if x1 - x0 >= bw - 2:
            return box
        y0 = min(w[1] for w in group)
        y1 = max(w[1] + w[3] for w in group)
        return [x0, y0, x1 - x0, y1 - y0]

    @staticmethod
    def crop_box(box, vw, vh, tall):
        """A THUMB_RATIO crop, in CSS px, around box [x, y, w, h]: wide enough to hold it at twice the scale of a
        full-width figure (down to 1.3 times when the region is wider), centred on it when it fits, else from its
        top left, where a region's reading starts."""
        bx, by, bw, bh = box
        mm_px = (116.0 / vh) if tall else (FULL_MM / vw)        # printed size of one CSS px in the full figure
        cap2, cap_wide = THUMB_MM / (2.0 * mm_px), THUMB_MM / (1.3 * mm_px)
        pad = 14.0
        need = bw + 2 * pad
        cw = min(vw, cap2 if need <= cap2 else min(need, cap_wide))
        ch = min(vh, cw / THUMB_RATIO)
        x0 = bx + bw / 2 - cw / 2 if need <= cw else bx - pad
        y0 = by + bh / 2 - ch / 2 if bh + 2 * pad <= ch else by - pad
        x0 = min(max(0.0, x0), vw - cw)
        y0 = min(max(0.0, y0), vh - ch)
        return x0, y0, cw, ch

    def _novel_css(self, f, im, W, H, vw, vh):
        """The changed region from the screen's first state (see _novel_box), in CSS px, cached per screenshot."""
        cache_p = self.build_dir / "thumb" / "novel.json"
        if not hasattr(self, "_novel_cache"):
            try:
                self._novel_cache = json.loads(cache_p.read_text(encoding="utf-8")) if cache_p.is_file() else {}
            except (json.JSONDecodeError, OSError):
                self._novel_cache = {}
        base = next((g for g in self.figures if g["screen"] == f["screen"] and g["id"] != f["id"]
                     and g["src"] is not None and g["tall"] == f["tall"] and g.get("role") == f.get("role")
                     and g["n"] < f["n"]), None)
        if base is None:
            return None
        key = f"{f['id']}:{base['id']}:{int(f['src'].stat().st_mtime)}:{int(base['src'].stat().st_mtime)}"
        if key in self._novel_cache:
            return self._novel_cache[key]
        from PIL import Image
        bsrc = base["src"].with_suffix(".png") if base["src"].with_suffix(".png").is_file() else base["src"]
        with Image.open(bsrc) as bm:
            bm = bm.convert("RGB")
        box = None
        if bm.size == im.size:
            nb = self._novel_box(im, bm, f["tall"])
            if nb:
                kx, ky = vw / W, vh / H
                box = [nb[0] * kx, nb[1] * ky, (nb[2] - nb[0]) * kx, (nb[3] - nb[1]) * ky]
        self._novel_cache[key] = box
        try:
            cache_p.parent.mkdir(parents=True, exist_ok=True)
            cache_p.write_text(json.dumps(self._novel_cache), encoding="utf-8")
        except OSError:
            pass
        return box

    def thumb(self, f, sel=None, kind=None) -> Path | None:
        """A storyboard thumbnail cut from a figure at the screenshot's own resolution, never scaled down.

        Where it looks, in order: the step's `focus` selector, the overlay the step names (kind), the scene's
        `look` selector (each measured in the prototype as whole elements), the region that changed from the
        screen's first state, else the top left of the screen's main area. The crop then moves, and grows only
        when it must, until no edge runs through a line of text or leaves a sliver of a picture (snap_crop,
        from the word and picture boxes measured with the regions). Cached in 05_BRD/build/thumb under a name
        that carries the crop; what it did is kept in self._crops for the build's warnings."""
        if f is None or f["src"] is None:
            return None
        src = f["src"].with_suffix(".png") if f["src"].with_suffix(".png").is_file() else f["src"]
        key = (f["id"], sel, kind)
        try:
            from PIL import Image
            with Image.open(src) as im:
                im = im.convert("RGB")
            W, H = im.size
            info = self._crops.get(key)
            if info is None:
                fr = self.focus_rect(f, sel, kind)
                what = None
                if fr:
                    box, vw, vh, what = fr
                else:
                    vw = int(round(W / 1.5)) if W > 1000 or f["tall"] else W
                    vh = int(round(H * vw / W))
                    box = self._novel_css(f, im, W, H, vw, vh)
                    if box is None:          # a first state with nothing measured: the top left of the main area
                        box = [vw * 0.155, vh * 0.07, 1.0, 1.0] if not f["tall"] else [0.0, vh * 0.07, 1.0, 1.0]
                reg = self.regions.get(f["id"]) or {}
                if reg.get("words"):
                    mm_px = (116.0 / vh) if f["tall"] else (FULL_MM / vw)
                    box = self.reading_box(box, reg["words"], THUMB_MM / (1.3 * mm_px) - 28.0)
                x0, y0, cw, ch = self.crop_box(box, vw, vh, f["tall"])
                cut = None
                if reg.get("words") is not None:
                    x0, y0, cw, ch, cut = self.snap_crop((x0, y0, cw, ch), box, vw, vh, reg.get("words") or [],
                                                         reg.get("pics") or [])
                kb = (reg.get("kinds") or {}).get(kind) if kind else None
                held = None
                if kb:
                    ix = max(0.0, min(x0 + cw, kb[0] + kb[2]) - max(x0, kb[0]))
                    iy = max(0.0, min(y0 + ch, kb[1] + kb[3]) - max(y0, kb[1]))
                    held = ix * iy / max(1.0, kb[2] * kb[3])
                edges = self.cut_edges((x0, y0, cw, ch), reg.get("words") or []) if reg.get("words") else ""
                # what no crop of this shape could avoid: the words an edge still runs through are left out of the
                # detail (set in their own background), so no half word shows and every card keeps one shape
                dlg = (reg.get("kinds") or {}).get("dialog")
                trim = self.trim_rects((x0, y0, cw, ch), reg.get("words") or [], reg.get("pics") or [],
                                       [dlg] if dlg else []) if edges else []
                info = {"crop": (x0, y0, cw, ch), "vw": vw, "what": what, "cut": cut, "kindHeld": held,
                        "edges": edges, "trim": trim, "trimmed": sum(1 for t in trim if t[4] == "w"), "faded": ""}
                self._crops[key] = info
            x0, y0, cw, ch = info["crop"]
            k = W / info["vw"]
            rect = (max(0, round(x0 * k)), max(0, round(y0 * k)), min(W, round((x0 + cw) * k)),
                    min(H, round((y0 + ch) * k)))
            trim = info.get("trim") or []
            tag = hashlib.sha1(f"{src.name}:{src.stat().st_mtime_ns}:{rect}:{trim}".encode()).hexdigest()[:10]
            out = self.build_dir / "thumb" / f"{f['id']}-story7-{tag}.jpg"
            if not out.is_file():
                out.parent.mkdir(parents=True, exist_ok=True)
                part = im.crop(rect)
                if trim:
                    dlg = ((self.regions.get(f["id"]) or {}).get("kinds") or {}).get("dialog")
                    keep = [((dlg[0] - x0) * k, (dlg[1] - y0) * k, dlg[2] * k, dlg[3] * k)] if dlg else []
                    part = self.blank(part, [((tx - x0) * k, (ty - y0) * k, tw * k, th * k) for tx, ty, tw, th, _ in trim],
                                      keep)
                part.save(out, "JPEG", quality=90, subsampling=0, optimize=True)
            return out
        except (OSError, ValueError) as e:
            self.warn(f"Figure {f['id']}: could not cut a storyboard thumbnail ({e}).")
            return None

    def before_after(self, j) -> str:
        """'Today' and 'With <app>' above a journey. A new build takes it from workToday: the steps of the day today
        the journey removes (its `removes`, else those the matching step of the app's day `replaces`), beside that
        step. Otherwise the background problem whose change cites the most of the journey's requirements. Empty when
        nothing matches."""
        nb = self.day_strip(j) if self.new_build else ""
        if nb:
            return nb
        probs = [p for p in ((self.brd.get("background") or {}).get("problems") or []) if isinstance(p, dict)]
        jreqs = {r for st in j.get("steps") or [] for r in as_list(st.get("reqs"))}
        best, score = None, 0
        for p in probs:
            hit = len(set(REG_ID.findall(str(p.get("change") or ""))) & jreqs)
            if hit > score:
                best, score = p, hit
        if not best:
            return ""
        app = esc(self.proj.get("appName") or self.project())
        today = self.t(best.get("problem"), "background.problems")
        if best.get("consequence"):
            today = f"<b>{today.rstrip('.')}.</b> {self.t(best.get('consequence'), 'background.problems')}"
        return ('<div class="ba"><div class="today"><span class="k">Today</span>' + today + '</div>'
                '<div class="arrow"></div><div class="with"><span class="k">With ' + app + '</span>'
                + self.t(best.get("change"), "background.problems") + '</div></div>')

    def day_strip(self, j) -> str:
        wt = self.brd.get("workToday") or {}
        today = [s for s in as_list(wt.get("steps")) if isinstance(s, dict)]
        withapp = [s for s in as_list(wt.get("withApp")) if isinstance(s, dict)]
        if not today or not withapp:
            return ""
        jreqs = {r for st in j.get("steps") or [] for r in as_list(st.get("reqs"))}
        removes = [k for k in as_list(j.get("removes")) if isinstance(k, int) and 1 <= k <= len(today)]
        if removes:
            withs = ([w for w in withapp if set(as_list(w.get("replaces"))) & set(removes)]
                     or [w for w in withapp if set(as_list(w.get("reqs"))) & jreqs][:1])
        else:
            def score(w):
                rep = [today[k - 1] for k in as_list(w.get("replaces")) if isinstance(k, int) and 1 <= k <= len(today)]
                return (len(set(as_list(w.get("reqs"))) & jreqs),
                        sum(self.has_wait(x) + self.is_yes(x.get("handoff")) for x in rep))
            best = max(withapp, key=score)
            if score(best)[0] == 0:
                return ""
            withs = [best]
            removes = [k for k in as_list(best.get("replaces")) if isinstance(k, int) and 1 <= k <= len(today)]
        if not removes or not withs:
            return ""
        app = esc(self.proj.get("appName") or self.project())
        bits = []
        for k in removes[:2]:
            st = today[k - 1]
            wrong = str(st.get("wrong") or "").strip().rstrip(".")
            bits.append(f"<b>Step {k}: {self.t(str(st.get('step')).rstrip('.'), 'workToday')}.</b>"
                        + (f" {self.t(wrong, 'workToday')}." if wrong and wrong.lower() not in ("runs smoothly", "none", "-")
                           else "")
                        + (f" Waits {self.t(str(st.get('wait')).rstrip('.'), 'workToday')}"
                           + (" (illustrative)" if self.wait_illustrative(st) else "") + "." if self.has_wait(st) else ""))
        withtxt = " ".join(f"<b>{self.t(str(w.get('step')).rstrip('.'), 'workToday')}.</b>" for w in withs[:2])
        return ('<div class="ba"><div class="today"><span class="k">Today</span>' + " ".join(bits) + '</div>'
                '<div class="arrow"></div><div class="with"><span class="k">With ' + app + '</span>' + withtxt
                + '</div></div>')

    def sec_journeys(self) -> str:
        h = [self.paras(self.brd.get("journeysIntro"), "journeysIntro")]
        h.append('<p class="small muted note">Each step shows the part of the screen it is about, enlarged from the '
                 'figure that proves it. Select a picture to open the full screenshot in section '
                 + self.secnum["screens"] + ".</p>" if self.figures else "")
        for j in self.brd.get("journeys") or []:
            jrole = j.get("role")
            # the role in brackets after the title, unless the title already names it ("... goes to the Team Lead")
            rname = html.unescape(self.role_name(jrole)) if jrole else ""
            named = rname and re.search(r"(?<!\w)" + re.escape(rname) + r"(?!\w)", str(j.get("title") or ""), re.I)
            who = f' <span class="muted">({esc(rname)})</span>' if jrole and not named else ""
            steps = j.get("steps") or []
            n = len(steps)
            cols = 1 if n <= 1 else 2
            items = []
            for i, st in enumerate(steps, 1):
                sid = st.get("screen")
                if sid and sid not in self.screen:
                    self.err(f"brd.json journey '{j.get('title')}': unknown screen '{sid}'.")
                ids = as_list(st.get("reqs"))
                for rid in ids:
                    if rid not in self.req:
                        self.err(f"brd.json journey '{j.get('title')}': unknown requirement {rid}.")
                if st.get("role") and st["role"] not in self.role:
                    self.err(f"brd.json journey '{j.get('title')}': unknown role '{st['role']}' on a step.")
                f = self.step_figure(st, jrole)
                kind = None if st.get("focus") else self.step_kind(st.get("step"))
                if kind and f is not None and not self._shows_kind(f, kind):
                    # the step names an overlay its figure does not show: a figure of the same screen proving the
                    # same requirements that does show it is the better picture
                    alt = [g for g in self.figures if g["screen"] == f["screen"] and g["src"] is not None
                           and set(g["reqs"]) & set(ids) and self._shows_kind(g, kind) and not st.get("figure")]
                    if alt:
                        f = alt[0]
                tp = self.thumb(f, st.get("focus"), kind)
                if f is not None and tp is not None and self.regions_fresh:
                    info = self._crops.get((f["id"], st.get("focus"), kind)) or {}
                    where = f"brd.json journey '{j.get('title')}' step {i}"
                    if kind and not self._shows_kind(f, kind):
                        self.warn(f"{where} names a {kind}, but Figure {f['n']} shows none. Point the step at the "
                                  "figure that does (\"figure\"), or give it a \"focus\" selector.")
                    elif kind and (info.get("kindHeld") or 0) < 0.8:
                        self.warn(f"{where} names a {kind}, but the detail cut from Figure {f['n']} holds only "
                                  f"{round(100 * (info.get('kindHeld') or 0))} percent of it. Give the step a \"focus\".")
                    if info.get("faded"):
                        self.faded_steps[f"{j.get('title')} / {i}"] = {"figure": f["n"], "words": info["cut"],
                                                                       "edges": info.get("faded") or ""}
                    if info.get("trim"):
                        # no crop of this shape avoids the text: the words an edge cuts are left out (reported)
                        self.trimmed_steps[f"{j.get('title')} / {i}"] = {
                            "figure": f["n"], "edges": info.get("edges") or "", "words": info.get("trimmed") or 0,
                            "icons": sum(1 for t in info["trim"] if t[4] == "p"),
                            "dimmed": sum(1 for t in info["trim"] if t[4] == "d")}
                pic = (f'<a class="thumb" href="#fig-{f["n"]}"><img src="{self.url(tp)}" '
                       f'alt="{esc("Detail of Figure " + str(f["n"]) + ": " + str(f["title"]).rstrip("."))}"></a>'
                       if tp else "")
                fl = f'<a class="fl" href="#fig-{f["n"]}">Fig. {f["n"]}</a>' if tp else ""
                # a step done by someone other than the journey's role says who
                srole = st.get("role") or (f.get("role") if f else None)
                tag = (f'<span class="who">{self.role_name(srole)}</span>'
                       if srole and jrole and srole != jrole and srole in self.role else "")
                # every card has one shape, picture above words: an odd last step keeps it and sits in the first column
                wide = False
                go = " go" if cols == 2 and i % 2 == 1 and i < n and not wide else ""
                items.append(f'<li class="step{go}{" wide" if wide else ""}">{pic}<div class="body">'
                             f'<span class="numrow"><span class="num">{i}</span>{tag}{fl}</span>'
                             f'<span class="what">{self.t(st.get("step"), "journeys")}</span>'
                             + (f'<span class="scr">{self.screen_link(sid)}</span>' if sid else "")
                             + (f'<span class="chips">{"".join(self.req_chip(r) for r in ids)}</span>' if ids else "")
                             + "</div></li>")
            story = any('class="thumb"' in x for x in items)
            h.append(f'<div class="journey"><h3>{self.t(j.get("title"), "journeys")}{who}</h3>'
                     f'{self.paras(j.get("intro"), "journeys")}{self.before_after(j)}'
                     f'<ol class="flow{" story" if story else ""}" style="grid-template-columns:repeat({cols},1fr)">'
                     f'{"".join(items)}</ol></div>')
        return "".join(h)

    def sec_requirements(self) -> str:
        c = self.counts
        mod = self.proj.get("projectType") == "modernisation"
        used = len({r.get("area") for r in self.R if r.get("area")})
        if self.new_build:
            h = [f"<p>{c['requirements']} requirements in {words(used)} area{'s' if used != 1 else ''}. Everything in a "
                 "new build is new, so each is given a phase and a MoSCoW priority and mapped to the work package that "
                 f"delivers it. Appendix {self.secnum['traceability']} traces each one to its source, screen and figure.</p>"]
        else:
            h = [f"<p>{c['requirements']} requirements in {words(used)} area{'s' if used != 1 else ''}. Each is classed Kept, "
                 "Fixed or New, given a phase and a MoSCoW priority, and mapped to the work package that delivers it. "
                 f"Appendix {self.secnum['traceability']} traces each one to its source, screen and figure.</p>"]
        meaning = ({"kept": "Behaviour the current system has today, rebuilt like for like.",
                    "fixed": "Behaviour the current system has today where the sources describe a problem; rebuilt "
                             "so the problem goes away.",
                    "new": "Not in the current system. A new capability or a later option."} if mod else
                   {"kept": "How the work is done today, carried into the new system unchanged.",
                    "fixed": "A pain point in today's way of working that the new system removes.",
                    "new": "A capability that does not exist today."})
        if not self.new_build:
            h.append(self.table(["Class", '<th class="c">Count</th>', "Meaning"],
                                [[self.class_chip(k), f'<td class="c">{c[k]}</td>', meaning[k]]
                                 for k in ("kept", "fixed", "new") if c.get(k)],
                                ["14%", "10%", "76%"]))
        notes = self.brd.get("areaNotes") or {}
        for k in notes:
            if k not in self.area:
                self.err(f"brd.json areaNotes: area '{k}' is not in the register.")
        for a in self.areas:
            rs = [r for r in self.R if r.get("area") == a["prefix"]]
            if not rs:
                continue
            h.append(f"<h3>{esc(a['name'])} ({esc(a['prefix'])})</h3>")
            h.append(self.paras(notes.get(a["prefix"]), "areaNotes"))
            rows = []
            for r in rs:
                cell = f"<b>{esc(r.get('title'))}</b>"
                for did in self.decisions_for_req(r["id"]):
                    cell += f' <a class="chip dec" href="#dec-{esc(did)}">Decision {esc(did)}</a>'
                cell += f"<br>{self.rt(r.get('statement'))}"
                if r.get("acceptance"):
                    cell += '<div class="acc"><b>Accepted when</b> ' + " ".join(self.rt(x) for x in r["acceptance"]) + "</div>"
                if r.get("openQuestion") and not self.decisions_for_req(r["id"]):
                    cell += f'<div class="q">Open question: {self.rt(r["openQuestion"])}</div>'
                figs = self.figs_for_req(r["id"])
                if figs:
                    where = ", ".join(f'<a class="x" href="#fig-{f["n"]}">Figure {f["n"]}</a>' for f in figs)
                    scr = [s for s in dict.fromkeys(f["screen"] for f in figs) if s]
                    cell += (f'<div class="seen"><b>Seen in</b> {where}'
                             + (f" ({', '.join(self.screen_link(s) for s in scr)})" if scr else "") + "</div>")
                row = [f'<td class="id" id="req-{esc(r["id"])}">{esc(r["id"])}</td>', cell,
                       self.class_chip(r.get("class")),
                       esc(self.phase_short(r.get("phase"))),
                       MOSCOW.get(r.get("moscow"), esc(r.get("moscow"))), esc(r.get("size") or ""),
                       esc(r.get("workPackage") or "")]
                rows.append(row[:2] + row[3:] if self.new_build else row)
            ph_head = "Release" if self.proj.get("releaseModel") == "single" else "Phase"
            if self.new_build:
                h.append(self.table(["ID", "Requirement", ph_head, "Priority", "Size", "WP"], rows,
                                    ["9%", "58%", "9%", "9%", "6%", "9%"]))
            else:
                h.append(self.table(["ID", "Requirement", "Class", ph_head, "Priority", "Size", "WP"], rows,
                                    ["9%", "51%", "9%", "8%", "9%", "6%", "8%"]))
        return "".join(h)

    def sample_day(self) -> str:
        """'Tuesday 20 October 2026': the prototype's pinned sample day (DATA.today), or empty when unknown."""
        d = _iso(self.today or "")
        return d.strftime("%A ") + fmt_date(d) if d else ""

    def sec_screens(self) -> str:
        S = self.secnum
        h = [self.paras(self.brd.get("screensIntro") or
                        f"{words(len(self.screens), True)} screens, in the order a user meets them. Every screen is "
                        "reproduced from the working prototype with its controls, its states, the overlays it opens, "
                        "the rules it enforces and what makes it more than a list and a form. Open the prototype "
                        "beside this section and the two should agree.", "screensIntro")]
        day = self.sample_day()
        if day:
            # the screenshots carry dates; say they are the prototype's sample day, not records
            h.append(f'<div class="sampleday"><span class="k">Sample day</span><p>The prototype runs on one pinned sample '
                     f'day, <b>{esc(day)}</b>, with fictional data, so every run of it looks the same. Dates in the '
                     'screenshots are that day and the weeks around it; they are not records of real work.</p></div>')
        if not self.screens:
            self.err("brd.json screens is empty.")
        h.append("<h3>How each screen is specified</h3>")
        h.append(self.table(["Heading", "Means"], [
            ["<b>On screen</b>", "The regions and controls actually present, in reading order."],
            ["<b>States</b>", "Empty, loading, error, blocked and read-only variants. Each is a separate piece of work."],
            ["<b>Opens</b>", "Which overlays from the inventory below are launched from this screen. The count beside "
                             "each screen is these; the app shell's overlays are listed once, not counted per screen."],
            ["<b>Enforces</b>", f"The business rules from section {S['rules']} that this screen applies."],
            ["<b>Complexity</b>", "A relative size (S, M or L) and what makes the screen more than a list and a form."]]
            + ([["<b>By role</b>", "On a screen more than one role opens: what the screen tells each role, and what "
                 "each can and cannot do there, read from the prototype."]] if self.lens else [])
            + ([["<b>Ring</b>", "A numbered ring on a screenshot marks what that state is there to show; the caption "
                 "says what it is."]] if any(self.callout(f) for f in self.figures) else []),
            ["20%", "80%"]))
        h.append("<h3>Screen inventory</h3>")
        rows = []
        for s in self.screens:
            sid = s.get("id")
            roles = self.screen_roles(s)
            n_own = len(self.opens_of(sid))
            rows.append([f"<b>{self.screen_title(sid)}</b>", f"<code>{esc(s.get('route') or '#/' + sid)}</code>",
                         ", ".join(self.role_name(x) for x in roles) or "-", self.t(s.get("purpose"), f"screens.{sid}"),
                         f'<td class="c">{n_own or "-"}</td>', f'<td class="c">{self.scrnum[sid]}</td>'])
        h.append(self.table(["Screen", "Route", "Who reaches it", "What it is for", '<th class="c">Overlays</th>',
                             '<th class="c">Spec</th>'], rows, ["19%", "15%", "20%", "30%", "9%", "7%"]))
        if self.overlays:
            kinds = Counter((o.get("type") or "Overlay").lower() for o in self.overlays)
            desc = and_join([f"{words(n)} {k}{'s' if n != 1 else ''}" for k, n in kinds.items()])
            shell = self.shell_overlays
            h.append("<h3>Overlay inventory</h3>")
            lede = f"{words(len(self.overlays), True)} overlays: {desc}."
            if shell:
                one = len(shell) == 1
                rest = len(self.overlays) - len(shell)
                lede += (f" {and_join([str(o.get('name')) for o in shell])} "
                         f"{'belongs' if one else 'belong'} to the app shell, which opens {'it' if one else 'them'} on the "
                         f"screens listed beside {'it' if one else 'them'}, so {'it is' if one else 'they are'} listed "
                         f"here once and not counted per screen"
                         + (f"; the other {words(rest)} {'is' if rest == 1 else 'are'} counted on the screens that open "
                            f"{'it' if rest == 1 else 'them'}." if rest else "."))
            lede += (" Each is listed because each is a separate piece of work with its own content, validation and "
                     "dismissal, and overlays are easily missed when work is sized from a screen count alone.")
            h.append(f"<p>{lede}</p>")
            rows = []
            for o in self.overlays:
                frm = as_list(o.get("from"))
                if o.get("shell"):
                    where = ("App shell, every screen" if not frm or set(frm) >= set(self.screen) else
                             "App shell: " + ", ".join(self.screen_title(x) for x in frm))
                else:
                    where = ", ".join(self.screen_link(x) for x in frm) or "-"
                figs = self.overlay_figures(o)
                seen = ('<span class="seenin">Seen in ' + ", ".join(
                    f'<a class="x" href="#fig-{g["n"]}">Figure {g["n"]}</a>' for g in sorted(figs, key=lambda g: g["n"]))
                        + "</span>") if figs else ""
                rows.append([f"<b>{self.t(o.get('name'), 'overlays')}</b>{seen}", esc(o.get("type") or "Overlay"),
                             where, self.t(o.get("behaviour"), "overlays")])
            h.append(self.table(["Overlay", "Type", "Opened from", "Contents and behaviour"], rows,
                                ["22%", "11%", "19%", "48%"]))
        else:
            self.warn("brd.json overlays is empty: list every modal, drawer, popover and toast in the prototype.")
        overlay_names = {str(o.get("name", "")).lower() for o in self.overlays}
        for s in self.screens:
            h.append(self.screen_block(s, overlay_names))
        return "".join(h)

    def screen_block(self, s, overlay_names) -> str:
        sid = s.get("id")
        ctx = f"brd.json screens.{sid}"
        self._ctx = ctx
        rs = self.reqs_on_screen(sid)
        roles = self.screen_roles(s)
        cls = "scr flow" if f"scr:{sid}" in self.flow_keys and sid not in self.scr_newpage else "scr newpage"
        h = [f'<h2 id="scr-{esc(sid)}" class="{cls}"><span class="n">{self.scrnum[sid]}</span>{self.screen_title(sid)}</h2>']
        first = min((int(r.get("phase") or 1) for r in self.R), default=1)
        now = [r for r in rs if int(r.get("phase") or 1) == first]
        later = [r for r in rs if int(r.get("phase") or 1) != first]
        opens = self.opens_of(sid)                 # from overlays[].from: the one source
        shell = self.shell_for.get(sid) or []
        rules = as_list(s.get("rules"))
        size = s.get("size")
        reqline = "".join(f'<span class="reqline">{self.req_chip(r["id"])} {esc(r.get("title"))}</span>' for r in now)
        reqline += "".join(f'<span class="reqline">{self.req_chip(r["id"])} {esc(r.get("title"))} '
                           f'<span class="chip ph">{esc(self.phase_label(r.get("phase")))}</span></span>' for r in later)
        h.append('<div class="facts"><div class="top">'
                 f'<div class="f"><div class="k">Used by</div><div class="v">{", ".join(self.role_name(x) for x in roles) or "-"}</div></div>'
                 f'<div class="f"><div class="k">Size</div><div class="v">'
                 + (f'{self.size_chip(size)} {SIZE_WORD.get(size, "")}' if size else "-") + '</div></div>'
                 f'<div class="f"><div class="k">Rules</div><div class="v">{", ".join(esc(r) for r in rules) or "Role checks only"}</div></div>'
                 f'<div class="f"><div class="k">Overlays</div><div class="v">{plural(len(opens), "overlay") if opens else "None"}'
                 + ('<span class="plus"> plus the app shell</span>' if shell else "") + '</div></div>'
                 '</div>'
                 + (f'<div class="reqs"><div class="k">Requirements on this screen</div><div class="v">{reqline}</div></div>' if rs else "")
                 + '</div>')
        h.append(self.paras(s.get("intro"), ctx))
        rows = self.screen_rows.get(sid) or {"main": [], "parts": [], "more": []}
        # the main screenshot, then the named parts, then its specification, then the other states it shows.
        # When the screenshot did not fit below the header (parts_first), the parts fill that space first.
        parts = [p for p in as_list(s.get("parts")) if isinstance(p, dict)]
        part_html = [self.part(p, (rows["parts"][i] if i < len(rows["parts"]) else []), f"{ctx}.parts")
                     for i, p in enumerate(parts)]
        main = self.fig_row(rows["main"]) if rows["main"] else ""
        spec_first = sid in self.parts_first and not parts
        if not spec_first:
            h.extend(part_html + [main] if sid in self.parts_first else [main] + part_html)
        for k in ("onScreen", "states", "complexity"):
            if not s.get(k):
                self.err(f"{ctx}.{k} is empty.")
        enf = self.t(s.get("enforces"), ctx)
        for rid in rules:
            if rid not in self.rule:
                self.err(f"{ctx}.rules: {rid} is not in the register.")
        if rules:
            items = ([f"<li>{enf}</li>"] if enf else []) + [
                f"<li><b>{esc(r)}</b> {esc(self.rule.get(r, {}).get('statement', ''))}</li>" for r in rules]
            enf = "<ul>" + "".join(items) + "</ul>" if len(items) > 1 else items[0][4:-5]
        if s.get("size") and s["size"] not in ("S", "M", "L"):
            self.err(f"{ctx}.size must be S, M or L.")
        # one overlay per line, its name and type kept together, and the figure that shows it open; then the app
        # shell's overlays on one line, not counted
        def ov_line(o):
            figs = [g for g in self.overlay_figures(o) if g["screen"] == sid]
            fl = (" " + ", ".join(f'<a class="x fl" href="#fig-{g["n"]}">Fig. {g["n"]}</a>' for g in figs)) if figs else ""
            return (f'<li><span class="nw">{self.t(o.get("name"), ctx)} <span class="chip ov">'
                    f'{esc(o.get("type") or "Overlay")}</span></span>{fl}</li>')
        opens_html = ('<ul class="opens">' + "".join(ov_line(o) for o in opens) + "</ul>") if opens else ""
        if shell:
            opens_html += f'<p class="shellov">Also from the app shell: {esc(and_join([str(o.get("name")) for o in shell]))}.</p>'
        # the specification: what is on it beside its states, then what it opens, enforces and why it is hard
        # kept whole when short, unless it is printed first to fill a gap above the screenshot: then it may run on
        short = len(str(s.get("onScreen") or "")) + len(str(s.get("states") or "")) < 900 and not spec_first
        h.append(f'<h4>Specification</h4><div class="spec2{" keep" if short else ""}">'
                 f'<div><div class="k">On screen</div><div class="v">{self.bullets(s.get("onScreen"), ctx)}</div></div>'
                 f'<div><div class="k">States</div><div class="v">{self.bullets(s.get("states"), ctx)}</div></div></div>'
                 '<div class="spec3">'
                 f'<div><div class="k">Opens</div><div class="v">{opens_html or "No overlays."}</div></div>'
                 f'<div><div class="k">Enforces</div><div class="v">{enf or "No business rule beyond the role checks."}</div></div>'
                 f'<div><div class="k">Complexity</div><div class="v">'
                 + (self.size_chip(s.get("size")) + " " if s.get("size") else "") + f'{self.t(s.get("complexity"), ctx)}</div></div></div>')
        h.append(self.by_role(sid, roles))
        if s.get("considerations"):
            h.append(f'<div class="card"><h4>Delivery considerations</h4>{self.ul(s["considerations"], ctx)}</div>')
        if spec_first:
            # the screenshot would have opened a page after a gap: the specification fills it, the figure follows
            h.append(main)
        if rows["more"]:
            more = [self.fig_row(r, more=True) for r in rows["more"]]
            lead_role = (rows["main"][0].get("role") if rows["main"] else None)
            others = all(f.get("role") and f.get("role") != lead_role for r in rows["more"] for f in r)
            seen = list(dict.fromkeys(f.get("role") for r in rows["more"] for f in r))
            label = ("More from this screen" if not others else
                     f"The same screen for the {(self.role.get(seen[0]) or {}).get('name') or seen[0]}" if len(seen) == 1
                     else "The same screen for the other roles")
            h.append(f'<div class="keep"><h4>{label}</h4>{more[0]}</div>')
            h.extend(more[1:])
        return "".join(h)

    def part(self, p, rows, ctx) -> str:
        """A named sub-section of a screen: a title, paragraphs, a table (often numbered steps) and figures."""
        h = [f'<h3 class="part">{self.t(p.get("title"), ctx)}</h3>', self.paras(p.get("paragraphs"), ctx)]
        tb = p.get("table") if isinstance(p.get("table"), dict) else None
        if tb and as_list(tb.get("head")) and isinstance(tb.get("rows"), list):
            head = [self.t(x, ctx) for x in as_list(tb["head"])]
            body = []
            for r in tb["rows"]:
                if not isinstance(r, list) or len(r) != len(head):
                    continue
                cells = []
                for j, c in enumerate(r):
                    txt = self.t(c, ctx)
                    if j == 0 and re.fullmatch(r"\d{1,2}", str(c).strip()):
                        cells.append(f'<td class="stepn"><span>{txt}</span></td>')
                    elif j == 0:
                        cells.append(f"<b>{txt}</b>")
                    else:
                        cells.append(txt)
                body.append(cells)
            numbered = all(re.fullmatch(r"\d{1,2}", str(r[0]).strip()) for r in tb["rows"] if isinstance(r, list) and r)
            n = len(head)
            if numbered:
                widths = ["7%"] + [f"{93 / (n - 1):.1f}%"] * (n - 1) if n > 1 else None
            else:
                widths = (["26%"] + [f"{74 / (n - 1):.1f}%"] * (n - 1)) if n > 1 else None
            h.append(self.table(head, body, widths, "steps" if numbered else ""))
        h.extend(self.fig_row(r) for r in rows)
        return "".join(h)

    def by_role(self, sid, roles) -> str:
        """How the screen differs by role, from the prototype's lens: what each role is told, can and cannot do."""
        have = [r for r in roles if self.role_lens(sid, r)]
        if len(roles) < 2 or len(have) < 2:
            return ""
        rows = []
        for r in have:
            e = self.role_lens(sid, r)
            note = " ".join(esc(self.unname(x)) for x in (e.get("t"), e.get("scope")) if x)
            can = "".join(f'<li class="y">{esc(x)}</li>' for x in as_list(e.get("can")))
            cant = "".join(f'<li class="n">{esc(x)}</li>' for x in as_list(e.get("cant")))
            rows.append([f"<b>{self.role_name(r)}</b>", f"<i>{note}</i>" if note else "-",
                         f'<ul class="yn">{can}</ul>' if can else "-", f'<ul class="yn">{cant}</ul>' if cant else "-"])
        return ('<div class="byrole keep"><div class="k">How it differs by role</div>'
                + self.table(["Role", "What the screen tells them", "Can", "Cannot"], rows,
                             ["17%", "41%", "21%", "21%"], "keep") + "</div>")

    def sec_components(self) -> str:
        """The components the screens share, each built once: what it is, where it is used, what makes it more
        than a widget, and a relative size. Sizing reads this before the screens."""
        comps = self.components
        uses = Counter(x for c in comps for x in as_list(c.get("usedBy")))
        reused = [c for c in comps if len(as_list(c.get("usedBy"))) > 1]
        top = max(comps, key=lambda c: len(as_list(c.get("usedBy"))), default=None)
        lede = (f"{words(len(comps), True)} components are shared by the {words(len(self.screens))} screens in "
                f"{self.secref('screens')}. Each is built once and reused, so it is sized once here and the screens "
                f"are sized as arrangements of it. {words(len(reused), True)} "
                f"{'is' if len(reused) == 1 else 'are'} used on more than one screen")
        if top is not None and len(as_list(top.get("usedBy"))) > 1:
            lede += (f"; the most reused, {esc(top.get('component'))}, appears on "
                     f"{plural(len(as_list(top.get('usedBy'))), 'screen', spelt=True)}")
        h = [f"<p>{lede}.</p>"]
        rows = []
        for c in comps:
            used = as_list(c.get("usedBy"))
            for k in ("what", "buildNote"):
                self._no_sizing_numbers(c.get(k), f"brd.json components '{c.get('component')}'.{k}")
            rows.append([f"<b>{self.t(c.get('component'), 'components')}</b>", self.t(c.get("what"), "components"),
                         ", ".join(self.screen_link(x) for x in used) + (f'<br><span class="small muted">'
                         f'{plural(len(used), "screen")}</span>' if used else "") if used else "-",
                         self.t(c.get("buildNote"), "components") or "-",
                         f'<td class="c">{self.size_chip(c.get("size")) or "-"}</td>'])
        h.append(self.table(["Component", "What it is", "Used on", "What makes it more than a widget",
                             '<th class="c">Size</th>'], rows, ["19%", "29%", "18%", "26%", "8%"]))
        unused = [s.get("id") for s in self.screens if s.get("id") not in uses]
        if unused:
            h.append(f'<p class="small muted">No shared component is listed for '
                     f'{and_join([self.screen_link(x) for x in unused])}.</p>')
        return "".join(h)

    def risk_map(self) -> str:
        """Likelihood across, impact up: each risk's number sits in its cell."""
        cell = {}
        for i, r in enumerate(self.risks, 1):
            k = (RATING.get(str(r.get("likelihood")).lower(), 2), RATING.get(str(r.get("impact")).lower(), 2))
            cell.setdefault(k, []).append(f"R{i}")
        names = {1: "Low", 2: "Medium", 3: "High"}
        h = ['<div class="riskmap"><div class="ylab">Impact</div><div class="grid">']
        for imp in (3, 2, 1):
            h.append(f'<div class="rl">{names[imp]}</div>')
            for lik in (1, 2, 3):
                sev = lik * imp
                tone = "hi" if sev >= 6 else ("md" if sev >= 3 else "lo")
                ids = "".join(f'<span class="chip">{x}</span>' for x in cell.get((lik, imp), []))
                h.append(f'<div class="c {tone}">{ids}</div>')
        h.append('<div></div>' + "".join(f'<div class="cl">{names[k]}</div>' for k in (1, 2, 3)))
        h.append('</div><div class="xlab">Likelihood</div></div>')
        return "".join(h)

    def sec_rules(self) -> str:
        notes = self.brd.get("ruleNotes") or {}
        for k in notes:
            if k not in self.rule:
                self.err(f"brd.json ruleNotes: {k} is not in the register.")
        h = [self.paras(self.brd.get("rulesIntro") or
                        "The rules are a register rather than notes in the code, because they are the part of the "
                        "system the business has to understand to trust it. Each has an identifier, and the screens "
                        "that apply it are named.", "rulesIntro")]
        rows = []
        for rid, r in self.rule.items():
            n = notes.get(rid) or {}
            scr = as_list(n.get("screens")) or [s.get("id") for s in self.screens if rid in as_list(s.get("rules"))]
            for x in scr:
                if x not in self.screen:
                    self.err(f"brd.json ruleNotes.{rid}: unknown screen '{x}'.")
            rows.append([f'<td class="id" id="rule-{esc(rid)}">{esc(rid)}</td>', f"<b>{self.rt(r.get('statement'))}</b>"
                         + (f"<br>{self.t(n.get('behaviour'), 'ruleNotes')}" if n.get("behaviour") else ""),
                         ", ".join(self.screen_title(x) for x in scr) or "-", self.sources_text(r.get("source")) or "-"])
        h.append(self.table(["ID", "Rule and behaviour", "Where", "Source"], rows, ["9%", "55%", "16%", "20%"]))
        return "".join(h)

    def sec_integrations(self) -> str:
        notes = self.brd.get("integrationNotes") or {}
        for k in notes:
            if k not in self.integ:
                self.err(f"brd.json integrationNotes: {k} is not in the register.")
        if not self.integ:
            return "<p>No integrations are in scope.</p>"
        rows = []
        pattern = {iid: str(self.bp_integration(iid).get("pattern") or "") for iid in self.integ}
        for iid, x in self.integ.items():
            n = notes.get(iid) or {}
            wp = n.get("workPackage")
            if wp and wp not in self.wp:
                self.err(f"brd.json integrationNotes.{iid}.workPackage: {wp} is not in the register.")
            how = DIRECTION.get(x.get("direction"), esc(x.get("direction")))
            if pattern[iid]:
                freq = str(self.bp_integration(iid).get("frequency") or "").strip()
                how += (f'<br><span class="small muted">{esc(PATTERN_WORD.get(pattern[iid].lower(), pattern[iid]))}'
                        + (f", {esc(lower_first(freq))}" if freq else "") + "</span>")
            rows.append([f'<td class="id" id="int-{esc(iid)}">{esc(iid)}</td>', f"<b>{esc(x.get('system'))}</b>",
                         how, esc(x.get("purpose")),
                         esc(self.phase_short(n.get("phase") or 1)), self.t(n.get("status") or "In scope", "integrationNotes"),
                         self.ids_text([wp]) if wp else "-"])
        ph = "Release" if self.proj.get("releaseModel") == "single" else "Phase"
        h = [self.context_diagram(), self.table(["ID", "System", "Direction" + (" and pattern" if any(pattern.values()) else ""),
                                                 "Purpose", ph, "Status", "WP"], rows,
                                                ["9%", "17%", "13%", "26%", "10%", "16%", "9%"])]
        if any(pattern.values()):
            h.append('<p class="src">Patterns are from the solution blueprint: how each connection is expected to be '
                     'made, to confirm with the owner of each system.</p>')
        if self.proj.get("existingSystem"):
            ex = str(self.proj["existingSystem"]).strip()
            h.append(f'<div class="card"><h4>{esc(ex[:1].upper() + ex[1:])}</h4><p>The existing product stays as it '
                     f'is. {esc(self.proj.get("appName") or self.project())} adds to it and exchanges data with it; '
                     'nothing in this document redraws or replaces it.</p></div>')
        for iid, x in self.integ.items():
            n = notes.get(iid) or {}
            if n.get("detail"):
                h.append(f"<h3>{esc(iid)} {esc(x.get('system'))}</h3>{self.paras(n['detail'], 'integrationNotes')}")
        return "".join(h)

    def sec_nfr(self) -> str:
        notes = self.brd.get("nfrNotes") or {}
        for k in notes:
            if k not in self.nfr:
                self.err(f"brd.json nfrNotes: {k} is not in the register.")
        if not self.nfr:
            self.warn("The register has no non-functional requirements.")
            return "<p>No non-functional requirements are recorded in the register yet.</p>"
        h = ["<p>Items marked <b>Stated</b> come from the customer's own material. Items marked <b>Proposed</b> are "
             "PhoenixDX targets to confirm.</p>"]
        h.append(self.table(["ID", "Requirement", "Basis"],
                            [[f'<td class="id" id="nfr-{esc(k)}">{esc(k)}</td>', self.rt(x.get("statement"))
                              + (f"<br>{self.t(notes.get(k, {}).get('note'), 'nfrNotes')}" if notes.get(k, {}).get("note") else ""),
                              esc((notes.get(k) or {}).get("basis") or "Proposed")]
                             for k, x in self.nfr.items()], ["10%", "74%", "16%"]))
        return "".join(h)

    def sec_data(self) -> str:
        d = self.brd.get("data") or {}
        ents = d.get("entities") or self.bp_entities()
        h = [self.paras(d.get("intro") or "The entities below are a proposal for the solution architecture team to "
                        "confirm. Names are indicative.", "data")]
        if ents:
            h.append(self.table(["Entity", "Purpose", "Key fields", "Phase"],
                                [[f"<b>{self.t(e.get('name'), 'data')}</b>", self.t(e.get("purpose"), "data"),
                                  self.t(e.get("fields"), "data"), esc(self.phase_short(e.get("phase") or 1))]
                                 for e in ents], ["20%", "30%", "38%", "12%"]))
            if not d.get("entities"):
                h.append('<p class="src">Entities from the solution blueprint.</p>')
        if d.get("volumes"):
            h.append("<h3>Volumes</h3>")
            h.append(self.table(["Measure", "Volume", "Source"],
                                [[f"<b>{self.t(v.get('measure'), 'data')}</b>", self.t(v.get("volume"), "data"),
                                  self.t(v.get("source"), "data")] for v in d["volumes"]], ["30%", "40%", "30%"]))
        return "".join(h)

    def opening_beats(self) -> list | None:
        """What the prototype's opening page really holds, in its order, from DATA.opening as figures_from_scenes.py
        read it: [] when the prototype has no opening story (its first page is only a title and a way in), None when
        demo-model.json predates the export (the build then says what a starter's opening holds)."""
        if not self.opening_read:
            return None
        o = self.opening or {}

        def n(k):
            v = o.get(k)
            return v if isinstance(v, int) and not isinstance(v, bool) else 0
        app = self.proj.get("appName") or self.project()
        out = []
        if n("gave"):
            out.append("what you gave us")
        if n("told"):
            out.append("what you told us")
        if n("flow"):
            out.append("how the work moves")
        if n("before") and n("after"):
            out.append(f"the day today and the day with {app}" if self.new_build else "the old way against the new")
        classes = [w for k, w in (("kept", "kept"), ("fixed", "fixed"), ("new", "new")) if n(k)]
        if classes and not self.new_build:
            out.append("what is " + and_join(classes))
        elif classes:
            out.append("what is new")
        return out

    def sec_scaffolding(self) -> str:
        beats = self.opening_beats()
        if beats is None:
            app = self.proj.get("appName") or self.project()
            beats = (["what you told us", f"the day today and the day with {app}"] if self.new_build else
                     ["what you gave us", "what you told us", "kept, fixed and new"])
        first = min((int(r.get("phase") or 1) for r in self.R), default=1)
        later_shown = any(int((self.req.get(x) or {}).get("phase") or first) != first for f in self.figures for x in f["reqs"])
        # the beats in the order the page tells them, one clause each (a clause may hold its own list)
        rows = ([("Opening page: " + "; ".join(beats), "Frames the demonstration", "No")] if beats else []) + [
            ("Role and persona switcher", "Lets one presenter show every role", "No. Real sign-in replaces it"),
            ("Pinned date and seeded fictional data", "Makes every run of the demonstration identical", "No. The build uses live data"),
            ("PROTOTYPE marker, credit line and \"All data is fictional\"", "Makes clear that nothing is real", "No"),
        ] + ([("Chips marking later-phase and AI features", "Shows options without building them",
               "No. Each is a requirement in a later phase")] if later_shown else [])
        # the internal For PDX briefing is never named in a client document (DESIGN.md section 6, rule 10)
        h = ["<p>The prototype carries material that exists to run a demonstration. None of it is part of the product "
             "and none of it is sized.</p>"]
        body = [[f"<b>{esc(a)}</b>", esc(b), esc(c)] for a, b, c in rows]
        body += [[f"<b>{self.t(x.get('element'), 'scaffolding')}</b>", self.t(x.get("purpose"), "scaffolding"),
                  self.t(x.get("inBuild") or "No", "scaffolding")] for x in self.brd.get("scaffolding") or []]
        h.append(self.table(["Element", "Purpose", "In the build?"], body, ["46%", "30%", "24%"]))
        return "".join(h)

    def _no_sizing_numbers(self, text, where):
        """Days, hours or dollars in a field that sizes work read as an estimate. A business rule's own limit
        ("the 10 hour limit", "10 hours a day") is the rule, not an estimate, and passes."""
        t = RULE_LIMIT.sub("the limit", str(text or ""))
        m = SIZING_WORDS.search(t)
        if m:
            self.err(f"{where}: \"...{t[max(0, m.start() - 30):m.end() + 10]}...\" reads like an estimate. Work "
                     "packages carry relative size only, no days, hours or dollars.")

    def sec_workpackages(self) -> str:
        notes = self.brd.get("workPackageNotes") or {}
        for k, n in notes.items():
            if k not in self.wp:
                self.err(f"brd.json workPackageNotes: {k} is not in the register.")
            for f in ("delivers", "considerations"):
                self._no_sizing_numbers(n.get(f), f"brd.json workPackageNotes.{k}.{f}")
        for f in ("licensing", "customerEffort"):
            self._no_sizing_numbers(self.brd.get(f), f"brd.json {f}")
        phases = sorted({self.wp_phase(w["id"]) for w in self.wps})
        h = [f"<p>{words(len(self.wps), True)} work packages. Each lists what it delivers, the requirements it closes, "
             "what it depends on and what shapes it. The size is relative (S, M or L) and is a starting point for the "
             "solution architecture team, not an estimate. No days or dollars appear in this document.</p>"]
        rows = []
        for w in self.wps:
            wid = w["id"]
            n = notes.get(wid) or {}
            dep = as_list(n.get("dependsOn"))
            for x in dep:
                if x not in self.wp:
                    self.err(f"brd.json workPackageNotes.{wid}.dependsOn: {x} is not in the register.")
            if w.get("size") not in ("S", "M", "L"):
                self.err(f"Work package {wid} has size '{w.get('size')}'; use S, M or L.")
            ids = [r["id"] for r in self.reqs_in_wp(wid)]
            if not ids:
                self.warn(f"Work package {wid} closes no requirement.")
            rows.append([f'<td class="id" id="wp-{esc(wid)}">{esc(wid)}</td>', f"<b>{esc(w.get('name'))}</b>",
                         esc(self.phase_label(self.wp_phase(wid))), self.ids_text(ids), self.ids_text(dep),
                         f'<td class="c">{self.size_chip(w.get("size"))}</td>'])
        h.append(self.table(["ID", "Package", "Phase", "Requirements closed", "Depends on", '<th class="c">Size</th>'],
                            rows, ["9%", "24%", "12%", "31%", "14%", "10%"]))
        summ = []
        for p in phases:
            ws = [w for w in self.wps if self.wp_phase(w["id"]) == p]
            sz = Counter(w.get("size") for w in ws)
            parts = [f"{sz[k]} {k}" for k in ("L", "M", "S") if sz.get(k)]
            summ.append(f"{self.phase_label(p)} has {words(len(ws))} package{'s' if len(ws) != 1 else ''} ({', '.join(parts)}).")
        h.append(f"<p>{' '.join(summ)}</p>")
        if self.wps:
            h.append(f'<div class="keep"><h3>The order the packages can start</h3>{self.wp_diagram()}</div>')
        h.append("<h3>What the sizes mean</h3>")
        h.append(self.table(["Size", "Meaning"], [
            [self.size_chip("S"), "Known components arranged on a screen, with few states and no new rules."],
            [self.size_chip("M"), "State, interaction, validation or an integration touch point beyond the obvious."],
            [self.size_chip("L"), "Something the rest of the build depends on being right, or several connected "
                                  "screens with rules between them."]], ["10%", "90%"]))
        h.append("<h3>Package detail</h3>")
        for w in self.wps:
            wid = w["id"]
            n = notes.get(wid) or {}
            if not n.get("delivers"):
                self.warn(f"brd.json workPackageNotes.{wid}.delivers is empty.")
            ids = [r["id"] for r in self.reqs_in_wp(wid)]
            h.append(f'<div class="wp card"><h4>{esc(wid)} {esc(w.get("name"))}{self.size_chip(w.get("size"))}'
                     f'{self.phase_chip(self.wp_phase(wid))}</h4>'
                     + (f"<p><b>Delivers</b> {self.t(n.get('delivers'), 'workPackageNotes')}</p>" if n.get("delivers") else "")
                     + (f"<p><b>Considerations</b> {self.t(n.get('considerations'), 'workPackageNotes')}</p>" if n.get("considerations") else "")
                     + (f"<p><b>Notes</b> {esc(w.get('notes'))}</p>" if w.get("notes") else "")
                     + (f"<p><b>Builds</b> {esc(and_join(self.bp_wp_components(wid)))}</p>" if self.bp_wp_components(wid) else "")
                     + f'<p class="small muted">Closes {self.ids_text(ids)}</p></div>')
        dn = self.brd.get("decisionNotes") or {}
        mv = [(did, x) for did, x in dn.items() if did in self.dec and (x.get("effect") or x.get("moves"))]
        if mv:
            h.append("<h3>What moves the size</h3>")
            rows = []
            for did, x in mv:
                for m in as_list(x.get("moves")):
                    if m not in self.wp:
                        self.err(f"brd.json decisionNotes.{did}.moves: {m} is not in the register.")
                self._no_sizing_numbers(x.get("effect"), f"brd.json decisionNotes.{did}.effect")
                rows.append([f"<b>{esc(did)}</b> {esc(self.dec[did].get('question'))}", self.t(x.get("effect"), "decisionNotes"),
                             self.ids_text(as_list(x.get("moves")))])
            h.append(self.table(["Decision", "Effect", "Package"], rows, ["42%", "44%", "14%"]))
        h.append("<h3>Sized separately</h3>")
        h.append("<p>These lines sit outside the work packages and are not sized in this document.</p>")
        wb = (self.proj.get("artefacts") or {}).get("sizingWorkbook")
        h.append(self.table(["Line", "What it covers", "Who supplies it"], [
            ["<b>Build effort</b>", "Effort per work package, from the architecture team's reading of sections "
             f"{self.secnum['screens']} and {self.secnum['workpackages']}"
             + (", entered in the sizing workbook." if wb else "."), "PhoenixDX solution architecture"],
            ["<b>Platform licensing</b>", self.t(self.brd.get("licensing") or
                                                 "Platform subscription, sized on users and application scope.", "licensing"),
             "Platform vendor, with " + esc(self.customer())],
            [f"<b>{esc(self.customer())} effort</b>", self.t(self.brd.get("customerEffort") or
                                                        "Subject matter experts, decisions, test data, user acceptance "
                                                        "testing and change management.", "customerEffort"),
             esc(self.customer())]], ["22%", "52%", "26%"]))
        return "".join(h)

    def sec_accelerators(self) -> str:
        acc = self.brd.get("accelerators") or self.bp_accelerators()
        h = []
        if not acc:
            self.warn("brd.json accelerators is empty.")
            h.append("<p>No PhoenixDX accelerator has been matched to this scope yet.</p>")
        else:
            h.append("<p>These PhoenixDX accelerators overlap with work in this document. They are named so the solution "
                     "architecture team can assess fit and reduce the work where one applies. Each needs confirmation "
                     "with its owner before it is assumed in an estimate.</p>")
            rows = []
            for a in acc:
                for w in as_list(a.get("appliesTo")):
                    if w not in self.wp:
                        self.err(f"brd.json accelerators '{a.get('name')}': {w} is not in the register.")
                self._no_sizing_numbers(a.get("application"), f"brd.json accelerators '{a.get('name')}'")
                rows.append([f"<b>{self.t(a.get('name'), 'accelerators')}</b>", self.t(a.get("application"), "accelerators"),
                             self.ids_text(as_list(a.get("appliesTo")))])
            h.append(self.table(["Accelerator", "Potential application", "Applies to"], rows, ["24%", "58%", "18%"]))
        return "".join(h)

    def sec_assumptions(self) -> str:
        asm = self.brd.get("assumptions") or []
        if not asm:
            self.warn("brd.json assumptions is empty.")
        h = [self.table(["#", "Assumption", "If it is wrong"],
                        [[f'<td class="id">A{i}</td>', self.t(a.get("assumption"), "assumptions"),
                          self.t(a.get("ifWrong"), "assumptions")] for i, a in enumerate(asm, 1)],
                        ["7%", "58%", "35%"]) if asm else "<p>No assumptions recorded.</p>"]
        dep = self.brd.get("dependencies") or []
        if dep:
            h.append("<h3>Dependencies</h3>")
            h.append(self.table(["Dependency", "Owner", "Needed for"],
                                [[self.t(d.get("dependency"), "dependencies"), self.t(d.get("owner"), "dependencies"),
                                  self.t(d.get("neededFor"), "dependencies")] for d in dep], ["50%", "24%", "26%"]))
        if self.risks:
            hi = sum(1 for r in self.risks
                     if RATING.get(str(r.get("likelihood")).lower(), 0) * RATING.get(str(r.get("impact")).lower(), 0) >= 6)
            h.append('<div class="keep"><h3>Risks</h3>'
                     f'<div class="riskhead">{self.risk_map()}<div class="risklede"><p>{words(len(self.risks), True)} '
                     f'risk{"s" if len(self.risks) != 1 else ""} to delivery, each with what reduces it. '
                     + (f"{words(hi, True)} {'sits' if hi == 1 else 'sit'} in the high band (red), and should be "
                        "settled before the work package it touches starts." if hi else
                        "None sits in the high band.")
                     + "</p><p class=\"small muted\">Likelihood and impact are PhoenixDX's reading of the sources, "
                     "to confirm with the people who own each risk.</p></div></div></div>")

            def rating(v):
                n = RATING.get(str(v).lower(), 0)
                bars = "".join(f'<i class="{"on" if k <= n else ""}"></i>' for k in (1, 2, 3))
                return f'<span class="nw"><span class="rate" aria-hidden="true">{bars}</span>{esc(str(v).capitalize())}</span>'
            h.append(self.table(["#", "Risk", "Likelihood", "Impact", "What reduces it"],
                                [[f'<td class="id">R{i}</td>', self.t(r.get("risk"), "risks"), rating(r.get("likelihood")),
                                  rating(r.get("impact")), self.t(r.get("mitigation"), "risks")]
                                 for i, r in enumerate(self.risks, 1)], ["6%", "33%", "14%", "14%", "33%"]))
        return "".join(h)

    def sec_decisions(self) -> str:
        notes = self.brd.get("decisionNotes") or {}
        for k, x in notes.items():
            if k not in self.dec:
                self.err(f"brd.json decisionNotes: {k} is not in the register.")
            for rid in as_list(x.get("reqs")):
                if rid not in self.req:
                    self.err(f"brd.json decisionNotes.{k}.reqs: {rid} is not in the register.")
        open_ = [d for d in self.decs if not is_answered(d)]
        done = [d for d in self.decs if is_answered(d)]
        h = []
        if open_:
            h.append(f"<p>{words(len(open_), True)} decision{'s' if len(open_) != 1 else ''} "
                     f"{'are' if len(open_) != 1 else 'is'} needed from {esc(self.customer())}. Each one can move the "
                     "size of the package named beside it.</p>")
            rows = []
            for d in open_:
                n = notes.get(d["id"]) or {}
                rows.append([f'<td class="id" id="dec-{esc(d["id"])}">{esc(d["id"])}</td>', f"<b>{self.rt(d.get('question'))}</b>"
                             + (f"<br>{self.t(n.get('why'), 'decisionNotes')}" if n.get("why") else ""),
                             "<br>".join(esc(o) for o in as_list(d.get("options"))) or "-",
                             esc(d.get("recommendation") or "-"), self.ids_text(self.decision_reqs(d["id"])),
                             self.ids_text(as_list(n.get("moves"))) if n.get("moves") else "-"])
            h.append(self.table(["ID", "Decision", "Options", "Recommended", "Requirements", "Moves"], rows,
                                ["8%", "38%", "17%", "15%", "12%", "10%"]))
        else:
            h.append("<p>No decisions are open.</p>")
        if done:
            h.append("<h3>Decisions already made</h3>")
            h.append(self.table(["ID", "Decision", "Answer", "Owner", "Date"],
                                [[f'<td class="id" id="dec-{esc(d["id"])}">{esc(d["id"])}</td>', self.rt(d.get("question")), self.rt(d.get("answer")),
                                  esc(d.get("owner") or "-"), esc(fmt_date(d["date"]) if d.get("date") else "-")]
                                 for d in done], ["8%", "40%", "26%", "14%", "12%"]))
        loose = [r for r in self.R if r.get("openQuestion") and not self.decisions_for_req(r["id"])]
        if loose:
            h.append("<h3>Open questions on requirements</h3>")
            h.append(self.table(["Requirement", "Question"],
                                [[f"<b>{esc(r['id'])}</b> {esc(r.get('title'))}", esc(r["openQuestion"])] for r in loose],
                                ["40%", "60%"]))
        return "".join(h)

    def sec_nextsteps(self) -> str:
        ns = self.brd.get("nextSteps") or []
        if not ns:
            self.err("brd.json nextSteps is empty: say what happens after this document is read.")
        return self.table(["#", "Step", "Who", "When"],
                          [[f'<td class="id">{i}</td>', self.t(x.get("step"), "nextSteps"), self.t(x.get("who"), "nextSteps"),
                            self.t(x.get("when"), "nextSteps")] for i, x in enumerate(ns, 1)], ["6%", "56%", "20%", "18%"])

    def sec_traceability(self) -> str:
        h = ["<p>Every requirement, with the source it came from, the screen that shows it, the figure that proves it "
             "and the work package that closes it. Generated from the register.</p>"]
        # coverage, counted: how much of the register each kind of evidence reaches, and what is not reached yet
        n = len(self.R)
        cov = [("traced to a source", [r for r in self.R if as_list(r.get("source"))]),
               ("placed on a screen", [r for r in self.R if as_list(r.get("screens"))]),
               ("proven by a figure", [r for r in self.R if self.figs_for_req(r["id"])]),
               ("closed by a work package", [r for r in self.R if r.get("workPackage") in self.wp])]
        tiles = "".join(f'<div class="ct{" part" if len(xs) < n else ""}"><div class="v">{len(xs)}<small> of {n}</small></div>'
                        f'<div class="l">{lab}</div></div>' for lab, xs in cov)
        gaps = []
        first = min((int(r.get("phase") or 1) for r in self.R), default=1)
        for lab, xs in cov:
            have = {r["id"] for r in xs}
            miss = [r for r in self.R if r["id"] not in have]
            if miss:
                gaps.append(f"not yet {lab}: " + ", ".join(
                    f"{self.id_chip(r['id'])}" + (f" ({esc(self.phase_label(r.get('phase')).lower())})"
                                                 if int(r.get("phase") or 1) != first else "") for r in miss))
        h.append(f'<div class="coverage">{tiles}</div>'
                 + (f'<p class="small muted">{"; ".join(gaps)[0].upper() + "; ".join(gaps)[1:]}.</p>' if gaps else
                    '<p class="small muted">Every requirement reaches every kind of evidence.</p>'))
        rows = []
        for r in self.R:
            figs = [f'<a class="x" href="#fig-{f["n"]}">{f["n"]}</a>' for f in self.figures if r["id"] in f["reqs"]]
            row = [f'<td class="id"><a class="x" href="#req-{esc(r["id"])}">{esc(r["id"])}</a></td>', esc(r.get("title")),
                   self.class_chip(r.get("class")),
                   esc(self.phase_short(r.get("phase"))), MOSCOW.get(r.get("moscow"), esc(r.get("moscow"))),
                   self.sources_text(r.get("source")) or "-",
                   ", ".join(self.screen_link(s) for s in as_list(r.get("screens"))) or "-",
                   ", ".join(figs) or "-", esc(r.get("workPackage") or "-")]
            rows.append(row[:2] + row[3:] if self.new_build else row)
        ph = "When" if self.proj.get("releaseModel") == "single" else "Ph"
        if self.new_build:
            h.append(self.table(["ID", "Requirement", ph, "Priority", "Source", "Screen", "Fig.", "WP"], rows,
                                ["8%", "24%", "7%", "8%", "24%", "15%", "6%", "8%"], "tiny"))
        else:
            h.append(self.table(["ID", "Requirement", "Class", ph, "Priority", "Source", "Screen", "Fig.", "WP"], rows,
                                ["8%", "20%", "8%", "6%", "8%", "22%", "14%", "6%", "8%"], "tiny"))
        # the same trace as a grid: requirement by screen, with the figure that proves each one
        if self.screens and len(self.screens) <= 9:
            rows, ticks = [], 0
            for r in self.R:
                cells = []
                for s in self.screens:
                    sid = s.get("id")
                    if sid not in as_list(r.get("screens")):
                        cells.append(f'<td class="c no">{NO}</td>')
                        continue
                    figs = [f for f in self.figures if f["screen"] == sid and r["id"] in f["reqs"]]
                    ticks += 0 if figs else 1
                    # one chip per cell, each figure number its own link; a long list wraps inside the chip
                    cells.append('<td class="c">' + ('<span class="chip req figs">Fig ' + ", ".join(
                        f'<a class="x" href="#fig-{f["n"]}">{f["n"]}</a>' for f in figs) + "</span>" if figs else YES)
                                 + "</td>")
                rows.append([f'<td class="id"><a class="x" href="#req-{esc(r["id"])}">{esc(r["id"])}</a> '
                             f'<span style="font-weight:normal;color:var(--slate)">{esc(r.get("title"))}</span></td>'] + cells)
            w = max(8, int(64 / len(self.screens)))
            h.append('<h3>Requirements by screen</h3><p>Where each requirement appears in the prototype. A figure number '
                     'means a screenshot in this document proves it; '
                     + ('a tick means the screen carries it without a dedicated figure; ' if ticks else '')
                     + 'a dot means it does not appear there.</p>')
            h.append(self.table(["Requirement"] + [soft_hyphens(self.screen_title(s.get("id"))) for s in self.screens], rows,
                                [f"{100 - w * len(self.screens)}%"] + [f"{w}%"] * len(self.screens), "tiny matrix"))
        return "".join(h)

    # ------------------------------------------------------------------ diagrams (inline SVG, Arial, 680 units = 174 mm)
    @staticmethod
    def _wrap(text, size, width, lines=2) -> list:
        """Greedy word wrap for SVG text: Arial averages about 0.53 of the font size per character."""
        per = max(4, int(width / (size * 0.53)))
        out, cur = [], ""
        for w in str(text or "").split():
            if len(cur) + len(w) + (1 if cur else 0) <= per:
                cur = f"{cur} {w}".strip()
            else:
                if cur:
                    out.append(cur)
                cur = w
        if cur:
            out.append(cur)
        if len(out) > lines:
            out = out[:lines]
            out[-1] = out[-1].rstrip(".,;") + "..."
        return out

    @staticmethod
    def _svg_text(x, y, lines, size, fill, weight="normal", anchor="start", lh=1.25) -> str:
        return "".join(f'<text x="{x:.1f}" y="{y + i * size * lh:.1f}" font-size="{size}" fill="{fill}" '
                       f'font-weight="{weight}" text-anchor="{anchor}">{esc(t)}</text>' for i, t in enumerate(lines))

    def role_device(self, rid) -> str:
        """Where the role works, as the prototype renders it (demo-model.json devices, measured by
        figures_from_scenes.py, which signs each role in and looks for a phone frame). A role whose every figure
        was captured at a phone's size is on a phone too (an older prototype that draws no frame), so the words
        never contradict the pictures."""
        kind = ((self.devices or {}).get(rid) or {}).get("kind")
        figs = [f for f in self.figures if f.get("role") == rid and f["src"] is not None]
        if kind == "phone" or (figs and all(f["tall"] for f in figs)):
            return "on a phone"
        if kind == "tablet":
            return "on a tablet"
        return "in a browser" if kind == "desktop" or figs else ""

    def context_diagram(self) -> str:
        """The system in its context: the roles that use it on the left, each integration on the right with an
        arrow in the direction data flows, its direction and its phase. Drawn from the register."""
        if not self.integ:
            return ""
        notes = self.brd.get("integrationNotes") or {}
        app = self.proj.get("appName") or self.project()
        left, right = self.roles, list(self.integ.items())
        rows = max(len(left), len(right), 1)
        rh, top = 60, 26
        H = top + rows * rh + 10
        cy = top + rows * rh / 2
        hx, hw, hh = 236, 150, max(84, min(rows * rh - 20, 30 + 14 * max(len(left), len(right))))
        sx0, sw_ = 462, 198
        g = ['<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
             'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#3F4F67"/></marker></defs>']
        g.append(self._svg_text(20, 14, ["People"], 10.5, "#5B6780", "bold"))
        g.append(self._svg_text(sx0, 14, ["Connected systems"], 10.5, "#5B6780", "bold"))

        def ypos(i, n):
            return top + (rows - n) * rh / 2 + i * rh + rh / 2

        def port(i, n):            # spread the lines along the hub's edge
            return cy + (i - (n - 1) / 2) * min(14, (hh - 20) / max(1, n - 1) if n > 1 else 0)
        for i, ro in enumerate(left):
            y, py = ypos(i, len(left)), port(i, len(left))
            g.append(f'<path d="M184 {y:.1f} C 212 {y:.1f}, 208 {py:.1f}, {hx - 1} {py:.1f}" fill="none" stroke="#B4BECC" '
                     f'stroke-width="1.4"/>')
            g.append(f'<rect x="20" y="{y - 22:.1f}" width="164" height="44" rx="8" fill="#F3F3F3"/>')
            g.append(self._svg_text(32, y - 4, [ro.get("name") or ro["id"]], 12, "#051327", "bold"))
            dev = self.role_device(ro["id"])
            cnt = sum(1 for r in self.R if ro["id"] in as_list(r.get("roles")))
            sub = ", ".join(x for x in (dev, plural(cnt, "requirement")) if x)
            g.append(self._svg_text(32, y + 12, [sub], 10.5, "#3F4F67"))
        for i, (iid, x) in enumerate(right):
            y, py = ypos(i, len(right)), port(i, len(right))
            d = x.get("direction")
            ms = ' marker-start="url(#ah)"' if d in ("in", "both") else ""
            me = ' marker-end="url(#ah)"' if d in ("out", "both") else ""
            g.append(f'<path d="M{hx + hw + 2} {py:.1f} C {hx + hw + 40} {py:.1f}, {sx0 - 40} {y:.1f}, {sx0 - 2} {y:.1f}" '
                     f'fill="none" stroke="#3F4F67" stroke-width="1.6"{ms}{me}/>')
            n = notes.get(iid) or {}
            ph = self.phase_label(n.get("phase") or 1)
            purpose = self._wrap(x.get("purpose"), 10.5, sw_ - 24, 2)
            bh = 34 + 13 * len(purpose)
            g.append(f'<rect x="{sx0}" y="{y - bh / 2:.1f}" width="{sw_}" height="{bh}" rx="8" fill="#EEF8FF" '
                     f'stroke="#8CC6ED" stroke-width="1"/>')
            yt = y - bh / 2 + 15
            g.append(self._svg_text(sx0 + 12, yt, [x.get("system") or iid], 12, "#051327", "bold"))
            g.append(self._svg_text(sx0 + 12, yt + 14, purpose, 10.5, "#3F4F67", lh=1.24))
            g.append(self._svg_text(sx0 + 12, yt + 14 + 13 * len(purpose),
                                    [f"{iid}, {DIRECTION.get(d, d or '').lower()}, {ph}"], 10.5, "#5B6780"))
        g.append(f'<rect x="{hx}" y="{cy - hh / 2:.1f}" width="{hw}" height="{hh}" rx="10" fill="#051327"/>')
        name = self._wrap(app, 15, hw - 20, 2)
        g.append(self._svg_text(hx + hw / 2, cy - 6 - 9 * (len(name) - 1), name, 15, "#FFFFFF", "bold", "middle"))
        g.append(self._svg_text(hx + hw / 2, cy + 16, [f"{plural(len(self.screens), 'screen')}, "
                                                        f"{plural(self.counts['requirements'], 'requirement')}"],
                                10.5, "#8CC6ED", "normal", "middle"))
        desc = (f"System context. {app} in the centre. People who use it: "
                + ", ".join(r.get("name") or r["id"] for r in left) + ". Connected systems: "
                + "; ".join(f"{x.get('system')}, {DIRECTION.get(x.get('direction'), '').lower()}, {x.get('purpose')}"
                            for _, x in right))
        return (f'<div class="diagram"><svg viewBox="0 0 680 {H:.0f}" role="img" aria-label="{esc(desc)}" '
                f'font-family="Arial, Helvetica, sans-serif">{"".join(g)}</svg>'
                f'<p class="src">Drawn from the requirement register: every role, and every integration with the direction '
                f'data moves (the arrowhead) and its phase.</p></div>')

    def wp_diagram(self) -> str:
        """Work packages in the order they can start: a column per step of the dependency chain, an arrow
        from each package to the ones that depend on it, the bar inside each box its relative size, and
        later-phase packages dashed."""
        if not self.wps:
            return ""
        notes = self.brd.get("workPackageNotes") or {}
        deps = {w["id"]: [d for d in as_list((notes.get(w["id"]) or {}).get("dependsOn")) if d in self.wp]
                for w in self.wps}
        level = {}

        def lev(wid, seen=()):
            if wid in level:
                return level[wid]
            if wid in seen:
                return 0          # a cycle: drawn, and the check reports it
            v = 0 if not deps[wid] else 1 + max(lev(d, seen + (wid,)) for d in deps[wid])
            level[wid] = v
            return v
        for w in self.wps:
            lev(w["id"])
        ncol = max(level.values()) + 1
        cols = [[w for w in self.wps if level[w["id"]] == c] for c in range(ncol)]
        nrow = max(len(c) for c in cols)
        gap = 30 if ncol > 1 else 0
        bw = min(190, (680 - gap * (ncol - 1)) / ncol)
        x0 = (680 - (bw * ncol + gap * (ncol - 1))) / 2
        bh, vg, top = 66, 16, 24
        H = top + nrow * (bh + vg) + 22
        first = min((int(r.get("phase") or 1) for r in self.R), default=1)
        pos = {}
        g = ['<defs><marker id="wh" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
             '<path d="M0 0L10 5L0 10z" fill="#3F4F67"/></marker></defs>']
        for c, col in enumerate(cols):
            x = x0 + c * (bw + gap)
            off = (nrow - len(col)) * (bh + vg) / 2
            g.append(self._svg_text(x, 14, ["Starts first" if c == 0 else f"Then, step {c + 1}"], 10.5, "#5B6780", "bold"))
            for i, w in enumerate(col):
                y = top + off + i * (bh + vg)
                pos[w["id"]] = (x, y)
        def gap_y(c, want):
            """The middle of the free vertical gap in column c nearest to the height want."""
            ys = sorted(pos[w["id"]][1] for w in cols[c])
            free = [top - vg / 2] + [y0 + bh + vg / 2 for y0 in ys[:-1]] + [ys[-1] + bh + vg / 2] if ys else [want]
            return min(free, key=lambda v: abs(v - want))
        for w in self.wps:
            for d in deps[w["id"]]:
                (ax, ay), (bx, by) = pos[d], pos[w["id"]]
                sx, sy, ex, ey = ax + bw, ay + bh / 2, bx - 2, by + bh / 2
                c0, c1 = level[d], level[w["id"]]
                if c1 - c0 <= 1:
                    mx = (sx + ex) / 2
                    path = f"M{sx:.1f} {sy:.1f} C {mx:.1f} {sy:.1f}, {mx:.1f} {ey:.1f}, {ex:.1f} {ey:.1f}"
                else:
                    gy = gap_y(c0 + 1, (sy + ey) / 2)
                    gx0 = x0 + (c0 + 1) * (bw + gap) - 4
                    gx1 = x0 + (c1 - 1) * (bw + gap) + bw + 4
                    path = (f"M{sx:.1f} {sy:.1f} C {sx + gap / 2:.1f} {sy:.1f}, {gx0 - gap / 2:.1f} {gy:.1f}, {gx0:.1f} {gy:.1f} "
                            f"L {gx1:.1f} {gy:.1f} C {gx1 + gap / 2:.1f} {gy:.1f}, {ex - gap / 2:.1f} {ey:.1f}, {ex:.1f} {ey:.1f}")
                g.append(f'<path d="{path}" fill="none" stroke="#3F4F67" stroke-width="1.4" marker-end="url(#wh)"/>')
        for w in self.wps:
            x, y = pos[w["id"]]
            later = self.wp_phase(w["id"]) != first
            dash = ' stroke-dasharray="4 3"' if later else ""
            g.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh}" rx="8" fill="{"#FFFFFF" if later else "#F3F3F3"}" '
                     f'stroke="{"#7D8BA0" if later else "#F3F3F3"}" stroke-width="1"{dash}/>')
            g.append(self._svg_text(x + 10, y + 15, [w["id"]], 10.5, "#D81F26", "bold"))
            sz = w.get("size") or ""
            g.append(f'<rect x="{x + bw - 28:.1f}" y="{y + 5}" width="20" height="15" rx="7" fill="#051327"/>')
            g.append(self._svg_text(x + bw - 18, y + 16.5, [sz], 10.5, "#FFFFFF", "bold", "middle"))
            g.append(self._svg_text(x + 10, y + 31, self._wrap(w.get("name"), 12, bw - 20, 2), 12, "#051327", "bold", lh=1.15))
            if later:
                g.append(self._svg_text(x + 10, y + bh - 8, [self.phase_label(self.wp_phase(w["id"]))], 10.5, "#5B6780"))
            else:
                full = bw - 20
                g.append(f'<rect x="{x + 10:.1f}" y="{y + bh - 12}" width="{full:.1f}" height="4" rx="2" fill="#DCE1E8"/>')
                g.append(f'<rect x="{x + 10:.1f}" y="{y + bh - 12}" width="{full * SIZE_WEIGHT.get(sz, 2) / 3:.1f}" height="4" '
                         f'rx="2" fill="#051327"/>')
        desc = "Work package sequence. " + " ".join(
            f"{w['id']} {w.get('name')}, size {w.get('size')}"
            + (f", after {and_join(deps[w['id']])}" if deps[w["id"]] else ", starts first") + "." for w in self.wps)
        return (f'<div class="diagram"><svg viewBox="0 0 680 {H:.0f}" role="img" aria-label="{esc(desc)}" '
                f'font-family="Arial, Helvetica, sans-serif">{"".join(g)}</svg>'
                f'<p class="src">Drawn from each package\'s dependencies. An arrow runs from a package to the ones that need it; '
                f'the bar is its relative size (S, M or L), not effort; dashed boxes are a later phase.</p></div>')

    # ------------------------------------------------------------------ visual summaries
    def hbar(self, label, segs, total, scale, tot=None) -> str:
        """One row of a horizontal bar chart. segs: [(count, colour, title)]; scale: the largest total."""
        width = (total / scale * 100) if scale else 0
        inner = "".join(
            f'<span class="seg" style="flex:{n} 1 0;background:{col}" title="{esc(t)}">'
            + (f'<span class="sn">{n}</span>' if len(segs) > 1 and n / max(1, scale) >= 0.07 else "") + '</span>'
            for n, col, t in segs if n)
        return (f'<div class="hbar{" zero" if not total else ""}"><span class="lab">{label}</span>'
                f'<span class="track"><span class="fill" style="width:{width:.2f}%">{inner}</span></span>'
                f'<span class="tot">{total if tot is None else tot}</span></div>')

    def mosaic_crop(self, f) -> Path | None:
        """A phone screenshot cut to its top part (4:5) so it sits beside wide ones in the glance mosaic."""
        if not f["tall"]:
            return self.print_src(f["id"], f["src"])
        out = self.build_dir / "thumb" / f"{f['id']}-tile45.jpg"
        src = self.print_src(f["id"], f["src"])
        if out.is_file() and out.stat().st_mtime >= src.stat().st_mtime:
            return out
        try:
            from PIL import Image
            with Image.open(src) as im:
                im = im.convert("RGB")
                W, H = im.size
                out.parent.mkdir(parents=True, exist_ok=True)
                im.crop((0, 0, W, round(min(H, W / 0.8)))).save(out, "JPEG", quality=88, subsampling=0, optimize=True)
            return out
        except OSError as e:
            self.warn(f"Figure {f['id']}: could not cut a mosaic tile ({e}).")
            return src

    def mosaic(self) -> str:
        """Three screens on the glance page: the first, the first phone screen, and the last, linked to
        their specifications. Fewer when the prototype has fewer screens with a screenshot."""
        lead = []
        for s in self.screens:
            row = (self.screen_rows.get(s.get("id")) or {}).get("main") or []
            f = next((g for g in row if g["src"] is not None), None)
            if f:
                lead.append((s, f))
        if not lead:
            return ""
        pick = [lead[0]]
        phone = next((x for x in lead if x[1]["tall"] and x not in pick), None)
        if phone:
            pick.append(phone)
        for x in reversed(lead):
            if len(pick) >= 3:
                break
            if x not in pick:
                pick.append(x)
        for x in lead:
            if len(pick) >= 3:
                break
            if x not in pick:
                pick.append(x)
        pick.sort(key=lambda x: self.screens.index(x[0]))
        tiles = []
        for s, f in pick:
            sid = s.get("id")
            tiles.append(f'<a class="mt{" ph" if f["tall"] else ""}" href="#scr-{esc(sid)}">'
                         f'<span class="mi"><img src="{self.url(self.mosaic_crop(f))}" alt="{esc(self.alt_text(f))}"></span>'
                         f'<span class="mc"><b><span class="n">{self.scrnum[sid]}</span> {self.screen_title(sid)}</b>'
                         f'<small>{self.t(s.get("purpose"), f"screens.{sid}") or ""}</small></span></a>')
        return (f'<div class="chart"><h3>The product, screen by screen</h3><div class="mosaic n{len(pick)}">{"".join(tiles)}</div>'
                f'<p class="src">Screenshots of the working prototype. Each opens its specification in '
                f'{self.secref("screens")}, where every state, overlay and rule is described.</p></div>')

    def glance(self) -> str:
        """One page that says what the document holds, every number counted from the register."""
        c = self.counts
        S = self.secnum
        app = self.proj.get("appName") or self.project()
        used = [a for a in self.areas if any(r.get("area") == a["prefix"] for r in self.R)]
        first = min((int(r.get("phase") or 1) for r in self.R), default=1)
        now = sum(1 for r in self.R if int(r.get("phase") or 1) == first)
        single = self.proj.get("releaseModel") == "single"
        later = c["requirements"] - now
        h = ['<h1 id="s-glance" class="sec newpage">At a glance</h1>']
        # requirements a figure shows only as a marked later-phase option are counted apart from the working ones
        scened = {r["id"] for r in self.R if r.get("scene")}
        previewed = sorted({x for f in self.figures for x in f["reqs"]} - scened)
        kind = (f", a new build that extends {esc(self.proj['existingSystem'])}" if self.proj.get("existingSystem")
                else ", a new build") if self.new_build else ""
        lede = (f"<b>{esc(app)}</b> for {esc(self.customer())}{kind}: {plural(c['requirements'], 'requirement')} in "
                f"{plural(len(used), 'area', spelt=True)}, {c['withScene']} of them shown working in the prototype"
                + (f" and {len(previewed)} more previewed as {'a marked option' if len(previewed) == 1 else 'marked options'}"
                   if previewed else "") + ". "
                f"This document specifies {plural(c['screens'], 'screen', spelt=True)} and "
                f"{plural(c['overlays'], 'overlay', spelt=True)} from {plural(c['figures'], 'screenshot')}, and "
                f"{plural(c['workPackages'], 'work package', spelt=True)} carry a relative size.")
        if later:
            lede += (f" {words(later, True)} of the requirements {'is' if later == 1 else 'are'} named for "
                     f"{'later' if single else 'a later phase'}.")
        h.append(f"<p>{lede}</p>")
        # tiles
        rule_screens = len({s.get("id") for s in self.screens if as_list(s.get("rules"))})
        dirs = Counter((x.get("direction") or "") for x in self.integ.values())
        dir_txt = ", ".join(f"{n} {DIRECTION.get(k, k).lower()}" for k, n in dirs.items() if k) or "none in scope"
        od = c["openDecisions"]
        tiles = [
            ("requirements", c["requirements"], "Requirements",
             f"{now} in {'this release' if single else self.phase_label(first)}", ""),
            ("screens", c["screens"], "Screens", plural(c["overlays"], "overlay")
             + (f", {c['shellOverlays']} in the app shell" if c.get("shellOverlays") else ""), ""),
            ("screens", c["figures"], "Figures", "screenshots of the prototype", ""),
            ("rules", c["rules"], "Business rules",
             f"applied on {plural(rule_screens, 'screen')}" if rule_screens else "in the register", ""),
            ("integrations", c["integrations"], "Integrations", dir_txt, ""),
            ("decisions", od, "Open decisions", f"to answer, section {S['decisions']}" if od else "none open",
             " alert" if od else ""),
        ]
        h.append('<div class="tiles">' + "".join(
            f'<a class="tile{alert}" href="#s-{key}"><div class="v">{v}</div><div class="l">{lab}</div><div class="s">{sub}</div></a>'
            for key, v, lab, sub, alert in tiles) + "</div>")
        # requirements by area and class
        classes = [k for k in ("kept", "fixed", "new") if c.get(k)]
        totals = {a["prefix"]: sum(1 for r in self.R if r.get("area") == a["prefix"]) for a in used}
        scale = max(totals.values() or [1])
        legend = "".join(f'<span><i style="background:{CLASS_COLOUR[k]}"></i>{CLASS_LABEL[k]} {c[k]}</span>' for k in classes)
        bars = "".join(self.hbar(f'{esc(a["name"])} <small>{esc(a["prefix"])}</small>',
                                 [(sum(1 for r in self.R if r.get("area") == a["prefix"] and r.get("class") == k),
                                   CLASS_COLOUR[k], CLASS_LABEL[k]) for k in classes],
                                 totals[a["prefix"]], scale) for a in used)
        if self.new_build or len(classes) < 2:
            # one class (a new build is all new): bars by area alone, no legend
            h.append(f'<div class="chart"><h3>Requirements by area</h3>{bars}'
                     f'<p class="src">{"Everything in a new build is new. " if self.new_build else ""}Counted from the '
                     f'requirement register; every requirement is listed in {self.secref("requirements")} and traced in '
                     f'{self.secref("traceability")}.</p></div>')
        else:
            h.append(f'<div class="chart"><h3>Requirements by area and class</h3><div class="legend">{legend}</div>{bars}'
                     f'<p class="src">Kept, Fixed and New say how each requirement relates to the way the work is done today. '
                     f'Counted from the requirement register; every requirement is listed in {self.secref("requirements")} '
                     f'and traced in {self.secref("traceability")}.</p></div>')
        # priority, phase, role
        mos = [(MOSCOW[k], c.get(k, 0), RAMP[i]) for i, k in enumerate(MOSCOW)]
        mscale = max([n for _, n, _ in mos] or [1])
        phs = sorted({int(r.get("phase") or 1) for r in self.R})
        pcount = [(self.phase_label(p), sum(1 for r in self.R if int(r.get("phase") or 1) == p), RAMP[min(i * 2, 3)])
                  for i, p in enumerate(phs)]
        pscale = max([n for _, n, _ in pcount] or [1])
        rcount = [(esc(ro.get("name")), sum(1 for r in self.R if ro["id"] in as_list(r.get("roles")))) for ro in self.roles]
        rscale = max([n for _, n in rcount] or [1])
        col = lambda title, rows: f'<div><h3>{title}</h3>{"".join(rows)}</div>'  # noqa: E731
        # decisions waiting take the third column when there are any (the phase split is in the tiles)
        open_ = [d for d in self.decs if not is_answered(d)]
        dec_col = ""
        lv = self.glance_level
        if open_:
            notes = self.brd.get("decisionNotes") or {}
            items = []
            # set closer when the glance ran over: the recommendation is in section 'decisions' (level 2), and from
            # level 3 only the first two decisions are listed here
            shown = open_[:2] if lv >= 3 else open_[:3]
            for d in shown:
                n = notes.get(d["id"]) or {}
                bits = []
                if d.get("recommendation") and lv < 2:
                    bits.append(f"Recommended: {esc(d['recommendation'])}")
                if n.get("moves"):
                    bits.append("Moves " + ", ".join(esc(m) for m in as_list(n["moves"])))
                items.append(f'<li><a class="id x" href="#dec-{esc(d["id"])}">{esc(d["id"])}</a><span><b>{self.rt(d.get("question"))}</b>'
                             + (f"<small>{'. '.join(bits)}.</small>" if bits else "") + "</span></li>")
            more = len(open_) - len(shown)
            dec_col = (f'<div class="decs"><h3>Waiting on {esc(self.customer())}</h3><ul class="dlist">{"".join(items)}</ul>'
                       + (f'<p class="src">And {plural(more, "more")} in {self.secref("decisions")}.</p>' if more > 0 else "")
                       + "</div>")
        h.append(f'<div class="chart cols3{" withdec" if dec_col else ""}">'
                 + col("By priority", [self.hbar(lab, [(n, colr, lab)], n, mscale) for lab, n, colr in mos])
                 + ("" if dec_col else col("By phase" if not single else "By release",
                                           [self.hbar(esc(lab), [(n, colr, lab)], n, pscale) for lab, n, colr in pcount]))
                 + col("By role", [self.hbar(lab, [(n, RAMP[0], lab)], n, rscale) for lab, n in rcount])
                 + dec_col + "</div>")
        # the product itself: three screens, each linked to its specification
        h.append(self.mosaic())
        # everything below the heading in one block, set closer by level when it ran over a page
        return h[0] + f'<div class="glance g{lv}">' + "".join(h[1:]) + "</div>"

    def sec_glossary(self) -> str:
        base = {} if self.new_build else {
            "Kept, Fixed, New": f"How a requirement relates to today (section {self.secnum['requirements']}).",
        }
        base.update({
            "MoSCoW": "Must, Should, Could, Won't: the priority given to each requirement.",
            "Prototype": "The clickable demonstration this document describes. Its data is fictional.",
            "Relative size (S, M, L)": f"Small, medium or large compared with the other packages (section {self.secnum['workpackages']}).",
            "Work package (WP)": "A unit of delivery that closes a set of requirements.",
            "PhoenixDX": "The company that prepared this document.",
        })
        if self.new_build:
            base["New build"] = "An application built from scratch, with no current system it replaces."
        if self.multi_phase():
            base["Phase"] = "A release. Phase 1 is the committed scope; later phases are options."
        for g in self.brd.get("glossary") or []:
            if g.get("term"):
                base[g["term"]] = g.get("meaning", "")
        rows = [[f"<b>{self.t(k, 'glossary')}</b>", self.t(v, "glossary")] for k, v in sorted(base.items(), key=lambda kv: kv[0].lower())]
        return self.table(["Term", "Meaning"], rows, ["26%", "74%"])
