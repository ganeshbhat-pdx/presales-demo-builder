"""The refine loop's log, snapshots and undo (docs/DESIGN.md 17.2).

One JSON line per event in .demo-creator/refine.jsonl:
  {ts, event, stage, round, notes[], changes[], pins:{open,done}, approved, ...}
event is open | snapshot | pins | round | next | undo | approved | closed. A loop for a checkpoint is open
from its "open" until its "approved" or "closed". Snapshots live in
.demo-creator/refine/<stage>/<loop>/round-<n>/ (the files the stage builds from plus its deliverable),
so "Undo the last round" puts every one of them back.

  python _tools/refine/refine_log.py open --stage prototype            start a loop (round 1)
  python _tools/refine/refine_log.py snapshot --stage prototype        before applying a round's changes
  python _tools/refine/refine_log.py pins --stage prototype --open 3 --done 1   (or --pins-json <file>)
  python _tools/refine/refine_log.py round --stage prototype --note "..." --change "..." [--pins-json <file>]
  python _tools/refine/refine_log.py next --stage prototype            "Another round": collect notes for round n+1
  python _tools/refine/refine_log.py undo --stage prototype            put back the last round's snapshot
  python _tools/refine/refine_log.py approve --stage prototype         "Perfect, carry on": closes the loop
  python _tools/refine/refine_log.py close --stage prototype           stop without approving (paused)
  python _tools/refine/refine_log.py status [--stage X] [--json]       the open loop, for the band
  python _tools/refine/refine_log.py read [--stage X] [--last N] [--json]
`append` is another name for `round`. Every command takes --project <root>.

Checkpoints: research, expert, plan, blueprint, prototype, script, briefing, brd (and any stage id).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

LOG = "refine.jsonl"
SNAP_DIR = "refine"
LABELS = {"research": "Research", "expert": "Instant Expert", "plan": "Plan", "blueprint": "Solution Blueprint",
          "prototype": "Prototype", "verify": "Test", "script": "Demo script and run-sheet",
          "briefing": "For PDX briefing", "brd": "BRD", "sizing": "Sizing", "handover": "Handover",
          "studio": "Demo Studio", "setup": "Set up", "intake": "Read inputs"}
# what a snapshot holds per checkpoint: "@kind" is a root deliverable, anything else a project path
SNAP = {
    "research": ["01_Research/research.md", "01_Research/board.json", "01_Research/palette.json",
                 "01_Research/site-colours.json", ".demo-creator/studio/index.html"],
    "expert": ["@instantExpert", "04_Demo/expert/expert.json", "04_Demo/expert/expert.md",
               "04_Demo/expert/summary.json"],
    "plan": ["02_Requirements/brief.md", "02_Requirements/plan.md", "02_Requirements/reqs.json",
             "02_Requirements/counts.json", "02_Requirements/gap-analysis.md", ".demo-creator/studio/index.html"],
    "blueprint": ["02_Requirements/blueprint.json", "@solutionBlueprint"],
    "prototype": ["@prototype"],
    "script": ["04_Demo/presenter-script.json", "@demoScript", "@runSheet"],
    "briefing": ["04_Demo/briefing/briefing.json", "@prototype"],
    "brd": ["05_BRD/brd.json", "05_BRD/figures.json", "@brd"],
    "sizing": ["@sizingWorkbook"],
}
EVENTS = ("open", "snapshot", "pins", "round", "next", "undo", "approved", "closed")


# ---------------------------------------------------------------- reading and writing the log
def xp(p, force: bool = False) -> Path:
    """Windows refuses paths over 260 characters unless they carry the extended prefix.

    force=True prefixes any length: needed for a folder whose own path is short but whose
    contents are long (shutil.rmtree walks below the path it is given)."""
    s = str(Path(p).absolute())
    pre = chr(92) * 2 + "?" + chr(92)
    if os.name == "nt" and (force or len(s) > 240) and not s.startswith(pre):
        return Path(pre + s)
    return Path(p)


def route_arg(value: str | None) -> str:
    """A screen or section given on the command line, as the page's address ending.

    "board?role=x" and "#/board?role=x" both mean the route "#/board?role=x"; "#jargon" stays a
    section anchor. Git Bash rewrites an argument that starts with a slash into a Windows path
    ("#/welcome" arrives as "#C:/Program Files/Git/welcome"); that is undone here.
    """
    v = (value or "").strip().replace(chr(92), "/")
    if not v:
        return ""
    m = re.match(r"^(#?)([A-Za-z]:/.*)$", v)
    if m:
        tail = m.group(2)
        roots = []
        exe = os.environ.get("EXEPATH")
        if exe:
            roots += [Path(exe).as_posix(), Path(exe).parent.as_posix()]
        roots += ["C:/Program Files/Git/usr", "C:/Program Files/Git", "C:/Program Files (x86)/Git"]
        for r in sorted(set(roots), key=len, reverse=True):
            r = r.rstrip("/") + "/"
            if tail.lower().startswith(r.lower()):
                return "#/" + tail[len(r):]
    if v.startswith("#"):
        return v
    if v.startswith("/"):
        return "#" + v
    return "#/" + v


def log_path(root: Path) -> Path:
    return Path(root) / dcstate.STATE_DIR / LOG


def read(root: Path) -> list[dict]:
    p = xp(log_path(root))
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict):
            out.append(rec)
    return out


def append(root: Path, rec: dict) -> dict:
    base = {"ts": dcstate.now_iso(), "event": "round", "stage": None, "round": None, "notes": [], "changes": [],
            "pins": {"open": 0, "done": 0}, "approved": False}
    base.update({k: v for k, v in rec.items() if v is not None})
    p = xp(log_path(root))
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(base, ensure_ascii=False) + "\n")
    return base


def loops(records: list[dict]) -> list[dict]:
    """Group records into loops: each starts at an 'open' and ends at 'approved' or 'closed'."""
    out, cur = [], {}
    for r in records:
        stg = r.get("stage")
        if r.get("event") == "open":
            if stg in cur:
                cur[stg]["ended"] = "superseded"
            cur[stg] = {"stage": stg, "records": [r], "ended": None}
            out.append(cur[stg])
            continue
        loop = cur.get(stg)
        if loop is None:
            loop = {"stage": stg, "records": [], "ended": None}
            cur[stg] = loop
            out.append(loop)
        loop["records"].append(r)
        if r.get("event") in ("approved", "closed"):
            loop["ended"] = r["event"]
            cur.pop(stg, None)
    return out


def summarise(loop: dict) -> dict:
    """Where a loop stands: round n and its phase (collecting notes, applying, applied), pins, changes."""
    recs = loop["records"]
    undone = {r.get("round") for r in recs if r.get("event") == "undo"}
    numbered = [r["round"] for r in recs if r.get("event") in ("round", "snapshot", "undo") and isinstance(r.get("round"), int)]
    max_seen = max(numbered + [0])
    phase_rec = next((r for r in reversed(recs) if r.get("event") in ("open", "snapshot", "round", "undo", "next")), {})
    ev = phase_rec.get("event", "open")
    changes, notes = [], []
    if ev == "snapshot":
        phase, rnd = "applying", phase_rec.get("round") or max_seen
    elif ev == "round":
        phase, rnd = "applied", phase_rec.get("round") or max_seen
        changes, notes = phase_rec.get("changes") or [], phase_rec.get("notes") or []
    else:
        phase, rnd = "collecting", max_seen + 1
        notes = [n for r in recs if r.get("event") == "pins" and recs.index(r) > recs.index(phase_rec)
                 for n in (r.get("notes") or [])] if phase_rec else []
    pins = {"open": 0, "done": 0}
    for r in recs:
        if r.get("event") != "snapshot" and isinstance(r.get("pins"), dict):
            pins = {"open": int(r["pins"].get("open") or 0), "done": int(r["pins"].get("done") or 0)}
    logged = {r.get("round") for r in recs if r.get("event") == "round"} - undone
    can_undo = any(r.get("round") not in undone for r in recs if r.get("event") == "snapshot")
    stg = loop["stage"]
    return {"open": loop["ended"] is None, "stage": stg, "label": LABELS.get(stg, (stg or "").capitalize()),
            "artefact": next((r.get("artefact") for r in recs if r.get("artefact")), None),
            "loop": next((r.get("loop") for r in recs if r.get("loop")), None),
            "round": rnd, "phase": phase, "roundsLogged": len(logged),
            "undone": sorted(x for x in undone if isinstance(x, int)), "pins": pins, "changes": changes,
            "notes": notes, "canUndo": can_undo, "approved": loop["ended"] == "approved",
            "ended": loop["ended"], "startedAt": recs[0].get("ts") if recs else None,
            "updatedAt": recs[-1].get("ts") if recs else None}


def open_loop(root: Path, stage: str | None = None) -> dict | None:
    """The newest open loop (for one stage when given), summarised; None when nothing is open."""
    for loop in reversed(loops(read(root))):
        if loop["ended"] is None and (stage is None or loop["stage"] == stage):
            return summarise(loop)
    return None


def require_loop(root: Path, stage: str) -> dict:
    loop = open_loop(root, stage)
    if not loop:
        raise SystemExit(f"No refine loop is open for {stage}. Start one with: refine_log.py open --stage {stage}")
    return loop


# ---------------------------------------------------------------- snapshots
def snap_targets(root: Path, stage: str, extra: list[str] | None = None) -> list[str]:
    """Project-relative paths a snapshot of this checkpoint holds (whether or not they exist yet)."""
    data = {}
    try:
        data = dcstate.normalise(dcstate.load(root))
    except (OSError, json.JSONDecodeError):
        pass
    out = []
    for item in SNAP.get(stage, []) + list(extra or []):
        if item.startswith("@"):
            kind = item[1:]
            if kind == "prototype" and (data.get("prototype") or {}).get("file"):
                out.append(data["prototype"]["file"])
            elif data and kind in dcstate.DELIVERABLES:
                out.append(dcstate.deliverable_name(data, kind))
        else:
            out.append(item.replace("\\", "/"))
    seen, uniq = set(), []
    for p in out:
        if p not in seen:
            seen.add(p)
            uniq.append(p)
    return uniq


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(xp(p), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def loop_id() -> str:
    """A folder name for one loop's snapshots, so a later loop never reads an earlier one's rounds."""
    from datetime import datetime
    return "loop" + datetime.now().strftime("%Y%m%dT%H%M%S")


def stage_dir(root: Path, stage: str) -> Path:
    return Path(root) / dcstate.STATE_DIR / SNAP_DIR / stage


def current_loop_id(root: Path, stage: str) -> str:
    """The open loop's folder name; else the newest loop folder on disk; else 'loop0'."""
    loop = open_loop(root, stage)
    if loop and loop.get("loop"):
        return loop["loop"]
    base = stage_dir(root, stage)
    if xp(base).is_dir():
        names = sorted(d.name for d in xp(base).iterdir() if d.is_dir() and d.name.startswith("loop"))
        if names:
            return names[-1]
    return "loop0"


def snap_folder(root: Path, stage: str, rnd: int, loop: str | None = None) -> Path:
    return stage_dir(root, stage) / (loop or current_loop_id(root, stage)) / f"round-{rnd}"


def take_snapshot(root: Path, stage: str, rnd: int, extra: list[str] | None = None) -> dict:
    folder = snap_folder(root, stage, rnd)
    if xp(folder).exists():
        shutil.rmtree(xp(folder, force=True))
    xp(folder / "files").mkdir(parents=True)
    manifest = {"stage": stage, "round": rnd, "ts": dcstate.now_iso(), "files": []}
    for rel in snap_targets(root, stage, extra):
        src = Path(root) / rel
        entry = {"path": rel, "existed": xp(src).is_file()}
        if entry["existed"]:
            dst = folder / "files" / rel
            xp(dst.parent).mkdir(parents=True, exist_ok=True)
            shutil.copy2(xp(src), xp(dst))
            entry["sha256"] = sha(src)
            entry["bytes"] = xp(src).stat().st_size
        manifest["files"].append(entry)
    with open(xp(folder / "manifest.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    return manifest


def snapshot_file(root: Path, stage: str, rel: str, rnd: int | None = None) -> Path | None:
    """The snapshot copy of one project file in the current loop, from round `rnd` or the newest
    round that holds it."""
    base = stage_dir(root, stage) / current_loop_id(root, stage)
    if not xp(base).is_dir():
        return None
    rounds = sorted((int(d.name.split("-")[1]) for d in xp(base).iterdir()
                     if d.is_dir() and d.name.startswith("round-") and d.name.split("-")[1].isdigit()), reverse=True)
    for r in ([rnd] if rnd else rounds):
        f = base / f"round-{r}" / "files" / rel
        if xp(f).is_file():
            return f
    return None


def restore(root: Path, stage: str, rnd: int) -> list[str]:
    """Put round `rnd`'s snapshot back. The files it replaces are kept in round-<n>/undone/."""
    folder = snap_folder(root, stage, rnd)
    mf = xp(folder / "manifest.json")
    if not mf.is_file():
        raise SystemExit(f"No snapshot for {stage} round {rnd}, so there is nothing to undo.")
    manifest = json.loads(mf.read_text(encoding="utf-8"))
    undone = folder / "undone"
    did = []
    for e in manifest.get("files", []):
        rel = e["path"]
        cur = Path(root) / rel
        if xp(cur).is_file():
            keep = undone / rel
            xp(keep.parent).mkdir(parents=True, exist_ok=True)
            shutil.copy2(xp(cur), xp(keep))
        if e.get("existed"):
            src = folder / "files" / rel
            if xp(src).is_file() and (not xp(cur).is_file() or sha(cur) != e.get("sha256")):
                xp(cur.parent).mkdir(parents=True, exist_ok=True)
                shutil.copy2(xp(src), xp(cur))
                did.append(f"restored {rel}")
        elif xp(cur).is_file():
            xp(cur).unlink()
            did.append(f"removed {rel} (it did not exist before the round; a copy is in the snapshot's undone folder)")
    return did


# ---------------------------------------------------------------- pins from the browser
def pins_from(path: str | None) -> tuple[dict | None, list[str]]:
    """Counts and notes from the read_pins snippet's output saved to a file ('-' reads stdin)."""
    if not path:
        return None, []
    raw = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise SystemExit(f"The pins file is not JSON ({e}).")
    done_n = None
    if isinstance(data, dict) and isinstance(data.get("open"), list):
        # the READ snippet's shape: {page, route, open: [...], done: <count>}
        done_n = int(data.get("done") or 0)
        data = [dict(p, status="open") for p in data["open"] if isinstance(p, dict)]
    elif isinstance(data, dict) and isinstance(data.get("pins"), list):
        data = data["pins"]
    if not isinstance(data, list):
        raise SystemExit("The pins file should hold the READ snippet's result or a list of pins.")
    open_ = [p for p in data if isinstance(p, dict) and p.get("status") != "done"]
    done = [p for p in data if isinstance(p, dict) and p.get("status") == "done"]
    notes = [f"Pin {p.get('n')}: {str(p.get('note', '')).strip()}" for p in open_ if p.get("note")]
    return {"open": len(open_), "done": done_n if done_n is not None else len(done)}, notes


# ---------------------------------------------------------------- plain output
def status_line(s: dict | None) -> str:
    if not s:
        return "No refine loop is open."
    pins = s["pins"]
    phase = {"collecting": "collecting notes", "applying": "making the changes",
             "applied": "changes made, waiting for your verdict"}[s["phase"]]
    bits = [f"Refining {s['label']}: round {s['round']}, {phase}",
            f"{pins['open']} open pin{'s' if pins['open'] != 1 else ''}"]
    if pins["done"]:
        bits.append(f"{pins['done']} done")
    if s["phase"] == "applied":
        n = len(s["changes"])
        bits.append(f"{n} change{'s' if n != 1 else ''} this round")
    return ", ".join(bits) + "."


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="The refine loop's log, snapshots and undo.")
    ap.add_argument("command", choices=["open", "snapshot", "pins", "round", "append", "next", "undo", "approve", "close", "status", "read"])
    ap.add_argument("--project")
    ap.add_argument("--stage", help="research, expert, plan, blueprint, prototype, script, briefing, brd, ...")
    ap.add_argument("--artefact", help="for open: which review copy the loop uses")
    ap.add_argument("--note", action="append", default=[], help="what the person asked for (repeatable)")
    ap.add_argument("--change", action="append", default=[], help="what was changed (repeatable)")
    ap.add_argument("--file", action="append", default=[], help="for snapshot: an extra project file to keep")
    ap.add_argument("--round", type=int, help="round number (default: the loop's current round)")
    ap.add_argument("--open", dest="pins_open", type=int)
    ap.add_argument("--done", dest="pins_done", type=int)
    ap.add_argument("--pins-json", help="file with the pins the browser snippet returned ('-' for stdin)")
    ap.add_argument("--last", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    cmd = "round" if a.command == "append" else a.command

    if cmd in ("status", "read"):
        if cmd == "status":
            s = open_loop(root, a.stage)
            if a.json:
                print(json.dumps(s or {"open": False}, ensure_ascii=False))
            else:
                print(status_line(s))
                if s and s["phase"] == "applied" and s["changes"]:
                    for c in s["changes"][:8]:
                        print(f"  changed: {c}")
            return 0
        recs = [r for r in read(root) if not a.stage or r.get("stage") == a.stage]
        if a.last:
            recs = recs[-a.last:]
        if a.json:
            print(json.dumps(recs, ensure_ascii=False))
        else:
            for r in recs:
                extra = "; ".join(r.get("changes") or r.get("notes") or [])
                print(f"{r.get('ts', '')[:16]}  {r.get('stage')}  round {r.get('round')}  {r.get('event')}"
                      + (f"  {extra[:120]}" if extra else "") + ("  APPROVED" if r.get("approved") else ""))
            if not recs:
                print("Nothing logged yet.")
        return 0

    if not a.stage:
        ap.error("--stage is required")
    stage = a.stage
    pins, pin_notes = pins_from(a.pins_json)
    if pins is None and (a.pins_open is not None or a.pins_done is not None):
        pins = {"open": a.pins_open or 0, "done": a.pins_done or 0}

    if cmd == "open":
        cur = open_loop(root, stage)
        if cur:
            print(f"A loop is already open: {status_line(cur)}")
            return 0
        rec = append(root, {"event": "open", "stage": stage, "round": 1, "artefact": a.artefact, "loop": loop_id(),
                            "pins": pins or {"open": 0, "done": 0}})
        dcstate.log(root, f"refine {stage}: loop opened")
        print(status_line(open_loop(root, stage)))
        return 0

    loop = require_loop(root, stage)
    if cmd == "snapshot":
        rnd = a.round or (loop["round"] if loop["phase"] != "applied" else loop["round"] + 1)
        man = take_snapshot(root, stage, rnd, a.file)
        kept = [f["path"] for f in man["files"] if f["existed"]]
        append(root, {"event": "snapshot", "stage": stage, "round": rnd, "files": kept})
        print(f"Snapshot of {LABELS.get(stage, stage)} before round {rnd}: {len(kept)} file{'s' if len(kept) != 1 else ''} kept"
              + (f" ({', '.join(Path(k).name for k in kept[:4])}{'...' if len(kept) > 4 else ''})" if kept else
                 " (none of its files exist yet)"))
        return 0
    if cmd == "pins":
        if pins is None:
            ap.error("pins needs --open/--done or --pins-json")
        append(root, {"event": "pins", "stage": stage, "round": loop["round"], "pins": pins, "notes": pin_notes})
        print(status_line(open_loop(root, stage)))
        return 0
    if cmd == "round":
        rnd = a.round or loop["round"]
        notes = list(a.note) + [n for n in pin_notes if n not in a.note]
        append(root, {"event": "round", "stage": stage, "round": rnd, "notes": notes, "changes": list(a.change),
                      "pins": pins or loop["pins"]})
        dcstate.log(root, f"refine {stage}: round {rnd} logged, {len(a.change)} changes")
        print(status_line(open_loop(root, stage)))
        return 0
    if cmd == "next":
        if loop["phase"] != "applied":
            print(f"Already collecting notes: {status_line(loop)}")
            return 0
        append(root, {"event": "next", "stage": stage, "round": loop["round"] + 1, "notes": list(a.note),
                      "pins": pins or loop["pins"]})
        print(status_line(open_loop(root, stage)))
        return 0
    if cmd == "undo":
        recs = [r for r in loops(read(root)) if r["stage"] == stage and r["ended"] is None][-1]["records"]
        undone = {r.get("round") for r in recs if r.get("event") == "undo"}
        snaps = [r.get("round") for r in recs if r.get("event") == "snapshot" and r.get("round") not in undone]
        if not snaps:
            print("Nothing to undo: no round of changes has a snapshot yet.")
            return 1
        rnd = snaps[-1]
        did = restore(root, stage, rnd)
        append(root, {"event": "undo", "stage": stage, "round": rnd, "changes": did, "pins": loop["pins"]})
        dcstate.log(root, f"refine {stage}: round {rnd} undone")
        print(f"Round {rnd} undone: " + ("; ".join(did) if did else "the files already matched the snapshot") + ".")
        print("Rebuild the review copy and reload the page.")
        return 0
    if cmd in ("approve", "close"):
        approved = cmd == "approve"
        append(root, {"event": "approved" if approved else "closed", "stage": stage, "round": loop["round"],
                      "notes": list(a.note), "pins": pins or loop["pins"], "approved": approved})
        dcstate.log(root, f"refine {stage}: " + ("approved after " if approved else "paused after ")
                    + f"{loop['roundsLogged']} round{'s' if loop['roundsLogged'] != 1 else ''}")
        print(f"{LABELS.get(stage, stage)} " + ("approved" if approved else "loop paused")
              + f" after {loop['roundsLogged']} round{'s' if loop['roundsLogged'] != 1 else ''}.")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
