"""The pattern library and the lessons from past demos, shared by every demo on this computer
(or by the whole team, when the library sits in a shared folder).

  python _tools/library/library.py where                               the library folder
  python _tools/library/library.py tag --industry "retail property" --app "records requests"
                                                                       what this demo is, for search and lessons
  python _tools/library/library.py search [--kind screen] [--q "approval queue"] [--limit 6] [--json]
  python _tools/library/library.py show <id>                          a pattern, its files and picture
  python _tools/library/library.py use <id> [--how "started the triage screen from it"]
  python _tools/library/library.py save --kind screen --name "Triage board" --summary "..." \\
         --tags board,approval --file 03_Prototype/library/triage.js [--file ...] [--picture shot.png]
  python _tools/library/library.py outcome won|lost|open|no-decision --landed "..." --missed "..." --next "..."
  python _tools/library/library.py lessons [--limit 8] [--json]        lessons that fit this demo, best first
  python _tools/library/library.py list                                everything in the library

Kinds: screen, flow, animation, component, opening, pitch. A pattern is a building block, not a
demo: its files are snippets (a render function, a CSS block, a motion recipe, a slide outline)
with the customer's name replaced by {{Customer}} and never a real person's name in them (save
refuses a pattern that holds a name from .demo-builder/private-names.txt, an email address or a
phone number). Patterns from demos that were won rank first; patterns that were used often rank
next.

Where the library lives, first match wins: the DEMO_BUILDER_LIBRARY environment variable,
"library" in .demo-builder/project.json (dc set library "<folder>"), then
<Documents>/Demo Builder Library. Point it at a shared OneDrive or Teams folder to share it with
the team.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

KINDS = ("screen", "flow", "animation", "component", "opening", "pitch")
OUTCOMES = ("won", "lost", "open", "no-decision")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\d)(?:\+?61|0)[2-478](?:[ -]?\d){8}(?!\d)")
TEXT_EXT = {".js", ".css", ".html", ".htm", ".md", ".txt", ".json", ".svg"}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def library_dir(root: Path | None, data: dict | None) -> Path:
    env = os.environ.get("DEMO_BUILDER_LIBRARY")
    if env:
        return Path(env).expanduser()
    if data and data.get("library"):
        return Path(str(data["library"])).expanduser()
    home = Path.home()
    docs = home / "Documents"
    return (docs if docs.is_dir() else home) / "Demo Builder Library"


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "pattern"


def tags_of(root: Path) -> dict:
    p = root / dcstate.STATE_DIR / "library.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except ValueError:
        return {}


def words(*parts) -> set[str]:
    return {w for p in parts for w in re.findall(r"[a-z0-9]{3,}", str(p or "").lower())}


def load_patterns(lib: Path) -> list[dict]:
    out = []
    for f in sorted((lib / "patterns").glob("*/pattern.json")):
        try:
            p = json.loads(f.read_text(encoding="utf-8"))
            p["_dir"] = str(f.parent)
            out.append(p)
        except ValueError:
            continue
    return out


def load_lessons(lib: Path) -> list[dict]:
    f = lib / "lessons.jsonl"
    if not f.is_file():
        return []
    out = []
    for line in f.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def score(p: dict, want: set[str], kind: str | None) -> float:
    if kind and p.get("kind") != kind:
        return -1
    overlap = len(want & words(p.get("name"), p.get("summary"), " ".join(p.get("tags") or []),
                               p.get("industry"), p.get("app")))
    bonus = {"won": 3, "open": 1, "no-decision": 0.5, "lost": 0}.get(p.get("outcome") or "open", 1)
    return overlap * 2 + bonus + min(int(p.get("uses") or 0), 5) * 0.4


def scrub_check(root: Path, text: str, customer: str) -> list[str]:
    problems = []
    names = []
    pn = root / dcstate.STATE_DIR / "private-names.txt"
    if pn.is_file():
        names = [x.strip() for x in pn.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]
    for n in names:
        if re.search(r"(?<![A-Za-z])" + re.escape(n) + r"(?![A-Za-z])", text, re.I):
            problems.append("holds a real person's name from private-names.txt")
            break
    if EMAIL.search(text):
        problems.append("holds an email address")
    if PHONE.search(text):
        problems.append("holds a phone number")
    return problems


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Pattern library and lessons from past demos.")
    ap.add_argument("command", choices=["where", "tag", "search", "show", "use", "save", "outcome", "lessons", "list"])
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--project")
    ap.add_argument("--kind", choices=KINDS)
    ap.add_argument("--q", default="")
    ap.add_argument("--limit", type=int, default=6)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--industry")
    ap.add_argument("--app")
    ap.add_argument("--name")
    ap.add_argument("--summary", default="")
    ap.add_argument("--tags", default="")
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--picture")
    ap.add_argument("--how", default="")
    ap.add_argument("--landed", action="append", default=[])
    ap.add_argument("--missed", action="append", default=[])
    ap.add_argument("--next", dest="nxt", action="append", default=[])
    a = ap.parse_args(argv)
    root = Path(a.project).resolve() if a.project else dcstate.find_root()
    data = dcstate.normalise(dcstate.load(root)) if root else {}
    lib = library_dir(root, data)
    t = tags_of(root) if root else {}
    customer = (data.get("customer") or "").strip()
    project_key = f"{customer} / {data.get('project') or ''}".strip(" /")

    if a.command == "where":
        print(lib)
        return 0

    if a.command == "tag":
        if not root:
            raise SystemExit("Run this inside a demo project.")
        if a.industry:
            t["industry"] = " ".join(a.industry.split())
        if a.app:
            t["app"] = " ".join(a.app.split())
        p = root / dcstate.STATE_DIR / "library.json"
        p.write_text(json.dumps(t, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"This demo: industry '{t.get('industry', '')}', app '{t.get('app', '')}'.")
        return 0

    if a.command in ("search", "list"):
        pats = load_patterns(lib)
        want = words(a.q, t.get("industry"), t.get("app")) if a.command == "search" else set()
        ranked = sorted(((score(p, want, a.kind), p) for p in pats), key=lambda x: -x[0])
        ranked = [(s, p) for s, p in ranked if s >= 0][: (a.limit if a.command == "search" else 10_000)]
        if a.json:
            print(json.dumps([{**{k: v for k, v in p.items()}, "score": round(s, 1)} for s, p in ranked], indent=2))
            return 0
        if not ranked:
            print(f"The library has nothing{' of that kind' if a.kind else ''} yet ({lib}).")
            return 0
        for s, p in ranked:
            print(f"{p['id']:<40} {p['kind']:<10} {(p.get('outcome') or 'open'):<11} used {p.get('uses', 0)}x  "
                  f"{p.get('name')}: {p.get('summary', '')[:70]}")
        return 0

    if a.command in ("show", "use"):
        if not a.arg:
            ap.error(f"{a.command} needs a pattern id")
        f = lib / "patterns" / a.arg / "pattern.json"
        if not f.is_file():
            raise SystemExit(f"No pattern called {a.arg} in {lib}")
        p = json.loads(f.read_text(encoding="utf-8"))
        if a.command == "show":
            print(json.dumps(p, indent=2, ensure_ascii=False))
            for name in p.get("files", []):
                print(f"file: {f.parent / name}")
            if p.get("picture"):
                print(f"picture: {f.parent / p['picture']}")
            return 0
        p["uses"] = int(p.get("uses") or 0) + 1
        p.setdefault("usedBy", []).append({"project": project_key, "at": now(), "how": a.how[:160]})
        f.write_text(json.dumps(p, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if root:
            u = root / dcstate.STATE_DIR / "library-used.json"
            used = json.loads(u.read_text(encoding="utf-8")) if u.is_file() else []
            used.append({"id": a.arg, "at": now(), "how": a.how[:160]})
            u.write_text(json.dumps(used, indent=2) + "\n", encoding="utf-8")
        print(f"Recorded: {a.arg} used ({p['uses']} times now).")
        return 0

    if a.command == "save":
        if not root:
            raise SystemExit("Run this inside a demo project.")
        if not (a.kind and a.name and a.file):
            ap.error("save needs --kind, --name and at least one --file")
        texts, files = [], []
        for fn in a.file:
            src = Path(fn) if Path(fn).is_absolute() else root / fn
            if not src.is_file():
                raise SystemExit(f"No such file: {fn}")
            files.append(src)
            if src.suffix.lower() in TEXT_EXT:
                texts.append(src.read_text(encoding="utf-8", errors="replace"))
        problems = scrub_check(root, "\n".join(texts) + a.summary + a.name, customer)
        if problems:
            print("Not saved: the pattern " + "; ".join(problems) + ". Replace people with role labels and try again.")
            return 1
        pid = f"{slug(a.name)}-{datetime.now().strftime('%Y%m%d%H%M')}"
        d = lib / "patterns" / pid
        d.mkdir(parents=True, exist_ok=True)
        names = []
        for src in files:
            dest = d / src.name
            if src.suffix.lower() in TEXT_EXT:
                body = src.read_text(encoding="utf-8", errors="replace")
                if customer:
                    body = re.sub(re.escape(customer), "{{Customer}}", body, flags=re.I)
                dest.write_text(body, encoding="utf-8")
            else:
                shutil.copy2(src, dest)
            names.append(src.name)
        pic = None
        if a.picture:
            ps = Path(a.picture) if Path(a.picture).is_absolute() else root / a.picture
            if ps.is_file():
                pic = "picture" + ps.suffix.lower()
                shutil.copy2(ps, d / pic)
        rec = {"id": pid, "kind": a.kind, "name": a.name, "summary": a.summary,
               "tags": [x.strip() for x in a.tags.split(",") if x.strip()],
               "industry": t.get("industry", ""), "app": t.get("app", ""), "from": project_key,
               "savedAt": now(), "outcome": "open", "uses": 0, "files": names, "picture": pic}
        (d / "pattern.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Saved to the library: {pid} ({d})")
        return 0

    if a.command == "outcome":
        if not root:
            raise SystemExit("Run this inside a demo project.")
        if a.arg not in OUTCOMES:
            ap.error("outcome is won, lost, open or no-decision")
        lesson = {"at": now(), "project": project_key, "industry": t.get("industry", ""), "app": t.get("app", ""),
                  "outcome": a.arg, "landed": a.landed, "missed": a.missed, "next": a.nxt}
        lib.mkdir(parents=True, exist_ok=True)
        with open(lib / "lessons.jsonl", "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(lesson, ensure_ascii=False) + "\n")
        n = 0
        for p in load_patterns(lib):
            if p.get("from") == project_key:
                d = Path(p.pop("_dir"))
                p["outcome"] = a.arg
                (d / "pattern.json").write_text(json.dumps(p, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                n += 1
        md = root / dcstate.STATE_DIR / "outcome.md"
        with open(md, "a", encoding="utf-8", newline="\n") as f:
            f.write(f"\n## {lesson['at'][:10]}: {a.arg}\n" + "".join(f"- Landed: {x}\n" for x in a.landed)
                    + "".join(f"- Missed: {x}\n" for x in a.missed) + "".join(f"- Next time: {x}\n" for x in a.nxt))
        print(f"Outcome recorded: {a.arg}. {n} pattern(s) from this demo marked {a.arg}. "
              "The next demo's plan, design and pitch will read these lessons.")
        return 0

    if a.command == "lessons":
        want = words(t.get("industry"), t.get("app"), a.q)
        ls = load_lessons(lib)
        ranked = sorted(ls, key=lambda x: (len(want & words(x.get("industry"), x.get("app"))) * 2
                                           + (1 if x.get("outcome") in ("won", "lost") else 0), x.get("at", "")),
                        reverse=True)
        ranked = ranked[: a.limit]
        if a.json:
            print(json.dumps(ranked, indent=2, ensure_ascii=False))
            return 0
        if not ranked:
            print("No lessons from past demos yet.")
            return 0
        for x in ranked:
            print(f"[{x.get('outcome')}] {x.get('industry') or 'any industry'}, {x.get('app') or 'any app'} ({x.get('at', '')[:10]})")
            for k, lab in (("landed", "landed"), ("missed", "missed"), ("next", "next time")):
                for v in x.get(k) or []:
                    print(f"   {lab}: {v}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
