"""Stale and missing deliverables, plus the handover chores that go with them.

  python _tools/qa/freshness.py            check; exit 1 when anything is stale
  python _tools/qa/freshness.py --gate     handover gate: a missing deliverable also fails
  python _tools/qa/freshness.py --json
  python _tools/qa/freshness.py --list     every current deliverable with its full path
  python _tools/qa/freshness.py --tidy     list older versions at the root that belong in _superseded/
  python _tools/qa/freshness.py --tidy --apply    move them there as "<name> (vN superseded)<ext>"
  python _tools/qa/freshness.py --open     open every current deliverable with the computer's own viewer

Stale means made from inputs that changed afterwards:
  BRD figure shots older than the prototype
  run-sheet older than 04_Demo/presenter-script.json or the prototype
  BRD older than 02_Requirements/reqs.json, 05_BRD/brd.json or any figure shot
  sizing workbook older than reqs.json
  02_Requirements/counts.json written for a different reqs.json
  For PDX briefing: 04_Demo/briefing/briefing.json newer than the prototype (embed again),
  or the prototype's briefing slot still empty
  Solution Blueprint older than 02_Requirements/blueprint.json, reqs.json or the prototype (its
  gallery is drawn with the prototype's own styles)
  BRD or sizing workbook not made by its own builder (build_brd.py, build_workbook.py stamp what
  they write in .demo-builder/built-by.json): written by hand or outside the plugin

The Solution Blueprint has no artefact toggle: it is expected only once 02_Requirements/
blueprint.json exists (the plan stage's solution design; the salesperson may say "not now").
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

KINDS = [  # (kind, artefact toggle, stage that makes it, plain label)
    ("prototype", "prototype", "prototype", "Prototype"),
    ("demoScript", "demoScript", "script", "Demo script"),
    ("runSheet", "runSheet", "script", "Presenter run-sheet"),
    ("instantExpert", "instantExpert", "expert", "Instant Expert"),
    ("solutionBlueprint", None, "plan", "Solution Blueprint"),
    ("brd", "brd", "brd", "Business Requirements Document"),
    ("sizingWorkbook", "sizingWorkbook", "sizing", "Sizing workbook"),
    ("clientPitch", "clientPitch", "script", "Client pitch"),
]
MARKERS = re.compile(r"prototype|demo\s*script|run-?\s?sheet|business\s+requirements\s+document|\bBRD\b|"
                     r"sizing\s+workbook|instant\s+expert|solution\s+blueprint|client\s+pitch", re.I)
BLUEPRINT_JSON = ("02_Requirements", "blueprint.json")
LOCAL_ONLY = {"claude.md", "agents.md", "readme.md"}


def xp(p) -> Path:
    """Windows refuses paths over 260 characters unless they carry the extended prefix."""
    s = str(Path(p).absolute())
    pre = chr(92) * 2 + "?" + chr(92)
    if os.name == "nt" and len(s) > 240 and not s.startswith(pre):
        return Path(pre + s)
    return Path(p)


def mtime(p: Path) -> float | None:
    try:
        return xp(p).stat().st_mtime
    except OSError:
        return None


def when(t: float | None) -> str:
    if t is None:
        return "-"
    d = datetime.fromtimestamp(t)
    return f"{d.day:02d} {d:%B %Y} {d:%H:%M}"


def expected(data: dict, kind: str, toggle: str | None, stage: str, root: Path | None = None) -> bool:
    if toggle is None:   # no toggle (the Solution Blueprint): expected once its source exists
        return root is not None and mtime(root.joinpath(*BLUEPRINT_JSON)) is not None
    if toggle == "clientPitch" and (data.get("pitch") or {}).get("deckUrl"):
        return False   # made as a Slides artifact: no local file to check
    default = toggle != "clientPitch"   # projects made before v1 have no pitch
    return bool(data["artefacts"].get(toggle, default)) and data["stages"].get(stage, {}).get("status") != "skipped"


def current(root: Path, data: dict) -> dict[str, Path]:
    out = {}
    for kind, *_ in KINDS:
        p = dcstate.deliverable_path(root, data, kind)
        if kind == "prototype":
            f = (data.get("prototype") or {}).get("file")
            if f and mtime(root / f) is not None:
                p = root / f
        out[kind] = p
    return out


def check(root: Path, data: dict, gate: bool) -> tuple[list[dict], list[str]]:
    problems, notes = [], []
    cur = current(root, data)

    def add(kind, what, detail):
        problems.append({"kind": kind, "what": what, "detail": detail})

    for kind, toggle, stage, label in KINDS:
        if not expected(data, kind, toggle, stage, root):
            continue
        if mtime(cur[kind]) is None:
            status = data["stages"].get(stage, {}).get("status")
            if gate or status == "done":
                add(kind, "missing", f"{label} not found: {cur[kind].name}")
            else:
                notes.append(f"{label}: not made yet")
    proto_t = mtime(cur["prototype"])
    shots_dir = root / "05_BRD" / "shots"
    figs_file = root / "05_BRD" / "figures.json"
    shot_files: list[Path] = []
    if figs_file.is_file():
        try:
            figs = json.loads(figs_file.read_text(encoding="utf-8"))
            figs = figs.get("figures", []) if isinstance(figs, dict) else figs
            for f in figs:
                fid = re.sub(r"[^A-Za-z0-9._-]+", "-", str(f.get("id", ""))).strip("-")
                for ext in ("png", "jpg"):
                    p = shots_dir / f"{fid}.{ext}"
                    if mtime(p) is None:
                        if expected(data, "brd", "brd", "brd"):
                            add("shots", "missing", f"figure shot {p.name} has not been captured")
                    else:
                        shot_files.append(p)
        except ValueError as e:
            add("shots", "unreadable", f"05_BRD/figures.json is not valid JSON: {e}")
    elif shots_dir.is_dir():
        shot_files = sorted(shots_dir.glob("*.png")) + sorted(shots_dir.glob("*.jpg"))
    if proto_t is not None:
        stale = [p.name for p in shot_files if mtime(p) < proto_t]
        if stale:
            add("shots", "stale", f"{len(stale)} figure shot(s) older than the prototype: {', '.join(stale[:6])}"
                + (" ..." if len(stale) > 6 else ""))
    # run-sheet
    rs_t = mtime(cur["runSheet"])
    ps = root / "04_Demo" / "presenter-script.json"
    if rs_t is not None:
        if mtime(ps) is not None and mtime(ps) > rs_t:
            add("runSheet", "stale", "presenter-script.json changed after the run-sheet was built")
        if proto_t is not None and proto_t > rs_t:
            add("runSheet", "stale", "the prototype changed after the run-sheet was built")
    # Instant Expert
    ie_t = mtime(cur["instantExpert"])
    ej = root / "04_Demo" / "expert" / "expert.json"
    if ie_t is not None and mtime(ej) is not None and mtime(ej) > ie_t:
        add("instantExpert", "stale", "expert.json changed after the Instant Expert page was built")
    # Solution Blueprint (02_Requirements/blueprint.json, drawn with the prototype's styles)
    bp_t = mtime(cur["solutionBlueprint"])
    if bp_t is not None:
        for src, label in ((root.joinpath(*BLUEPRINT_JSON), "blueprint.json"),
                           (root / "02_Requirements" / "reqs.json", "reqs.json")):
            t = mtime(src)
            if t is not None and t > bp_t:
                add("solutionBlueprint", "stale", f"{label} changed after the Solution Blueprint was built")
        if proto_t is not None and proto_t > bp_t:
            add("solutionBlueprint", "stale", "the prototype changed after the Solution Blueprint was built")
    # BRD
    brd_t = mtime(cur["brd"])
    if brd_t is not None:
        for src, label in ((root / "02_Requirements" / "reqs.json", "reqs.json"), (root / "05_BRD" / "brd.json", "brd.json")):
            t = mtime(src)
            if t is not None and t > brd_t:
                add("brd", "stale", f"{label} changed after the BRD was built")
        newer = [p.name for p in shot_files if mtime(p) > brd_t]
        if newer:
            add("brd", "stale", f"{len(newer)} figure shot(s) newer than the BRD: {', '.join(newer[:4])}")
    # counts.json (reqs_check.py) must describe the register as it is now
    cj, rj = root / "02_Requirements" / "counts.json", root / "02_Requirements" / "reqs.json"
    if mtime(cj) is not None and mtime(rj) is not None:
        try:
            sha = json.loads(xp(cj).read_text(encoding="utf-8")).get("reqsSha256")
            if sha and sha != hashlib.sha256(xp(rj).read_bytes()).hexdigest():
                add("counts", "stale", "counts.json no longer matches reqs.json (run reqs_check.py)")
        except ValueError:
            add("counts", "unreadable", "02_Requirements/counts.json is not valid JSON")
    # workbook
    wb_t = mtime(cur["sizingWorkbook"])
    if wb_t is not None:
        t = mtime(root / "02_Requirements" / "reqs.json")
        if t is not None and t > wb_t:
            add("sizingWorkbook", "stale", "reqs.json changed after the sizing workbook was built")
    # For PDX briefing embedded in the prototype
    if expected(data, "briefing", "forPdxBriefing", "briefing") and proto_t is not None:
        bj = root / "04_Demo" / "briefing" / "briefing.json"
        bj_t = mtime(bj)
        status = data["stages"].get("briefing", {}).get("status")
        if bj_t is not None and bj_t > proto_t:
            add("briefing", "stale", "briefing.json changed after it was embedded in the prototype")
        if status == "done" or gate:
            page = xp(cur["prototype"]).read_text(encoding="utf-8", errors="replace")
            m = re.search(r"<script\b[^>]*\bid=[\"']dc-briefing-data[\"'][^>]*>(.*?)</script>", page, re.S | re.I)
            if not m:
                add("briefing", "missing", "the prototype has no For PDX briefing slot (dc-briefing-data)")
            elif m.group(1).strip() in ("", "null"):
                add("briefing", "missing", "the For PDX briefing is not embedded in the prototype yet")
    # Made by its own stage (1.7.0): the BRD and the sizing workbook must come from build_brd.py and
    # build_workbook.py, which stamp what they wrote. A file written any other way fails the gate.
    stamps = dcstate.built_by(root)
    for kind, tool, skill in (("brd", "build_brd.py", "brd"), ("sizingWorkbook", "build_workbook.py", "sizing")):
        toggle = kind
        if not expected(data, kind, toggle, "brd" if kind == "brd" else "sizing", root) or mtime(cur[kind]) is None:
            continue
        st = stamps.get(kind) or {}
        try:
            same = st.get("sha256") == dcstate.file_sha(xp(cur[kind]))
        except OSError:
            same = False
        if not same:
            what = "not made by its skill" if not st else "changed since its skill built it"
            if kind == "sizingWorkbook" and st:
                # The architects may already have typed figures in: a note, not a failure.
                notes.append(f"{cur[kind].name}: changed since it was built (figures typed in?)")
                continue
            add(kind, "provenance", f"{cur[kind].name} was {what}: rebuild it with the demo-builder:{skill} skill "
                f"({tool}), never by hand")
    # QA matrix (informational)
    hj = root / "03_Prototype" / "qa" / "hashes.json"
    if proto_t is not None and mtime(hj) is not None and mtime(hj) < proto_t:
        notes.append("03_Prototype/qa/hashes.json is older than the prototype (shots.py --matrix rebuilds it)")
    return problems, notes


def superseded_candidates(root: Path, data: dict) -> list[Path]:
    keep = {p.stem.lower() for p in current(root, data).values()}
    out = []
    for p in sorted(root.iterdir()):
        if not xp(p).is_file() or p.name.startswith(".") or p.name.lower() in LOCAL_ONLY:
            continue
        if p.stem.lower() in keep:
            continue
        if MARKERS.search(p.stem):
            out.append(p)
    return out


def tidy(root: Path, data: dict, apply: bool) -> list[tuple[Path, Path]]:
    dest_dir = root / "_superseded"
    moves = []
    for p in superseded_candidates(root, data):
        stem = dcstate.clean_name(p.stem)
        n = 1
        if dest_dir.is_dir():
            for q in dest_dir.iterdir():
                m = re.fullmatch(re.escape(stem) + r" \(v(\d+) superseded\)", q.stem)
                if m:
                    n = max(n, int(m.group(1)) + 1)
        target = dest_dir / f"{stem} (v{n} superseded){p.suffix}"
        moves.append((p, target))
        if apply:
            dest_dir.mkdir(exist_ok=True)
            shutil.move(str(xp(p)), str(xp(target)))
            dcstate.log(root, f"superseded {p.name} -> _superseded/{target.name}")
    return moves


def open_file(p: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(str(p))  # noqa: S606 (the person's own viewer)
    elif sys.platform == "darwin":
        subprocess.run(["open", str(p)], check=False)
    else:
        subprocess.run(["xdg-open", str(p)], check=False)


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Stale and missing deliverables.")
    ap.add_argument("--project", help="project root (default: found from the current folder)")
    ap.add_argument("--gate", action="store_true", help="handover: missing deliverables fail too")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--list", action="store_true", help="print every current deliverable with its full path")
    ap.add_argument("--tidy", action="store_true", help="older versions at the root that belong in _superseded/")
    ap.add_argument("--apply", action="store_true", help="with --tidy: move them")
    ap.add_argument("--open", action="store_true", help="open every current deliverable")
    args = ap.parse_args(argv)
    root = Path(args.project).resolve() if args.project else dcstate.require_root()
    data = dcstate.normalise(dcstate.load(root))

    if args.tidy:
        moves = tidy(root, data, args.apply)
        if not moves:
            print("Nothing to move: the root holds only current deliverables.")
        for a, b in moves:
            print(f"{'moved' if args.apply else 'would move'}: {a.name} -> _superseded/{b.name}")
        return 0
    if args.list or args.open:
        rows = []
        for kind, toggle, stage, label in KINDS:
            p = current(root, data)[kind]
            if mtime(p) is not None:
                rows.append((label, p))
                for comp in sorted(root.glob(p.stem + ".*")):
                    if comp != p and comp.suffix.lower() in (".pdf", ".docx", ".html"):
                        rows.append((f"{label} ({comp.suffix[1:].upper()})", comp))
        for label, p in rows:
            print(f"{label}: {p.resolve()}  (updated {when(mtime(p))})")
            if args.open:
                open_file(p.resolve())
        if not rows:
            print("No deliverables yet.")
        return 0

    problems, notes = check(root, data, args.gate)
    if args.json:
        print(json.dumps({"ok": not problems, "problems": problems, "notes": notes}, indent=1, ensure_ascii=False))
    else:
        print(f"Freshness: {'all current' if not problems else f'{len(problems)} problem(s)'}"
              + (" (handover gate)" if args.gate else ""))
        for p in problems:
            print(f"  - {p['what']}: {p['detail']}")
        for n in notes:
            print(f"  note: {n}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
