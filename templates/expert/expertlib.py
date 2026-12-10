"""Shared helpers for the Instant Expert tools (docs/DESIGN-v2.md section C).

expert.json lives at 04_Demo/expert/expert.json. Its shape is documented in
skills/instant-expert/references/expert-json.md. build_expert.py and
check_expert.py both validate it here, so the two can never disagree.

Every message is written for the person fixing the JSON: it names the item the
way a reader would ("Jargon 3 (DIFOT)"), says what is wrong, and says what to do.
"""
from __future__ import annotations

import html
import json
import re
import tempfile
from datetime import date
from pathlib import Path
from urllib.parse import parse_qsl

EXPERT_DIR = Path("04_Demo") / "expert"
SCHEMA = 1

# Figure dash, en dash, em dash, horizontal bar, minus sign: never in anything we write.
DASH_CODES = (0x2012, 0x2013, 0x2014, 0x2015, 0x2212)
DASHES = re.compile("[" + "".join(map(chr, DASH_CODES)) + "]")
ESCAPED_DASHES = re.compile(r"\\u(2012|2013|2014|2015|2212)|&(mdash|ndash|#821[12]|#x201[34]);", re.I)

SOURCE_ID = re.compile(r"^S\d{1,3}$")
ITEM_ID = re.compile(r"^[a-z][a-z0-9-]{0,23}$")
HASH = re.compile(r"^#/[\w-]*(\?[\w=&%.-]*)?$")
DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<![\w#/.=-])(?:\+?61[ ]?|0)[2-478](?:[ ]?\d){8}(?![\w])|(?<![\w#/.=-])1[38]00(?:[ ]?\d){6}(?![\w])")

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]

HORIZONS = {"now": "Happening now", "next": "Next two years", "watch": "One to watch"}
DIRECTIONS = ("in", "out", "both", "replace", "none")


# ------------------------------------------------------------------ paths and loading

def expert_dir(root: Path | str) -> Path:
    return Path(root) / EXPERT_DIR


def expert_path(root: Path | str) -> Path:
    return expert_dir(root) / "expert.json"


def load_expert(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"There is no Instant Expert content yet ({path}). Write expert.json first.")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"expert.json is not valid JSON: line {e.lineno}, column {e.colno}: {e.msg}. "
                         "Fix that line and run again.")


def private_names(root: Path | str) -> list[str]:
    p = Path(root) / ".demo-creator" / "private-names.txt"
    if not p.is_file():
        return []
    return [x.strip() for x in p.read_text(encoding="utf-8").splitlines()
            if x.strip() and not x.strip().startswith("#")]


def find_names(text: str, names: list[str]) -> list[str]:
    return [n for n in names if re.search(r"(?<![\w])" + re.escape(n) + r"(?![\w])", text, re.I)]


# ------------------------------------------------------------------ small formatting helpers

def fmt_date(s: str | None) -> str:
    """'2026-07-01' -> '1 July 2026'; '2025-08' -> 'August 2025'; '2024' -> '2024'."""
    if not s:
        return ""
    m = re.match(r"^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$", str(s))
    if not m:
        return str(s)
    y, mo, d = m.groups()
    if mo and d:
        return f"{int(d)} {MONTHS[int(mo) - 1]} {y}"
    if mo:
        return f"{MONTHS[int(mo) - 1]} {y}"
    return y


def date_key(s: str | None) -> str:
    return (str(s or "") + "-00-00")[:10]


def valid_date(s) -> bool:
    if not isinstance(s, str) or not DATE.match(s):
        return False
    parts = [int(x) for x in s.split("-")]
    try:
        date(parts[0], parts[1] if len(parts) > 1 else 1, parts[2] if len(parts) > 2 else 1)
    except ValueError:
        return False
    return True


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-") or "demo"


def scene_key(h: str) -> tuple[str, str, str]:
    """('board', 'today', 'dispatcher') from '#/board?role=dispatcher&scene=today', in any order."""
    h = (h or "").strip()
    m = re.match(r"^#/([\w-]*)(?:\?(.*))?$", h)
    if not m:
        return ("", "", "")
    q = dict(parse_qsl(m.group(2) or ""))
    return (m.group(1) or "welcome", q.get("scene", ""), q.get("role", ""))


def walk_strings(obj, path: str = ""):
    """Yield (path, string) for every string in a JSON value."""
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_strings(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_strings(v, f"{path}[{i}]")


# ------------------------------------------------------------------ validation

class Problems:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


def _txt(v) -> bool:
    return isinstance(v, str) and v.strip() != ""


def _label(kind: str, i: int, name: str | None = None) -> str:
    n = f" ({name[:40]})" if name else ""
    return f"{kind} {i + 1}{n}"


def _list(p: Problems, data: dict, key: str, label: str, lo: int, hi: int, hard_lo: bool = True) -> list:
    v = data.get(key)
    if v is None:
        v = []
    if not isinstance(v, list):
        p.err(f"{label} must be a list.")
        return []
    if len(v) < lo:
        (p.err if hard_lo else p.warn)(f"{label} has {len(v)}; it needs at least {lo}.")
    if len(v) > hi:
        p.err(f"{label} has {len(v)}; keep it to {hi} at most (pick the strongest).")
    return v


def check_basis(p: Problems, item, label: str, source_ids: set[str], used: set[str],
                required: bool = True) -> None:
    """A factual item carries sourceIds (known ids) or illustrative: true, and never 'unverified'."""
    if not isinstance(item, dict):
        p.err(f"{label} must be an object with text and its source.")
        return
    ids = item.get("sourceIds")
    illus = item.get("illustrative") is True
    if ids is not None:
        if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
            p.err(f"{label}: sourceIds must be a list of source ids like [\"S1\"].")
            ids = []
        for x in ids:
            if x not in source_ids:
                p.err(f"{label} cites {x}, which is not in sources.")
            else:
                used.add(x)
    if required and not ids and not illus:
        p.err(f"{label} has no source and is not marked illustrative. Add \"sourceIds\": [\"S1\"] or "
              f"\"illustrative\": true.")


def _fact_list(p, block: dict, key: str, label: str, lo: int, hi: int, sids, used, hard_lo=True,
               need_date=False) -> list:
    items = _list(p, block, key, label, lo, hi, hard_lo)
    for i, it in enumerate(items):
        lab = _label(label, i, it.get("text") if isinstance(it, dict) else None)
        if not isinstance(it, dict) or not _txt(it.get("text")):
            p.err(f"{lab} needs \"text\".")
            continue
        check_basis(p, it, lab, sids, used)
        if need_date and not valid_date(it.get("date")):
            p.err(f"{lab} needs a \"date\" as YYYY-MM-DD (or YYYY-MM, or YYYY).")
        elif it.get("date") is not None and not valid_date(it.get("date")):
            p.err(f"{lab}: date \"{it.get('date')}\" is not YYYY-MM-DD.")
    return items


def validate(ex: dict, project: dict | None = None) -> tuple[Problems, dict]:
    """Return (problems, stats). stats has counts the page and the summary show."""
    p = Problems()
    used: set[str] = set()
    stats = {"facts": 0, "sourced": 0}
    if not isinstance(ex, dict):
        p.err("expert.json must be one JSON object.")
        return p, stats
    if ex.get("schema") != SCHEMA:
        p.err(f"\"schema\" must be {SCHEMA}.")
    if not valid_date(ex.get("preparedAt")) or len(str(ex.get("preparedAt"))) != 10:
        p.err("\"preparedAt\" must be the date it was researched, as YYYY-MM-DD.")
    if ex.get("research") not in ("web", "offline"):
        p.err("\"research\" must be \"web\" (public sources were searched) or \"offline\" (web research was off).")
    if project and _txt(ex.get("customer")) and ex["customer"].strip() != str(project.get("customer", "")).strip():
        p.warn(f"\"customer\" is \"{ex['customer']}\" but the project is for \"{project.get('customer')}\".")
    if not _txt(ex.get("customer")):
        p.err("\"customer\" is missing.")

    # sources first: everything else cites them
    sources = _list(p, ex, "sources", "sources", 1, 60)
    sids: set[str] = set()
    for i, s in enumerate(sources):
        lab = _label("Source", i, s.get("title") if isinstance(s, dict) else None)
        if not isinstance(s, dict):
            p.err(f"{lab} must be an object.")
            continue
        sid = s.get("id")
        if not isinstance(sid, str) or not SOURCE_ID.match(sid):
            p.err(f"{lab}: id must look like S1, S2, ...")
        elif sid in sids:
            p.err(f"{lab}: id {sid} is used twice.")
        else:
            sids.add(sid)
        if not _txt(s.get("title")):
            p.err(f"{lab} needs a title.")
        if not _txt(s.get("publisher")):
            p.err(f"{lab} needs a publisher (the organisation, or \"the customer\" for their own files).")
        url, file_ = s.get("url"), s.get("file")
        if url:
            if not (isinstance(url, str) and re.match(r"^https?://[^\s]+$", url)):
                p.err(f"{lab}: url must start with https:// or http://.")
            if not (valid_date(s.get("accessed")) and len(str(s.get("accessed"))) == 10):
                p.err(f"{lab}: a web source needs \"accessed\" as YYYY-MM-DD.")
        elif not _txt(file_):
            p.err(f"{lab} needs a \"url\" (web) or a \"file\" (one of the customer's files, project-relative).")
        if s.get("date") is not None and not valid_date(s.get("date")):
            p.err(f"{lab}: date \"{s.get('date')}\" is not YYYY-MM-DD, YYYY-MM or YYYY.")
    if ex.get("research") == "web" and not any(isinstance(s, dict) and s.get("url") for s in sources):
        p.err("research is \"web\" but no source has a url. Either cite the public pages or set research to \"offline\".")

    # 1. customer in 60 seconds
    c = ex.get("customer60")
    if not isinstance(c, dict):
        p.err("\"customer60\" is missing (the customer in 60 seconds).")
        c = {}
    if not isinstance(c.get("oneLiner"), dict) or not _txt((c.get("oneLiner") or {}).get("text")):
        p.err("customer60.oneLiner needs {\"text\": ..., \"sourceIds\": [...]}.")
    else:
        check_basis(p, c["oneLiner"], "The one-line summary", sids, used)
    for key, lab, lo, hi in (("whatTheyDo", "What they do", 1, 4), ("scale", "Scale", 1, 3),
                             ("whyNow", "Why now", 1, 4), ("wantFromUs", "What they want from us", 1, 4)):
        _fact_list(p, c, key, lab, lo, hi, sids, used, hard_lo=(key != "scale"))

    # 2. industry
    ind = ex.get("industry")
    if not isinstance(ind, dict):
        p.err("\"industry\" is missing (the industry in 5 minutes).")
        ind = {}
    if not _txt(ind.get("name")):
        p.err("industry.name is missing (a short name for the industry, for example \"Road freight\").")
    if not isinstance(ind.get("summary"), dict) or not _txt((ind.get("summary") or {}).get("text")):
        p.err("industry.summary needs {\"text\": ..., \"sourceIds\": [...]}.")
    else:
        check_basis(p, ind["summary"], "The industry summary", sids, used)
    _fact_list(p, ind, "makesMoney", "How it makes money", 2, 5, sids, used)
    vc = _list(p, ind, "valueChain", "Value chain stages", 3, 7)
    seen = set()
    for i, s in enumerate(vc):
        lab = _label("Value chain stage", i, s.get("name") if isinstance(s, dict) else None)
        if not isinstance(s, dict) or not _txt(s.get("name")) or not _txt(s.get("what")):
            p.err(f"{lab} needs \"name\" and \"what\".")
            continue
        if not ITEM_ID.match(str(s.get("id", ""))) or s["id"] in seen:
            p.err(f"{lab} needs a unique lowercase \"id\" such as \"vc{i + 1}\".")
        seen.add(s.get("id"))
        if len(s["name"]) > 28:
            p.warn(f"{lab}: the name is long for the diagram; keep it under 28 characters.")
        check_basis(p, s, lab, sids, used)
    for key, lab, lo, hi, need in (("forces", "Force", 2, 6, ("name", "effect")),
                                   ("regulation", "Regulation", 1, 6, ("name", "what", "forUs")),
                                   ("trends", "Trend", 2, 6, ("name", "what"))):
        items = _list(p, ind, key, f"industry.{key}", lo, hi)
        for i, it in enumerate(items):
            l2 = _label(lab, i, it.get("name") if isinstance(it, dict) else None)
            if not isinstance(it, dict) or not all(_txt(it.get(f)) for f in need):
                p.err(f"{l2} needs " + ", ".join(f"\"{f}\"" for f in need) + ".")
                continue
            check_basis(p, it, l2, sids, used)
            if key == "trends" and it.get("horizon") not in HORIZONS:
                p.err(f"{l2}: horizon must be one of {', '.join(HORIZONS)}.")
            if key == "regulation" and it.get("short") is not None and (not _txt(it.get("short")) or len(it["short"]) > 8):
                p.err(f"{l2}: \"short\" is the badge (an acronym up to 8 characters) or leave it out.")

    # 3. processes
    procs = _list(p, ex, "processes", "Core processes", 3, 6)
    step_ids: set[str] = set()
    pids = set()
    hashes: list[tuple[str, str]] = []
    for i, pr in enumerate(procs):
        lab = _label("Process", i, pr.get("name") if isinstance(pr, dict) else None)
        if not isinstance(pr, dict):
            p.err(f"{lab} must be an object.")
            continue
        pid = pr.get("id")
        if not isinstance(pid, str) or not ITEM_ID.match(pid) or pid in pids:
            p.err(f"{lab} needs a unique lowercase \"id\" such as \"p{i + 1}\".")
        pids.add(pid)
        for f in ("name", "summary", "trigger", "outcome"):
            if not _txt(pr.get(f)):
                p.err(f"{lab} needs \"{f}\".")
        check_basis(p, pr, lab, sids, used)
        lanes = _list(p, pr, "lanes", f"{lab}: lanes", 2, 6)
        lane_ids = []
        for j, ln in enumerate(lanes):
            if not isinstance(ln, dict) or not ITEM_ID.match(str(ln.get("id", ""))) or not _txt(ln.get("name")):
                p.err(f"{lab}: lane {j + 1} needs a lowercase \"id\" and a \"name\" (a role or a system).")
                continue
            if ln["id"] in lane_ids:
                p.err(f"{lab}: lane id \"{ln['id']}\" is used twice.")
            lane_ids.append(ln["id"])
            if len(ln["name"]) > 22:
                p.warn(f"{lab}: lane name \"{ln['name']}\" is long for the diagram; keep it under 22 characters.")
        steps = _list(p, pr, "steps", f"{lab}: steps", 3, 8)
        sseen = set()
        for j, st in enumerate(steps):
            l2 = f"{lab}, step {j + 1}" + (f" ({st.get('name')[:40]})" if isinstance(st, dict) and _txt(st.get("name")) else "")
            if not isinstance(st, dict):
                p.err(f"{l2} must be an object.")
                continue
            sid = st.get("id")
            if not isinstance(sid, str) or not ITEM_ID.match(sid) or sid in sseen:
                p.err(f"{l2} needs a unique lowercase \"id\" such as \"s{j + 1}\".")
            sseen.add(sid)
            step_ids.add(f"{pid}.{sid}")
            if not _txt(st.get("name")):
                p.err(f"{l2} needs a \"name\".")
            elif len(st["name"]) > 44:
                p.err(f"{l2}: the name is too long for the diagram ({len(st['name'])} characters); keep it under 44.")
            if st.get("actor") not in lane_ids:
                p.err(f"{l2}: actor \"{st.get('actor')}\" is not one of this process's lanes ({', '.join(lane_ids)}).")
            for f in ("whatGoesWrong", "whoFeelsIt"):
                if st.get(f) is not None and not _txt(st.get(f)):
                    p.err(f"{l2}: \"{f}\" is text or null.")
            if _txt(st.get("whatGoesWrong")) and not _txt(st.get("whoFeelsIt")):
                p.warn(f"{l2} says what goes wrong but not who feels it.")
            sc = st.get("prototypeScene")
            if sc is not None:
                if not isinstance(sc, str) or not HASH.match(sc):
                    p.err(f"{l2}: prototypeScene must be a deep link like \"#/board?role=dispatcher&scene=today\" or null.")
                else:
                    hashes.append((l2, sc))
            if "sourceIds" in st or "illustrative" in st or "unverified" in st:
                check_basis(p, st, l2, sids, used, required=False)
        if not any(isinstance(st, dict) and _txt(st.get("whatGoesWrong")) for st in steps):
            p.warn(f"{lab}: no step says what goes wrong. The page is built around failure points.")

    # 4. jargon
    jargon = _list(p, ex, "jargon", "Jargon terms", 8, 40)
    if 8 <= len(jargon) < 12:
        p.warn(f"Only {len(jargon)} jargon terms; 15 to 30 makes the decoder and flashcards worth using.")
    terms = set()
    for i, j in enumerate(jargon):
        lab = _label("Jargon", i, j.get("term") if isinstance(j, dict) else None)
        if not isinstance(j, dict):
            p.err(f"{lab} must be an object.")
            continue
        for f in ("term", "plain", "sentence"):
            if not _txt(j.get(f)):
                p.err(f"{lab} needs \"{f}\".")
        t = str(j.get("term", "")).strip().lower()
        if t in terms:
            p.err(f"{lab}: the term appears twice.")
        terms.add(t)
        for f in ("notToConfuse", "pronounce", "tts", "category"):
            if j.get(f) is not None and not _txt(j.get(f)):
                p.err(f"{lab}: \"{f}\" is text or null.")
        if _txt(j.get("term")) and _txt(j.get("sentence")) and j["term"].lower() not in j["sentence"].lower():
            p.warn(f"{lab}: the example sentence does not use the term itself.")
        check_basis(p, j, lab, sids, used)

    # 5. KPIs
    kpis = _list(p, ex, "kpis", "Measures (kpis)", 3, 8)
    for i, k in enumerate(kpis):
        lab = _label("Measure", i, k.get("name") if isinstance(k, dict) else None)
        if not isinstance(k, dict):
            p.err(f"{lab} must be an object.")
            continue
        for f in ("name", "definition", "typicalRange", "howPrototypeMoves"):
            if not _txt(k.get(f)):
                p.err(f"{lab} needs \"{f}\".")
        rs = k.get("rangeSource")
        illus = k.get("illustrative") is True
        if rs is not None:
            if rs not in sids:
                p.err(f"{lab}: rangeSource {rs} is not in sources.")
            else:
                used.add(rs)
        if rs is None and not illus:
            p.err(f"{lab}: the typical range has no rangeSource. Cite one, or set \"illustrative\": true.")
        if k.get("better") not in (None, "higher", "lower"):
            p.err(f"{lab}: better must be \"higher\" or \"lower\".")
        g = k.get("gauge")
        if g is not None:
            ok = isinstance(g, dict) and all(isinstance(g.get(x), (int, float)) for x in ("min", "max", "low", "high"))
            if not ok or not (g["min"] <= g["low"] <= g["high"] <= g["max"]) or g["min"] == g["max"]:
                p.err(f"{lab}: gauge needs numbers with min <= low <= high <= max (and min below max).")
        sc = k.get("scene")
        if sc is not None:
            if not isinstance(sc, str) or not HASH.match(sc):
                p.err(f"{lab}: scene must be a deep link or null.")
            else:
                hashes.append((lab, sc))
        if "sourceIds" in k:
            check_basis(p, k, lab, sids, used, required=False)

    # 6. their world
    tw = ex.get("theirWorld")
    if not isinstance(tw, dict):
        p.err("\"theirWorld\" is missing.")
        tw = {}
    _fact_list(p, tw, "facts", "Their world fact", 1, 10, sids, used, need_date=True)
    _fact_list(p, tw, "strategySignals", "Strategy signal", 1, 6, sids, used, hard_lo=False)
    systems = _list(p, tw, "systems", "Systems", 0, 8)
    for i, s in enumerate(systems):
        lab = _label("System", i, s.get("name") if isinstance(s, dict) else None)
        if not isinstance(s, dict) or not _txt(s.get("name")) or not _txt(s.get("role")):
            p.err(f"{lab} needs \"name\" and \"role\".")
            continue
        if s.get("direction") not in DIRECTIONS:
            p.err(f"{lab}: direction must be one of {', '.join(DIRECTIONS)} (as seen from the new app).")
        check_basis(p, s, lab, sids, used)
    news = _list(p, tw, "news", "News items", 0, 10)
    if not news:
        p.warn("theirWorld.news is empty. Recent dated news makes the presenter sound current.")
    for i, n in enumerate(news):
        lab = _label("News", i, n.get("headline") if isinstance(n, dict) else None)
        if not isinstance(n, dict) or not _txt(n.get("headline")) or not _txt(n.get("whyItMatters")):
            p.err(f"{lab} needs \"headline\" and \"whyItMatters\".")
            continue
        if not valid_date(n.get("date")):
            p.err(f"{lab} needs a \"date\" (YYYY-MM-DD, YYYY-MM or YYYY).")
        check_basis(p, n, lab, sids, used)

    # 7. insider
    ins = ex.get("insider")
    if not isinstance(ins, dict):
        p.err("\"insider\" is missing (use, avoid, askThem).")
        ins = {}
    for key, lab, lo, need in (("use", "Phrase to use", 3, ("say", "why")),
                               ("avoid", "Phrase to avoid", 2, ("say", "instead", "why")),
                               ("askThem", "Question to ask them", 3, ("q", "why"))):
        items = _list(p, ins, key, f"insider.{key}", lo, 8)
        for i, it in enumerate(items):
            if not isinstance(it, dict) or not all(_txt(it.get(f)) for f in need):
                p.err(f"{_label(lab, i)} needs " + ", ".join(f"\"{f}\"" for f in need) + ".")

    # 8. bridge
    bridge = _list(p, ex, "bridge", "Demo bridge rows", 0, 10)
    for i, b in enumerate(bridge):
        lab = _label("Demo bridge row", i, b.get("pain") if isinstance(b, dict) else None)
        if not isinstance(b, dict) or not all(_txt(b.get(f)) for f in ("pain", "processStep", "scene", "say")):
            p.err(f"{lab} needs \"pain\", \"processStep\", \"scene\" and \"say\".")
            continue
        if b["processStep"] not in step_ids:
            p.err(f"{lab}: processStep \"{b['processStep']}\" is not a step (use \"<process id>.<step id>\", "
                  f"for example \"p1.s3\").")
        if not HASH.match(b["scene"]):
            p.err(f"{lab}: scene must be a deep link like \"#/board?role=dispatcher&scene=today\".")
        else:
            hashes.append((lab, b["scene"]))

    # 9. tough questions
    tough = _list(p, ex, "tough", "Tough questions", 4, 14)
    for i, t in enumerate(tough):
        if not isinstance(t, dict) or not _txt(t.get("q")) or not _txt(t.get("a")):
            p.err(f"{_label('Tough question', i)} needs \"q\" and \"a\".")
        elif "sourceIds" in t:
            check_basis(p, t, _label("Tough question", i), sids, used, required=False)

    # 10. quiz
    quiz = _list(p, ex, "quiz", "Quiz questions", 10, 15)
    for i, q in enumerate(quiz):
        lab = _label("Quiz question", i, q.get("q") if isinstance(q, dict) else None)
        if not isinstance(q, dict) or not _txt(q.get("q")) or not _txt(q.get("why")):
            p.err(f"{lab} needs \"q\" and \"why\" (the explanation shown after answering).")
            continue
        opts = q.get("options")
        if not isinstance(opts, list) or not (3 <= len(opts) <= 5) or not all(_txt(o) for o in opts):
            p.err(f"{lab} needs 3 to 5 \"options\", each a short text.")
            continue
        if len({o.strip().lower() for o in opts}) != len(opts):
            p.err(f"{lab}: two options are the same.")
        a = q.get("answer")
        if isinstance(a, bool) or not (isinstance(a, int) and 0 <= a < len(opts)) and not (isinstance(a, str) and a in opts):
            p.err(f"{lab}: answer must be the exact text of one option (or its 0-based position); got {a!r}.")

    # 11. cheat sheet
    cs = ex.get("cheatSheet")
    if not isinstance(cs, dict):
        p.err("\"cheatSheet\" is missing.")
        cs = {}
    for f in ("headline", "openWith"):
        if not _txt(cs.get(f)):
            p.err(f"cheatSheet.{f} is missing.")
    for key, lo, hi in (("remember", 2, 4), ("ask", 1, 4), ("avoid", 1, 4)):
        items = _list(p, cs, key, f"cheatSheet.{key}", lo, hi)
        for it in items:
            if not _txt(it):
                p.err(f"cheatSheet.{key} items are short texts.")
            elif len(it) > 150:
                p.warn(f"cheatSheet.{key}: \"{it[:40]}...\" is long for a one-page sheet (keep under 150 characters).")
    nums = _list(p, cs, "numbers", "cheatSheet.numbers", 0, 6)
    for i, n in enumerate(nums):
        lab = _label("Cheat sheet number", i, n.get("label") if isinstance(n, dict) else None)
        if not isinstance(n, dict) or not _txt(n.get("label")) or not _txt(n.get("value")):
            p.err(f"{lab} needs \"label\" and \"value\".")
            continue
        check_basis(p, n, lab, sids, used)
    words = _list(p, cs, "words", "cheatSheet.words", 4, 12)
    for w in words:
        if not isinstance(w, str) or w.strip().lower() not in terms:
            p.err(f"cheatSheet.words: \"{w}\" is not a jargon term (use the exact term).")

    # anything a researcher flagged and nobody resolved
    def flagged(o, path):
        if isinstance(o, dict):
            if "unverified" in o:
                p.err(f"{path or 'An item'} is still flagged unverified. Find a public source for it, or replace the "
                      f"flag with \"illustrative\": true and a short \"note\".")
            for k, v in o.items():
                flagged(v, f"{path}.{k}" if path else k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                flagged(v, f"{path}[{i}]")
    flagged(ex, "")

    # stats and unused sources
    facts = 0
    sourced = 0

    def count(o):
        nonlocal facts, sourced
        if isinstance(o, dict):
            if "sourceIds" in o or "illustrative" in o or "rangeSource" in o:
                facts += 1
                if o.get("sourceIds") or o.get("rangeSource"):
                    sourced += 1
            for v in o.values():
                count(v)
        elif isinstance(o, list):
            for v in o:
                count(v)
    count({k: v for k, v in ex.items() if k != "sources"})
    stats.update({"facts": facts, "sourced": sourced, "hashes": hashes, "usedSources": sorted(used),
                  "unusedSources": sorted(sids - used, key=lambda s: int(s[1:]))})
    for s in stats["unusedSources"]:
        p.warn(f"Source {s} is listed but nothing cites it.")
    return p, stats


def text_problems(text: str, names: list[str], label: str) -> list[str]:
    """Dashes, private names and contact details in any text we wrote."""
    out = []
    d = DASHES.findall(text) + ESCAPED_DASHES.findall(text)
    if d:
        out.append(f"{label}: {len(d)} em or en dash(es). Use a comma, a colon or \"to\" instead.")
    hit = find_names(text, names)
    if hit:
        out.append(f"{label}: names of real people from the inputs appear ({', '.join(hit[:5])}). Use their role.")
    mails = [m.rstrip(".") for m in EMAIL.findall(text) if not m.lower().endswith((".png", ".jpg"))]
    if mails:
        out.append(f"{label}: contact details (email addresses) appear: {', '.join(sorted(set(mails))[:3])}.")
    phones = PHONE.findall(text)
    if phones:
        out.append(f"{label}: what look like phone numbers appear: {', '.join(sorted(set(phones))[:3])}.")
    return out


# ------------------------------------------------------------------ the prototype's scenes

DUMP = """<script>
(function(){var M='@@DCEX'+'PERT@@',t0=Date.now();
function out(o){var p=document.createElement('pre');p.textContent=M+JSON.stringify(o)+M;(document.body||document.documentElement).appendChild(p);}
function tick(){var D=window.DEMO;
if(D&&D.ready){try{out({ok:true,scenes:(D.scenes||[]).map(function(s){return {id:s.id,title:s.title,hash:s.hash,role:s.role};}),screens:D.screens||[],roles:(D.roles||[]).map(function(r){return {id:r.id,name:r.name};})});}catch(e){out({ok:false,reason:'unreadable'});}return;}
if(Date.now()-t0>9000){out({ok:false,reason:D?'not-ready':'no-demo'});return;}
setTimeout(tick,60);}
if(document.readyState==='complete'){tick();}else{addEventListener('load',tick);}
})();
</script>"""

DEMO_REASONS = {
    "no-demo": "the prototype has no window.DEMO",
    "not-ready": "the prototype never finished loading (DEMO.ready stayed false)",
    "unreadable": "the prototype's scenes could not be read",
}


def prototype_file(root: Path, project: dict) -> Path:
    from common import dcstate  # noqa: WPS433 (the _tools folder is on sys.path)
    name = (project.get("prototype") or {}).get("file") or dcstate.deliverable_name(project, "prototype")
    return Path(root) / name


def read_scenes(proto: Path) -> tuple[dict | None, str]:
    """window.DEMO scenes from a throwaway copy of the prototype, read with common.browser.dump_dom."""
    from common import browser
    if not browser.find_browser():
        return None, "no Chrome or Edge was found on this computer"
    src = proto.read_text(encoding="utf-8", errors="replace")
    cut = src.lower().rfind("</body>")
    doc = src[:cut] + DUMP + src[cut:] if cut >= 0 else src + DUMP
    with tempfile.TemporaryDirectory(prefix="dc-expert-", ignore_cleanup_errors=True) as tmp:
        page = Path(tmp) / "prototype-probe.html"
        page.write_text(doc, encoding="utf-8")
        try:
            dom = browser.dump_dom(browser.file_url(page, "#/"), budget_ms=11000)
        except Exception as e:  # reported to the caller, never hidden
            return None, f"the browser could not open the prototype ({e})"
    m = re.search(r"@@DCEXPERT@@(.*?)@@DCEXPERT@@", dom, re.S)
    if not m:
        return None, "the prototype did not report its scenes"
    try:
        data = json.loads(html.unescape(m.group(1)))
    except json.JSONDecodeError:
        return None, DEMO_REASONS["unreadable"]
    if not data.get("ok"):
        return None, DEMO_REASONS.get(data.get("reason"), "the prototype could not be read")
    return data, ""


def reqs_scene_hashes(root: Path) -> list[str]:
    p = Path(root) / "02_Requirements" / "reqs.json"
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return []
    return [r["scene"] for r in data.get("requirements", []) if isinstance(r, dict) and r.get("scene")]
