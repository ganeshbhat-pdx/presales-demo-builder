#!/usr/bin/env python
"""Check that this computer has what Demo Builder needs, and record it in project.json.

  python _tools/scaffold/doctor.py              plain summary
  python _tools/scaffold/doctor.py --json       the same as JSON
  python _tools/scaffold/doctor.py --install    install missing Python packages (pip --user)
  python _tools/scaffold/doctor.py --install --dry-run   show the install command, run nothing
  python _tools/scaffold/doctor.py --quick      skip the headless browser test

Checks: Python version, the packages PyMuPDF (fitz), pypdf, Pillow (PIL), openpyxl, python-docx
(docx) and edge-tts (edge_tts), a Chrome or Edge browser (found by common/browser.py and, unless
--quick, proven with one headless screenshot) and node (optional).

Inside a demo project it also warns, in plain words, when the folder sits so deep that the longest
deliverable path would pass 240 characters (Chrome and the preview server cannot open past 260).

Exit code 0 when everything required is ready, 1 when something required is missing.
When run inside a demo project (or with --project) the result is stored in project.json
under "toolchain". Testing aid: DC_DOCTOR_FAKE_MISSING=edge_tts,docx reports those as missing.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # the _tools (or templates) folder
from common import browser, dcstate  # noqa: E402

MIN_PYTHON = (3, 10)

# import name, pip name, plain purpose, required (edge_tts becomes required with voice consent)
PACKAGES = [
    ("fitz", "PyMuPDF", "reading PDFs and checking the BRD pages", True),
    ("pypdf", "pypdf", "assembling the BRD PDF", True),
    ("PIL", "Pillow", "screenshots and images", True),
    ("openpyxl", "openpyxl", "reading spreadsheets and writing the sizing workbook", True),
    ("docx", "python-docx", "reading Word documents", True),
    ("edge_tts", "edge-tts", "the Australian voice for the For PDX briefing", False),
]

PROBE = r"""
import importlib, json, sys
from importlib import metadata
res = {}
for mod, dist in json.loads(sys.argv[1]):
    try:
        importlib.import_module(mod)
    except Exception as e:
        res[mod] = {"ok": False, "version": None, "error": f"{type(e).__name__}: {e}"}
        continue
    try:
        ver = metadata.version(dist)
    except metadata.PackageNotFoundError:
        ver = None
    res[mod] = {"ok": True, "version": ver, "error": None}
print(json.dumps(res))
"""


def out(text: str = "") -> None:
    sys.stdout.write(text + "\n")


def in_venv() -> bool:
    return sys.prefix != getattr(sys, "base_prefix", sys.prefix)


def python_command() -> str:
    """The shortest command that starts this same interpreter: python, python3, or its full path."""
    me = Path(sys.executable).resolve()
    for cand in ("python", "python3"):
        exe = shutil.which(cand)
        if not exe:
            continue
        try:
            r = subprocess.run([exe, "-c", "import sys; print(sys.executable)"],
                               capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if r.returncode == 0 and r.stdout.strip() and Path(r.stdout.strip()).resolve() == me:
            return cand
    return str(me)


def probe_packages() -> dict:
    pairs = [[mod, dist] for mod, dist, _, _ in PACKAGES]
    flags = ["-P"] if sys.version_info >= (3, 11) else []
    r = subprocess.run([sys.executable, *flags, "-c", PROBE, json.dumps(pairs)],
                       capture_output=True, text=True, timeout=180)
    if r.returncode != 0:
        raise RuntimeError(f"Package check failed to run: {r.stderr.strip()[-400:]}")
    res = json.loads(r.stdout.strip().splitlines()[-1])
    fake = {m.strip() for m in os.environ.get("DC_DOCTOR_FAKE_MISSING", "").split(",") if m.strip()}
    for mod in fake & set(res):
        res[mod] = {"ok": False, "version": None, "error": "reported missing for testing (DC_DOCTOR_FAKE_MISSING)"}
    return res


def check_browser(quick: bool) -> dict:
    exe = browser.find_browser()
    info = {"path": exe, "works": None, "error": None}
    if not exe:
        info["error"] = "No Google Chrome or Microsoft Edge found."
        return info
    if quick:
        return info
    with tempfile.TemporaryDirectory(prefix="dc-doctor-") as tmp:
        page = Path(tmp) / "check.html"
        page.write_text("<!doctype html><html><body style='background:#0a7'>ok</body></html>",
                        encoding="utf-8")
        try:
            png = browser.screenshot(browser.file_url(page), Path(tmp) / "check.png",
                                     width=200, height=100, scale=1, budget_ms=1500, timeout=60)
            info["works"] = png.stat().st_size > 0
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            info["works"] = False
            info["error"] = f"{type(e).__name__}: {e}"
    return info


def check_node() -> dict:
    exe = shutil.which("node")
    if not exe:
        return {"path": None, "version": None}
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20)
        ver = r.stdout.strip().lstrip("v") if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        ver = None
    return {"path": exe, "version": ver}


PATH_LIMIT = 240   # Windows stops at 260 characters; Chrome and python -m http.server cannot open past it


def path_check(root: Path, data: dict | None) -> dict:
    """How long the longest deliverable path in this project folder would be (DESIGN.md section 2).

    Deliverable names carry the customer, the app and the project, so a deep folder can push a file
    past what Chrome and the preview server can open. tooLong is True past PATH_LIMIT characters.
    """
    root = Path(root).resolve()
    longest, name = len(str(root)), ""
    for kind in dcstate.DELIVERABLES:
        try:
            p = dcstate.deliverable_path(root, data or {}, kind)
        except (KeyError, ValueError, TypeError):
            continue
        if len(str(p)) > longest:
            longest, name = len(str(p)), p.name
    return {"root": str(root), "rootLength": len(str(root)), "longest": longest, "file": name,
            "limit": PATH_LIMIT, "tooLong": longest > PATH_LIMIT}


def path_warning(check: dict) -> str | None:
    """One plain paragraph when the folder is too deep, else None."""
    if not check.get("tooLong"):
        return None
    room = check["longest"] - check["rootLength"]
    return (f"This project folder sits too deep on the disk: the longest file the demo makes ({check['file']}) "
            f"would have a path of {check['longest']} characters. Chrome and the preview server cannot open files "
            f"past 260, so pages may refuse to open. Move the project to a shorter folder, for example "
            f"C:\\Demos\\<customer name> (the folder path needs to stay under about {PATH_LIMIT - room} characters), "
            f"before going on.")


def voice_needed(data: dict | None) -> bool:
    if not data:
        return False
    return bool(data.get("consents", {}).get("neuralVoice")) and bool(
        data.get("artefacts", {}).get("forPdxBriefing", True))


def run_checks(quick: bool, data: dict | None) -> dict:
    pyver = ".".join(str(x) for x in sys.version_info[:3])
    pkgs = probe_packages()
    need_voice = voice_needed(data)
    packages = []
    for mod, dist, purpose, required in PACKAGES:
        res = pkgs.get(mod, {"ok": False, "version": None, "error": "not checked"})
        packages.append({
            "import": mod, "pip": dist, "purpose": purpose,
            "required": required or (mod == "edge_tts" and need_voice),
            "ok": res["ok"], "version": res["version"], "error": res["error"],
        })
    br = check_browser(quick)
    node = check_node()
    missing_required = [p["pip"] for p in packages if p["required"] and not p["ok"]]
    missing_any = [p["pip"] for p in packages if not p["ok"]]
    problems = []
    if sys.version_info < MIN_PYTHON:
        problems.append(f"Python {pyver} is too old; {'.'.join(map(str, MIN_PYTHON))} or newer is needed.")
    if missing_required:
        problems.append("Missing helpers: " + ", ".join(missing_required))
    if not br["path"]:
        problems.append("No Chrome or Edge browser found (needed for screenshots and PDFs).")
    elif br["works"] is False:
        problems.append("The browser was found but could not take a test screenshot.")
    return {
        "ready": not problems,
        "problems": problems,
        "python": {"command": python_command(), "path": sys.executable, "version": pyver,
                   "ok": sys.version_info >= MIN_PYTHON, "venv": in_venv()},
        "packages": packages,
        "missing": missing_any,
        "missingRequired": missing_required,
        "browser": br,
        "node": node,
    }


def install(missing: list[str], dry_run: bool) -> dict:
    cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input"]
    cmd += ([] if in_venv() else ["--user"]) + missing
    shown = " ".join(f'"{c}"' if " " in c else c for c in cmd)
    if dry_run:
        return {"command": shown, "ran": False, "ok": None, "output": ""}
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    tail = (r.stdout + "\n" + r.stderr).strip().splitlines()[-15:]
    return {"command": shown, "ran": True, "ok": r.returncode == 0, "output": "\n".join(tail)}


def record(root: Path, rep: dict) -> None:
    data = dcstate.normalise(dcstate.load(root))
    data["toolchain"] = {
        "python": rep["python"]["command"],
        "pythonPath": rep["python"]["path"],
        "pythonVersion": rep["python"]["version"],
        "browser": rep["browser"]["path"],
        "browserWorks": rep["browser"]["works"],
        "node": rep["node"]["path"],
        "nodeVersion": rep["node"]["version"],
        "packages": {p["pip"]: p["version"] if p["ok"] else None for p in rep["packages"]},
        "missing": rep["missing"],
        "ready": rep["ready"],
        "checkedAt": dcstate.now_iso(),
    }
    dcstate.save(root, data)
    dcstate.log(root, "doctor: " + ("ready" if rep["ready"] else "; ".join(rep["problems"])))


def print_plain(rep: dict) -> None:
    ok, bad = "\u2713", "x"
    if rep["ready"]:
        out("Everything the demo tools need is ready on this computer.")
    else:
        out("Some things are missing:")
        for p in rep["problems"]:
            out(f"  - {p}")
    out()
    py = rep["python"]
    out(f"  {ok if py['ok'] else bad}  Python {py['version']} (run as: {py['command']})")
    for p in rep["packages"]:
        mark = ok if p["ok"] else (bad if p["required"] else "-")
        extra = p["version"] or ("needed" if p["required"] else "optional, only for the narrated voice")
        out(f"  {mark}  {p['pip']}: {p['purpose']} ({extra})")
    br = rep["browser"]
    if br["path"]:
        state = {True: "works", False: "found but the test failed", None: "found, not tested"}[br["works"]]
        out(f"  {ok if br['works'] is not False else bad}  Browser for screenshots and PDFs: {state} ({br['path']})")
        if br["error"]:
            out(f"       {br['error']}")
    else:
        out(f"  {bad}  Browser for screenshots and PDFs: none found. Install Google Chrome.")
    nd = rep["node"]
    if nd["path"]:
        out(f"  {ok}  Node {nd['version']} (optional)")
    else:
        out("  -  Node not found (optional; a few prototype code checks are skipped without it)")
    for w in rep.get("warnings") or []:
        out()
        out(f"Note: {w}")
    if rep.get("install"):
        ins = rep["install"]
        out()
        if not ins["ran"]:
            out(f"Would run: {ins['command']}")
        elif ins["ok"]:
            out("Installed the missing helpers.")
        else:
            out("The install did not finish. Last lines:")
            out(ins["output"])


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(prog="doctor.py", description="Check the Demo Builder toolchain.")
    ap.add_argument("--project", help="project folder (default: found from the current folder)")
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--install", action="store_true", help="pip install --user any missing packages")
    ap.add_argument("--dry-run", action="store_true", help="with --install: print the command only")
    ap.add_argument("--quick", action="store_true", help="skip the headless browser test")
    ap.add_argument("--no-record", action="store_true", help="do not write project.json")
    args = ap.parse_args(argv)

    root = dcstate.find_root(Path(args.project) if args.project else None)
    if root is None and not args.project:
        here = Path(__file__).resolve()
        if here.parents[1].name == "_tools" and dcstate.state_path(here.parents[2]).is_file():
            root = here.parents[2]
    data = dcstate.normalise(dcstate.load(root)) if root else None

    rep = run_checks(args.quick, data)
    if args.install and rep["missing"]:
        rep["install"] = install(rep["missing"], args.dry_run)
        if rep["install"]["ran"]:
            fresh = run_checks(True, data)  # browser result does not change with pip
            fresh["browser"] = rep["browser"]
            fresh["install"] = rep["install"]
            fresh["problems"] = [p for p in fresh["problems"] if "browser" not in p.lower()] + \
                [p for p in rep["problems"] if "browser" in p.lower()]
            fresh["ready"] = not fresh["problems"]
            rep = fresh
    rep["warnings"] = []
    if root:
        rep["paths"] = path_check(root, data)
        warn = path_warning(rep["paths"])
        if warn:
            rep["warnings"].append(warn)
    rep["recordedIn"] = None
    if root and not args.no_record:
        record(root, rep)
        rep["recordedIn"] = str(dcstate.state_path(root))

    if args.json:
        out(json.dumps(rep, indent=2, ensure_ascii=False))
    else:
        print_plain(rep)
    return 0 if rep["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
