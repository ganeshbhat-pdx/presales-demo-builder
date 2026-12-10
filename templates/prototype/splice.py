"""Change the prototype safely: every edit is anchored, snapshotted and checked.

    python _tools/prototype/splice.py --init
        copy the starter to the deliverable name (once) and record it in project.json
    python _tools/prototype/splice.py --list
        list the named regions (/* dc:region <name> */ ... /* dc:end <name> */)
    python _tools/prototype/splice.py --extract data --to 03_Prototype/src/data.js
        write a region's current content to a fragment file, to edit it there
    python _tools/prototype/splice.py --label new-data --region data --with 03_Prototype/src/data.js
        replace a region's content with a fragment file (markers are kept)
    python _tools/prototype/splice.py --label fix-title --find 03_Prototype/src/old.txt --replace 03_Prototype/src/new.txt
        replace one exact piece of text; it must occur exactly once
    python _tools/prototype/splice.py --label round-2 --plan 03_Prototype/src/round-2.json
        several edits in one go: [{"region": "data", "with": "src/data.js"},
                                  {"find": "...", "replace": "..."},
                                  {"find_file": "a.txt", "replace_file": "b.txt"}]
    python _tools/prototype/splice.py --label version --stamp
        write project.json prototype.version into DEMO_VERSION

Every write: (1) all anchors are checked first and nothing is written if any fails,
(2) the current file is copied to 03_Prototype/snapshots/proto-<n>-before-<label>.html,
(3) the change is written, (4) check_proto.py runs. If the check fails, the broken
version is kept as proto-<n>-failed-<label>.html and the prototype is put back exactly
as it was, so the deliverable is never left broken. Paths are relative to the project.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))   # the _tools folder
sys.path.insert(0, str(HERE))
from common import dcstate  # noqa: E402
import check_proto  # noqa: E402

REGION_START = "/* dc:region {name} */"
REGION_END = "/* dc:end {name} */"
REGION_RE = re.compile(r"/\* dc:region ([\w-]+) \*/")
VERSION_RE = re.compile(r'const DEMO_VERSION = "[^"]*"; /\* dc:version \*/')


class SpliceError(Exception):
    pass


# ---------- locating things ----------
def project_root(arg: str | None) -> Path:
    return Path(arg).resolve() if arg else dcstate.require_root()


def prototype_path(root: Path, arg: str | None = None) -> Path:
    if arg:
        p = Path(arg)
        return (p if p.is_absolute() else root / p).resolve()
    data = dcstate.normalise(dcstate.load(root))
    name = (data.get("prototype") or {}).get("file") or dcstate.deliverable_name(data, "prototype")
    return root / name


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def write(p: Path, text: str) -> None:
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def src_text(root: Path, value: str) -> str:
    p = Path(value)
    p = p if p.is_absolute() else root / p
    if not p.is_file():
        raise SpliceError(f"fragment file not found: {value}")
    return read(p)


# ---------- the edits ----------
def region_bounds(text: str, name: str) -> tuple[int, int]:
    s, e = REGION_START.format(name=name), REGION_END.format(name=name)
    cs, ce = text.count(s), text.count(e)
    if cs != 1 or ce != 1:
        raise SpliceError(f"region '{name}': start marker found {cs} time(s), end marker {ce} time(s); each must appear exactly once")
    a = text.index(s) + len(s)
    b = text.index(e)
    if b < a:
        raise SpliceError(f"region '{name}': the end marker comes before the start marker")
    return a, b


def get_region(text: str, name: str) -> str:
    a, b = region_bounds(text, name)
    return text[a:b].strip("\n")


def set_region(text: str, name: str, content: str) -> str:
    a, b = region_bounds(text, name)
    return text[:a] + "\n" + content.strip("\n") + "\n" + text[b:]


def replace_once(text: str, find: str, repl: str) -> str:
    if not find:
        raise SpliceError("the text to find is empty")
    n = text.count(find)
    if n != 1:
        snippet = find.strip().splitlines()[0][:70] if find.strip() else find[:70]
        raise SpliceError(f"anchor found {n} time(s), needs exactly one: \"{snippet}\"")
    return text.replace(find, repl, 1)


def stamp_version(text: str, version: str) -> str:
    n = len(VERSION_RE.findall(text))
    if n != 1:
        raise SpliceError(f"DEMO_VERSION marker found {n} time(s), needs exactly one")
    return VERSION_RE.sub(f'const DEMO_VERSION = "{version}"; /* dc:version */', text, count=1)


def apply_ops(text: str, ops: list[dict], root: Path) -> str:
    for i, op in enumerate(ops, 1):
        try:
            if "region" in op:
                content = op["with_text"] if "with_text" in op else src_text(root, op["with"])
                text = set_region(text, op["region"], content)
            else:
                find = op["find"] if "find" in op else src_text(root, op["find_file"])
                repl = op["replace"] if "replace" in op else src_text(root, op["replace_file"])
                text = replace_once(text, find, repl)
        except KeyError as e:
            raise SpliceError(f"edit {i} is missing {e}")
        except SpliceError as e:
            raise SpliceError(f"edit {i}: {e}")
    return text


# ---------- snapshot, write, check, roll back ----------
def clean_label(label: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (label or "change").lower()).strip("-")
    return (s or "change")[:48]


def next_snapshot_no(snap_dir: Path) -> int:
    nums = [int(m.group(1)) for p in snap_dir.glob("proto-*.html") if (m := re.match(r"proto-(\d+)-", p.name))]
    return max(nums, default=0) + 1


def commit(root: Path, proto: Path, new_text: str, label: str, check: bool = True,
           keep_on_fail: bool = False, scenes: bool = False) -> bool:
    """Snapshot, write, check. Returns True when the new version is in place and passes."""
    old_text = read(proto)
    if new_text == old_text:
        print("No change: the prototype already has this content.")
        return True
    snap_dir = root / "03_Prototype" / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    n = next_snapshot_no(snap_dir)
    lab = clean_label(label)
    before = snap_dir / f"proto-{n}-before-{lab}.html"
    shutil.copyfile(proto, before)
    write(proto, new_text)
    print(f"Snapshot saved: 03_Prototype/snapshots/{before.name}")
    if not check:
        dcstate.log(root, f"prototype splice '{lab}' (not checked)")
        return True
    ok = check_proto.run(proto, root, use_browser=True, scenes=scenes, quiet=True)
    if ok:
        dcstate.log(root, f"prototype splice '{lab}' passed check")
        return True
    if keep_on_fail:
        print("The check failed. The change was kept as asked; fix it before anyone sees the prototype.")
        dcstate.log(root, f"prototype splice '{lab}' FAILED check, kept")
        return False
    failed = snap_dir / f"proto-{n}-failed-{lab}.html"
    write(failed, new_text)
    write(proto, old_text)
    print(f"The check failed, so the prototype was put back as it was. The failed version is 03_Prototype/snapshots/{failed.name}")
    dcstate.log(root, f"prototype splice '{lab}' FAILED check, rolled back")
    return False


def init(root: Path) -> Path:
    data = dcstate.normalise(dcstate.load(root))
    name = (data.get("prototype") or {}).get("file") or dcstate.deliverable_name(data, "prototype")
    dest = root / name
    if dest.exists():
        print(f"The prototype already exists: {dest}")
    else:
        starter = HERE / "starter.html"
        if not starter.is_file():
            raise SpliceError(f"starter not found at {starter}")
        shutil.copyfile(starter, dest)
        for d in ("src", "snapshots", "qa"):
            (root / "03_Prototype" / d).mkdir(parents=True, exist_ok=True)
        print(f"Created {dest}")
    if (data.get("prototype") or {}).get("file") != name:
        data.setdefault("prototype", {})["file"] = name
        if not data["prototype"].get("version"):
            data["prototype"]["version"] = 1
        dcstate.save(root, data)
        dcstate.log(root, f"prototype file set to {name}")
    return dest


def list_regions(text: str) -> None:
    lines = text.split("\n")
    for name in REGION_RE.findall(text):
        try:
            a, b = region_bounds(text, name)
            la, lb = text.count("\n", 0, a) + 1, text.count("\n", 0, b) + 1
            print(f"  {name:<14} lines {la:>5} to {lb:<5} {len(text[a:b]):>8,} chars")
        except SpliceError as e:
            print(f"  {name:<14} BROKEN: {e}")
    print(f"  ({len(lines):,} lines in total)")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Safe, checked edits to the prototype.")
    ap.add_argument("--project", help="project root (default: found from the current folder)")
    ap.add_argument("--file", help="prototype file (default: the project's prototype)")
    ap.add_argument("--label", help="a short name for this change, used in the snapshot name")
    ap.add_argument("--init", action="store_true", help="copy the starter to the deliverable name")
    ap.add_argument("--list", action="store_true", help="list the named regions")
    ap.add_argument("--extract", metavar="REGION", help="write a region's content to --to")
    ap.add_argument("--to", help="file to write the extracted region to")
    ap.add_argument("--region", help="region to replace (with --with)")
    ap.add_argument("--with", dest="with_", help="fragment file holding the region's new content")
    ap.add_argument("--find", help="file holding the exact text to find")
    ap.add_argument("--replace", help="file holding the replacement text")
    ap.add_argument("--find-text", help="exact text to find (short anchors only)")
    ap.add_argument("--replace-text", help="replacement text (short only)")
    ap.add_argument("--plan", help="JSON file listing several edits")
    ap.add_argument("--stamp", action="store_true", help="write project.json prototype.version into DEMO_VERSION")
    ap.add_argument("--dry-run", action="store_true", help="check the anchors and stop")
    ap.add_argument("--no-check", action="store_true", help="skip check_proto.py (not recommended)")
    ap.add_argument("--keep-on-fail", action="store_true", help="keep the change even if the check fails")
    ap.add_argument("--scenes", action="store_true", help="the check also opens every scene")
    a = ap.parse_args()

    try:
        root = project_root(a.project)
        if a.init:
            init(root)
            return 0
        proto = prototype_path(root, a.file)
        if not proto.is_file():
            raise SpliceError(f"prototype not found: {proto.name}. Run with --init first.")
        text = read(proto)
        if a.list:
            print(f"Regions in {proto.name}:")
            list_regions(text)
            return 0
        if a.extract:
            if not a.to:
                raise SpliceError("--extract needs --to <file>")
            out = Path(a.to)
            out = out if out.is_absolute() else root / out
            out.parent.mkdir(parents=True, exist_ok=True)
            write(out, get_region(text, a.extract) + "\n")
            print(f"Wrote region '{a.extract}' to {out.relative_to(root) if out.is_relative_to(root) else out}")
            return 0

        ops: list[dict] = []
        if a.plan:
            plan = json.loads(src_text(root, a.plan))
            if not isinstance(plan, list):
                raise SpliceError("the plan must be a JSON list of edits")
            ops += plan
        if a.region:
            if not a.with_:
                raise SpliceError("--region needs --with <fragment file>")
            ops.append({"region": a.region, "with": a.with_})
        if a.find or a.replace:
            if not (a.find and a.replace):
                raise SpliceError("--find and --replace go together")
            ops.append({"find_file": a.find, "replace_file": a.replace})
        if a.find_text is not None or a.replace_text is not None:
            if a.find_text is None or a.replace_text is None:
                raise SpliceError("--find-text and --replace-text go together")
            ops.append({"find": a.find_text, "replace": a.replace_text})
        new = apply_ops(text, ops, root)
        if a.stamp:
            data = dcstate.normalise(dcstate.load(root))
            v = str((data.get("prototype") or {}).get("version") or 1)
            new = stamp_version(new, v)
            print(f"Version stamp: {v}")
        if not ops and not a.stamp:
            ap.print_help()
            return 2
        if a.dry_run:
            print(f"Dry run: {len(ops)} edit(s) would apply cleanly{' plus the version stamp' if a.stamp else ''}.")
            return 0
        if not a.label:
            raise SpliceError("--label is required for a change (it names the snapshot)")
        ok = commit(root, proto, new, a.label, check=not a.no_check, keep_on_fail=a.keep_on_fail, scenes=a.scenes)
        return 0 if ok else 1
    except SpliceError as e:
        print(f"Not changed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
