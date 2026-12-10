#!/usr/bin/env python
"""Check the Instant Expert before anyone relies on it.

  python _tools/expert/check_expert.py                 expert.json, expert.md and the built page
  python _tools/expert/check_expert.py --no-browser    skip the checks that open a headless browser
  python _tools/expert/check_expert.py --json <file>   check another expert.json (the page is not checked)

Content gates: the schema; every fact carries a source or is marked illustrative, every cited
source exists, nothing is still flagged unverified; quiz answers are real options; process
steps name a real lane; the cheat sheet's words are real jargon terms.
Safety gates: no em or en dashes (literal or escaped), no names from
.demo-builder/private-names.txt, no email addresses or phone numbers, people by role.
Prototype gates: every deep link (process steps, KPIs, demo bridge) is a scene in the
prototype's window.DEMO.scenes, read in a headless browser; before a prototype exists they
are compared with the scenes the requirement register plans.
Page gates: built and newer than expert.json, offline (no external scripts, styles, fonts or
network calls, classic scripts only), the internal banner, all eleven sections, the quiz in
the page matches expert.json; in a headless browser it starts with no script errors, still
works when browser storage is blocked, and the cheat sheet prints on exactly one A4 page.

Exit code 0 when nothing failed. Warnings never fail the check.
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))   # the _tools folder
from common import dcstate, browser  # noqa: E402
from expert import expertlib as X  # noqa: E402

LIMIT = 16 * 1024 * 1024
BANNER = "Internal preparation, not for the customer"
SECTION_IDS = ["customer", "industry", "processes", "jargon", "measures", "world", "insider", "bridge",
               "tough", "quiz", "cheat"]
HONORIFIC = re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Dr|Prof)\.?\s+[A-Z][a-z]+")
BLOCK_STORAGE = ("<script>(function(){function no(){throw new Error('storage blocked');}"
                 "try{Object.defineProperty(window,'localStorage',{configurable:true,get:no});}catch(e){}})();</script>")


class Report:
    def __init__(self, quiet: bool = False) -> None:
        self.fails: list[str] = []
        self.warns: list[str] = []
        self.quiet = quiet

    def ok(self, msg: str) -> None:
        if not self.quiet:
            print(f"  OK    {msg}")

    def warn(self, msg: str) -> None:
        self.warns.append(msg)
        print(f"  WARN  {msg}")

    def fail(self, msg: str) -> None:
        self.fails.append(msg)
        print(f"  FAIL  {msg}")


def attr(dom: str, name: str) -> str | None:
    m = re.search(r"<html\b[^>]*\b" + re.escape(name) + r'="([^"]*)"', dom, re.I)
    return htmllib.unescape(m.group(1)) if m else None


def strip_data_uris(text: str) -> str:
    return re.sub(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+", "data:", text)


# ------------------------------------------------------------------ content

def check_content(ex: dict, raw: str, project: dict, names: list[str], rep: Report) -> dict:
    probs, stats = X.validate(ex, project)
    for m in probs.errors:
        rep.fail(m)
    for m in probs.warnings:
        rep.warn(m)
    if not probs.errors:
        rep.ok(f"schema and content: {len(ex['processes'])} processes, {len(ex['jargon'])} words, {len(ex['kpis'])} "
               f"measures, {len(ex['quiz'])} quiz questions, {len(ex['sources'])} sources")
        rep.ok(f"every fact is sourced or marked illustrative ({stats['sourced']} of {stats['facts']} sourced)")
        rep.ok("every quiz answer is one of its options")
    for m in X.text_problems(raw, names, "expert.json"):
        rep.fail(m)
    hon = sorted(set(HONORIFIC.findall(raw)))
    if hon:
        rep.fail(f"expert.json names people ({', '.join(hon[:3])}). Describe people by role.")
    if not X.text_problems(raw, names, "x") and not hon:
        rep.ok(f"no dashes, contact details or names of people"
               + (f" (checked {len(names)} private name(s))" if names else ""))
    return stats


# ------------------------------------------------------------------ deep links

def check_links(root: Path, project: dict, ex: dict, stats: dict, use_browser: bool, rep: Report) -> None:
    hashes = stats.get("hashes") or []
    proto = X.prototype_file(root, project)
    if not proto.is_file():
        planned = X.reqs_scene_hashes(root)
        if not hashes:
            rep.ok("no prototype yet and no deep links yet (they are added once the prototype exists)")
            return
        if planned:
            pk = {X.scene_key(h)[:2] for h in planned}
            off = [f"{lab}: {h}" for lab, h in hashes if X.scene_key(h)[:2] not in pk]
            if off:
                rep.warn(f"{len(off)} deep link(s) are not scenes the requirement register plans: {'; '.join(off[:3])}")
        rep.warn(f"{len(hashes)} deep link(s) not checked: the prototype is not built yet. Run this check again after it is.")
        return
    if not ex.get("bridge"):
        rep.warn("the prototype exists but the demo bridge is empty. Add a row for each pain the demo answers.")
    if not hashes:
        rep.warn("the prototype exists but no process step, measure or bridge row links to it")
        return
    if not use_browser:
        rep.warn(f"{len(hashes)} deep link(s) not checked against the prototype (--no-browser)")
        return
    data, why = X.read_scenes(proto)
    if not data:
        rep.fail(f"could not read the prototype's scenes, so its {len(hashes)} deep link(s) were not checked: {why}")
        return
    keys = {X.scene_key(s.get("hash") or "") for s in data["scenes"]}
    k2 = {k[:2] for k in keys}
    screens = {s.get("id") for s in data.get("screens") or []}
    roles = {r.get("id") for r in data.get("roles") or []}
    bad, other_role = [], []
    for lab, h in hashes:
        k = X.scene_key(h)
        if k[1]:
            if k in keys:
                continue
            if k[:2] in k2:
                other_role.append(f"{lab}: {h}")
                continue
            bad.append(f"{lab}: {h} (no such scene)")
        else:
            if k[0] not in screens and k[0] != "welcome":
                bad.append(f"{lab}: {h} (no screen called '{k[0]}')")
            elif k[2] and k[2] not in roles:
                bad.append(f"{lab}: {h} (no role called '{k[2]}')")
    if other_role:
        rep.warn(f"{len(other_role)} deep link(s) use a different role than the prototype's scene: {'; '.join(other_role[:3])}")
    if bad:
        rep.fail(f"{len(bad)} deep link(s) do not exist in the prototype: " + "; ".join(bad[:5]) +
                 (" ..." if len(bad) > 5 else "") + ". Use the hashes from build_expert.py --scenes.")
    else:
        rep.ok(f"all {len(hashes)} deep link(s) are scenes in the prototype ({len(data['scenes'])} scenes read)")


# ------------------------------------------------------------------ the built page

def check_page(page: Path, json_path: Path, ex: dict, names: list[str], use_browser: bool, rep: Report) -> None:
    if not page.is_file():
        rep.fail(f"the page has not been built ({page.name}). Run: python _tools/expert/build_expert.py")
        return
    if page.stat().st_mtime < json_path.stat().st_mtime:
        rep.fail("the page is older than expert.json. Rebuild it: python _tools/expert/build_expert.py")
    size = page.stat().st_size
    if size > LIMIT:
        rep.fail(f"the page is {size / 1048576:.1f} MB; keep it under 16 MB")
    text = page.read_text(encoding="utf-8", errors="replace")
    lean = strip_data_uris(text)
    offline = []
    for pat, why in ((r"<script\b[^>]*\bsrc\s*=", "an external script"),
                     (r"<link\b[^>]*rel=[\"']?stylesheet", "an external stylesheet"),
                     (r"@import", "a CSS @import"),
                     (r"url\(\s*[\"']?(?:https?:)?//", "a web address inside CSS"),
                     (r"@font-face", "a web font"),
                     (r"type=[\"']module[\"']", "a module script"),
                     (r"\bfetch\s*\(|XMLHttpRequest|navigator\.sendBeacon|new\s+WebSocket", "a network call"),
                     (r"<(?:img|iframe|video|audio|source)\b[^>]*\bsrc=[\"']?(?:https?:)?//", "an external picture or frame")):
        if re.search(pat, lean, re.I):
            offline.append(why)
    if offline:
        rep.fail("the page is not fully offline: it has " + ", ".join(offline))
    else:
        rep.ok(f"one offline file ({size / 1024:.0f} KB): no external scripts, styles, fonts or network calls")
    if BANNER not in text:
        rep.fail(f'the page does not say "{BANNER}"')
    missing = [s for s in SECTION_IDS if f'id="{s}"' not in text]
    if missing:
        rep.fail(f"the page is missing section(s): {', '.join(missing)}")
    m = re.search(r'<script type="application/json" id="dc-expert-data">(.*?)</script>', text, re.S)
    if not m:
        rep.fail("the page has no embedded data block; rebuild it")
    else:
        d = json.loads(m.group(1).replace("<\\/", "</"))
        if len(d.get("quiz") or []) != len(ex.get("quiz") or []) or len(d.get("jargon") or []) != len(ex.get("jargon") or []):
            rep.fail("the page's quiz or jargon does not match expert.json; rebuild it")
    if BANNER in text and not missing and m:
        rep.ok("internal banner, all 11 sections, and the quiz and jargon match expert.json")
    probs = X.text_problems(lean, names, "the page")
    for p in probs:
        rep.fail(p)
    if not probs:
        rep.ok("the page has no dashes, contact details or private names")
    if not use_browser:
        rep.warn("the page was not opened in a browser (--no-browser), and the cheat sheet was not printed")
        return
    if not browser.find_browser():
        rep.warn("no Chrome or Edge found, so the page was not opened and the cheat sheet was not printed")
        return
    try:
        dom = browser.dump_dom(browser.file_url(page), budget_ms=5000)
    except Exception as e:  # reported, never hidden
        rep.fail(f"the page could not be opened in a headless browser: {e}")
        return
    if attr(dom, "data-expert-ready") != "1":
        rep.fail("the page did not finish starting in a headless browser (its script stopped early)")
    elif attr(dom, "data-expert-errors") not in ("0", None):
        rep.fail(f"the page raised {attr(dom, 'data-expert-errors')} script error(s) when it opened")
    else:
        rep.ok("opens in a headless browser with no script errors")
    with tempfile.TemporaryDirectory(prefix="dc-expert-check-", ignore_cleanup_errors=True) as tmp:
        cut = text.find("<script")
        blocked = Path(tmp) / "blocked.html"
        blocked.write_text(text[:cut] + BLOCK_STORAGE + text[cut:], encoding="utf-8")
        dom2 = browser.dump_dom(browser.file_url(blocked), budget_ms=5000)
        if attr(dom2, "data-expert-ready") == "1" and attr(dom2, "data-expert-errors") in ("0", None):
            rep.ok("still works when browser storage is blocked (private windows, locked-down machines)")
        else:
            rep.fail("the page breaks when browser storage is blocked; every storage call must be wrapped")
        pdf = Path(tmp) / "cheat.pdf"
        try:
            browser.print_pdf(page, pdf)
        except Exception as e:
            rep.fail(f"the cheat sheet could not be printed: {e}")
            return
        pages, size_ok = pdf_pages(pdf)
        if pages is None:
            rep.warn("the cheat sheet printed, but no PDF reader (pypdf or PyMuPDF) was found to count its pages")
        elif pages != 1:
            rep.fail(f"the cheat sheet prints on {pages} pages; it must fit one A4 page. Shorten the cheat sheet "
                     f"(fewer or shorter remember, ask, avoid or number lines, or fewer words).")
        elif not size_ok:
            rep.fail("the cheat sheet printed on one page, but not A4")
        else:
            rep.ok("the cheat sheet prints on exactly one A4 page")


def pdf_pages(pdf: Path) -> tuple[int | None, bool]:
    try:
        from pypdf import PdfReader
        r = PdfReader(str(pdf))
        sizes = [(float(p.mediabox.width), float(p.mediabox.height)) for p in r.pages]
    except ImportError:
        try:
            import fitz
            with fitz.open(str(pdf)) as d:
                sizes = [(p.rect.width, p.rect.height) for p in d]
        except ImportError:
            return None, False
    ok = all(abs(w - 595.3) < 3 and abs(h - 841.9) < 3 for w, h in sizes)
    return len(sizes), ok


def check_md(md: Path, json_path: Path, names: list[str], rep: Report) -> None:
    if not md.is_file():
        rep.fail("expert.md is missing (the briefing and the demo script read it). Run build_expert.py")
        return
    if md.stat().st_mtime < json_path.stat().st_mtime:
        rep.fail("expert.md is older than expert.json. Rebuild with build_expert.py")
    probs = X.text_problems(md.read_text(encoding="utf-8"), names, "expert.md")
    for p in probs:
        rep.fail(p)
    if not probs:
        rep.ok("expert.md is current, with no dashes, contact details or private names")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Check the Instant Expert content and page.")
    ap.add_argument("--project", help="project folder (default: the one holding the current folder)")
    ap.add_argument("--json", help="check this expert.json instead (content and deep links only)")
    ap.add_argument("--no-browser", action="store_true", help="skip the checks that open a headless browser")
    ap.add_argument("--quiet", action="store_true", help="print only warnings and failures")
    a = ap.parse_args()
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    project = dcstate.normalise(dcstate.load(root))
    json_path = Path(a.json).resolve() if a.json else X.expert_path(root)
    rep = Report(quiet=a.quiet)
    print(f"Checking the Instant Expert for {project.get('customer')}")
    if not json_path.is_file():
        rep.fail(f"there is no expert.json yet ({json_path})")
        print("Result: FAIL")
        return 1
    raw = json_path.read_text(encoding="utf-8")
    try:
        ex = json.loads(raw)
    except json.JSONDecodeError as e:
        rep.fail(f"expert.json is not valid JSON: line {e.lineno}, column {e.colno}: {e.msg}")
        print("Result: FAIL")
        return 1
    names = X.private_names(root)
    stats = check_content(ex, raw, project, names, rep)
    check_links(root, project, ex, stats, not a.no_browser, rep)
    if not a.json:
        check_md(X.expert_dir(root) / "expert.md", json_path, names, rep)
        check_page(dcstate.deliverable_path(root, project, "instantExpert"), json_path, ex, names,
                   not a.no_browser, rep)
    if rep.fails:
        print(f"Result: FAIL ({len(rep.fails)} problem(s), {len(rep.warns)} warning(s))")
        return 1
    print(f"Result: PASS ({len(rep.warns)} warning(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
