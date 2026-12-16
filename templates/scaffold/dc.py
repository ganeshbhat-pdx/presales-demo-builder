#!/usr/bin/env python
"""Demo Builder state CLI (docs/DESIGN.md section 4). Every skill changes project state through this.

  python _tools/scaffold/dc.py status [--json]        one-screen plain summary + next stage
  python _tools/scaffold/dc.py stage <id> <status> [--note "..."]
  python _tools/scaffold/dc.py next                   prints the next stage id, or "none"
  python _tools/scaffold/dc.py feedback "<text>"      appends a dated line to feedback.md
  python _tools/scaffold/dc.py freeze [--json]        stamps prototype.frozenAt, version + 1, prints
  python _tools/scaffold/dc.py name <kind> [--path]   prints the deliverable file name (or full path)
  python _tools/scaffold/dc.py set <dotted.key> <json-value>   e.g. set consents.neuralVoice true

The engagement (docs/DESIGN.md section 18) is set part by part: engagement.type must be one of
dcstate.ENGAGEMENT_TYPES (or null); a new type brings its own label and likely stack unless they
were set by hand, and needs confirming again; engagement.confirmed true stamps confirmedAt.
  python _tools/scaffold/dc.py set engagement.type outsystems-agentic
  python _tools/scaffold/dc.py set engagement.evidence '[{"doc": "00_Inputs/notes.md", "ref": "Systems", "quote": "..."}]'
  python _tools/scaffold/dc.py set engagement.confirmed true

Every command takes --project <root>. Default: the project folder holding the current folder, or,
when this file sits in a project's _tools folder, that project.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # the _tools (or templates) folder
from common import dcstate  # noqa: E402

FEEDBACK_HEADER = (
    "# Corrections and preferences\n\n"
    "Every correction the user has made on this demo, oldest first. Claude reads this at the start\n"
    "of every stage and follows every line. Add to it only with `dc.py feedback`.\n\n"
)
LOG_HEADER = "# Log\n\nStage changes and tool runs, oldest first.\n\n"

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
DASHES = re.compile("[\u2012\u2013\u2014\u2015\u2212]")

# Same marks as the progress band drawn by the mod (hooks/register.tsx).
GLYPH = {"done": "\u25cf", "doing": "\u25c9", "todo": "\u25cb", "skipped": "\u25cc", "blocked": "\u25b2"}
STATUS_WORDS = {"done": "", "doing": "in progress", "todo": "", "skipped": "not chosen",
                "blocked": "waiting on you"}

# What happens at each stage, said to a salesperson.
NEXT_TEXT = {
    "setup": "I get this folder and the helper tools ready.",
    "intake": "I read the customer's files. Put them in the 00_Inputs folder first.",
    "research": "I research the customer, their brand and their users.",
    "research-offline": "I work out the customer's brand and users from your files only (web search is off).",
    "expert": "I build your Instant Expert pack: the industry, its processes and jargon, so you sound like an insider.",
    "plan": "I plan what the prototype shows and ask you to approve the direction, then work out how it would be built.",
    "prototype": "I build the clickable prototype, then ask you to look at it.",
    "verify": "I test every screen at common screen sizes and fix what turns up.",
    "script": "I write the demo script and the presenter run-sheet for you to review.",
    "briefing": "I make the narrated For PDX briefing for the PhoenixDX team.",
    "brd": "I freeze the prototype (once you confirm), take screenshots and write the BRD.",
    "sizing": "I build the sizing workbook for the architects.",
    "handover": "I run the final checks and open every deliverable for a last look.",
}
DELIVERABLE_LABELS = [
    ("prototype", "Prototype"),
    ("demoScript", "Demo script"),
    ("runSheet", "Presenter run-sheet"),
    ("instantExpert", "Instant Expert (internal)"),
    ("solutionBlueprint", "Solution Blueprint (internal)"),
    ("brd", "Business Requirements Document"),
    ("sizingWorkbook", "Sizing workbook"),
]
ENUMS = {
    "projectType": ("new-build", "modernisation"),
    "releaseModel": ("single", "phased"),
    "mode": ("checkpoints", "autopilot", "guided"),
}
DECISIONS_HEADER = ("# Decisions the demo builder made by itself\n\n"
                    "Every choice the demo builder made by itself instead of asking you, newest last.\n"
                    "Change any of them by telling Claude, for example \"make it phased after all\".\n\n")
CONFIDENCE = ("high", "medium", "low")
ENGAGEMENT_KEYS = ("type", "label", "stack", "confidence", "evidence", "confirmed", "confirmedAt")


# ---------------------------------------------------------------- helpers

def out(text: str = "") -> None:
    sys.stdout.write(text + "\n")


def no_dashes(value):
    """Replace em and en dashes (and their look-alikes) with hyphens, recursively."""
    if isinstance(value, str):
        return DASHES.sub("-", value)
    if isinstance(value, list):
        return [no_dashes(v) for v in value]
    if isinstance(value, dict):
        return {k: no_dashes(v) for k, v in value.items()}
    return value


def parse_iso(text: str | None) -> datetime | None:
    if not text:
        return None
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None


def fmt_date(d) -> str:
    """DD Month YYYY."""
    return f"{d.day:02d} {MONTHS[d.month - 1]} {d.year}"


def fmt_when(iso: str | None) -> str:
    d = parse_iso(iso)
    if d is None:
        return str(iso or "")
    if d.tzinfo is not None:
        d = d.astimezone()
    hour = d.hour % 12 or 12
    return f"{fmt_date(d)} at {hour}:{d.minute:02d} {'am' if d.hour < 12 else 'pm'}"


def resolve_root(arg: str | None) -> Path:
    """--project if given, else walk up from cwd, else the project this _tools copy sits in."""
    if arg:
        found = dcstate.find_root(Path(arg))
        if found is None:
            raise SystemExit(
                f"Not a Demo Builder project: no .demo-builder/project.json in {Path(arg).resolve()} "
                "or above. Start one with /demo-builder:new-demo."
            )
        return found
    found = dcstate.find_root()
    if found is None:
        here = Path(__file__).resolve()
        if here.parents[1].name == "_tools" and dcstate.state_path(here.parents[2]).is_file():
            found = here.parents[2]
    return found if found is not None else dcstate.require_root()


def load(root: Path) -> dict:
    try:
        return dcstate.normalise(dcstate.load(root))
    except json.JSONDecodeError as e:
        raise SystemExit(
            f"The project file {dcstate.state_path(root)} is damaged and could not be read "
            f"(line {e.lineno}, column {e.colno}: {e.msg}). Nothing was changed."
        )


def stage_label(stage_id: str) -> str:
    return next(s["label"] for s in dcstate.STAGES if s["id"] == stage_id)


def next_text(data: dict, stage_id: str | None) -> str:
    if stage_id is None:
        return "Nothing left to do. Every chosen step is done."
    if stage_id == "wait":
        running = ", ".join(stage_label(s) for s in dcstate.background_stages(data))
        return f"Waiting for {running} to finish in the background."
    entry = data["stages"][stage_id]
    key = stage_id
    if stage_id == "research" and not data["consents"].get("webResearch", True):
        key = "research-offline"
    text = NEXT_TEXT[key]
    if entry.get("status") == "blocked":
        return f"{stage_label(stage_id)} is waiting on you: {entry.get('note') or 'see the last message'}."
    if entry.get("status") == "doing":
        return f"Carry on with {stage_label(stage_id)}. {text}"
    return f"{stage_label(stage_id)}. {text}"


def existing_product(data: dict) -> str:
    """The product a new build adds to (project.json existingSystem), or "" (DESIGN.md section 3)."""
    if data.get("projectType") == "modernisation":
        return ""
    return " ".join(DASHES.sub("-", str(data.get("existingSystem") or "")).split())


def engagement_view(data: dict) -> dict:
    """What kind of engagement this is (DESIGN.md section 18), ready to show: label, likely stack,
    whether the person has confirmed it, and how sure intake was."""
    eng = data.get("engagement") or {}
    etype = eng.get("type")
    known = dcstate.ENGAGEMENT_TYPES.get(etype) or {}
    label = eng.get("label") or known.get("label")
    stack = [str(s) for s in (eng.get("stack") or []) if str(s).strip()] or list(known.get("stack") or [])
    evidence = [e for e in (eng.get("evidence") or []) if isinstance(e, dict)]
    return {"type": etype, "label": label, "stack": stack, "confidence": eng.get("confidence"),
            "evidence": len(evidence), "confirmed": bool(eng.get("confirmed")) and bool(etype),
            "confirmedAt": eng.get("confirmedAt")}


def engagement_line(view: dict) -> str:
    """'Engagement: Agentic OutSystems (AI agents on ODC), confirmed 12 October 2026' and the like."""
    if not view["type"]:
        return "Engagement: not worked out yet (I read it from the customer's files, then check it with you)"
    text = f"Engagement: {view['label']}"
    if view["confirmed"]:
        d = parse_iso(view["confirmedAt"])
        return text + (f", confirmed {fmt_date(d)}" if d else ", confirmed")
    why = []
    if view["confidence"]:
        why.append(f"{view['confidence']} confidence")
    if view["evidence"]:
        why.append(f"from {view['evidence']} piece{'s' if view['evidence'] != 1 else ''} of evidence")
    return text + ", to confirm with you" + (f" ({', '.join(why)})" if why else "")


def ensure_text_file(path: Path, header: str) -> bool:
    """Create `path` with `header` if missing. Returns True when created."""
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(header)
    return True


# ---------------------------------------------------------------- commands

def build_status(root: Path, data: dict) -> dict:
    stages = []
    for s in dcstate.STAGES:
        e = data["stages"][s["id"]]
        stages.append({"id": s["id"], "label": s["label"], "status": e.get("status", "todo"),
                       "note": e.get("note"), "updatedAt": e.get("updatedAt")})
    counted = [s for s in stages if s["status"] != "skipped"]
    nxt = dcstate.next_stage(data)
    deliverables = []
    for kind, label in DELIVERABLE_LABELS:
        p = dcstate.deliverable_path(root, data, kind)
        if p.is_file():
            deliverables.append({"kind": kind, "label": label, "path": str(p.resolve())})
    return {
        "root": str(root.resolve()),
        "customer": data.get("customer"),
        "project": data.get("project"),
        "appName": data.get("appName"),
        "projectType": data.get("projectType"),
        "existingSystem": existing_product(data) or None,
        "engagement": engagement_view(data),
        "releaseModel": data.get("releaseModel"),
        "demoDate": data.get("demoDate"),
        "stages": stages,
        "done": sum(1 for s in counted if s["status"] == "done"),
        "total": len(counted),
        "next": nxt,
        "nextText": next_text(data, nxt),
        "deliverables": deliverables,
        "prototype": data.get("prototype"),
        "artefacts": data.get("artefacts"),
        "consents": data.get("consents"),
        "python": (data.get("toolchain") or {}).get("python") or "python",
        "previewPort": (data.get("preview") or {}).get("port"),
    }


def cmd_status(root: Path, as_json: bool) -> int:
    data = load(root)
    st = build_status(root, data)
    if as_json:
        out(json.dumps(st, indent=2, ensure_ascii=False))
        return 0
    out(f"{st['customer']}: {st['project']}")
    facts = []
    if data.get("appName"):
        facts.append(f"App: {data['appName']}")
    existing = existing_product(data)
    if data.get("projectType") == "modernisation":
        facts.append("Modernisation")
    else:
        facts.append("New build that adds to what they have" if existing else "New build")
    facts.append("phased releases" if data.get("releaseModel") == "phased" else "one release")
    demo = parse_iso(data.get("demoDate"))
    if demo:
        facts.append(f"demo on {fmt_date(demo)}")
    out(" \u00b7 ".join(facts))
    if existing:
        out(f"It adds to their existing product: {existing}")
    eng = st["engagement"]
    out(engagement_line(eng))
    if eng["type"] and eng["stack"]:
        out(f"Likely stack: {', '.join(eng['stack'])}")
    out(f"Progress: {st['done']} of {st['total']} steps done")
    out()
    width = max(len(s["label"]) for s in st["stages"])
    for s in st["stages"]:
        words = STATUS_WORDS.get(s["status"], s["status"])
        if s["note"] and s["status"] in ("doing", "blocked"):
            words = f"{words}: {s['note']}"
        out(f"  {GLYPH.get(s['status'], '?')}  {s['label'].ljust(width)}  {words}".rstrip())
    out()
    out(f"Next: {st['nextText']}")
    if st["next"] is not None:
        out('Press Continue, or type "continue".')
    proto = data.get("prototype") or {}
    if proto.get("frozenAt"):
        out(f"The prototype is frozen at version {proto.get('version')} ({fmt_when(proto['frozenAt'])}).")
    out()
    if st["deliverables"]:
        out("Ready to open:")
        lw = max(len(d["label"]) for d in st["deliverables"])
        for d in st["deliverables"]:
            out(f"  {d['label'].ljust(lw)}  {d['path']}")
    else:
        out("Nothing to open yet.")
    return 0


def cmd_stage(root: Path, stage: str, status: str, note: str | None, background: bool = False) -> int:
    data = dcstate.set_stage(root, stage, status, no_dashes(note) if note else None, background)
    nxt = dcstate.next_stage(data)
    out(f"{stage_label(stage)}: {status}.")
    out(f"Next stage: {nxt or 'none'}")
    return 0


def cmd_timings(root: Path, as_json: bool) -> int:
    """How long each stage took (from its first doing to done), for tuning the pipeline."""
    data = load(root)
    rows, total = [], 0
    for s in dcstate.STAGES:
        e = data["stages"][s["id"]]
        secs = e.get("seconds")
        rows.append({"id": s["id"], "label": s["label"], "status": e.get("status"), "seconds": secs,
                     "startedAt": e.get("startedAt"), "doneAt": e.get("updatedAt") if e.get("status") == "done" else None})
    starts = [dcstate.parse_iso(r["startedAt"]) for r in rows if r["startedAt"]]
    ends = [dcstate.parse_iso(r["doneAt"]) for r in rows if r["doneAt"]]
    if starts and ends:
        total = round((max(ends) - min(starts)).total_seconds())
    try:   # build time apart from team time, and tokens and cost (usage.py, 1.7.0)
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import usage  # noqa: E402
        use = usage.report(root)
    except Exception as e:  # never let the readout break the timings
        use = {"error": f"{type(e).__name__}: {e}"}
    if as_json:
        out(json.dumps({"stages": rows, "wallSeconds": total, "usage": use}, indent=2, default=str))
        return 0
    for r in rows:
        t = "" if r["seconds"] is None else f"{r['seconds'] // 60}m {r['seconds'] % 60:02d}s"
        out(f"{r['label']:<12} {r['status'] or '':<8} {t}")
    if total:
        out(f"{'Start to end':<12} {'':<8} {total // 60}m {total % 60:02d}s (wall clock; parallel stages overlap)")
    t = use.get("totals") if isinstance(use, dict) else None
    if t:
        out(f"Waiting on the team at checkpoints: {t['teamSeconds'] // 60}m. "
            f"Tokens: {t['tokens']:,} (about US${t['cost']:.2f} at API list prices). "
            "Per stage: python _tools/scaffold/usage.py")
    return 0


def cmd_next(root: Path) -> int:
    out(dcstate.next_stage(load(root)) or "none")
    return 0


def cmd_feedback(root: Path, text: str) -> int:
    text = " ".join(no_dashes(text).split())
    if not text:
        raise SystemExit("Nothing to record: the feedback text is empty.")
    path = root / dcstate.STATE_DIR / "feedback.md"
    ensure_text_file(path, FEEDBACK_HEADER)
    stamp = fmt_when(dcstate.now_iso())
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(f"- {stamp}: {text}\n")
    dcstate.log(root, f"feedback recorded: {text[:80]}")
    out(f"Recorded in feedback.md ({stamp}).")
    return 0


def cmd_mode(root: Path) -> int:
    out(dcstate.normalise(load(root)).get("mode", "guided"))
    return 0


def cmd_decide(root: Path, stage: str, question: str, answer: str, why: str | None) -> int:
    """Autopilot: record a choice taken without asking, so the person can review it at handover."""
    q, a = " ".join(no_dashes(question).split()), " ".join(no_dashes(answer).split())
    if not q or not a:
        raise SystemExit("A decision needs the question and the answer taken.")
    reason = " ".join(no_dashes(why or "").split())
    path = root / dcstate.STATE_DIR / "decisions.md"
    ensure_text_file(path, DECISIONS_HEADER)
    stamp = fmt_when(dcstate.now_iso())
    line = f"- {stamp} [{stage}] {q} **{a}**" + (f" ({reason})" if reason else "")
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")
    dcstate.log(root, f"decided on autopilot [{stage}]: {q[:60]} -> {a[:40]}")
    out(f"Decision recorded ({stamp}).")
    return 0


def cmd_freeze(root: Path, as_json: bool) -> int:
    data = load(root)
    proto = data.get("prototype") or {}
    was = proto.get("frozenAt")
    proto["version"] = int(proto.get("version") or 0) + 1
    proto["frozenAt"] = dcstate.now_iso()
    proto.setdefault("file", None)
    data["prototype"] = proto
    dcstate.save(root, data)
    dcstate.log(root, f"prototype frozen at version {proto['version']}")
    if as_json:
        out(json.dumps({"version": proto["version"], "frozenAt": proto["frozenAt"],
                        "wasFrozenAt": was}, ensure_ascii=False))
        return 0
    out(f"Prototype frozen: version {proto['version']}, {fmt_when(proto['frozenAt'])}.")
    if was:
        out(f"It was already frozen ({fmt_when(was)}); stamped again as a new version.")
    out("No more prototype edits until the user explicitly asks to unfreeze "
        "(dc.py set prototype.frozenAt null).")
    return 0


def cmd_name(root: Path, kind: str, as_path: bool) -> int:
    if kind not in dcstate.DELIVERABLES:
        raise SystemExit(f"Unknown kind '{kind}'. Kinds: {', '.join(dcstate.DELIVERABLES)}")
    data = load(root)
    if as_path:
        out(str(dcstate.deliverable_path(root, data, kind).resolve()))
    else:
        out(dcstate.deliverable_name(data, kind))
    return 0


def _validate(key: str, value) -> None:
    parts = key.split(".")
    top = parts[0]
    if top in ("stages",):
        raise SystemExit("Stages change only through: dc.py stage <id> <status> [--note \"...\"]")
    if top in ("schema", "createdAt", "updatedAt", "createdBy"):
        raise SystemExit(f"'{top}' is managed by the tools and cannot be set by hand.")
    if top in ENUMS and len(parts) == 1 and value not in ENUMS[top]:
        raise SystemExit(f"{top} must be one of: {', '.join(ENUMS[top])}")
    if top in ("artefacts", "consents") and len(parts) == 2 and not isinstance(value, bool):
        raise SystemExit(f"{key} must be true or false.")
    if top in ("customer", "project") and len(parts) == 1 and not (isinstance(value, str) and value.strip()):
        raise SystemExit(f"{top} must be a non-empty name.")
    if key == "existingSystem" and value is not None and not (isinstance(value, str) and value.strip()):
        raise SystemExit("existingSystem is a short plain note of the product they already have, or null.")
    if key == "demoDate" and value is not None:
        if not (isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)):
            raise SystemExit("demoDate must be YYYY-MM-DD (as JSON, with quotes) or null.")
        datetime.strptime(value, "%Y-%m-%d")
    if top == "engagement":
        _validate_engagement(key, value)


def engagement_types_text() -> str:
    return "; ".join(f"{k} ({v['label']})" for k, v in dcstate.ENGAGEMENT_TYPES.items())


def _validate_engagement(key: str, value) -> None:
    """engagement.* (DESIGN.md section 18): the type must be one dcstate knows, and every part keeps its shape."""
    parts = key.split(".")
    if len(parts) == 1:
        if not isinstance(value, dict):
            raise SystemExit('engagement is a group: set one part, for example engagement.type "outsystems-odc", '
                             "or give the whole group as a JSON object.")
        unknown = [k for k in value if k not in ENGAGEMENT_KEYS]
        if unknown:
            raise SystemExit(f"engagement has no part called {', '.join(unknown)}. Parts: {', '.join(ENGAGEMENT_KEYS)}.")
        for k, v in value.items():
            if k != "confirmedAt":
                _validate_engagement(f"engagement.{k}", v)
        if value.get("confirmed") and not value.get("type"):
            raise SystemExit("An engagement cannot be confirmed without its type.")
        return
    if len(parts) != 2 or parts[1] not in ENGAGEMENT_KEYS:
        raise SystemExit(f"engagement has no part called {'.'.join(parts[1:])}. Parts: {', '.join(ENGAGEMENT_KEYS)}.")
    part = parts[1]
    if part == "type" and value is not None and value not in dcstate.ENGAGEMENT_TYPES:
        raise SystemExit(f"engagement.type must be one of: {engagement_types_text()}; or null while it is not known.")
    if part == "label" and value is not None and not (isinstance(value, str) and value.strip()):
        raise SystemExit("engagement.label is a short plain name, or null for the type's own name.")
    if part == "stack" and not (isinstance(value, list) and all(isinstance(s, str) and s.strip() for s in value)):
        raise SystemExit('engagement.stack is a list of names, for example ["OutSystems Developer Cloud", "OutSystems UI"].')
    if part == "confidence" and value is not None and value not in CONFIDENCE:
        raise SystemExit(f"engagement.confidence must be one of: {', '.join(CONFIDENCE)}; or null.")
    if part == "confirmed" and not isinstance(value, bool):
        raise SystemExit("engagement.confirmed must be true or false.")
    if part == "confirmedAt":
        raise SystemExit("engagement.confirmedAt is stamped by the tools when engagement.confirmed is set to true.")
    if part == "evidence":
        if not isinstance(value, list):
            raise SystemExit('engagement.evidence is a list such as [{"doc": "00_Inputs/brief.pdf", "ref": "p4", '
                             '"quote": "short paraphrase"}].')
        for i, ev in enumerate(value):
            if not (isinstance(ev, dict) and isinstance(ev.get("doc"), str) and ev["doc"].strip()):
                raise SystemExit(f"engagement.evidence[{i}] needs doc: the file (or \"onboarding\") it comes from.")
            extra = [k for k in ev if k not in ("doc", "ref", "quote")]
            if extra:
                raise SystemExit(f"engagement.evidence[{i}] has {', '.join(extra)}; each piece has only doc, ref and quote.")


def settle_engagement(data: dict, before: dict, key: str, value) -> list[str]:
    """After an engagement.* change: keep the label and likely stack in step with the type, and the
    confirmation honest (a new type needs confirming again; confirming stamps the time)."""
    eng = data.get("engagement")
    if not isinstance(eng, dict):
        eng = data["engagement"] = {}
    for k, v in dcstate.DEFAULT_ENGAGEMENT.items():
        eng.setdefault(k, list(v) if isinstance(v, list) else v)
    notes = []
    old_t, new_t = before.get("type"), eng.get("type")
    old_def = dcstate.ENGAGEMENT_TYPES.get(old_t) or {}
    new_def = dcstate.ENGAGEMENT_TYPES.get(new_t) or {}
    whole = key == "engagement"
    if new_t != old_t or whole:
        if not (whole and value.get("label")) and key != "engagement.label" and \
                (not eng.get("label") or eng.get("label") == old_def.get("label")):
            eng["label"] = new_def.get("label")
        if not (whole and value.get("stack")) and key != "engagement.stack" and \
                (not eng.get("stack") or list(eng.get("stack") or []) == list(old_def.get("stack") or [])):
            eng["stack"] = list(new_def.get("stack") or [])
    if new_t != old_t and before.get("confirmed") and not (whole and "confirmed" in value):
        eng["confirmed"] = False
        notes.append("The engagement type changed, so it needs confirming with the person again.")
    if not new_t:
        eng["confirmed"] = False
    if eng.get("confirmed"):
        if not before.get("confirmed") or not eng.get("confirmedAt") or new_t != old_t:
            eng["confirmedAt"] = dcstate.now_iso()
    else:
        eng["confirmedAt"] = None
    return notes


def cmd_set(root: Path, key: str, raw: str) -> int:
    key = key.strip().strip(".")
    if not key:
        raise SystemExit("Give a key, for example consents.neuralVoice")
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        value = raw  # a bare word is taken as text
    value = no_dashes(value)
    if key == "engagement.stack" and isinstance(value, str):
        value = [s.strip() for s in value.split(",") if s.strip()]   # "A, B, C" is a list too
    _validate(key, value)
    data = load(root)
    if key == "existingSystem" and value is not None and data.get("projectType") == "modernisation":
        raise SystemExit("existingSystem is for a new build that adds to a product they already have. "
                         "This project is a modernisation; set projectType to \"new-build\" first if that is wrong.")
    if key == "engagement.confirmed" and value and not (data.get("engagement") or {}).get("type"):
        raise SystemExit('Set the engagement type first (dc.py set engagement.type "outsystems-odc"), then confirm it.')
    before = json.loads(json.dumps(data.get("engagement") or {}))
    parts = key.split(".")
    cur = data
    for p in parts[:-1]:
        nxt = cur.get(p)
        if nxt is None:
            nxt = cur[p] = {}
        elif not isinstance(nxt, dict):
            raise SystemExit(f"'{p}' holds a value, not a group, so '{key}' cannot be set.")
        cur = nxt
    old = cur.get(parts[-1])
    cur[parts[-1]] = value
    notes = []
    if parts[0] == "artefacts":
        # Switching an optional artefact back on brings its skipped stage back to todo.
        for s in dcstate.STAGES:
            opt = s["optional"]
            if opt and data["artefacts"].get(opt) and data["stages"][s["id"]].get("status") == "skipped":
                data["stages"][s["id"]] = {"status": "todo", "updatedAt": dcstate.now_iso()}
    if parts[0] == "engagement":
        notes = settle_engagement(data, before, key, value)
    data = dcstate.normalise(data)
    dcstate.save(root, data)
    shown = json.dumps(value, ensure_ascii=False)
    dcstate.log(root, f"set {key} = {shown}")
    out(f"Set {key} to {shown} (was {json.dumps(old, ensure_ascii=False)}).")
    if parts[0] == "engagement":
        out(engagement_line(engagement_view(data)))
    for n in notes:
        out(n)
    return 0


# ---------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--project", default=argparse.SUPPRESS,
                        help="project folder (default: found from the current folder)")
    ap = argparse.ArgumentParser(prog="dc.py", parents=[common],
                                 description="Demo Builder project state.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("status", parents=[common], help="plain summary")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("stage", parents=[common], help="set a stage status")
    p.add_argument("id", choices=dcstate.STAGE_IDS)
    p.add_argument("status", choices=dcstate.STATUSES)
    p.add_argument("--note")
    p.add_argument("--background", action="store_true",
                   help="autopilot fast lane: a background agent runs this stage; dc next passes over it")
    p = sub.add_parser("timings", parents=[common], help="how long each stage took")
    p.add_argument("--json", action="store_true")
    sub.add_parser("next", parents=[common], help="print the next stage id")
    p = sub.add_parser("feedback", parents=[common], help="record a user correction")
    p.add_argument("text", nargs="+")
    p = sub.add_parser("freeze", parents=[common], help="freeze the prototype")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("name", parents=[common], help="deliverable file name")
    p.add_argument("kind", choices=list(dcstate.DELIVERABLES))
    p.add_argument("--path", action="store_true", help="print the full path instead")
    sub.add_parser("mode", parents=[common], help="print checkpoints, autopilot or guided")
    p = sub.add_parser("decide", parents=[common], help="autopilot: record a choice made without asking")
    p.add_argument("stage")
    p.add_argument("question")
    p.add_argument("answer")
    p.add_argument("--why")
    p = sub.add_parser("set", parents=[common], help="set a value in project.json")
    p.add_argument("key")
    p.add_argument("value")
    args = ap.parse_args(argv)

    root = resolve_root(getattr(args, "project", None))
    if args.cmd in ("stage", "feedback", "decide", "freeze", "set"):
        # Stages can run in parallel (autopilot): every write holds the project lock.
        with dcstate.ProjectLock(root):
            return dispatch(args, root, ap)
    return dispatch(args, root, ap)


def dispatch(args, root: Path, ap) -> int:
    if args.cmd == "status":
        return cmd_status(root, args.json)
    if args.cmd == "stage":
        return cmd_stage(root, args.id, args.status, args.note, args.background)
    if args.cmd == "timings":
        return cmd_timings(root, args.json)
    if args.cmd == "next":
        return cmd_next(root)
    if args.cmd == "feedback":
        return cmd_feedback(root, " ".join(args.text))
    if args.cmd == "mode":
        return cmd_mode(root)
    if args.cmd == "decide":
        return cmd_decide(root, args.stage, args.question, args.answer, args.why)
    if args.cmd == "freeze":
        return cmd_freeze(root, args.json)
    if args.cmd == "name":
        return cmd_name(root, args.kind, args.path)
    if args.cmd == "set":
        return cmd_set(root, args.key, args.value)
    ap.error(f"unknown command {args.cmd}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
