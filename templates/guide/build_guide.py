"""Build the For PDX Guide: the walkthrough as a document to read, with the screen for every sentence.

Usage (from the project folder, after embed_briefing.py has captured the walkthrough's pictures):
    python _tools/guide/build_guide.py                 build guide.html, the PDF, page renders, then check
    python _tools/guide/build_guide.py --html-only     04_Demo/guide/guide.html only (no PDF)
    python _tools/guide/build_guide.py --open          also open the PDF when it passes
    python _tools/guide/build_guide.py --no-capture    never start the browser for pictures (use what exists)
    python _tools/guide/build_guide.py --retake        take every picture again into 04_Demo/guide/shots
                                                       (ignores the walkthrough's own pictures)

Made from the same files as the For PDX walkthrough, so the two cannot disagree:
04_Demo/briefing/briefing.json, its pictures and measured pins (04_Demo/briefing/shots/),
04_Demo/presenter-script.json, 04_Demo/expert/expert.json, 02_Requirements/reqs.json and
.demo-builder/project.json. Without briefing.json it builds from the presenter script and the
register alone, and says so on its first page.

Writes 04_Demo/guide/guide.html (with img/), 04_Demo/guide/build/guide.pdf, page renders and a
contact sheet in 04_Demo/guide/qa/, 04_Demo/guide/guide.json (what each sentence shows) and, when
check_guide.py passes, the deliverable "<Customer> <App> - For PDX Guide.pdf" at the project root.
Exit codes: 0 built and passed, 1 problems (the deliverable is not replaced), 2 cannot run.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate, browser  # noqa: E402
from brd import brd_pdf  # noqa: E402
from guide import guidelib as gl  # noqa: E402
from guide.guide_html import Doc  # noqa: E402
from guide import check_guide  # noqa: E402

HERE = Path(__file__).resolve().parent
MAX_PASSES = 5


def lp(p: Path) -> str:
    """A path Windows can open past 260 characters (deliverable names are long)."""
    s = str(Path(p).resolve())
    pre = "\\\\?\\"
    return pre + s if sys.platform.startswith("win") and len(s) > 240 and not s.startswith(pre) else s


def open_file(p: Path) -> None:
    try:
        if sys.platform.startswith("win"):
            os.startfile(lp(p))  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p)])
    except OSError as e:
        gl.say(f"Could not open the PDF automatically ({e}).")


def model_json(g: gl.Guide, pages: dict) -> dict:
    """What the guide shows, sentence by sentence (read by check_guide.py and anyone who wants it)."""
    out = {"builtAt": dcstate.now_iso(), "appFingerprint": g.fp, "briefing": bool(g.briefing), "contents": pages,
           "counts": g.counts(), "chapters": []}
    for c in g.walk:
        row = {"id": c["id"], "n": c["n"], "title": c["title"], "app": c["app"], "steps": []}
        for st in c["steps"]:
            fr = st.get("frame") or {}
            img = g.bank.img(fr.get("bid"))
            row["steps"].append({"n": st["n"], "sentences": st["idx"], "hash": fr.get("hash"),
                                 "picture": Path(img).relative_to(g.root).as_posix() if img else None,
                                 "pin": st.get("pin"), "box": st.get("box"),
                                 "sequence": [f["label"] for f in st.get("seq") or []], "problems": st["problems"]})
        out["chapters"].append(row)
    return out


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Build the For PDX Guide (PDF) from the walkthrough's own sources.")
    ap.add_argument("--project", help="project folder (default: found from the current folder)")
    ap.add_argument("--html-only", action="store_true", help="write 04_Demo/guide/guide.html only")
    ap.add_argument("--open", action="store_true", help="open the PDF when it is built and passes")
    ap.add_argument("--no-capture", action="store_true", help="use only pictures that exist; take none")
    ap.add_argument("--retake", action="store_true", help="take every picture again into 04_Demo/guide/shots")
    a = ap.parse_args(argv)

    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    if not dcstate.state_path(root).is_file():
        gl.say(f"Not a Demo Builder project: {root}")
        return 2
    t0 = time.time()
    g = gl.Guide(root)
    if not g.briefing and not g.script:
        gl.say("There is nothing to make the guide from yet: no 04_Demo/briefing/briefing.json and no "
               "04_Demo/presenter-script.json. Write the demo script (and the For PDX briefing) first.")
        return 2
    gdir = gl.guide_dir(root)
    (gdir / "build").mkdir(parents=True, exist_ok=True)
    g.plan()
    gl.say(f"Guide for {g.customer()} {g.app()}: {len(g.walk)} chapters, {len(g.run)} demo parts, "
           f"{len(g.bank.wants)} screens to show" + ("" if g.briefing else " (no briefing: built from the presenter script)"))
    g.bank.resolve(capture=not a.no_capture, retake=a.retake)
    if g.bank.captured:
        gl.say(f"Captured {len(g.bank.captured)} screen(s) from the prototype into 04_Demo/guide/shots"
               + (" (the walkthrough has no picture of them)." if g.briefing else "."))
    g.finish()

    doc = Doc(g)
    doc.assets()
    css = (HERE / "guide.css").read_text(encoding="utf-8").replace("ICON_URL", "img/pdx-icon.png")
    html_path = gdir / "guide.html"
    html_path.write_text(doc.render({}, css), encoding="utf-8", newline="\n")
    c = g.counts()
    gl.say(f"HTML: {html_path.relative_to(root).as_posix()} ({c['appSentences']} app sentences in {c['steps']} steps, "
           f"{c['sequences']} action sequences, {doc.img_count} pictures)")
    if a.html_only:
        doc.pics.tidy()
        (gdir / "guide.json").write_text(json.dumps(model_json(g, {}), indent=1, ensure_ascii=False), encoding="utf-8")
        return 0

    # print, read where every heading landed, write the page numbers into the contents, until they settle
    pdf = gdir / "build" / "guide-print.pdf"
    pages: dict = {}
    stable = False
    for n in range(1, MAX_PASSES + 1):
        html_path.write_text(doc.render(pages, css), encoding="utf-8", newline="\n")
        try:
            browser.print_pdf(html_path, pdf, budget_ms=30000, timeout=300)
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            gl.say(f"Chrome could not print the PDF ({e}).")
            return 1
        dests = brd_pdf.anchors(pdf)
        found = {anchor: dests[anchor][0] for anchor, *_ in doc.toc if anchor in dests}
        missing = [anchor for anchor, *_ in doc.toc if anchor not in dests]
        # the project and the cheat sheet are one page each: print them tighter when they run over
        import fitz
        with fitz.open(pdf) as d_:
            total = len(d_)
        tighter = []
        if found.get("s-walk", 0) - found.get("s-project", 0) > 1 and "project" not in doc.tight:
            tighter.append("project")
        if found.get("s-cheat") and found["s-cheat"] != total and "cheat" not in doc.tight:
            tighter.append("cheat")
        doc.tight.update(tighter)
        gl.say(f"pass {n}: {len(found)} headings placed, {total} pages" + (f", {len(missing)} not found" if missing else "")
               + (f"; printing {' and '.join(tighter)} tighter to keep to one page" if tighter else ""))
        if found == pages and not missing and not tighter:
            stable = True
            break
        pages = found
    doc.pics.tidy()
    if not stable:
        gl.say("The contents page numbers did not settle; the PDF may show wrong page numbers.")
    title = f"{g.customer()} {g.app()} - For PDX Guide"
    meta = {"title": title, "author": "PhoenixDX", "subject": f"For PDX Guide to the {g.app()} demo (internal)",
            "keywords": "pdx-guide; internal; prepared by PhoenixDX", "creator": "PhoenixDX Demo Builder",
            "producer": "PhoenixDX Demo Builder"}
    outline = [[lvl, f"{num} {ttl}", pages[anchor]] for anchor, num, ttl, lvl in doc.toc if anchor in pages]
    final = brd_pdf.optimise(pdf, gdir / "build" / "guide.pdf", meta, outline)
    qa = gdir / "qa"
    pngs = brd_pdf.render_pages(final, qa, dpi=90)
    sheets = brd_pdf.contact_sheets(pngs, qa, cols=6, rows=4, thumb_w=240)
    (gdir / "guide.json").write_text(json.dumps(model_json(g, pages), indent=1, ensure_ascii=False), encoding="utf-8")
    gl.say(f"PDF: {len(pngs)} pages, {final.stat().st_size / 1048576:.1f} MB; page renders and "
           f"{len(sheets)} contact sheet(s) in {qa.relative_to(root).as_posix()} ({time.time() - t0:.0f} s)")

    ok, _rep = check_guide.run(root, pdf=final, guide=g, quiet=False)
    dest = dcstate.deliverable_path(root, g.data, "pdxGuide")
    if not ok:
        gl.say(f"Not delivered: fix the problems above and build again. The draft is {final.relative_to(root).as_posix()}.")
        return 1
    shutil.copyfile(lp(final), lp(dest))
    os.utime(lp(dest))
    dcstate.log(root, f"build_guide: {dest.name}, {len(pngs)} pages, {c['appSentences']} app sentences")
    gl.say(f"Delivered: {dest}")
    if a.open:
        open_file(dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
