"""Self-check for the research stage.

Usage, from the project root:
  python _tools/research/check_research.py

Exit 1 unless 01_Research/research.md has every section, every [n] citation has a source (and,
with web research on, every findings section cites one), there are no em or en dashes, private
names or contact details, no pictures were saved in 01_Research (never the logo), and
01_Research/palette.json passes contrast.py's re-measurement.

With a research board (01_Research/board.jsonl, written by board.py) it also checks that
board.json and research.md were rebuilt from the current board and research-notes.md, that
every lens has finished (met its minimum, or is marked thin with a plain reason), that the
hand-written "In short" and "What this means for the prototype" exist, and that the board holds
no private names or contact details. A project researched before the board existed is checked
as before.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
sys.path.insert(0, str(Path(__file__).resolve().parent))       # contrast.py
from common import dcstate  # noqa: E402
import contrast as cx  # noqa: E402

SECTIONS = [
    ("In short", r"In short"),
    ("Brand and accessibility", r"Brand and accessibility"),
    ("What good looks like", r"What good looks like"),
    ("<Customer> and their industry", r".*\bindustry\b"),
    ("What this means for the prototype", r"What this means for the prototype"),
    ("Gaps", r"Gaps"),
    ("Sources", r"Sources"),
]
CITED_SECTIONS = ("Brand and accessibility", "What good looks like", "<Customer> and their industry")
DASHES = re.compile("[\u2012\u2013\u2014\u2015]")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<![\w/.-])(?:\+?61[\s-]?|0)[2-478](?:[\s-]?\d){8}(?![\w/-])|(?<!\d)1[38]00(?:[\s-]?\d){6}(?!\d)")
PICTURES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".ico", ".tif", ".tiff"}
FILE_SOURCE = re.compile(r"the customer's file|\b0\d_[A-Za-z]+/")
PLACEHOLDER = "To be written in research-notes.md"


def sections(md: str) -> dict[str, str]:
    out = {}
    for label, pat in SECTIONS:
        m = re.search(rf"^##\s+{pat}.*?$(.*?)(?=^##\s|\Z)", md, re.I | re.M | re.S)
        if m:
            out[label] = m.group(1)
    return out


def board_lines(res: Path) -> list[dict]:
    try:
        text = (res / "board.jsonl").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    out = []
    for raw in text.splitlines():
        try:
            o = json.loads(raw)
        except ValueError:
            continue
        if isinstance(o, dict):
            out.append(o)
    return out


def measured_values(res: Path) -> tuple[set[str], set[float]]:
    """Every hex and ratio recorded by contrast.py and site_colours.py, plus sourced board colours."""
    hexes: set[str] = set()
    ratios: set[float] = set()

    def walk(o) -> None:
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", v):
                    hexes.add(v.upper())
                elif isinstance(v, (int, float)) and k in ("ratio", "onWhite", "onBlack", "need"):
                    ratios.add(round(float(v), 2))
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", o):
            hexes.add(o.upper())

    for name in ("palette.json", "site-colours.json"):
        f = res / name
        if f.is_file():
            try:
                walk(json.loads(f.read_text(encoding="utf-8")))
            except ValueError:
                pass
    for line in board_lines(res):                  # a colour a cited source publishes (a brand guide)
        if line.get("kind") == "colour" and line.get("sourceId"):
            text = f"{line.get('title', '')} {line.get('detail', '')}"
            hexes.update(h.upper() for h in re.findall(r"#[0-9A-Fa-f]{6}\b", text))
            ratios.update(round(float(r), 2) for r in re.findall(r"\b(\d{1,2}\.\d{1,2}):1\b", text))
    ratios |= {4.5, 3.0, 7.0}           # the WCAG bars themselves may be quoted
    return hexes, ratios


def sha12(path: Path) -> str | None:
    try:
        return hashlib.sha1(path.read_bytes()).hexdigest()[:12]
    except OSError:
        return None


def check_board(res: Path, md: str, online: bool, names: list[str]) -> tuple[list[str], list[str]]:
    """The research board: rebuilt, complete, honest about thin lenses, and clean."""
    problems, warnings = [], []
    jsonl = res / "board.jsonl"
    try:
        board = json.loads((res / "board.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ["01_Research/board.json is missing or damaged: run python _tools/research/board.py"], warnings
    cur = sha12(jsonl) or ""
    notes_sha = sha12(res / "research-notes.md")
    if board.get("jsonlSha1") != cur:
        problems.append("board.json is older than board.jsonl: run python _tools/research/board.py")
    m = re.search(r"board ([0-9a-f]{12}|) notes ([0-9a-f]{12}|none)", md)
    if not m:
        problems.append("research.md was not built from the board: run python _tools/research/board.py "
                        "(write your own words in 01_Research/research-notes.md, not in research.md)")
    else:
        if m.group(1) != cur:
            problems.append("research.md is older than the board: run python _tools/research/board.py")
        if m.group(2) != (notes_sha or "none"):
            problems.append("research.md is older than research-notes.md: run python _tools/research/board.py")
    if notes_sha is None:
        problems.append("01_Research/research-notes.md is missing: write In short and What this means for "
                        "the prototype there, then run board.py")
    for lens in board.get("lenses") or []:
        if not isinstance(lens, dict):
            continue
        label, lid = lens.get("label", lens.get("id")), lens.get("id")
        if not online and lid != "inputs":
            continue
        if lens.get("status") != "done":
            problems.append(f"lens '{label}' has not finished ({lens.get('sources', 0)} of "
                            f"{lens.get('minimum', 0)} sources): research it further, or mark it thin with "
                            f"board.py --status {lid} done --note \"<why>\"")
        elif lens.get("thin") and not lens.get("note"):
            problems.append(f"lens '{label}' is thin ({lens.get('sources', 0)} of {lens.get('minimum', 0)} "
                            f"sources) with no reason: board.py --status {lid} done --note \"<why, in plain words>\"")
    if board.get("skipped"):
        warnings.append(f"board.jsonl has {board['skipped']} damaged line(s) that were skipped")
    try:
        raw = jsonl.read_text(encoding="utf-8", errors="replace")
    except OSError:
        raw = ""
    for i, line in enumerate(raw.splitlines(), 1):
        if DASHES.search(line) or re.search(r"\\u201[34]", line, re.I):
            problems.append(f"board.jsonl line {i}: em or en dash (append through board.py, which removes them)")
        for n in names:
            if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", line, re.I):
                problems.append(f"board.jsonl line {i}: private name {n[0]}{'*' * (len(n) - 1)}; use the role")
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if isinstance(o, dict) and o.get("kind") != "source":
            text = f"{o.get('title', '')} {o.get('detail', '')}"
            if EMAIL.search(text) or PHONE.search(text):
                problems.append(f"board.jsonl line {i}: contact details; remove them")
    return problems, warnings


def check(root: Path) -> tuple[list[str], list[str]]:
    problems, warnings = [], []
    data = dcstate.normalise(dcstate.load(root)) if dcstate.state_path(root).is_file() else {"consents": {}}
    online = bool(data["consents"].get("webResearch", True))
    res = root / "01_Research"
    md_path = res / "research.md"
    if not md_path.is_file():
        hint = " (run python _tools/research/board.py)" if (res / "board.jsonl").is_file() else ""
        return [f"01_Research/research.md is missing{hint}"], warnings
    md = md_path.read_text(encoding="utf-8")
    secs = sections(md)
    for label, _ in SECTIONS:
        if label not in secs:
            problems.append(f"research.md: missing section '## {label}'")
    if PLACEHOLDER in secs.get("What this means for the prototype", ""):
        problems.append("research.md: 'What this means for the prototype' is not written yet; write it in "
                        "01_Research/research-notes.md and run board.py")
    src = secs.get("Sources", "")
    listed = set(int(n) for n in re.findall(r"^\s*\[(\d+)\]", src, re.M))
    body = md.split(src, 1)[0] if src else md
    cited = set(int(n) for n in re.findall(r"\[(\d+)\]", body))
    for n in sorted(cited - listed):
        problems.append(f"research.md: citation [{n}] has no entry under Sources")
    for n in sorted(listed - cited):
        warnings.append(f"research.md: source [{n}] is never cited")
    for line in src.splitlines():
        if re.match(r"^\s*\[\d+\]", line):
            if online and not re.search(r"https?://", line) and not FILE_SOURCE.search(line):
                problems.append(f"research.md: source has no link: {line.strip()[:80]}")
            if re.search(r"(?<![\w/.-])20\d\d-\d\d-\d\d(?![\w.])", line):
                warnings.append("research.md: write access dates as DD Month YYYY")
    if online:
        for label in CITED_SECTIONS:
            if label in secs and not re.search(r"\[\d+\]", secs[label]):
                problems.append(f"research.md: '{label}' cites no source")
        if not listed:
            problems.append("research.md: web research is on but Sources lists nothing")
    names_file = root / dcstate.STATE_DIR / "private-names.txt"
    names = [n.strip() for n in names_file.read_text(encoding="utf-8").splitlines()
             if len(n.strip()) >= 2] if names_file.is_file() else []
    for i, line in enumerate(md.splitlines(), 1):
        if DASHES.search(line):
            problems.append(f"research.md line {i}: em or en dash; use a hyphen or rephrase")
        for n in names:
            if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", line, re.I):
                problems.append(f"research.md line {i}: private name {n[0]}{'*' * (len(n) - 1)}; use the role")
        if EMAIL.search(line):
            problems.append(f"research.md line {i}: an email address; remove contact details")
        if PHONE.search(line):
            problems.append(f"research.md line {i}: a phone number; remove contact details")
    for p in res.rglob("*"):
        # v1: the customer's own logo, fetched by fetch_logo.py, is the one picture allowed.
        if p.parent == res / "brand" and p.stem == "logo" and (res / "brand" / "logo.json").is_file():
            continue
        if p.is_file() and p.suffix.lower() in PICTURES:
            problems.append(f"01_Research holds a picture ({p.name}); research never saves images, "
                            "and never the customer's logo. Delete it")
    measured_hex, measured_ratio = measured_values(res)
    for i, line in enumerate(md.splitlines(), 1):
        for h in re.findall(r"#[0-9A-Fa-f]{6}\b", line):
            if h.upper() not in measured_hex:
                problems.append(f"research.md line {i}: {h} is not in palette.json or site-colours.json; "
                                "paste values from contrast.py table, never type them")
        for rt in re.findall(r"\b(\d{1,2}\.\d{1,2}):1\b", line):
            if float(rt) not in measured_ratio:
                problems.append(f"research.md line {i}: ratio {rt}:1 is not a measured value; "
                                "paste values from contrast.py table, never type them")
    if (res / "board.jsonl").is_file():
        p2, w2 = check_board(res, md, online, names)
        problems += p2
        warnings += w2
    pal = res / "palette.json"
    if not pal.is_file():
        problems.append("01_Research/palette.json is missing")
    else:
        try:
            p = json.loads(pal.read_text(encoding="utf-8"))
            problems += [f"palette.json: {b}" for b in cx.recheck(p)]
            if online and p.get("neutral"):
                warnings.append("palette.json is the neutral palette although web research is on; "
                                "say why in research.md")
        except ValueError as e:
            problems.append(f"palette.json is not valid JSON ({e})")
    return list(dict.fromkeys(problems)), list(dict.fromkeys(warnings))


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description="Check 01_Research/research.md, palette.json and the research board.")
    ap.add_argument("--project")
    a = ap.parse_args(argv)
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    problems, warnings = check(root)
    for w in warnings:
        print(f"Warning: {w}")
    if problems:
        print(f"{len(problems)} problem(s):")
        for p in problems:
            print(f"  - {p}")
        return 1
    board = (" The research board is complete and research.md is current."
             if (root / "01_Research" / "board.jsonl").is_file() else "")
    print("Research OK: every section present, every citation sourced, palette passes, "
          f"no dashes, private names, contact details or pictures.{board}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
