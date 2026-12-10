"""The research board: the one writer of 01_Research/board.jsonl, and its collation.

Usage, from the project root:
  python _tools/research/board.py                          collate board.jsonl into board.json and research.md
  python _tools/research/board.py --append-file 01_Research/inbox/industry.jsonl
  python _tools/research/board.py --append '{"lens": "industry", "kind": "fact", ...}'
  python _tools/research/board.py --status customer,users,industry running
  python _tools/research/board.py --status peers done --note "Few public sources for this niche"
  python _tools/research/board.py --category "dispatch boards for freight operators"
  python _tools/research/board.py --import-palette        measured colours onto the board (brand lens)
  python _tools/research/board.py --drop "carriers earn per consignment"   take a wrong finding off
  python _tools/research/board.py --sources                numbered sources, to cite in research-notes.md
  python _tools/research/board.py --previews               ASCII sketches for the research checkpoint
  python _tools/research/board.py --expert-seed            01_Research/expert-seed.json for the Instant Expert
  python _tools/research/board.py --json                   a machine-readable summary on stdout

01_Research/board.jsonl holds one JSON object per line (docs/DESIGN.md section 16.1):
  {ts, lens, kind, title, detail, sourceId, confidence}
  lens        inputs | customer | users | industry | processes | peers | technology | ux | brand
  kind        source | fact | quote | term | process | kpi | colour | persona | question | theme
  sourceId    null, or the id of a source line ("S3"); a source line carries its own id
  confidence  high | medium | low
Optional: date (a source's publication date, YYYY-MM-DD, YYYY-MM or YYYY), publisher (a source's
organisation) and data (a small object of kind-specific detail, for the Instant Expert).
A source line's title is the source's title and its detail the url (or, for the customer's
own files, the project-relative path). Every append is validated: bad lines are skipped with a
note, local source ids ("L1") are renumbered to board ids ("S12"), a url already on the board
keeps its first id, and exact repeats are dropped, so appending the same file twice is harmless.

Collation writes 01_Research/board.json (lens coverage, counts, themes, the latest lines, terms,
processes, palette, questions and short insight lines for the progress band) and rebuilds
01_Research/research.md (sectioned by lens, every finding with its numbered source and date).
The hand-written parts of research.md ("In short", "What this means for the prototype" and extra
"Gaps") come from 01_Research/research-notes.md, which only Claude writes; board.py never does.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True                                  # keep _tools free of __pycache__

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import time  # noqa: E402
from collections import Counter  # noqa: E402
from datetime import datetime  # noqa: E402
from pathlib import Path  # noqa: E402
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

SCHEMA = 1
RESEARCH_DIR = "01_Research"
BOARD_JSONL = "board.jsonl"
BOARD_JSON = "board.json"
STATE_JSON = "board-state.json"
NOTES_MD = "research-notes.md"
RESEARCH_MD = "research.md"
SEED_JSON = "expert-seed.json"
LOCK = ".board.lock"

# The nine lenses, in board order: the customer's own files first, then DESIGN 16.1 (1) to (8).
LENSES = [
    {"id": "inputs", "label": "Their files", "heading": "From the customer's files", "minimum": 1,
     "prefix": "From their files"},
    {"id": "customer", "label": "The customer", "heading": "The customer", "minimum": 5,
     "prefix": "The customer"},
    {"id": "users", "label": "Their users", "heading": "Their customers and users", "minimum": 5,
     "prefix": "Their users"},
    {"id": "industry", "label": "The industry", "heading": "The industry", "minimum": 5,
     "prefix": "Industry"},
    {"id": "processes", "label": "Processes", "heading": "Core processes and where they fail", "minimum": 5,
     "prefix": "Process"},
    {"id": "peers", "label": "Peers", "heading": "Peers and alternatives", "minimum": 5,
     "prefix": "Peers"},
    {"id": "technology", "label": "Technology", "heading": "Technology landscape", "minimum": 5,
     "prefix": "Technology"},
    {"id": "ux", "label": "Best UX", "heading": "What good looks like for {category}", "minimum": 5,
     "prefix": "Good UX"},
    {"id": "brand", "label": "Brand", "heading": "Brand and accessibility", "minimum": 5,
     "prefix": "Brand"},
]
LENS_IDS = [x["id"] for x in LENSES]
LENS_BY_ID = {x["id"]: x for x in LENSES}
WEB_LENSES = [x for x in LENS_IDS if x != "inputs"]
KINDS = ("source", "fact", "quote", "term", "process", "kpi", "colour", "persona", "question", "theme")
CONFIDENCE = ("high", "medium", "low")
STATUSES = ("waiting", "running", "done")

LENS_ALIASES = {
    "input": "inputs", "files": "inputs", "their files": "inputs", "the customer's files": "inputs",
    "customer files": "inputs", "the customer": "customer", "company": "customer",
    "user": "users", "customers": "users", "their users": "users", "customers and users": "users",
    "their customers and users": "users", "personas": "users",
    "the industry": "industry", "economics": "industry", "regulation": "industry", "jargon": "industry",
    "kpis": "industry", "world": "customer",
    "process": "processes", "core processes": "processes",
    "peer": "peers", "competitors": "peers", "alternatives": "peers", "peers and alternatives": "peers",
    "tech": "technology", "systems": "technology", "technology landscape": "technology",
    "best ux": "ux", "best in class ux": "ux", "design": "ux", "best-practice ux": "ux",
    "brand and accessibility": "brand", "accessibility": "brand", "palette": "brand",
}
KIND_ALIASES = {
    "sources": "source", "finding": "fact", "facts": "fact", "quotes": "quote", "word": "term",
    "jargon": "term", "terms": "term", "processes": "process", "measure": "kpi", "metric": "kpi",
    "kpis": "kpi", "color": "colour", "colours": "colour", "colors": "colour", "role": "persona",
    "personas": "persona", "questions": "question", "openquestion": "question", "themes": "theme",
}
KIND_LABEL = {"quote": "They say", "persona": "Who", "process": "Process", "colour": "Colour",
              "term": "Term", "kpi": "Measure", "question": "Question", "theme": "Theme"}

TITLE_MAX = 300
DETAIL_MAX = 1200
DATA_MAX = 4000
INSIGHT_MAX = 90
LATEST_N = 12
THEMES_MAX = 8

DASH_RANGE = re.compile(r"(?<=\d)\s*[\u2012\u2013\u2014\u2015\u2212]\s*(?=\d)")
DASH_SPACED = re.compile(r"\s+[\u2012\u2013\u2014\u2015]\s+")
DASH_ANY = re.compile("[\u2012\u2013\u2014\u2015\u2212]")
DASH_ENTITY = re.compile(r"&(?:mdash|ndash|#8211|#8212|#x2013|#x2014);", re.I)
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<![\w/.-])(?:\+?61[\s-]?|0)[2-478](?:[\s-]?\d){8}(?![\w/-])|(?<!\d)1[38]00(?:[\s-]?\d){6}(?!\d)")
URL = re.compile(r"^https?://[^\s/$.?#][^\s]*$", re.I)
HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")
DATE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$")
SID = re.compile(r"^S(\d+)$")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]

STOP = set("""a an the and or but if then than of to in on at by for from with without into onto over under
about across after before between during through per via as is are was were be been being am it its it's
this that these those there their they them we our you your he she his her not no nor so too very can
could should would may might must will shall do does did done have has had having also just only more most
much many some any each every other such own same both all few one two three new old use used uses using
make makes made need needs get gets got like well what which who whom whose when where why how up down
out off again further once here per cent percent etc eg ie vs into upon while because whether within
around among amongst often usually typically generally include includes including based""".split())


# --------------------------------------------------------------------------- small helpers

def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def undash(s: str) -> str:
    s = DASH_ENTITY.sub("-", s)
    s = DASH_RANGE.sub(" to ", s)
    s = DASH_SPACED.sub(", ", s)
    return DASH_ANY.sub("-", s)


def tidy(s, limit: int) -> tuple[str, bool]:
    """One line of plain text, no em or en dashes; cut at a word boundary past `limit`."""
    s = CONTROL.sub(" ", undash(str(s)))
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"^[-,;:]+\s+", "", s)                         # a dash left at the start by undash
    if len(s) <= limit:
        return s, False
    cut = s[:limit].rsplit(" ", 1)[0].rstrip(",;:")
    return cut, True


def deep_tidy(o, depth: int = 0):
    if depth > 6:
        return None
    if isinstance(o, str):
        return tidy(o, DETAIL_MAX)[0]
    if isinstance(o, list):
        return [deep_tidy(v, depth + 1) for v in o[:40]]
    if isinstance(o, dict):
        return {str(k)[:40]: deep_tidy(v, depth + 1) for k, v in list(o.items())[:40]}
    if isinstance(o, (int, float, bool)) or o is None:
        return o
    return str(o)


def fmt_date(d: str | None) -> str:
    """'2026-07-01' -> '01 July 2026'; '2026-07' -> 'July 2026'; '2026' -> '2026'."""
    if not d:
        return ""
    m = DATE.match(str(d)[:10])
    if not m:
        return ""
    y, mo, da = m.group(1), m.group(2), m.group(3)
    try:
        if da:
            return f"{int(da):02d} {MONTHS[int(mo) - 1]} {y}"
        if mo:
            return f"{MONTHS[int(mo) - 1]} {y}"
    except (ValueError, IndexError):
        return ""
    return y


def valid_date(d) -> bool:
    if not isinstance(d, str):
        return False
    m = DATE.match(d)
    if not m:
        return False
    try:
        if m.group(3):
            datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        elif m.group(2):
            return 1 <= int(m.group(2)) <= 12
    except ValueError:
        return False
    return True


def valid_ts(ts) -> bool:
    if not isinstance(ts, str) or len(ts) < 16 or "T" not in ts:
        return False
    try:
        datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def source_key(detail: str) -> str:
    """Identity of a source: its url without scheme case, www., fragment, tracking or trailing /."""
    d = detail.strip()
    if URL.match(d):
        p = urlsplit(d)
        host = p.netloc.lower()
        host = host[4:] if host.startswith("www.") else host
        q = urlencode([(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith("utm_")])
        return urlunsplit(("http", host, p.path.rstrip("/") or "/", q, ""))
    return "file:" + d.replace("\\", "/").lower().strip("/")


def is_file_ref(d: str) -> bool:
    d = d.replace("\\", "/").strip()
    return bool(d) and not URL.match(d) and not re.match(r"^([A-Za-z]:|/)", d) and ".." not in d.split("/") \
        and not re.search(r"[<>|?*\x00]", d)


def sid_num(sid) -> int:
    m = SID.match(sid or "")
    return int(m.group(1)) if m else 0


def research_dir(root: Path) -> Path:
    return Path(root) / RESEARCH_DIR


def atomic_write(path: Path, text: str) -> None:
    """Temp file then replace; retried briefly because a reader (the mod) may hold the file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    for i in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.05 * (i + 1))
    os.replace(tmp, path)


class Lock:
    """One writer: a lock file beside the board, waited on for up to 20 seconds."""

    def __init__(self, res: Path):
        self.path = res / LOCK
        self.fd = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.time() + 20
        while True:
            try:
                self.fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(self.fd, str(os.getpid()).encode())
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > 60:
                        self.path.unlink()
                        continue
                except OSError:
                    pass
                if time.time() > deadline:
                    raise SystemExit("The research board is busy (another update is running). Try again.")
                time.sleep(0.05)

    def __exit__(self, *exc):
        try:
            os.close(self.fd)
        finally:
            try:
                self.path.unlink()
            except OSError:
                pass


def private_names(root: Path) -> list[re.Pattern]:
    f = Path(root) / dcstate.STATE_DIR / "private-names.txt"
    if not f.is_file():
        return []
    try:
        names = [n.strip() for n in f.read_text(encoding="utf-8").splitlines() if len(n.strip()) >= 2]
    except OSError:
        return []
    return [re.compile(rf"(?<!\w){re.escape(n)}(?!\w)", re.I) for n in names]


def load_project(root: Path) -> dict:
    try:
        return dcstate.normalise(dcstate.load(root))
    except (OSError, ValueError):
        return {"consents": {}, "customer": "", "project": ""}


def read_state(res: Path) -> dict:
    try:
        s = json.loads((res / STATE_JSON).read_text(encoding="utf-8"))
        if isinstance(s, dict):
            s.setdefault("lenses", {})
            return s
    except (OSError, ValueError):
        pass
    return {"lenses": {}, "category": None}


def write_state(res: Path, state: dict) -> None:
    atomic_write(res / STATE_JSON, json.dumps(state, indent=2, ensure_ascii=False) + "\n")


def sha12(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()[:12]


# --------------------------------------------------------------------------- reading and validating

def parse_items(text: str, label: str) -> tuple[list[tuple[str, object]], list[str]]:
    """(where, object) pairs from a JSON array, one object, JSON lines, or the ```json blocks of an agent's reply."""
    notes: list[str] = []
    text = text.lstrip("\ufeff").strip()
    blocks = re.findall(r"```[A-Za-z]*[ \t]*\r?\n(.*?)```", text, re.S)
    chunks = [b.strip() for b in blocks] if blocks else [text]
    items: list[tuple[str, object]] = []
    for c, chunk in enumerate(chunks, 1):
        where = f"block {c} " if len(chunks) > 1 else ""
        if not chunk:
            continue
        try:
            o = json.loads(chunk)
            if isinstance(o, dict) and isinstance(o.get("lines"), list):
                o = o["lines"]
            if isinstance(o, list):
                items += [(f"{where}item {i}", x) for i, x in enumerate(o, 1)]
            elif isinstance(o, dict):
                items.append((f"{where}item 1", o))
            else:
                notes.append(f"{label} {where}: skipped, expected JSON objects")
            continue
        except ValueError:
            pass
        for i, line in enumerate(chunk.splitlines(), 1):
            st = line.strip().rstrip(",")
            if not st or st in ("[", "]") or st.startswith("//"):
                continue
            try:
                items.append((f"{where}line {i}", json.loads(st)))
            except ValueError:
                notes.append(f"{label} {where}line {i}: skipped, not valid JSON")
    if not items and not notes:
        notes.append(f"{label}: nothing to add")
    return items, notes


def normalise(raw, where: str, default_lens: str | None, names: list[re.Pattern]) -> tuple[dict | None, list[str]]:
    """A clean board line, or None and why. Never raises on bad input."""
    notes: list[str] = []
    if not isinstance(raw, dict):
        return None, [f"{where}: skipped, not a JSON object"]
    lens = str(raw.get("lens") or default_lens or "").strip().lower()
    lens = LENS_ALIASES.get(lens, lens)
    if lens not in LENS_BY_ID:
        return None, [f"{where}: skipped, unknown lens '{tidy(lens, 30)[0]}'"]
    kind = re.sub(r"[\s_-]", "", str(raw.get("kind") or "").strip().lower())
    kind = KIND_ALIASES.get(kind, kind)
    if kind not in KINDS:
        return None, [f"{where}: skipped, unknown kind '{tidy(raw.get('kind') or '', 30)[0]}'"]
    title, cut = tidy(raw.get("title") or "", TITLE_MAX)
    if not title:
        return None, [f"{where}: skipped, no title"]
    if cut:
        notes.append(f"{where}: title shortened to {TITLE_MAX} characters")
    detail, cut = tidy(raw.get("detail") if raw.get("detail") is not None else "", DETAIL_MAX)
    if cut:
        notes.append(f"{where}: detail shortened to {DETAIL_MAX} characters")
    conf = str(raw.get("confidence") or "medium").strip().lower()
    if conf not in CONFIDENCE:
        notes.append(f"{where}: confidence '{tidy(conf, 20)[0]}' read as medium")
        conf = "medium"
    sid = raw.get("sourceId")
    if sid is None and isinstance(raw.get("sourceIds"), list) and raw["sourceIds"]:
        sid = raw["sourceIds"][0]
    sid = None if sid in (None, "", "null") else str(sid).strip()
    ts = raw.get("ts") if valid_ts(raw.get("ts")) else now_iso()
    line = {"ts": ts, "lens": lens, "kind": kind, "title": title, "detail": detail,
            "sourceId": sid, "confidence": conf}
    if raw.get("date") not in (None, ""):
        d = str(raw["date"]).strip()[:10]
        if valid_date(d):
            line["date"] = d
        else:
            notes.append(f"{where}: date '{tidy(d, 20)[0]}' dropped, use YYYY-MM-DD, YYYY-MM or YYYY")
    if raw.get("publisher") not in (None, ""):
        line["publisher"] = tidy(raw["publisher"], 120)[0]
    if raw.get("data") is not None:
        if isinstance(raw["data"], dict):
            data = deep_tidy(raw["data"])
            if len(json.dumps(data, ensure_ascii=False)) <= DATA_MAX:
                line["data"] = data
            else:
                notes.append(f"{where}: data dropped, larger than {DATA_MAX} characters")
        else:
            notes.append(f"{where}: data dropped, it must be an object")
    if kind == "source":
        if URL.match(detail):
            pass
        elif is_file_ref(detail) and (lens == "inputs" or re.match(r"^0\d_", detail)):
            line["detail"] = detail.replace("\\", "/")
        else:
            return None, [f"{where}: skipped, a source needs its url (or, for the customer's files, the file path) as detail"]
    blob = " ".join([title, detail, json.dumps(line.get("data") or {}, ensure_ascii=False),
                     line.get("publisher", "")])
    if kind != "source" and EMAIL.search(blob):
        return None, [f"{where}: skipped, it holds an email address (no contact details on the board)"]
    if PHONE.search(blob if kind != "source" else title):
        return None, [f"{where}: skipped, it holds a phone number (no contact details on the board)"]
    for pat in names:
        if pat.search(blob):
            return None, [f"{where}: skipped, it names a person from the customer's files (describe people by role)"]
    return line, notes


def check_stored(raw) -> dict | None:
    """A line already on the board: trusted shape, re-checked cheaply."""
    if not isinstance(raw, dict):
        return None
    if raw.get("lens") not in LENS_BY_ID or raw.get("kind") not in KINDS:
        return None
    if not isinstance(raw.get("title"), str) or not raw["title"].strip():
        return None
    out = {"ts": raw.get("ts") if isinstance(raw.get("ts"), str) else "", "lens": raw["lens"], "kind": raw["kind"],
           "title": raw["title"], "detail": raw.get("detail") if isinstance(raw.get("detail"), str) else "",
           "sourceId": raw.get("sourceId") if isinstance(raw.get("sourceId"), str) else None,
           "confidence": raw.get("confidence") if raw.get("confidence") in CONFIDENCE else "medium"}
    for k in ("date", "publisher"):
        if isinstance(raw.get(k), str):
            out[k] = raw[k]
    if isinstance(raw.get("data"), dict):
        out["data"] = raw["data"]
    if out["kind"] == "source" and not SID.match(out["sourceId"] or ""):
        return None
    return out


def read_board(res: Path) -> tuple[list[dict], list[str], bytes]:
    path = res / BOARD_JSONL
    try:
        data = path.read_bytes()
    except OSError:
        return [], [], b""
    lines, notes = [], []
    for i, raw in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
        s = raw.strip()
        if not s:
            continue
        try:
            o = json.loads(s)
        except ValueError:
            notes.append(f"board.jsonl line {i}: skipped, not valid JSON")
            continue
        line = check_stored(o)
        if line is None:
            notes.append(f"board.jsonl line {i}: skipped, not a board line (lens, kind and title are needed)")
            continue
        lines.append(line)
    return lines, notes, data


# --------------------------------------------------------------------------- appending (the one writer)

def append(root: Path, items: list, default_lens: str | None, label: str) -> dict:
    res = research_dir(root)
    names = private_names(root)
    report = {"added": 0, "sources": 0, "duplicates": 0, "skipped": 0, "notes": [], "lenses": Counter()}
    with Lock(res):
        existing, _, _ = read_board(res)
        by_key, known, top = {}, set(), 0
        for ln in existing:
            if ln["kind"] == "source":
                by_key.setdefault(source_key(ln["detail"]), ln["sourceId"])
                known.add(ln["sourceId"])
                top = max(top, sid_num(ln["sourceId"]))
        seen = {(ln["lens"], ln["kind"], ln["title"].lower(), ln["detail"].lower()) for ln in existing}
        local: dict[str, str] = {}
        out: list[dict] = []
        cleaned = []
        for i, item in enumerate(items, 1):
            where, raw = item if isinstance(item, tuple) else (f"item {i}", item)
            line, notes = normalise(raw, f"{label} {where}", default_lens, names)
            report["notes"] += notes
            if line is None:
                report["skipped"] += 1
                continue
            cleaned.append((i, where, line))
        for i, where, line in cleaned:                     # sources first, so facts can point at them
            if line["kind"] != "source":
                continue
            lid = line["sourceId"] or f"#{i}"
            key = source_key(line["detail"])
            if key in by_key:
                local[lid] = by_key[key]
                report["duplicates"] += 1
                continue
            top += 1
            gid = f"S{top}"
            local[lid] = gid
            by_key[key] = gid
            known.add(gid)
            line["sourceId"] = gid
            out.append(line)
            report["sources"] += 1
            report["lenses"][line["lens"]] += 1
        for i, where, line in cleaned:
            if line["kind"] == "source":
                continue
            sid = line["sourceId"]
            if sid is not None:
                if sid in local:
                    line["sourceId"] = local[sid]
                elif sid not in known:
                    report["notes"].append(f"{label} {where}: source '{tidy(sid, 20)[0]}' is not on the board; "
                                           "kept without a source, confidence low")
                    line["sourceId"] = None
                    line["confidence"] = "low"
            sig = (line["lens"], line["kind"], line["title"].lower(), line["detail"].lower())
            if sig in seen:
                report["duplicates"] += 1
                continue
            seen.add(sig)
            out.append(line)
            report["lenses"][line["lens"]] += 1
        if out:
            path = res / BOARD_JSONL
            text = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out)
            prefix = b""
            try:
                with open(path, "rb") as f:
                    f.seek(0, os.SEEK_END)
                    if f.tell():
                        f.seek(-1, os.SEEK_END)
                        prefix = b"" if f.read(1) == b"\n" else b"\n"
            except OSError:
                pass
            with open(path, "ab") as f:                    # one write: a reader never sees half a batch
                f.write(prefix + text.encode("utf-8"))
        report["added"] = len(out)
    return report


def drop(root: Path, text: str, limit: int = 8) -> tuple[list[dict], str | None]:
    """Take lines off the board: a source by its id ("S12"), anything else by words in its title.
    Refuses when more than `limit` lines match, so a vague phrase never empties a lens."""
    res = research_dir(root)
    want = text.strip().lower()
    if len(want) < 3 and not SID.match(text.strip()):
        return [], "Give at least three characters of the title, or a source id such as S12."
    with Lock(res):
        path = res / BOARD_JSONL
        try:
            raw_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return [], "The research board is empty."
        keep, gone = [], []
        for raw in raw_lines:
            try:
                o = json.loads(raw)
            except ValueError:
                keep.append(raw)
                continue
            ln = check_stored(o)
            hit = ln is not None and ((ln["kind"] == "source" and (ln["sourceId"] or "").lower() == want)
                                      or (ln["kind"] != "source" and want in ln["title"].lower()))
            (gone if hit else keep).append(o if hit else raw)
        if not gone:
            return [], f"Nothing on the board matches '{text}'."
        if len(gone) > limit:
            return [], f"{len(gone)} lines match '{text}'; use more of the title so fewer lines match."
        atomic_write(path, "".join(x + "\n" for x in keep))
    try:
        dcstate.log(root, f"research board: took off {len(gone)} line(s) matching '{tidy(text, 60)[0]}'")
    except OSError:
        pass
    return gone, None


def import_palette(root: Path) -> list[dict]:
    """Board lines for the measured colours, so the board shows the palette that contrast.py wrote."""
    res = research_dir(root)
    items: list[dict] = []
    roles = (("accent", "Accent fill", "buttons, the active tab and highlights, about 5% of the screen"),
             ("accentText", "Coloured text", "links and coloured text"),
             ("accentUi", "UI colour", "borders, focus rings and icons"),
             ("ink", "Body text", "text"))
    try:
        pal = json.loads((res / "palette.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pal = None
    sc = None
    try:
        sc = json.loads((res / "site-colours.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    src_url = sc.get("url") if isinstance(sc, dict) and isinstance(sc.get("url"), str) and URL.match(sc["url"]) else None
    measured = (sc or {}).get("measuredOn") if isinstance(sc, dict) else None
    if src_url:
        items.append({"lens": "brand", "kind": "source", "sourceId": "L1",
                      "title": f"Colours measured on the customer's home page{(', ' + measured) if measured else ''}",
                      "detail": src_url, "confidence": "high"})
    if isinstance(pal, dict):
        by = {c.get("pair"): c for c in pal.get("contrast") or [] if isinstance(c, dict)}
        pairs = {"accent": "onAccent on accent", "accentText": "accentText on surface",
                 "accentUi": "accentUi on surface", "ink": "ink on surface", "onAccent": "onAccent on accent"}
        for key, name, use in roles:
            h = pal.get(key)
            if not (isinstance(h, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", h)):
                continue
            c = by.get(pairs[key]) or {}
            ratio = f", {c['ratio']}:1 measured" if isinstance(c.get("ratio"), (int, float)) else ""
            items.append({"lens": "brand", "kind": "colour", "title": f"{name} {h.upper()}",
                          "detail": f"Used for {use}{ratio}. {'Neutral palette' if pal.get('neutral') else 'Customer-inspired, measured from their site'}.",
                          "sourceId": "L1" if src_url and not pal.get("neutral") else None, "confidence": "high"})
    elif isinstance(sc, dict):
        for h in (sc.get("candidates") or [])[:3]:
            if isinstance(h, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", h):
                items.append({"lens": "brand", "kind": "colour", "title": f"Brand candidate {h.upper()}",
                              "detail": "Measured on their home page; not yet checked for contrast.",
                              "sourceId": "L1" if src_url else None, "confidence": "medium"})
    return items


# --------------------------------------------------------------------------- collation

def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", text.lower())


def stem(w: str) -> str:
    if w.endswith("'s"):
        w = w[:-2]
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 5 and w.endswith("sses"):
        return w[:-2]
    if len(w) > 4 and w.endswith("s") and not w.endswith("ss") and not w.endswith("us"):
        return w[:-1]
    return w


REFS = re.compile(r"\([^)]*\)|\b(?:bullet|page|slide|sheet|row|section|p)\s*\d+\b", re.I)
NOISE = set("""bullet page slide sheet row section notes note file files discovery call source sources named
says said want wants wanted pain pains rule rules today their they them customer customers""".split())


def keywords(text: str, skip: set[str]) -> set[str]:
    """Stems of the content words, plus two-word phrases ("proof delivery", "dangerous good")."""
    out: set[str] = set()
    for clause in re.split(r"[:;,.!?()\"]+", REFS.sub(" ", text)):    # pairs never cross punctuation
        prev, gap = None, 0
        for t in tokens(clause):
            if t in STOP or t in NOISE or t.isdigit() or len(t) < 3:
                gap += 1
                if gap > 1:
                    prev = None
                continue
            s = stem(t)
            if s in skip:
                prev, gap = None, 0
                continue
            if len(t) >= 4:
                out.add(s)
            if prev is not None and prev != s:
                out.add(f"{prev} {s}")
            prev, gap = s, 0
    return out


FINDING_KINDS = ("fact", "quote", "process", "kpi", "persona", "term")


def phrase_for(key: str, texts: list[str]) -> str:
    """The commonest short phrase holding a key's words, in order ("proof of delivery")."""
    want = key.split()
    counts: Counter = Counter()
    first: dict[str, int] = {}
    surface: dict[str, Counter] = {}
    for t in texts:
        words = re.findall(r"[A-Za-z0-9][A-Za-z0-9'&/]*", REFS.sub(" ", t))
        low = [w.lower() for w in words]
        found = set()
        for n in (4, 3, 2, 1):
            if n < len(want):
                continue
            for i in range(len(words) - n + 1):
                gram = low[i:i + n]
                if gram[0] in STOP or gram[-1] in STOP or gram[0][0].isdigit():
                    continue
                stems = [stem(g) for g in gram]
                pos, ok = 0, True
                for w in want:                                 # the key's words appear in order
                    try:
                        pos = stems.index(w, pos) + 1
                    except ValueError:
                        ok = False
                        break
                if not ok:
                    continue
                k = " ".join(stems)                            # "work diaries" and "work diary" count together
                if k in found:
                    continue
                found.add(k)
                counts[k] += 1
                if k not in first:
                    first[k] = len(first)
                surface.setdefault(k, Counter())[" ".join(words[i:i + n])] += 1
    if not counts:
        return key.capitalize()
    # the phrase most findings share; the longer one when two are as common ("electronic work diary")
    best = min(counts, key=lambda k: (-counts[k], -len(k.split()), first[k]))
    s = surface[best].most_common(1)[0][0]                    # the commonest spelling ("heavy vehicle")
    if s.isupper() and len(s) > 5:
        s = s.capitalize()
    return s[0].upper() + s[1:]


def rank(line: dict, sources: dict) -> tuple:
    conf = {"high": 0, "medium": 1, "low": 2}[line["confidence"]]
    return (conf, 0 if line["sourceId"] in sources else 1, len(line["title"]))


KIND_WEIGHT = {"fact": 0, "quote": 0, "process": 1, "kpi": 2, "persona": 3, "term": 4}


def lead_rank(line: dict, sources: dict) -> tuple:
    """The finding that best speaks for a theme: a sourced, confident fact of a readable length."""
    conf = {"high": 0, "medium": 1, "low": 2}[line["confidence"]]
    n = len(line["title"])
    return (KIND_WEIGHT.get(line["kind"], 5), conf, 0 if line["sourceId"] in sources else 1,
            0 if 30 <= n <= 110 else 1, n)


STARTERS = {"The", "A", "An", "This", "That", "These", "Those", "Their", "Its", "Every", "Each", "One",
            "Any", "Most", "Some", "All", "How", "What", "When", "Where", "Who", "Used", "Uses"}


def plain_start(s: str) -> str:
    """Lower-case an ordinary first word after a colon or comma ("Success means" -> "success means").
    A capitalised word followed by another ("Heavy Vehicle National Law") is a name and keeps it."""
    m = re.match(r"([A-Z][a-z]*)\b(?:\s+(\S))?", s)
    if not m:
        return s
    if m.group(1) in STARTERS or not (m.group(2) or "a")[0].isupper():
        return s[0].lower() + s[1:]
    return s


def theme_match(shared: set[str]) -> bool:
    """A finding belongs to a written theme when they share a two-word phrase and another word, or three words."""
    pairs = sum(1 for k in shared if " " in k)
    return (pairs >= 1 and len(shared) >= 3) or len(shared) - pairs >= 3


def build_themes(lines: list[dict], sources: dict, skip: set[str]) -> list[dict]:
    findings = [ln for ln in lines if ln["kind"] in FINDING_KINDS]
    names = sorted({n for s in sources.values() if not URL.match(s["detail"])
                    for n in (s["title"], s["title"].rsplit(".", 1)[0]) if len(n) >= 4}, key=len, reverse=True)
    files = re.compile("|".join(re.escape(n) for n in names), re.I) if names else None

    def text(ln: dict, part: str | None = None) -> str:            # file names are references, not themes
        t = ln[part] if part else f"{ln['title']} {ln['detail']}"
        return files.sub(" ", t) if files else t

    kw = [keywords(text(ln), skip) for ln in findings]
    df = Counter(k for ks in kw for k in ks)
    limit = max(4, int(len(findings) * 0.25))                 # a word in most findings is not a theme
    themes: list[dict] = []
    used: set[int] = set()

    def lens_order(ids):
        return [x for x in LENS_IDS if x in ids]

    for ln in lines:                                           # Claude's own themes first
        if ln["kind"] != "theme" or len(themes) >= THEMES_MAX:
            continue
        tk = keywords(text(ln), skip)
        match = [i for i, ks in enumerate(kw) if theme_match(ks & tk)]
        lenses = {ln["lens"]} | {findings[i]["lens"] for i in match}
        sids = [ln["sourceId"]] if ln["sourceId"] in sources else []
        for i in sorted(match, key=lambda i: rank(findings[i], sources)):
            s = findings[i]["sourceId"]
            if s in sources and s not in sids:
                sids.append(s)
        used.update(match)
        themes.append({"title": ln["title"], "detail": ln["detail"], "lenses": lens_order(lenses),
                       "sourceIds": sids[:8], "count": len(match), "auto": False})
    taken = {stem(t) for th in themes for t in tokens(th["title"])}
    while len(themes) < THEMES_MAX:
        groups: dict[str, list[int]] = {}
        for i, ks in enumerate(kw):
            if i in used:
                continue
            for k in ks:
                pair = " " in k
                if 2 <= df[k] <= (limit * 2 if pair else limit) and not (set(k.split()) & taken if not pair
                                                                          else k in taken):
                    groups.setdefault(k, []).append(i)
        best, best_score = None, None
        for k, idx in groups.items():
            pair = " " in k
            lenses = {findings[i]["lens"] for i in idx}
            srcs = {findings[i]["sourceId"] for i in idx if findings[i]["sourceId"] in sources}
            if len(idx) < 2 or (len(lenses) < 2 and len(idx) < 3) or (not pair and (len(idx) < 3 or len(lenses) < 2)):
                continue
            score = ((len(lenses) * 3 + len(idx) + len(srcs)) * (2 if pair else 1), -min(idx))
            if best_score is None or score > best_score:
                best, best_score = k, score
        if best is None:
            break
        idx = groups[best]
        taken.add(best)
        taken.update(best.split())
        title = phrase_for(best, [text(findings[i], "title") for i in idx] + [text(findings[i], "detail") for i in idx])
        if len(title.split()) < 2:                             # one plain word ("Plan") is not a theme
            continue
        used.update(idx)
        members = sorted(idx, key=lambda i: lead_rank(findings[i], sources))
        lead = findings[members[0]]
        taken.update(stem(t) for t in tokens(title) if t not in STOP)
        sids: list[str] = []
        for i in members:
            s = findings[i]["sourceId"]
            if s in sources and s not in sids:
                sids.append(s)
        themes.append({"title": title, "detail": lead["title"].rstrip(".") + ".",
                       "lenses": lens_order({findings[i]["lens"] for i in idx}),
                       "sourceIds": sids[:8], "count": len(idx), "auto": True})
    return themes


def fit(prefix: str, text: str, limit: int = INSIGHT_MAX) -> str | None:
    """'<prefix>: <text>' within `limit` characters, cut only at a clause boundary; None if it cannot fit."""
    text = text.strip().rstrip(".").strip()
    if not text:
        return None
    whole = f"{prefix}: {text}"
    if len(whole) <= limit:
        return whole
    room = limit - len(prefix) - 2
    best = None
    for m in re.finditer(r"(?:[,;:.]\s|\s\()", text):
        if 12 <= m.start() <= room:
            best = m.start()
    if best:
        return f"{prefix}: {text[:best].rstrip(' ,;:(')}"
    return None


INSIGHT_LENS_ORDER = ["industry", "processes", "users", "customer", "technology", "ux", "peers", "brand", "inputs"]


def build_insights(lines: list[dict], sources: dict) -> list[str]:
    """Short plain lines for the progress band: facts from each lens in turn, a word to know between them."""
    pools: dict[str, list[tuple]] = {x: [] for x in LENS_IDS}
    terms_pool: list[tuple] = []
    seen: set[str] = set()

    def clean(s: str) -> str:
        return re.sub(r"\s+", " ", REFS.sub("", s)).strip().rstrip(".")

    for pos, ln in enumerate(lines):
        k = ln["kind"]
        if ln["confidence"] == "low" or k in ("source", "colour", "question", "theme"):
            continue
        title, detail = clean(ln["title"]), clean(ln["detail"])
        if k == "term":
            s = fit(f"Term: {title}", plain_start(detail).replace(": ", ", ")) if detail else None
        elif k == "kpi":
            s = (fit("Measure", f"{title}, {plain_start(detail)}") if detail else None) or fit("Measure", title)
        elif k == "process":
            s = fit("Process", title)
        elif k == "persona":
            s = (fit("Who uses it", f"{title}, {plain_start(detail)}") if detail else None) \
                or fit("Who uses it", title)
        elif k == "quote":
            s = fit("They say", f"\"{title.strip(chr(34))}\"")
        else:
            s = fit(LENS_BY_ID[ln["lens"]]["prefix"], title)
        if not s or s.lower() in seen:
            continue
        seen.add(s.lower())
        key = (KIND_WEIGHT.get(k, 5) if k != "term" else 0, *rank(ln, sources)[:2], pos)
        (terms_pool if k == "term" else pools[ln["lens"]]).append((key, s))
    for x in pools:
        pools[x].sort()
    terms_pool.sort()
    facts: list[str] = []
    while any(pools[x] for x in INSIGHT_LENS_ORDER):           # one from each lens in turn
        for x in INSIGHT_LENS_ORDER:
            if pools[x]:
                facts.append(pools[x].pop(0)[1])
    words = [s for _, s in terms_pool]
    out: list[str] = []
    while (facts or words) and len(out) < 30:
        if facts:
            out.append(facts.pop(0))
        if words and len(out) < 30:
            out.append(words.pop(0))
    return out


def lens_stats(lines: list[dict], sources: dict, state: dict, online: bool) -> list[dict]:
    out = []
    for spec in LENSES:
        lid = spec["id"]
        mine = [ln for ln in lines if ln["lens"] == lid]
        src = {ln["sourceId"] for ln in mine if ln["sourceId"] in sources}
        minimum = spec["minimum"] if (online or lid == "inputs") else 0
        st = (state.get("lenses") or {}).get(lid) or {}
        explicit = st.get("status") if st.get("status") in STATUSES else None
        findings = sum(1 for ln in mine if ln["kind"] != "source")
        if explicit == "done" or (len(src) >= minimum and (minimum > 0 or findings)):
            status = "done"
        elif explicit == "running" or mine:
            status = "running"
        else:
            status = "waiting"
        entry = {"id": lid, "label": spec["label"], "sources": len(src), "minimum": minimum,
                 "facts": sum(1 for ln in mine if ln["kind"] in ("fact", "quote")),
                 "findings": findings, "status": status,
                 "thin": status == "done" and len(src) < minimum}
        if st.get("note"):
            entry["note"] = st["note"]
        out.append(entry)
    return out


def dedupe(lines: list[dict], kind: str, sources: dict) -> list[dict]:
    best: dict[str, dict] = {}
    order: list[str] = []
    for ln in lines:
        if ln["kind"] != kind:
            continue
        k = ln["title"].lower().strip(" .")
        if k not in best:
            best[k] = ln
            order.append(k)
        elif rank(ln, sources) < rank(best[k], sources):
            best[k] = ln
    return [best[k] for k in order]


def collate(root: Path) -> tuple[dict, list[str]]:
    res = research_dir(root)
    lines, notes, raw = read_board(res)
    state = read_state(res)
    project = load_project(root)
    online = bool(project.get("consents", {}).get("webResearch", True))
    sources = {ln["sourceId"]: ln for ln in lines if ln["kind"] == "source"}
    for ln in lines:                                           # a dangling id never reaches a reader
        if ln["kind"] != "source" and ln["sourceId"] and ln["sourceId"] not in sources:
            ln["sourceId"] = None
    lenses = lens_stats(lines, sources, state, online)
    skip = set()
    for w in (project.get("customer") or "", project.get("appName") or ""):
        skip |= {stem(t) for t in tokens(w)}
    themes = build_themes(lines, sources, skip)
    terms = dedupe(lines, "term", sources)
    processes = dedupe(lines, "process", sources)
    questions = dedupe(lines, "question", sources)
    palette: list[str] = []
    for ln in lines:
        if ln["kind"] == "colour":
            for h in HEX.findall(f"{ln['title']} {ln['detail']}"):
                if h.upper() not in palette:
                    palette.append(h.upper())
    counts = {"sources": len(sources),
              "facts": sum(1 for ln in lines if ln["kind"] in ("fact", "quote")),
              "terms": len(terms), "processes": len(processes),
              "kpis": len(dedupe(lines, "kpi", sources)),
              "personas": len(dedupe(lines, "persona", sources)),
              "questions": len(questions), "themes": len(themes)}
    board = {
        "schema": SCHEMA, "updatedAt": now_iso(),
        "customer": project.get("customer") or "", "project": project.get("project") or "",
        "research": "web" if online else "offline",
        "lenses": lenses, "counts": counts, "themes": themes,
        "latest": lines[-LATEST_N:], "terms": terms, "processes": processes,
        "palette": palette[:10], "questions": questions,
        "insights": build_insights(lines, sources),
        "sources": [{"id": s["sourceId"], "title": s["title"], "url": s["detail"], "lens": s["lens"],
                     **({"date": s["date"]} if s.get("date") else {}),
                     **({"publisher": s["publisher"]} if s.get("publisher") else {})}
                    for s in sorted(sources.values(), key=lambda s: sid_num(s["sourceId"]))],
        "lines": len(lines), "skipped": len(notes), "jsonlSha1": sha12(raw), "notes": notes[:20],
    }
    md, notes_sha = render_markdown(root, project, board, lines, sources, state, online)
    board["notesSha1"] = notes_sha
    atomic_write(res / BOARD_JSON, json.dumps(board, indent=1, ensure_ascii=False) + "\n")
    if lines or (res / NOTES_MD).is_file():
        atomic_write(res / RESEARCH_MD, md)
    return board, notes


# --------------------------------------------------------------------------- research.md

def read_notes(res: Path) -> tuple[dict[str, str], str]:
    path = res / NOTES_MD
    try:
        raw = path.read_bytes()
    except OSError:
        return {}, ""
    text = undash(raw.decode("utf-8", errors="replace"))
    out: dict[str, str] = {}
    for m in re.finditer(r"^##\s+(.+?)\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S):
        head = m.group(1).strip().lower()
        body = m.group(2).strip("\n").rstrip()
        if head.startswith("in short"):
            out["in short"] = body
        elif head.startswith("what this means"):
            out["what this means"] = body
        elif head.startswith("gaps"):
            out["gaps"] = body
    return out, sha12(raw)


def cite(ln: dict, sources: dict) -> str:
    s = sources.get(ln["sourceId"]) if ln["sourceId"] else None
    if not s:
        if ln["lens"] == "inputs":
            return " (from their files)"
        return " (general knowledge, not checked against a source)" if ln["confidence"] == "low" \
            else " (no source yet)"
    n = sid_num(s["sourceId"])
    when = fmt_date(s.get("date"))
    if when:
        return f" [{n}] ({when})"
    seen = fmt_date((s.get("ts") or "")[:10])
    verb = "found" if URL.match(s["detail"]) else "read"
    return f" [{n}] ({verb} {seen})" if seen else f" [{n}]"


def bullet(ln: dict, sources: dict) -> str:
    title = ln["title"].rstrip()
    label = KIND_LABEL.get(ln["kind"])
    if ln["kind"] == "quote":
        head = f"\u201c{title.strip(chr(34))}\u201d"
    elif label and ln["kind"] not in ("fact",):
        head = f"**{label}: {title.rstrip('.')}**"
    else:
        head = f"**{title.rstrip('.')}**"
    body = f": {ln['detail'].rstrip()}" if ln["detail"] else ""
    if body and not body.endswith((".", "?", "!", ")")):
        body += "."
    flag = " (unconfirmed)" if ln["confidence"] == "low" and ln["sourceId"] else ""
    return f"- {head}{body}{cite(ln, sources)}{flag}"


def render_markdown(root: Path, project: dict, board: dict, lines: list[dict], sources: dict,
                    state: dict, online: bool) -> tuple[str, str]:
    res = research_dir(root)
    notes, notes_sha = read_notes(res)
    customer = project.get("customer") or "the customer"
    proj = project.get("project") or ""
    category = (state.get("category") or "").strip() or "this kind of app"
    files = sum(1 for s in sources.values() if not URL.match(s["detail"]))
    web = len(sources) - files
    today = fmt_date(datetime.now().date().isoformat())
    L: list[str] = [f"# Research: {customer}{', ' + proj if proj else ''}", ""]
    if online:
        L.append(f"Prepared {today} from {web} public source{'s' if web != 1 else ''} and {files} "
                 f"file{'s' if files != 1 else ''} from the customer, across {len(LENSES)} angles. People are "
                 "described by role; competitors are not named.")
    else:
        L.append(f"Prepared {today} from the customer's files; web research was switched off. People are "
                 "described by role.")
    L += ["", f"<!-- Built by _tools/research/board.py from board.jsonl and research-notes.md. Edit those, "
              f"not this file. board {board['jsonlSha1']} notes {notes_sha or 'none'} -->", ""]

    L += ["## In short", ""]
    if notes.get("in short"):
        L += [notes["in short"], ""]
    else:
        picks = [ln for ln in sorted(lines, key=lambda x: rank(x, sources))
                 if ln["kind"] in ("fact", "kpi", "process") and ln["sourceId"] in sources][:5]
        if picks:
            L += [f"- {ln['title'].rstrip('.')}.{cite(ln, sources)}" for ln in picks]
            L += ["", "<!-- Picked from the board automatically: write your own In short in research-notes.md. -->"]
        else:
            L.append("Nothing on the research board yet.")
        L.append("")

    L += ["## Themes", ""]
    if board["themes"]:
        for th in board["themes"]:
            labs = ", ".join(LENS_BY_ID[x]["label"] for x in th["lenses"])
            refs = "".join(f"[{sid_num(s)}]" for s in th["sourceIds"])
            L.append(f"- **{th['title']}**: {th['detail'].rstrip('.')}. ({labs}{', ' if labs else ''}"
                     f"{th['count']} finding{'s' if th['count'] != 1 else ''}){' ' + refs if refs else ''}")
    else:
        L.append("No themes yet: they appear when findings from different lenses share a subject.")
    L.append("")

    special = ("term", "kpi", "question", "source", "theme")
    order = ["inputs", "customer", "users", "industry", "processes", "peers", "technology", "ux", "brand"]
    for lid in order:
        spec = LENS_BY_ID[lid]
        stat = next(x for x in board["lenses"] if x["id"] == lid)
        L += [f"## {spec['heading'].format(category=category)}", ""]
        if lid == "brand":
            table = palette_table(res)
            if table:
                L += [table, ""]
        mine = [ln for ln in lines if ln["lens"] == lid and ln["kind"] not in special]
        mine.sort(key=lambda x: ("persona", "process", "fact", "quote", "colour").index(x["kind"])
                  if x["kind"] in ("persona", "process", "fact", "quote", "colour") else 9)
        if mine:
            L += [bullet(ln, sources) for ln in mine]
        else:
            note = (stat.get("note") or "").rstrip(". ")
            L.append("Nothing found yet." if stat["status"] != "done" else
                     f"Nothing found{': ' + note if note else ''}.")
        if lid == "brand":
            L.append("- Their own logo is used only in the private demo and pitch for them. The palette is measured from their site.")
        if stat["thin"]:
            L.append(f"- Thin: {stat['sources']} of {stat['minimum']} sources"
                     f"{': ' + stat['note'].rstrip('. ') if stat.get('note') else ''}.")
        L.append("")

    terms = sorted(board["terms"], key=lambda x: x["title"].lower())
    L += ["## Words to know", ""]
    L += [f"- **{t['title']}**: {t['detail'].rstrip('.') or 'meaning to confirm'}.{cite(t, sources)}" for t in terms] \
        or ["No terms yet."]
    L.append("")
    kpis = dedupe(lines, "kpi", sources)
    L += ["## Measures that matter", ""]
    L += [bullet(k, sources).replace("**Measure: ", "**", 1) for k in kpis] or ["No measures yet."]
    L.append("")
    L += ["## Open questions", ""]
    qs = board["questions"]
    L += [f"{i}. {q['title'].rstrip()}{' ' + q['detail'] if q['detail'] else ''} "
          f"({LENS_BY_ID[q['lens']]['label']}){cite(q, sources) if q['sourceId'] else ''}"
          for i, q in enumerate(qs, 1)] or ["None yet."]
    L.append("")

    L += ["## What this means for the prototype", ""]
    L += [notes["what this means"]] if notes.get("what this means") else \
        ["To be written in research-notes.md when every angle has reported."]
    L.append("")

    L += ["## Gaps", ""]
    gaps = [] if online else ["- Web research was switched off: the angles beyond their files hold only "
                              "general knowledge, marked as such."]
    for st in board["lenses"]:
        spec = LENS_BY_ID[st["id"]]
        name = spec["heading"].format(category=category)
        if st["thin"]:
            gaps.append(f"- {name}: {st['sources']} of {st['minimum']} sources"
                        f"{': ' + st['note'].rstrip('. ') if st.get('note') else ''}.")
        elif st["status"] != "done" and (online or st["id"] == "inputs"):
            gaps.append(f"- {name}: still {'being researched' if st['status'] == 'running' else 'to research'} "
                        f"({st['sources']} of {st['minimum']} sources so far).")
    unsourced = sum(1 for ln in lines if ln["kind"] in FINDING_KINDS and ln["lens"] != "inputs"
                    and ln["sourceId"] not in sources)
    if unsourced:
        gaps.append(f"- {unsourced} finding{'s are' if unsourced != 1 else ' is'} general knowledge, "
                    "not checked against a source.")
    if notes.get("gaps"):
        gaps.append(notes["gaps"])
    L += gaps or ["- None: every angle met its minimum."]
    L.append("")

    L += ["## Sources", ""]
    for s in sorted(sources.values(), key=lambda s: sid_num(s["sourceId"])):
        n = sid_num(s["sourceId"])
        title = s["title"].replace(",", "") if s["title"].count(",") > 2 else s["title"]
        accessed = fmt_date((s.get("ts") or "")[:10])
        if URL.match(s["detail"]):
            parts = [title, s.get("publisher") or urlsplit(s["detail"]).netloc.removeprefix("www."), s["detail"]]
            if s.get("date"):
                parts.append(f"published {fmt_date(s['date'])}")
            if accessed:
                parts.append(f"accessed {accessed}")
        else:
            parts = [title, "the customer's file", s["detail"]]
            if accessed:
                parts.append(f"read {accessed}")
        L.append(f"[{n}] " + ", ".join(parts))
    if not sources:
        L.append("No sources yet." if online else "No web sources: research was switched off.")
    L.append("")
    return "\n".join(L), notes_sha


def palette_table(res: Path) -> str | None:
    try:
        pal = json.loads((res / "palette.json").read_text(encoding="utf-8"))
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import contrast as cx  # noqa: E402
        return cx.markdown_table(pal)
    except Exception:                                           # a damaged palette is check_research's job
        return None


# --------------------------------------------------------------------------- previews, sources, expert seed

def cut(s: str, n: int) -> str:
    """ASCII, at most n characters, cut at a word boundary with '...' when it is too long."""
    s = s.encode("ascii", "ignore").decode()
    if len(s) <= n:
        return s
    return s[:n - 3].rsplit(" ", 1)[0].rstrip(" ,;:.") + "..."


def previews(board: dict) -> dict:
    """Sketches for AskUserQuestion previews: at most 12 lines of 44 ASCII characters each."""
    th = ["What we learnt: the top themes"]
    for i, t in enumerate(board["themes"][:5], 1):
        labels = ", ".join(LENS_BY_ID[x]["label"] for x in t["lenses"])
        n = f"{t['count']} finding{'s' if t['count'] != 1 else ''}"
        who = f"   {labels}, {n}" if len(labels) + len(n) + 5 <= 44 else f"   {len(t['lenses'])} angles, {n}"
        th += [cut(f"{i}. {t['title']}", 44), who]
    if len(th) == 1:
        th.append("(no themes yet)")
    c = board["counts"]
    th.append(cut(f"{c['sources']} sources, {c['facts']} facts, {c['terms']} words", 44))
    cov = ["Sources found per angle (of the minimum)"]
    for st in board["lenses"]:
        full = max(st["minimum"], 1)
        filled = min(5, round(5 * min(st["sources"], full) / full)) if st["minimum"] else 5
        mark = "thin" if st["thin"] else ("ok" if st["status"] == "done" else "...")
        cov.append(f"{st['label'][:12].ljust(12)} {'#' * filled}{'.' * (5 - filled)} "
                   f"{st['sources']:>2}/{st['minimum']:<2} {mark}")
    words = ["Words to know"] + [cut(f"{t['title']}: {t['detail']}", 44) for t in board["terms"][:9]]
    return {"themes": "\n".join(x.rstrip() for x in th), "coverage": "\n".join(cov),
            "words": "\n".join(words if len(words) > 1 else words + ["(no words yet)"])}


def expert_seed(root: Path, board: dict) -> dict:
    """The board shaped like expert.json's parts, so the Instant Expert starts from the research."""
    res = research_dir(root)
    lines, _, _ = read_board(res)
    sources = {ln["sourceId"]: ln for ln in lines if ln["kind"] == "source"}

    def basis(ln: dict) -> dict:
        if ln["sourceId"] in sources:
            return {"sourceIds": [ln["sourceId"]]}
        return {"illustrative": True, "note": "General knowledge from the research; no source on the board"}

    out_sources = []
    for s in sorted(sources.values(), key=lambda s: sid_num(s["sourceId"])):
        item = {"id": s["sourceId"], "title": s["title"]}
        if URL.match(s["detail"]):
            item["publisher"] = s.get("publisher") or urlsplit(s["detail"]).netloc.removeprefix("www.")
            item["url"] = s["detail"]
            if s.get("date"):
                item["date"] = s["date"]
            item["accessed"] = (s.get("ts") or now_iso())[:10]
        else:
            item["publisher"] = s.get("publisher") or "The customer (their files)"
            item["file"] = s["detail"]
        out_sources.append(item)
    jargon, kpis, procs, facts, personas = [], [], [], {}, []
    for t in dedupe(lines, "term", sources):
        d = t.get("data") or {}
        jargon.append({"term": t["title"], "plain": t["detail"], "sentence": d.get("sentence"),
                       "notToConfuse": d.get("notToConfuse"), "pronounce": d.get("pronounce"),
                       "tts": d.get("tts"), "category": d.get("category"), **basis(t)})
    for k in dedupe(lines, "kpi", sources):
        d = k.get("data") or {}
        item = {"name": k["title"], "definition": k["detail"], "typicalRange": d.get("typicalRange"),
                "better": d.get("better"), **basis(k)}
        if k["sourceId"] in sources and d.get("typicalRange"):
            item["rangeSource"] = k["sourceId"]
        if all(isinstance(d.get(x), (int, float)) for x in ("min", "max", "low", "high")):
            item["gauge"] = {x: d[x] for x in ("min", "max", "low", "high")} | {"unit": d.get("unit") or ""}
        kpis.append(item)
    for p in dedupe(lines, "process", sources):
        d = p.get("data") or {}
        procs.append({"name": p["title"], "summary": p["detail"], "trigger": d.get("trigger"),
                      "outcome": d.get("outcome"), "lanes": d.get("lanes"), "steps": d.get("steps"),
                      "lens": p["lens"], **basis(p)})
    for ln in lines:
        if ln["kind"] in ("fact", "quote"):
            d = ln.get("data") or {}
            facts.setdefault(ln["lens"], []).append(
                {"text": ln["title"], "detail": ln["detail"], "topic": d.get("topic"),
                 "date": ln.get("date") or (sources.get(ln["sourceId"]) or {}).get("date"),
                 "confidence": ln["confidence"], **{k: v for k, v in d.items() if k != "topic"}, **basis(ln)})
        elif ln["kind"] == "persona":
            personas.append({"role": ln["title"], "detail": ln["detail"], **(ln.get("data") or {}), **basis(ln)})
    topics = Counter(f.get("topic") for fs in facts.values() for f in fs)
    gaps = []
    if len(jargon) < 15:
        gaps.append(f"jargon: {len(jargon)} words on the board, the pack wants 15 to 30")
    if len(procs) < 3:
        gaps.append(f"processes: {len(procs)} on the board, the pack wants 3 to 6")
    if not any(p.get("steps") for p in procs):
        gaps.append("processes: no process has its steps yet (lanes, steps, what goes wrong)")
    if len(kpis) < 3:
        gaps.append(f"kpis: {len(kpis)} measures on the board, the pack wants 4 to 7")
    if not any(k.get("rangeSource") for k in kpis):
        gaps.append("kpis: no measure has a sourced typical range")
    for topic, want, what in (("regulation", 1, "regulation"), ("trend", 2, "trends"),
                              ("valueChain", 3, "value chain stages"), ("makesMoney", 2, "how the industry earns"),
                              ("news", 2, "dated news")):
        if topics.get(topic, 0) < want:
            gaps.append(f"{what}: {topics.get(topic, 0)} on the board (topic '{topic}'), the pack wants {want} or more")

    def bare(items: list[dict]) -> list[dict]:                 # leave out what the board does not know
        return [{k: v for k, v in it.items() if v not in (None, "", [])} for it in items]

    return {"schema": 1, "builtAt": now_iso(), "customer": board["customer"], "research": board["research"],
            "note": "Built from the research board. Source ids match the board and research.md; copy them "
                    "into expert.json as they are. Still to write: a sentence for each word that has none, "
                    "and howPrototypeMoves for each measure.",
            "sources": out_sources, "jargon": bare(jargon), "kpis": bare(kpis), "processes": bare(procs),
            "facts": {k: bare(v) for k, v in facts.items()}, "personas": bare(personas),
            "questions": [q["title"] for q in board["questions"]], "themes": board["themes"], "gaps": gaps}


# --------------------------------------------------------------------------- CLI

def summary_lines(board: dict) -> list[str]:
    c = board["counts"]
    done = sum(1 for x in board["lenses"] if x["status"] == "done")
    thin = sum(1 for x in board["lenses"] if x["thin"])
    running = sum(1 for x in board["lenses"] if x["status"] == "running")
    out = [f"Research board: {board['lines']} lines, {c['sources']} sources, {c['facts']} facts, "
           f"{c['terms']} words, {c['processes']} processes, {c['questions']} questions; "
           f"lenses done {done} of {len(board['lenses'])}"
           + (f" ({thin} thin)" if thin else "") + (f", {running} running" if running else "") + "."]
    for x in board["lenses"]:
        flag = "thin" if x["thin"] else x["status"]
        out.append(f"  {x['label']:<13}{flag:<8}{x['sources']} of {x['minimum']} sources, {x['findings']} findings"
                   + (f"  ({x['note']})" if x.get("note") else ""))
    if board["themes"]:
        out.append("Themes: " + "; ".join(t["title"] for t in board["themes"][:6]))
    return out


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    t0 = time.perf_counter()
    ap = argparse.ArgumentParser(description="Append to and collate the research board (01_Research/board.jsonl).")
    ap.add_argument("--project")
    ap.add_argument("--append", action="append", default=[], metavar="JSON",
                    help="one line or a JSON array of lines; '-' reads standard input")
    ap.add_argument("--append-file", action="append", default=[], metavar="PATH",
                    help="JSON lines, a JSON array, or an agent reply holding a ```json block")
    ap.add_argument("--lens", help="lens for appended lines that do not name one")
    ap.add_argument("--status", nargs=2, metavar=("LENSES", "STATUS"),
                    help="mark lenses (comma separated, or 'all' or 'web') waiting, running or done")
    ap.add_argument("--note", help="with --status: a short plain note shown on the board (why a lens is thin)")
    ap.add_argument("--category", help="the kind of app, for the UX heading: 'dispatch boards for freight operators'")
    ap.add_argument("--drop", metavar="TEXT",
                    help="take lines off the board: words from a finding's title, or a source id such as S12")
    ap.add_argument("--import-palette", action="store_true",
                    help="add the measured palette (palette.json, site-colours.json) as brand colour lines")
    ap.add_argument("--sources", action="store_true", help="print the numbered sources to cite in research-notes.md")
    ap.add_argument("--previews", action="store_true", help="print ASCII sketches for the research checkpoint")
    ap.add_argument("--expert-seed", action="store_true", help="write 01_Research/expert-seed.json")
    ap.add_argument("--json", action="store_true", help="print a machine-readable summary")
    ap.add_argument("--quiet", action="store_true", help="print only the first summary line and notes")
    a = ap.parse_args(argv)
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    res = research_dir(root)
    rc = 0
    appended = None
    if a.lens and LENS_ALIASES.get(a.lens.lower(), a.lens.lower()) not in LENS_BY_ID:
        print(f"Unknown lens '{a.lens}'. Lenses: {', '.join(LENS_IDS)}")
        return 2

    if a.drop is not None:
        gone, why = drop(root, a.drop)
        if why:
            print(why)
            rc = 1
        else:
            print(f"Took {len(gone)} line{'s' if len(gone) != 1 else ''} off the board: "
                  + "; ".join(f"{g.get('title', '')[:70]} ({g.get('kind')})" for g in gone))

    if a.status or a.category is not None:
        with Lock(res):
            state = read_state(res)
            if a.status:
                which, status = a.status
                status = status.lower()
                if status not in STATUSES:
                    print(f"Unknown status '{status}'. Use waiting, running or done.")
                    return 2
                ids = LENS_IDS if which == "all" else WEB_LENSES if which == "web" else \
                    [LENS_ALIASES.get(x.strip().lower(), x.strip().lower()) for x in which.split(",") if x.strip()]
                bad = [x for x in ids if x not in LENS_BY_ID]
                if bad:
                    print(f"Unknown lens {', '.join(bad)}. Lenses: {', '.join(LENS_IDS)}")
                    return 2
                for x in ids:
                    entry = {"status": status, "at": now_iso()}
                    if a.note:
                        entry["note"] = tidy(a.note, 140)[0]
                    elif status != "done" and (state["lenses"].get(x) or {}).get("note"):
                        entry["note"] = state["lenses"][x]["note"]
                    state["lenses"][x] = entry
            if a.category is not None:
                state["category"] = tidy(a.category, 80)[0] or None
            write_state(res, state)

    batches: list[tuple[list, str]] = []
    notes: list[str] = []
    for i, s in enumerate(a.append, 1):
        text = sys.stdin.read() if s == "-" else s
        items, n = parse_items(text, f"--append {i}")
        batches.append((items, f"--append {i}"))
        notes += n
    for p in a.append_file:
        path = Path(p) if Path(p).is_absolute() else (Path.cwd() / p if (Path.cwd() / p).exists() else root / p)
        try:
            text = path.read_text(encoding="utf-8-sig")
        except OSError as e:
            print(f"Could not read {p}: {e.strerror or e}")
            rc = 1
            continue
        items, n = parse_items(text, path.name)
        batches.append((items, path.name))
        notes += n
    if a.import_palette:
        items = import_palette(root)
        if not items:
            print("No palette.json or site-colours.json in 01_Research yet: nothing to import.")
        batches.append((items, "palette"))
    if batches:
        appended = {"added": 0, "sources": 0, "duplicates": 0, "skipped": 0, "lenses": Counter()}
        for items, label in batches:
            r = append(root, items, LENS_ALIASES.get((a.lens or "").lower(), a.lens), label)
            for k in ("added", "sources", "duplicates", "skipped"):
                appended[k] += r[k]
            appended["lenses"].update(r["lenses"])
            notes += r["notes"]
        if a.append or a.append_file:
            total_items = sum(len(b[0]) for b in batches)
            if total_items and appended["added"] == 0 and appended["duplicates"] == 0:
                rc = 1

    board, read_notes_ = collate(root)
    notes += read_notes_
    out_seed = None
    if a.expert_seed:
        seed = expert_seed(root, board)
        atomic_write(res / SEED_JSON, json.dumps(seed, indent=1, ensure_ascii=False) + "\n")
        out_seed = seed
    ms = round((time.perf_counter() - t0) * 1000)

    if a.json:
        payload = {"counts": board["counts"], "lenses": board["lenses"],
                   "themes": [t["title"] for t in board["themes"]], "insights": len(board["insights"]),
                   "notes": notes, "ms": ms}
        if appended is not None:
            payload["appended"] = {**{k: v for k, v in appended.items() if k != "lenses"},
                                   "byLens": dict(appended["lenses"])}
        if a.previews:
            payload["previews"] = previews(board)
        if out_seed is not None:
            payload["expertSeed"] = {"file": f"{RESEARCH_DIR}/{SEED_JSON}", "gaps": out_seed["gaps"]}
        print(json.dumps(payload, indent=1, ensure_ascii=False))
        return rc

    if appended is not None:
        by = ", ".join(f"{LENS_BY_ID[k]['label']} {v}" for k, v in appended["lenses"].items())
        print(f"Added {appended['added']} line{'s' if appended['added'] != 1 else ''}"
              f" ({appended['sources']} new source{'s' if appended['sources'] != 1 else ''})"
              + (f": {by}" if by else "")
              + (f"; {appended['duplicates']} already on the board" if appended["duplicates"] else "")
              + (f"; {appended['skipped']} skipped" if appended["skipped"] else "") + ".")
    lines_out = summary_lines(board)
    print(lines_out[0] if a.quiet else "\n".join(lines_out))
    if a.sources:
        print("Sources (cite as [n] in research-notes.md):")
        for s in board["sources"]:
            print(f"  [{sid_num(s['id'])}] {s['title']} ({LENS_BY_ID[s['lens']]['label']}) {s['url']}")
    if a.previews:
        pv = previews(board)
        for k in ("themes", "coverage", "words"):
            print(f"--- preview: {k}\n{pv[k]}")
    if out_seed is not None:
        print(f"Wrote {RESEARCH_DIR}/{SEED_JSON}: {len(out_seed['sources'])} sources, {len(out_seed['jargon'])} words, "
              f"{len(out_seed['processes'])} processes, {len(out_seed['kpis'])} measures.")
        for g in out_seed["gaps"]:
            print(f"  Gap for the Instant Expert: {g}")
    for n in notes[:30]:
        print(f"Note: {n}")
    if len(notes) > 30:
        print(f"Note: {len(notes) - 30} more notes not shown.")
    if not a.quiet:
        print(f"Wrote {RESEARCH_DIR}/{BOARD_JSON} and {RESEARCH_DIR}/{RESEARCH_MD} in {ms} ms.")
    return rc


if __name__ == "__main__":
    sys.exit(main())
