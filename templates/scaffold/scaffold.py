#!/usr/bin/env python
"""Create or complete a Demo Builder project folder (docs/DESIGN.md section 2).

Run it from the plugin, not from a project's _tools copy:

  python <plugin>/templates/scaffold/scaffold.py --project <dir>
  python <plugin>/templates/scaffold/scaffold.py --project <dir> --init \
      --customer "Northwind Logistics" --project-name "Dispatch Modernisation" \
      [--app "Dispatch Hub"] [--website https://northwind.example] \
      [--type new-build|modernisation] [--release single|phased] [--audience "..."] \
      [--demo-date 2026-10-20] [--notes "..."] [--existing "what they already have"] \
      [--engagement outsystems-odc|outsystems-o11|outsystems-agentic|ai-first|other|unsure] \
      [--briefing yes|no] [--expert yes|no] [--sizing yes|no] [--research yes|no] [--voice yes|no]

--existing marks a new build that extends a product the customer already has (DESIGN.md 16.3):
it is stored as existingSystem, a short plain note of what that product is. Only with --type new-build.

--engagement is the person's answer to "what kind of engagement is this?" (DESIGN.md section 18):
one of dcstate.ENGAGEMENT_TYPES, stored with its label and likely stack and the onboarding answer as
its evidence, not yet confirmed (the plan confirms it). "unsure" (the default) leaves the type empty
for intake to work out from the customer's files.

The project name may also be given as a second --project after --init (the first --project is
always the folder). --init writes .demo-builder/project.json only when it is missing.

Every run (idempotent; an existing file is never overwritten, except _tools/ when its VERSION
differs from the plugin version, or with --force-tools):
  - the folder tree from layout.json, with a short README.md where a folder would be empty
  - CLAUDE.md from CLAUDE.md.tmpl
  - .demo-builder/feedback.md and log.md
  - .claude/launch.json: preview server on the first free port 8790-8799 on 127.0.0.1
    (recorded as preview.port), as two configurations on that one port: "prototype" and
    "studio" (the Demo Studio page, /.demo-builder/studio/index.html); an older launch.json
    without "studio" gains it, nothing else in it changes
  - _tools/: a copy of the plugin's templates/ tree plus VERSION
  - a plain warning when the folder sits so deep that the longest deliverable path would pass 240
    characters (doctor.path_check; Chrome and the preview server cannot open past 260)
It never marks a stage done; the build-demo skill does that with dc.py.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import json
import os
import re
import shutil
import socket
import stat
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent          # .../templates/scaffold
TEMPLATES = HERE.parent                         # .../templates
PLUGIN_ROOT = TEMPLATES.parent                  # .../demo-builder
MANIFEST = PLUGIN_ROOT / ".claude-plugin" / "plugin.json"

sys.path.insert(0, str(TEMPLATES))
from common import dcstate  # noqa: E402
import dc  # noqa: E402  (sibling: headers, date format, dash rules)
import doctor  # noqa: E402  (sibling: python_command)

PORTS = range(8790, 8800)
DASHES = dc.DASHES
TYPE_TEXT = {"new-build": "New build", "modernisation": "Modernisation of an existing system"}
# The opening page's story for each kind of project (DESIGN.md sections 6 and 16.3).
STORY_TEXT = {
    "new-build": "the story: what you told us, the day in the life today, the day in the life with the app",
    "modernisation": "the story: what you gave us, what you told us, kept, fixed, new",
}
RELEASE_TEXT = {"single": "One release",
                "phased": "Phased: later phases appear in the prototype only as marked chips"}


def out(text: str = "") -> None:
    sys.stdout.write(text + "\n")


def clean_text(s: str | None) -> str:
    return " ".join(DASHES.sub("-", s or "").split())


def yes_no(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    v = value.strip().lower()
    if v in ("yes", "y", "true", "1", "on"):
        return True
    if v in ("no", "n", "false", "0", "off"):
        return False
    raise SystemExit(f"Expected yes or no, got '{value}'.")


def parse_date(value: str | None) -> str | None:
    if not value or value.strip().lower() in ("none", "null", "unknown", "tbc"):
        return None
    v = clean_text(value)
    for fmt in ("%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(v, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    raise SystemExit(f"Could not read the demo date '{value}'. Use YYYY-MM-DD, for example 2026-10-20.")


UNSURE = ("", "unsure", "not-sure", "not sure", "none", "null", "unknown", "tbc")


def engagement_answer(value: str | None) -> dict:
    """The onboarding answer as project.json engagement (DESIGN.md section 18)."""
    eng = {k: (list(v) if isinstance(v, list) else v) for k, v in dcstate.DEFAULT_ENGAGEMENT.items()}
    v = clean_text(value).lower()
    if v in UNSURE:
        return eng
    if v not in dcstate.ENGAGEMENT_TYPES:
        raise SystemExit(f"--engagement must be one of: {', '.join(dcstate.ENGAGEMENT_TYPES)}, or unsure.")
    known = dcstate.ENGAGEMENT_TYPES[v]
    eng.update({"type": v, "label": known["label"], "stack": list(known["stack"]),
                "evidence": [{"doc": "onboarding", "ref": "the answer given when the demo was set up"}]})
    return eng


# ---------------------------------------------------------------- project.json

def new_project(args, name: str) -> dict:
    customer = clean_text(args.customer)
    project = clean_text(name)
    if not customer or not project:
        raise SystemExit("--init needs both a customer name (--customer) and a project name (--project-name).")
    infer_type = args.type in (None, "unsure")
    infer_release = args.release in (None, "unsure")
    if not infer_type and args.type not in TYPE_TEXT:
        raise SystemExit("--type must be new-build, modernisation or unsure.")
    if not infer_release and args.release not in RELEASE_TEXT:
        raise SystemExit("--release must be single, phased or unsure.")
    # "unsure" starts as the plain default; intake works out the real answer and logs it (autopilot.md).
    args.type = "new-build" if infer_type else args.type
    args.release = "single" if infer_release else args.release
    existing = clean_text(args.existing) or None
    if existing and args.type != "new-build":
        raise SystemExit("--existing is for a new build that extends a product they already have; "
                         "a replacement of their current system is --type modernisation without it.")
    website = clean_text(args.website) or None
    if website and not re.match(r"^[a-z][a-z0-9+.-]*://", website, re.I):
        website = "https://" + website
    briefing = yes_no(args.briefing, True)
    now = dcstate.now_iso()
    return {
        "schema": dcstate.SCHEMA,
        "customer": customer,
        "project": project,
        "appName": clean_text(args.app) or None,
        "website": website,
        "projectType": args.type,
        "releaseModel": args.release,
        "demoDate": parse_date(args.demo_date),
        "audience": clean_text(args.audience),
        "notes": clean_text(args.notes),
        **({"existingSystem": existing} if existing else {}),
        "engagement": engagement_answer(args.engagement),
        "brief": {"need": clean_text(args.need), "driver": clean_text(args.driver),
                  "companySize": clean_text(args.size), "users": clean_text(args.users),
                  **({"presentingTo": {"name": clean_text(args.person_name or ""), "role": clean_text(args.person_role or "")}}
                     if (args.person_name or args.person_role) else {})},
        "infer": {"projectType": infer_type, "releaseModel": infer_release},
        "mode": mode_answer(args.mode),
        **({"inputsFrom": str(Path(args.inputs_from).expanduser())} if clean_text(args.inputs_from) else {}),
        "artefacts": {"prototype": True, "demoScript": True, "runSheet": True,
                      "forPdxBriefing": briefing, "instantExpert": yes_no(args.expert, True), "brd": True,
                      "sizingWorkbook": yes_no(args.sizing, True), "clientPitch": True},
        "consents": {"webResearch": yes_no(args.research, True),
                     "neuralVoice": yes_no(args.voice, False)},
        "createdAt": now,
        "updatedAt": now,
        "createdBy": "new-demo-skill",
        "stages": {sid: {"status": "todo"} for sid in dcstate.STAGE_IDS},
        "prototype": {"file": None, "version": 0, "frozenAt": None},
        "toolchain": {},
    }


def mode_answer(raw) -> str:
    """checkpoints (the default for a new project: runs by itself, stops at the three team review
    moments), autopilot (start to finish) or guided (stops at every checkpoint)."""
    text = (raw or "checkpoints").strip().lower()
    if text in ("checkpoints", "team", "review", "reviews", "default"):
        return "checkpoints"
    if text in ("guided", "step", "steps", "manual", "no", "off"):
        return "guided"
    if text in ("autopilot", "auto", "yes", "on"):
        return "autopilot"
    raise SystemExit("--mode must be checkpoints, autopilot or guided.")


# Never copied from a customer's folder: version control, caches and OS clutter.
SKIP_DIRS = {".git", ".svn", ".hg", "node_modules", "__pycache__", ".venv", "venv", ".idea", ".vs", "bin", "obj"}
SKIP_FILES = {".DS_Store", "Thumbs.db", "desktop.ini"}


def import_inputs(root: Path, data: dict, report: dict) -> None:
    """Copy the folder named in inputsFrom into 00_Inputs once (DESIGN autopilot 2).

    The original is only read. A file that already sits in 00_Inputs under the same relative path
    is kept, never overwritten. Success stamps inputsImportedAt, so later runs skip it; to read the
    folder again, set inputsImportedAt to null.
    """
    src_raw = clean_text(data.get("inputsFrom"))
    if not src_raw or data.get("inputsImportedAt"):
        return
    src = Path(src_raw).expanduser()
    if not src.is_absolute():
        src = (root / src)
    try:
        src = src.resolve()
    except OSError:
        pass
    dest = root / "00_Inputs"
    if src.is_file():
        # One file (a zip, a brief): copied as it is; intake opens zips itself.
        target = dest / src.name
        kept = target.exists()
        if not kept:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
        data["inputsImportedAt"] = dcstate.now_iso()
        report["inputs"] = {"from": str(src), "copied": 0 if kept else 1, "kept": 1 if kept else 0}
        report["created"].append(f"00_Inputs ({src.name} copied)")
        dcstate.log(root, f"scaffold: copied {src.name} from the customer's files")
        return
    if not src.is_dir():
        report["warnings"].append(f"The customer files folder was not found, so nothing was copied: {src}")
        return
    if src == root or root in src.parents or src in root.parents:
        report["warnings"].append("The customer files folder overlaps this project folder, so nothing was copied. "
                                  "Pick a folder outside the project.")
        return
    copied = kept = 0
    for path in sorted(src.rglob("*")):
        rel = path.relative_to(src)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]) or (path.is_dir() and path.name in SKIP_DIRS):
            continue
        if not path.is_file() or path.is_symlink() or path.name in SKIP_FILES or path.name.startswith("~$"):
            continue
        target = dest / rel
        if target.exists():
            kept += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        copied += 1
    data["inputsImportedAt"] = dcstate.now_iso()
    report["inputs"] = {"from": str(src), "copied": copied, "kept": kept}
    report["created"].append(f"00_Inputs ({copied} customer files copied)")
    dcstate.log(root, f"scaffold: copied {copied} files from the customer files folder ({kept} already there)")


# ---------------------------------------------------------------- pieces

def write_new(path: Path, text: str) -> bool:
    """Write `text` to `path` only if it does not exist. True when written."""
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return True


def make_folders(root: Path, report: dict) -> None:
    layout = json.loads((HERE / "layout.json").read_text(encoding="utf-8"))
    for entry in layout["folders"]:
        folder = root / entry["path"]
        if not folder.is_dir():
            folder.mkdir(parents=True, exist_ok=True)
            report["created"].append(entry["path"] + "/")
        text = entry.get("readme")
        if not text:
            continue
        readme = folder / "README.md"
        if readme.exists():
            continue
        empty = not any(folder.iterdir())
        if (entry.get("always") or empty) and write_new(readme, text):
            report["created"].append(f"{entry['path']}/README.md")


def type_text(data: dict) -> str:
    """'New build', 'New build that extends their existing product: ...' or 'Modernisation ...'."""
    kind = data.get("projectType")
    existing = clean_text(data.get("existingSystem")).replace("|", "/")
    if kind != "modernisation" and existing:
        return f"New build that extends their existing product: {existing}"
    return TYPE_TEXT.get(kind, "New build")


def engagement_text(data: dict) -> str:
    """The engagement row of CLAUDE.md: the type and likely stack, or how it will be worked out."""
    view = dc.engagement_view(data)
    if not view["type"]:
        return "Not worked out yet: intake reads it from the customer's files and the plan confirms it with the user"
    stack = f" (likely stack: {', '.join(view['stack'])})" if view["stack"] else ""
    state = "confirmed" if view["confirmed"] else "the user's first answer, to confirm in the plan"
    return clean_text(f"{view['label']}{stack}; {state}").replace("|", "/")


def render_claude_md(data: dict) -> str:
    created = dc.parse_iso(data.get("createdAt")) or datetime.now()
    demo = dc.parse_iso(data.get("demoDate"))

    def cell(v) -> str:
        return clean_text(str(v)).replace("|", "/")

    values = {
        "customer": cell(data.get("customer")),
        "project": cell(data.get("project")),
        "appName": cell(data.get("appName") or f"{data.get('project')} (no separate app name)"),
        "website": cell(data.get("website") or "Not given"),
        "projectTypeText": type_text(data),
        "engagementText": engagement_text(data),
        "openingStory": STORY_TEXT.get(data.get("projectType"), STORY_TEXT["new-build"]),
        "releaseText": RELEASE_TEXT.get(data.get("releaseModel"), "One release"),
        "audience": cell(data.get("audience") or "not given yet; ask before writing the demo script"),
        "briefNeed": cell((data.get("brief") or {}).get("need") or "not given: work it out from the files and the research"),
        "briefRest": cell(" / ".join(((data.get("brief") or {}).get(k) or "not sure") for k in ("driver", "companySize", "users"))),
        "createdDate": dc.fmt_date(created),
        "demoDate": dc.fmt_date(demo) if demo else "not set",
    }
    text = (HERE / "CLAUDE.md.tmpl").read_text(encoding="utf-8")
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    left = re.findall(r"\{\{\w+\}\}", text)
    if left:
        raise SystemExit(f"CLAUDE.md.tmpl has placeholders with no value: {', '.join(sorted(set(left)))}")
    return text


def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        if s.connect_ex(("127.0.0.1", port)) == 0:
            return False  # something is already listening
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def port_from_launch(path: Path) -> int | None:
    try:
        cfg = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    for c in cfg.get("configurations", []):
        if "http.server" in c.get("runtimeArgs", []) and isinstance(c.get("port"), int):
            return c["port"]
    return None


def server_config(name: str, cmd: str, port: int) -> dict:
    """One launch.json entry: the project folder served on 127.0.0.1:<port>."""
    return {
        "name": name,
        "runtimeExecutable": cmd,
        "runtimeArgs": ["-m", "http.server", str(port), "--bind", "127.0.0.1"],
        "port": port,
    }


def add_studio_config(path: Path, port: int | None, report: dict) -> bool:
    """An older launch.json gains the 'studio' entry (same server, same port); nothing else changes.

    The Demo Studio page is .demo-builder/studio/index.html under the same project folder, so it
    is served by the same python http.server as the prototype. Leaves the file alone when it
    cannot be read, already has a 'studio' entry, or has no http.server port to copy.
    """
    try:
        cfg = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    configs = cfg.get("configurations") if isinstance(cfg, dict) else None
    if not isinstance(configs, list) or not port:
        return False
    if any(isinstance(c, dict) and c.get("name") == "studio" for c in configs):
        return False
    base = next((c for c in configs if isinstance(c, dict) and c.get("port") == port), {})
    cmd = base.get("runtimeExecutable") or doctor.python_command()
    configs.append(server_config("studio", cmd, port))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(cfg, indent=2) + "\n")
    report["created"].append(".claude/launch.json (studio preview added)")
    return True


def ensure_launch(root: Path, data: dict, report: dict) -> None:
    path = root / ".claude" / "launch.json"
    recorded = (data.get("preview") or {}).get("port")
    if path.exists():
        port = port_from_launch(path)
        if not add_studio_config(path, port, report):
            report["kept"].append(".claude/launch.json")
        if port and port != recorded:
            data.setdefault("preview", {})["port"] = port
        report["port"] = port or recorded
        return
    if isinstance(recorded, int) and recorded in PORTS:
        port = recorded
    else:
        port = next((p for p in PORTS if port_free(p)), PORTS[0])
    cmd = doctor.python_command()
    # "prototype" stays first (older readers take configurations[0]); "studio" is the same
    # server, named so Claude can open .demo-builder/studio/index.html with preview_start.
    cfg = {"version": "0.0.1", "configurations": [
        server_config("prototype", cmd, port),
        server_config("studio", cmd, port),
    ]}
    write_new(path, json.dumps(cfg, indent=2) + "\n")
    report["created"].append(".claude/launch.json")
    data.setdefault("preview", {})["port"] = port
    report["port"] = port


def _lp(path: Path) -> Path:
    """On Windows, the extended-length form of `path` so deep folders pass the 260-character limit."""
    if os.name != "nt":
        return path
    s = str(Path(path).resolve())
    prefix = "\\\\?\\"
    if s.startswith(prefix):
        return Path(s)
    if s.startswith("\\\\"):
        return Path(prefix + "UNC\\" + s[2:])
    return Path(prefix + s)


def _rm_tree(path: Path) -> None:
    def on_error(func, p, _exc):
        os.chmod(p, stat.S_IWRITE)  # read-only files on Windows
        func(p)
    if sys.version_info >= (3, 12):
        shutil.rmtree(_lp(path), onexc=on_error)
    else:
        shutil.rmtree(_lp(path), onerror=on_error)


def refresh_tools(root: Path, force: bool, report: dict) -> None:
    dest = root / "_tools"
    if not MANIFEST.is_file():
        report["tools"] = "skipped: run from a project copy, not the plugin; _tools left as it is"
        return
    version = str(json.loads(MANIFEST.read_text(encoding="utf-8")).get("version") or "0")
    report["toolsVersion"] = version
    if dest.resolve() == TEMPLATES.resolve():
        report["tools"] = "skipped: source and destination are the same folder"
        return
    current = (dest / "VERSION").read_text(encoding="utf-8").strip() if (dest / "VERSION").is_file() else None
    if dest.is_dir() and current == version and not force:
        report["tools"] = "kept"
        report["kept"].append(f"_tools/ (version {version})")
        return
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", "Thumbs.db")
    staging, old = root / "_tools.new", root / "_tools.old"
    for leftover in (staging, old):
        if leftover.exists():
            _rm_tree(leftover)
    shutil.copytree(_lp(TEMPLATES), _lp(staging), ignore=ignore)
    (_lp(staging) / "VERSION").write_text(version + "\n", encoding="utf-8")
    action = "copied" if not dest.exists() else f"refreshed from {current or 'unknown'} to {version}"
    if dest.exists():
        try:
            _lp(dest).rename(_lp(old))
        except OSError as e:
            # A file inside _tools is in use: copy over it in place instead, and say so.
            shutil.copytree(_lp(staging), _lp(dest), dirs_exist_ok=True)
            _rm_tree(staging)
            # Not a clean copy: mark it so the next run tries a full refresh again.
            (_lp(dest) / "VERSION").write_text(f"{version} (partial)\n", encoding="utf-8")
            report["tools"] = f"{action} in place (old files not removed: {type(e).__name__})"
            report["created"].append(f"_tools/ ({version})")
            return
        _lp(staging).rename(_lp(dest))
        try:
            _rm_tree(old)
        except OSError as e:
            report["warnings"].append(f"Could not remove _tools.old ({e}); it can be deleted by hand.")
    else:
        _lp(staging).rename(_lp(dest))
    report["tools"] = action
    report["created"].append(f"_tools/ ({version})")


def summarise(items: list[str]) -> str:
    """'16 folders, 13 folder notes, CLAUDE.md, ...' from the created list."""
    if not items:
        return "nothing (everything was already there)"
    folders = [i for i in items if i.endswith("/")]
    notes = [i for i in items if i.endswith("/README.md")]
    rest = [i for i in items if i not in folders and i not in notes]
    parts = []
    if folders:
        parts.append(f"{len(folders)} folder{'s' if len(folders) != 1 else ''}")
    if notes:
        parts.append(f"{len(notes)} folder note{'s' if len(notes) != 1 else ''}")
    return ", ".join(parts + rest)


def guard_folder(root: Path, allow_any: bool) -> None:
    if allow_any:
        return
    home = Path.home().resolve()
    if root == home or root == Path(root.anchor) or root in home.parents:
        raise SystemExit(
            f"Refusing to set up a demo project in {root}: that is your home folder or a drive root. "
            "Make a new empty folder for the demo and open Claude Code there."
        )


# ---------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(prog="scaffold.py", description="Create or complete a demo project folder.")
    ap.add_argument("--project", action="append", required=True,
                    help="the project folder; with --init a second --project is the project name")
    ap.add_argument("--init", action="store_true", help="create .demo-builder/project.json if missing")
    ap.add_argument("--customer")
    ap.add_argument("--project-name", "--name", dest="project_name")
    ap.add_argument("--app")
    ap.add_argument("--website")
    ap.add_argument("--type", default=None, help="new-build, modernisation, or unsure (worked out later)")
    ap.add_argument("--release", default=None, help="single, phased, or unsure (worked out later)")
    ap.add_argument("--need", help="what they need built, in a line")
    ap.add_argument("--driver", help="why now: cost, legacy, growth, experience, efficiency, ai, compliance")
    ap.add_argument("--size", help="company size band: 1-50, 51-250, 251-1000, 1001-5000, 5000+")
    ap.add_argument("--users", help="who uses it: staff, customers, both, partners")
    ap.add_argument("--audience")
    ap.add_argument("--person-name", dest="person_name", help="the main person being presented to (private)")
    ap.add_argument("--person-role", dest="person_role", help="their position")
    ap.add_argument("--demo-date")
    ap.add_argument("--notes")
    ap.add_argument("--existing", help="new build only: the product they already have that this extends")
    ap.add_argument("--engagement", help="outsystems-odc, outsystems-o11, outsystems-agentic, ai-first, other, "
                                         "or unsure (the default: worked out from the customer's files)")
    ap.add_argument("--briefing")
    ap.add_argument("--expert")
    ap.add_argument("--sizing")
    ap.add_argument("--research")
    ap.add_argument("--voice")
    ap.add_argument("--mode", help="checkpoints (default: stops at the three team review moments), autopilot (no stops but the design pick) or guided (every checkpoint)")
    ap.add_argument("--inputs-from", dest="inputs_from",
                    help="a folder of the customer's files, copied into 00_Inputs at setup (never changed)")
    ap.add_argument("--force-tools", action="store_true", help="refresh _tools even if VERSION matches")
    ap.add_argument("--allow-any-folder", action="store_true", help="skip the home-folder guard")
    ap.add_argument("--json", action="store_true", help="print a JSON report")
    args = ap.parse_args(argv)

    if len(args.project) > 2:
        raise SystemExit("--project was given more than twice.")
    root = Path(args.project[0]).expanduser().resolve()
    name = args.project_name or (args.project[1] if len(args.project) == 2 else None)
    if len(args.project) == 2 and args.project_name:
        raise SystemExit("Give the project name once: either --project-name or a second --project.")
    guard_folder(root, args.allow_any_folder)

    report = {"root": str(root), "created": [], "kept": [], "warnings": [], "projectJson": None,
              "tools": None, "toolsVersion": None, "port": None}

    state = dcstate.state_path(root)
    if state.is_file():
        try:
            data = dcstate.load(root)
        except json.JSONDecodeError as e:
            raise SystemExit(f"{state} is damaged (line {e.lineno}: {e.msg}). Nothing else was changed.")
        before = json.dumps(data, sort_keys=True, ensure_ascii=False)
        report["projectJson"] = "kept" if not args.init else "kept (already existed; answers not changed)"
    elif args.init:
        if not name:
            raise SystemExit("--init needs the project name: --project-name \"...\"")
        data = new_project(args, name)
        before = None
        report["projectJson"] = "created"
    else:
        raise SystemExit(
            "No demo project here yet (.demo-builder/project.json is missing). "
            "Start one with /demo-builder:new-demo, or run this again with --init and the answers."
        )

    # Validated: from here on the folder is written. Headers first, so log lines land under them.
    root.mkdir(parents=True, exist_ok=True)
    if dc.ensure_text_file(root / dcstate.STATE_DIR / "feedback.md", dc.FEEDBACK_HEADER):
        report["created"].append(".demo-builder/feedback.md")
    if dc.ensure_text_file(root / dcstate.STATE_DIR / "log.md", dc.LOG_HEADER):
        report["created"].append(".demo-builder/log.md")
    dcstate.normalise(data)
    make_folders(root, report)
    import_inputs(root, data, report)
    if write_new(root / "CLAUDE.md", render_claude_md(data)):
        report["created"].append("CLAUDE.md")
    else:
        report["kept"].append("CLAUDE.md")
    ensure_launch(root, data, report)
    paths = doctor.path_check(root, data)
    report["longestPath"] = paths["longest"]
    warn = doctor.path_warning(paths)
    if warn:
        report["warnings"].append(warn)

    # Save the answers before the slowest step, so a failed copy never loses them.
    after = json.dumps(data, sort_keys=True, ensure_ascii=False)
    if before is None or before != after:
        dcstate.save(root, data)
        if report["projectJson"] != "created":
            report["projectJson"] = "updated (defaults filled in)"
            report["created"].append(".demo-builder/project.json (defaults filled in)")
        else:
            report["created"].append(".demo-builder/project.json")
    if report["projectJson"].startswith("kept"):
        report["kept"].append(".demo-builder/project.json")

    try:
        refresh_tools(root, args.force_tools, report)
    except (OSError, shutil.Error) as e:
        dcstate.log(root, f"scaffold: tools copy failed: {e}")
        raise SystemExit(f"The project folder is set up, but copying the tools into _tools failed: {e}")

    created = summarise(report["created"])
    if report["created"]:
        dcstate.log(root, f"scaffold: created {created}; tools {report['tools']}")

    if args.json:
        out(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    out(f"Demo project folder ready: {root}")
    out(f"  Customer: {data.get('customer')} | Project: {data.get('project')}")
    out(f"  Created: {created}")
    if report["kept"]:
        out(f"  Kept as it was: {', '.join(report['kept'])}")
    out(f"  Tools: {report['tools']}")
    out(f"  Preview port: {report['port']}")
    for w in report["warnings"]:
        out(f"  Note: {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
