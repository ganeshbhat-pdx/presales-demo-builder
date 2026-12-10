#!/usr/bin/env python
"""Spot files added to (or replaced in) 00_Inputs after the inputs were read.

  python _tools/scaffold/newfiles.py           list new or changed input files, plainly
  python _tools/scaffold/newfiles.py --json    the same as JSON
  python _tools/scaffold/newfiles.py --mark    remember the current files as read

The build-demo skill runs --mark right after the intake stage finishes, and runs the plain check
at the start of every later session. The record is .demo-builder/inputs-seen.json. With no record
yet, a file counts as new when it was created or modified after the intake stage was last
updated. Ignored: 00_Inputs/README.md, 00_Inputs/_extracted/, hidden files, Office lock files.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import json
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import dcstate  # noqa: E402
import dc  # noqa: E402

SEEN = "inputs-seen.json"
JUNK = {"desktop.ini", "thumbs.db", ".ds_store"}


def scan(root: Path) -> dict:
    inputs = root / "00_Inputs"
    files = {}
    if not inputs.is_dir():
        return files
    for dirpath, dirnames, filenames in os.walk(inputs):
        rel_dir = Path(dirpath).relative_to(inputs)
        dirnames[:] = sorted(d for d in dirnames
                             if not d.startswith(".") and not (rel_dir == Path(".") and d == "_extracted"))
        for name in sorted(filenames):
            if name.startswith(".") or name.startswith("~$") or name.lower() in JUNK:
                continue
            rel = (rel_dir / name).as_posix()
            if rel == "README.md":
                continue
            st = (Path(dirpath) / name).stat()
            born = getattr(st, "st_birthtime", None)
            if born is None and os.name == "nt":
                born = st.st_ctime  # creation time on Windows
            files[rel] = {"size": st.st_size, "mtime": round(st.st_mtime, 3),
                          "born": round(born, 3) if born else None}
    return files


def check(root: Path, data: dict) -> dict:
    intake = data["stages"].get("intake") or {}
    res = {"intakeDone": intake.get("status") == "done", "basis": None, "new": [], "changed": [],
           "total": 0}
    files = scan(root)
    res["total"] = len(files)
    if not res["intakeDone"]:
        res["basis"] = "intake not finished; every file will be read then"
        return res
    seen_path = root / dcstate.STATE_DIR / SEEN
    if seen_path.is_file():
        seen = json.loads(seen_path.read_text(encoding="utf-8")).get("files", {})
        res["basis"] = "record of files already read"
        for rel, info in files.items():
            old = seen.get(rel)
            if old is None:
                res["new"].append(rel)
            elif old.get("size") != info["size"] or abs((old.get("mtime") or 0) - info["mtime"]) > 0.002:
                res["changed"].append(rel)
        return res
    cutoff = dc.parse_iso(intake.get("updatedAt"))
    if cutoff is None:
        res["basis"] = "no record and no intake time; run --mark to start tracking"
        return res
    res["basis"] = "files created or modified after the inputs were read"
    limit = cutoff.timestamp() + 1  # the stage time is stored to the whole second
    for rel, info in files.items():
        if max(info["mtime"], info["born"] or 0) > limit:
            res["new"].append(rel)
    return res


def mark(root: Path) -> int:
    files = scan(root)
    path = root / dcstate.STATE_DIR / SEEN
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"markedAt": dcstate.now_iso(),
               "files": {k: {"size": v["size"], "mtime": v["mtime"]} for k, v in files.items()}}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    dcstate.log(root, f"inputs marked as read ({len(files)} files)")
    return len(files)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(prog="newfiles.py", description="New files in 00_Inputs since intake.")
    ap.add_argument("--project")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--mark", action="store_true", help="remember the current files as read")
    args = ap.parse_args(argv)
    root = dc.resolve_root(args.project)

    if args.mark:
        n = mark(root)
        if args.json:
            dc.out(json.dumps({"marked": n}))
        else:
            dc.out(f"Noted {n} input file{'s' if n != 1 else ''} as read.")
        return 0

    res = check(root, dc.load(root))
    if args.json:
        dc.out(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if not res["intakeDone"]:
        dc.out("The inputs have not been read yet, so every file in 00_Inputs will be read then.")
        return 0
    if not res["new"] and not res["changed"]:
        dc.out("No new files in 00_Inputs since the inputs were read.")
        return 0
    if res["new"]:
        dc.out(f"{len(res['new'])} new file{'s' if len(res['new']) != 1 else ''} in 00_Inputs:")
        for r in res["new"]:
            dc.out(f"  {r}")
    if res["changed"]:
        dc.out(f"{len(res['changed'])} changed file{'s' if len(res['changed']) != 1 else ''} in 00_Inputs:")
        for r in res["changed"]:
            dc.out(f"  {r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
