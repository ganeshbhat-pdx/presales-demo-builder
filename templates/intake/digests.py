"""Bookkeeping for the intake stage: which files still need a digest, the self-check of
01_Research/input-digests.md, and the private list of real people's names.

Usage, from the project root:
  python _tools/intake/digests.py todo [--json] [--prune]
      Lists the digester jobs still needed: files with no digest, or whose digest was written
      for an older copy (sha1 differs). Small files are grouped into batches. --prune deletes
      digests whose source file has gone.
  python _tools/intake/digests.py check
      Exit 1 unless 01_Research/input-digests.md has every section, names every input, every
      readable file has an up-to-date digest, and no digest holds a dash, a private name or
      contact details.
  python _tools/intake/digests.py names "First Last" "Another Person"
  python _tools/intake/digests.py names --file people.txt
      Adds names to .demo-builder/private-names.txt (one per line, deduplicated). Never prints them.

Per-file digests live in 01_Research/digests/<name>.md and start with the line that `todo`
prints, e.g.  <!-- digest-of: 00_Inputs/brief.pdf | sha1: 3f2a... -->
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True                                  # keep _tools free of __pycache__
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

SECTIONS = [
    "What you gave us", "What you told us", "Roles", "Screens", "Rules", "Integrations",
    "Success criteria", "Non-goals", "Branding cues", "Legacy screenshots", "Contradictions",
    "Open questions",
]
HEADER = re.compile(r"<!--\s*digest-of:\s*(.+?)\s*\|\s*sha1:\s*([0-9a-f]{40})\s*-->")
DASHES = re.compile("[\u2012\u2013\u2014\u2015]")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<![\w/.-])(?:\+?61[\s-]?|0)[2-478](?:[\s-]?\d){8}(?![\w/-])|(?<!\d)1[38]00(?:[\s-]?\d){6}(?!\d)")
BATCH_CHARS = 12000
BATCH_FILES = 8
SHOTS_PER_JOB = 10


def manifest(root: Path) -> dict:
    p = root / "00_Inputs" / "_extracted" / "manifest.json"
    if not p.is_file():
        raise SystemExit("No manifest yet. Run: python _tools/intake/extract_inputs.py")
    return json.loads(p.read_text(encoding="utf-8"))


def L(p) -> str:
    """OS-call form of a path: adds Windows' long-path prefix past 240 characters."""
    s = os.path.abspath(str(p))
    if os.name == "nt" and len(s) > 240 and not s.startswith("\\\\"):
        s = "\\\\?\\" + s
    return s


def read_text(p: Path) -> str:
    with open(L(p), encoding="utf-8") as f:
        return f.read()


def digest_path(root: Path, label: str) -> Path:
    """01_Research/digests/<label>.md, kept short (long archive paths get a hash suffix)."""
    name = dcstate.clean_name(label.replace(" > ", "__").replace("/", "_")) or "input"
    if len(name) > 60:
        name = name[:50].rstrip(" ._") + "_" + hashlib.sha1(label.encode("utf-8")).hexdigest()[:8]
    return root / "01_Research" / "digests" / (name + ".md")


def header_line(entry: dict) -> str:
    return f"<!-- digest-of: {entry['file']} | sha1: {entry['sha1']} -->"


def read_header(p: Path) -> tuple[str, str] | None:
    try:
        with open(L(p), encoding="utf-8") as f:
            first = f.readline()
    except OSError:
        return None
    m = HEADER.search(first)
    return (m.group(1), m.group(2)) if m else None


def subjects(m: dict) -> list[dict]:
    """Everything that needs its own digest: readable files, source code archives and
    stand-alone screenshots (pictures inside documents are read with their document)."""
    out = []
    for e in m["files"]:
        if e.get("toRead"):
            out.append({"type": "file", "entry": e})
        elif e["kind"] in ("zip", "archive") and e.get("codeFiles"):
            out.append({"type": "code", "entry": e})
        elif e["kind"] == "image" and e.get("likelyScreenshot"):
            out.append({"type": "screenshot", "entry": e})
    return out


def reads_for(root: Path, s: dict) -> dict:
    e = s["entry"]
    read = [o for o in e.get("outputs", []) if o.endswith(".txt")]
    pictures = [o for o in e.get("outputs", []) if o.endswith(".png") and "/" in o and ".pages/" in o]
    shots = [m["file"] for m in e.get("media") or [] if m.get("likelyScreenshot")]
    if s["type"] == "code":
        read = [o for o in e.get("outputs", []) if o.endswith(".unpacked")]
    if s["type"] == "screenshot":
        read, shots = [], [e["file"]]
    if not read and s["type"] == "file":
        read = [e["file"]]
    return {"read": read, "pagePictures": pictures, "screenshots": shots[:20]}


def todo(root: Path, prune: bool = False) -> dict:
    m = manifest(root)
    subs = subjects(m)
    needed, fresh = [], 0
    for s in subs:
        e = s["entry"]
        dp = digest_path(root, e["label"])
        h = read_header(dp)
        if h and h[0] == e["file"] and h[1] == e["sha1"]:
            fresh += 1
            continue
        reason = "new" if not os.path.exists(L(dp)) else ("changed" if h and h[1] != e["sha1"] else "no valid first line")
        words = e.get("digestWords") or (800 if s["type"] == "code" else 80)
        needed.append({"type": s["type"], "file": e["file"], "label": e["label"], "kind": e["kind"],
                       "small": bool(e.get("small")), "chars": e.get("chars", 0), "words": words,
                       "reason": reason, "digest": dp.relative_to(root).as_posix(),
                       "firstLine": header_line(e), **reads_for(root, s)})
    # orphans: digests whose source is no longer an input
    known = {digest_path(root, s["entry"]["label"]).name for s in subs}
    ddir = root / "01_Research" / "digests"
    orphans = sorted(p for p in ddir.glob("*.md") if p.name not in known) if ddir.is_dir() else []
    if prune:
        for p in orphans:
            os.unlink(L(p))
    # jobs: big files alone; small files batched; screenshots batched
    jobs: list[dict] = []
    batch: list[dict] = []
    for n in needed:
        if n["type"] == "file" and n["small"]:
            if batch and (len(batch) >= BATCH_FILES or sum(x["chars"] for x in batch) + n["chars"] > BATCH_CHARS):
                jobs.append({"kind": "batch", "items": batch})
                batch = []
            batch.append(n)
    if batch:
        jobs.append({"kind": "batch", "items": batch})
    jobs = [{"kind": "single", "items": [n]} for n in needed if n["type"] in ("file", "code") and not n["small"]] + jobs
    shots = [n for n in needed if n["type"] == "screenshot"]
    for i in range(0, len(shots), SHOTS_PER_JOB):
        jobs.append({"kind": "screenshots", "items": shots[i:i + SHOTS_PER_JOB]})
    for j in jobs:
        j["words"] = min(1000, sum(min(i["words"], 250) if j["kind"] != "single" else i["words"] for i in j["items"]))
    return {"needed": len(needed), "fresh": fresh, "orphans": [p.relative_to(root).as_posix() for p in orphans],
            "pruned": prune, "jobs": jobs}


def print_todo(t: dict) -> None:
    orphan_word = "removed" if t["pruned"] else "to remove (run with --prune)"
    print(f"Digests needed: {t['needed']} in {len(t['jobs'])} job(s); up to date: {t['fresh']}; "
          f"orphans {orphan_word}: {len(t['orphans'])}.")
    for i, j in enumerate(t["jobs"], 1):
        print(f"Job {i} [{j['kind']}, cap {j['words']} words in total]")
        for n in j["items"]:
            print(f"  - {n['label']} ({n['kind']}, {n['reason']})")
            if n["read"]:
                print(f"    read: {'; '.join(n['read'])}")
            if n["pagePictures"]:
                print(f"    page pictures (read visually): {'; '.join(n['pagePictures'][:12])}"
                      + (" ..." if len(n["pagePictures"]) > 12 else ""))
            if n["screenshots"]:
                print(f"    screenshots: {'; '.join(n['screenshots'])}")
            print(f"    write: {n['digest']}")
            print(f"    first line: {n['firstLine']}")
    for o in t["orphans"]:
        print(f"{'Removed orphan' if t['pruned'] else 'Orphan'}: {o}")


# --------------------------------------------------------------------------- check

def private_names(root: Path) -> list[str]:
    p = root / dcstate.STATE_DIR / "private-names.txt"
    if not p.is_file():
        return []
    return [ln.strip() for ln in p.read_text(encoding="utf-8").splitlines() if len(ln.strip()) >= 2]


def mask(name: str) -> str:
    return name[0] + "*" * (len(name) - 1)


def section_text(md: str, title: str) -> str:
    m = re.search(rf"^##\s+{re.escape(title)}\b.*?$(.*?)(?=^##\s|\Z)", md, re.I | re.M | re.S)
    return m.group(1) if m else ""


def listed_in(section: str, names: list[str]) -> bool:
    """True when one of the names is a whole table cell or the start of a list item, so a file
    called 'Discovery' is not taken as listed just because 'Discovery notes.md' is."""
    for name in names:
        n = re.escape(name.lower())
        pats = [rf"\|\s*`?{n}`?\s*\|", rf"^\s*(?:[-*]|\d+\.)\s+`?{n}`?\s*(?::|\(|\||$)", rf"`{n}`"]
        if any(re.search(p, section, re.M) for p in pats):
            return True
    return False


def scan_text(label: str, text: str, names: list[str], problems: list[str]) -> None:
    for i, line in enumerate(text.splitlines(), 1):
        if DASHES.search(line):
            problems.append(f"{label} line {i}: em or en dash; use a hyphen or rephrase")
        for n in names:
            if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", line, re.I):
                problems.append(f"{label} line {i}: private name {mask(n)}; describe the person by role")
        if EMAIL.search(line):
            problems.append(f"{label} line {i}: an email address; remove contact details")
        if PHONE.search(line):
            problems.append(f"{label} line {i}: a phone number; remove contact details")


def check(root: Path) -> tuple[list[str], list[str]]:
    problems, warnings = [], []
    m = manifest(root)
    names = private_names(root)
    if not (root / dcstate.STATE_DIR / "private-names.txt").is_file():
        problems.append(".demo-builder/private-names.txt is missing (write it even when it is empty)")
    path = root / "01_Research" / "input-digests.md"
    if not path.is_file():
        problems.append("01_Research/input-digests.md is missing")
        md = ""
    else:
        md = path.read_text(encoding="utf-8")
        try:
            new_build = dcstate.load(root).get("projectType") == "new-build"
        except (OSError, ValueError):
            new_build = False
        for s in SECTIONS:
            if new_build and s == "Legacy screenshots":      # a new build has no old screens to show
                continue
            if not re.search(rf"^##\s+{re.escape(s)}\b", md, re.I | re.M):
                problems.append(f"input-digests.md: missing section '## {s}'")
        gave = section_text(md, "What you gave us").lower()
        for e in m["files"]:
            if e.get("parent"):
                continue
            if not listed_in(gave, [Path(e["file"]).name, e["label"]]):
                problems.append(f"input-digests.md: '{e['label']}' is not listed under What you gave us "
                                "(as a table cell or a list item)")
        scan_text("input-digests.md", md, names, problems)
        if re.search(r"(?<![\w/.-])20\d\d-\d\d-\d\d(?![\w.])", md):     # not inside file names
            warnings.append("input-digests.md has YYYY-MM-DD dates; people read this, use DD Month YYYY")
        oq = section_text(md, "Open questions")
        bare = [ln for ln in oq.splitlines() if ln.strip().startswith(("-", "*")) and "(" not in ln]
        if bare:
            warnings.append(f"{len(bare)} open question(s) have no (file, page or section) reference")
    t = todo(root)
    for j in t["jobs"]:
        for n in j["items"]:
            problems.append(f"No up-to-date digest for {n['label']} ({n['reason']})")
    for o in t["orphans"]:
        warnings.append(f"Digest for a file that is no longer an input: {o} (run todo --prune)")
    ddir = root / "01_Research" / "digests"
    for p in sorted(ddir.glob("*.md")) if ddir.is_dir() else []:
        scan_text(f"digests/{p.name}", read_text(p), names, problems)
    return problems, warnings


# --------------------------------------------------------------------------- names

def add_names(root: Path, new: list[str]) -> tuple[int, int]:
    p = root / dcstate.STATE_DIR / "private-names.txt"
    p.parent.mkdir(parents=True, exist_ok=True)
    have = private_names(root)
    seen = {n.lower() for n in have}
    added = 0
    for n in new:
        n = re.sub(r"\s+", " ", n).strip().strip(",;")
        if len(n) < 2 or n.lower() in seen:
            continue
        have.append(n)
        seen.add(n.lower())
        added += 1
    have.sort(key=str.lower)
    p.write_text("".join(n + "\n" for n in have), encoding="utf-8", newline="\n")
    return added, len(have)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description="Intake digests: todo, check, names.")
    ap.add_argument("--project")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("todo")
    t.add_argument("--json", action="store_true")
    t.add_argument("--prune", action="store_true")
    sub.add_parser("check")
    n = sub.add_parser("names")
    n.add_argument("name", nargs="*")
    n.add_argument("--file")
    a = ap.parse_args(argv)
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    if a.cmd == "todo":
        r = todo(root, a.prune)
        print(json.dumps(r, indent=2, ensure_ascii=False) if a.json else "", end="" if not a.json else "\n")
        if not a.json:
            print_todo(r)
        return 0
    if a.cmd == "check":
        problems, warnings = check(root)
        for w in warnings:
            print(f"Warning: {w}")
        if problems:
            print(f"{len(problems)} problem(s):")
            for p in problems:
                print(f"  - {p}")
            return 1
        print("Intake digest OK: every section present, every input listed, digests current, "
              "no dashes, private names or contact details.")
        return 0
    if a.cmd == "names":
        new = list(a.name)
        if a.file:
            new += Path(a.file).read_text(encoding="utf-8").splitlines()
        added, total = add_names(root, new)
        print(f"Private names: {added} added, {total} in the list (.demo-builder/private-names.txt).")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
