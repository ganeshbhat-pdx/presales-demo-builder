"""Demo Builder project state: <project>/.demo-builder/project.json.

Every tool imports this module rather than touching project.json by hand, so
the file has one writer and one shape. See docs/DESIGN.md section 3.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path

SCHEMA = 1

# Order is the pipeline order. `optional` names the artefacts toggle that
# switches a stage off; a stage whose toggle is false is "skipped".
STAGES = [
    {"id": "setup", "label": "Set up", "optional": None},
    {"id": "intake", "label": "Read inputs", "optional": None},
    {"id": "research", "label": "Research", "optional": None},
    {"id": "expert", "label": "Expert", "optional": "instantExpert"},
    {"id": "plan", "label": "Plan", "optional": None},
    {"id": "prototype", "label": "Prototype", "optional": None},
    {"id": "verify", "label": "Test", "optional": None},
    {"id": "script", "label": "Demo script", "optional": "demoScript"},
    {"id": "briefing", "label": "For PDX", "optional": "forPdxBriefing"},
    {"id": "brd", "label": "BRD", "optional": "brd"},
    {"id": "sizing", "label": "Sizing", "optional": "sizingWorkbook"},
    {"id": "handover", "label": "Handover", "optional": None},
]
STAGE_IDS = [s["id"] for s in STAGES]
STATUSES = ("todo", "doing", "done", "skipped", "blocked")

DEFAULT_ARTEFACTS = {
    "prototype": True,
    "demoScript": True,
    "runSheet": True,
    "forPdxBriefing": True,
    "instantExpert": True,
    "brd": True,
    "sizingWorkbook": False,
    "clientPitch": False,   # v1: the client pitch deck; old projects never had one
}
DEFAULT_CONSENTS = {"webResearch": True, "neuralVoice": False}

# What kind of engagement this is, and the likely stack. Intake infers it from the documents
# (with evidence and a confidence), the plan confirms it with the person, and solution design,
# the blueprint, the BRD and sizing read it. See docs/DESIGN.md section 18.
ENGAGEMENT_TYPES = {
    "outsystems-odc": {"label": "OutSystems Developer Cloud (ODC)",
                       "stack": ["OutSystems Developer Cloud", "OutSystems UI", "ODC Portal", "REST and connectors"]},
    "outsystems-o11": {"label": "OutSystems 11",
                       "stack": ["OutSystems 11", "Service Studio", "OutSystems UI", "Integration Studio"]},
    "outsystems-agentic": {"label": "Agentic OutSystems (AI agents on ODC)",
                           "stack": ["OutSystems Developer Cloud", "OutSystems AI agents and Mentor", "LLM provider", "OutSystems UI"]},
    "ai-first": {"label": "AI-first agentic solution",
                 "stack": ["Agentic AI (LLM and agent framework)", "MCP or tool integrations", "Web front end", "Retrieval over the customer's knowledge"]},
    "other": {"label": "Another platform or not decided", "stack": []},
}
DEFAULT_ENGAGEMENT = {"type": None, "label": None, "stack": [], "confidence": None,
                      "evidence": [], "confirmed": False, "confirmedAt": None}

STATE_DIR = ".demo-builder"
# checkpoints (the default since 1.7.0): runs by itself and stops at the three team review moments;
# autopilot: runs start to finish (only the design pick stops it); guided: stops at every checkpoint.
MODES = ("checkpoints", "autopilot", "guided")
BUILT_BY = "built-by.json"
STATE_FILE = "project.json"


def parse_iso(text: str):
    from datetime import datetime
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def state_path(root: Path | str) -> Path:
    return Path(root) / STATE_DIR / STATE_FILE


def find_root(start: Path | str | None = None) -> Path | None:
    """Walk up from `start` (default: cwd) to the folder holding .demo-builder/project.json."""
    here = Path(start or os.getcwd()).resolve()
    for p in [here, *here.parents]:
        if state_path(p).is_file():
            return p
    return None


def require_root(start: Path | str | None = None) -> Path:
    root = find_root(start)
    if root is None:
        raise SystemExit(
            "Not a Demo Builder project: no .demo-builder/project.json here or above. "
            "Run /demo-builder:new-demo first."
        )
    return root


def load(root: Path | str) -> dict:
    with open(state_path(root), encoding="utf-8") as f:
        return json.load(f)


class ProjectLock:
    """A cross-process lock on project.json, so stages running in parallel never lose each
    other's writes (load, change, save happens under it). A lock older than 30 s is stale."""

    def __init__(self, root: Path | str, wait: float = 20.0):
        self.path = state_path(root).parent / ".lock"
        self.wait = wait
        self.held = False

    def __enter__(self):
        import time
        self.path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + self.wait
        while True:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                self.held = True
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > 30:
                        self.path.unlink()
                        continue
                except FileNotFoundError:
                    continue
                if time.monotonic() > deadline:
                    return self  # never block the build: carry on unlocked, as before
                time.sleep(0.05)

    def __exit__(self, *exc):
        if self.held:
            try:
                self.path.unlink()
            except FileNotFoundError:
                pass
        return False


def save(root: Path | str, data: dict) -> None:
    """Atomic write: temp file in the same folder, then os.replace."""
    path = state_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    data["updatedAt"] = now_iso()
    fd, tmp = tempfile.mkstemp(prefix=".project.", suffix=".json", dir=path.parent)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def normalise(data: dict) -> dict:
    """Fill defaults so older or hand-written files read the same way."""
    data.setdefault("schema", SCHEMA)
    arts = {**DEFAULT_ARTEFACTS, **(data.get("artefacts") or {})}
    data["artefacts"] = arts
    data["consents"] = {**DEFAULT_CONSENTS, **(data.get("consents") or {})}
    stages = data.get("stages") or {}
    for s in STAGES:
        cur = stages.get(s["id"]) or {"status": "todo"}
        if s["optional"] and not arts.get(s["optional"], True) and cur.get("status") == "todo":
            cur["status"] = "skipped"
        stages[s["id"]] = cur
    data["stages"] = stages
    data.setdefault("prototype", {"file": None, "version": 0, "frozenAt": None})
    data.setdefault("toolchain", {})
    # The one-click brief (v1) and what is left to infer; older projects have neither.
    brief = data.get("brief") if isinstance(data.get("brief"), dict) else {}
    data["brief"] = {k: brief.get(k) or "" for k in ("need", "driver", "companySize", "users")}
    person = brief.get("presentingTo")
    if isinstance(person, dict) and (person.get("name") or person.get("role")):
        # Private: the client reviewer's subject. Never printed into a deliverable.
        data["brief"]["presentingTo"] = {"name": person.get("name") or "", "role": person.get("role") or ""}
    infer = data.get("infer") if isinstance(data.get("infer"), dict) else {}
    data["infer"] = {"projectType": bool(infer.get("projectType")), "releaseModel": bool(infer.get("releaseModel"))}
    # Projects made before autopilot existed keep stopping at checkpoints.
    if data.get("mode") not in MODES:
        data["mode"] = "guided"
    eng = {**DEFAULT_ENGAGEMENT, **(data.get("engagement") or {})}
    if eng["type"] in ENGAGEMENT_TYPES and not eng["label"]:
        eng["label"] = ENGAGEMENT_TYPES[eng["type"]]["label"]
    data["engagement"] = eng
    return data


def set_stage(root: Path | str, stage: str, status: str, note: str | None = None,
              background: bool = False) -> dict:
    if stage not in STAGE_IDS:
        raise SystemExit(f"Unknown stage '{stage}'. Stages: {', '.join(STAGE_IDS)}")
    if status not in STATUSES:
        raise SystemExit(f"Unknown status '{status}'. Statuses: {', '.join(STATUSES)}")
    data = normalise(load(root))
    before = data["stages"].get(stage) or {}
    stamp = now_iso()
    entry = {"status": status, "updatedAt": stamp}
    # Timings: when a stage started, and how long it took once done (dc timings).
    started = stamp if status == "doing" and before.get("status") != "doing" else before.get("startedAt")
    if started and status in ("doing", "done", "blocked"):
        entry["startedAt"] = started
    if status == "done" and started:
        try:
            entry["seconds"] = max(0, round((parse_iso(stamp) - parse_iso(started)).total_seconds()))
        except ValueError:
            pass
    # A stage running in a background agent (autopilot fast lane): dc next passes over it.
    if status == "doing" and (background or before.get("background")):
        entry["background"] = True
    if note:
        entry["note"] = note
    data["stages"][stage] = entry
    save(root, data)
    log(root, f"stage {stage} -> {status}" + (f": {note}" if note else ""))
    return data


def background_stages(data: dict) -> list[str]:
    """Stages a background agent is running now (autopilot fast lane)."""
    data = normalise(data)
    return [s["id"] for s in STAGES
            if data["stages"][s["id"]].get("status") == "doing" and data["stages"][s["id"]].get("background")]


def next_stage(data: dict) -> str | None:
    """First stage that is not done or skipped, passing over stages running in the background.
    Handover waits for them: while one runs and only handover is left, the answer is "wait"."""
    data = normalise(data)
    running = background_stages(data)
    for s in STAGES:
        if s["id"] in running:
            continue
        if data["stages"][s["id"]]["status"] not in ("done", "skipped"):
            if s["id"] == "handover" and running:
                return "wait"
            return s["id"]
    if running:
        return "wait"
    return None


def log(root: Path | str, line: str) -> None:
    p = Path(root) / STATE_DIR / "log.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8", newline="\n") as f:
        f.write(f"- {now_iso()} {line}\n")


_ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_DASHES = re.compile("[‒–—―−]")


def clean_name(s: str) -> str:
    """Safe for a file name on Windows and macOS. No em or en dashes, ever."""
    s = _DASHES.sub("-", s or "")
    s = _ILLEGAL.sub("", s)
    return re.sub(r"\s+", " ", s).strip().rstrip(".")


DELIVERABLES = {
    "prototype": "{who} - Prototype.html",
    "demoScript": "{who} - Demo Script.md",
    "runSheet": "{who} - Presenter Run-Sheet.html",
    "instantExpert": "{who} - Instant Expert.html",
    "solutionBlueprint": "{who} - Solution Blueprint.html",
    "pdxGuide": "{who} - For PDX Guide.pdf",
    "brd": "{customer} {project} - Business Requirements Document.pdf",
    "sizingWorkbook": "{customer} {project} - Sizing Workbook.xlsx",
    "clientPitch": "{who} - Client Pitch.html",
}


def deliverable_name(data: dict, kind: str) -> str:
    """Root-level deliverable file name. `who` is '<Customer> <App>' (app falls back to project)."""
    customer = clean_name(data.get("customer", "Customer"))
    project = clean_name(data.get("project", "Project"))
    app = clean_name(data.get("appName") or project)
    who = app if app.lower().startswith(customer.lower()) else f"{customer} {app}"
    return clean_name(DELIVERABLES[kind].format(who=who, customer=customer, project=project))


def deliverable_path(root: Path | str, data: dict, kind: str) -> Path:
    return Path(root) / deliverable_name(data, kind)


# ------------------------------------------------------------------ provenance
def file_sha(path: Path | str) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stamp_built(root: Path | str, kind: str, path: Path | str, tool: str) -> None:
    """Record that a deliverable was made by its own stage's builder (the handover gate checks it,
    so a BRD or workbook written any other way is caught)."""
    p = Path(root) / STATE_DIR / BUILT_BY
    try:
        rec = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except (OSError, ValueError):
        rec = {}
    rec[kind] = {"file": Path(path).name, "sha256": file_sha(path), "tool": tool, "at": now_iso()}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def built_by(root: Path | str) -> dict:
    p = Path(root) / STATE_DIR / BUILT_BY
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except (OSError, ValueError):
        return {}
