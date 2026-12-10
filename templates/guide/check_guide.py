"""Check the For PDX Guide: show what you say, and nothing that must not be there.

Usage (from the project folder):
    python _tools/guide/check_guide.py            check the delivered guide; ends "Result: PASS" or "Result: FAIL"
    python _tools/guide/check_guide.py --json     the same, as JSON

Fails when:
  - an app sentence (any sentence of a chapter about the app) has no screen, or its pin cannot be
    drawn (no pin, or the selector matches nothing visible on that screen)
  - a screen picture is missing, or older than the prototype (the app, not the briefing slots)
  - an action (search, filter, drag, drop, approve, assign, submit) has fewer than two frames
  - a deep link is not one of the prototype's scenes
  - any name from .demo-creator/private-names.txt, or an em or en dash, appears in the HTML or PDF
  - the PDF is missing or older than its sources (briefing.json, presenter-script.json, expert.json,
    reqs.json, the app), a page lacks the "<n>   Internal" footer or the PhoenixDX mark top right,
    a page is empty, text is under 7.5pt, a font other than Arial or Courier New is embedded, the
    contents numbers do not match where the headings landed, or the cheat sheet is not exactly the
    last page
Reports the page count and the image count. Exit 0 on PASS, 1 on FAIL.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402
from guide import guidelib as gl  # noqa: E402

MM = 72 / 25.4


def visible_text(html: str) -> str:
    t = re.sub(r"<(style|script)\b.*?</\1>", " ", html, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    import html as h
    return h.unescape(t)


def name_hits(text: str, names: list[str]) -> list[str]:
    return [n for n in names if re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", text, re.I)]


def pdf_checks(pdf: Path, names: list[str], contents: dict) -> tuple[list[str], dict]:
    import fitz
    from brd import brd_pdf
    problems, info = [], {}
    doc = fitz.open(pdf)
    n = len(doc)
    info["pages"] = n
    xrefs, foot_bad, icon_bad, empty, small, dash_pages, fonts = set(), [], [], [], [], [], set()
    text_all = []
    for i, page in enumerate(doc):
        pno = i + 1
        for im in page.get_images(full=True):
            xrefs.add(im[0])
        t = page.get_text()
        text_all.append(t)
        if gl.DASHES.search(t):
            dash_pages.append(pno)
        for f in page.get_fonts():
            fonts.add(re.sub(r"^[A-Z]{6}\+", "", f[3]))
        if any(2.0 <= sp["size"] < 7.495 and sp["text"].strip() for b in page.get_text("dict")["blocks"]
               for ln in b.get("lines", []) for sp in ln["spans"]):
            small.append(pno)
        if pno == 1:
            continue
        w, h = page.rect.width, page.rect.height
        foot = " ".join(page.get_text(clip=fitz.Rect(0, h - 20 * MM, w, h)).split())
        if not re.search(rf"(^|\s){pno}\s+Internal(\s|$)", foot):
            foot_bad.append(pno)
        if not any(b["bbox"][0] > w * 0.75 and b["bbox"][3] < 20 * MM for b in page.get_image_info()):
            icon_bad.append(pno)
        body = page.get_text(clip=fitz.Rect(0, 20 * MM, w, h - 20 * MM)).strip()
        if len(body) < 15 and not [b for b in page.get_image_info() if b["bbox"][3] > 20 * MM]:
            empty.append(pno)
    doc.close()
    info["images"] = len(xrefs)
    info["fonts"] = sorted(fonts)
    if dash_pages:
        problems.append(f"Em or en dashes in the PDF on pages {dash_pages}.")
    hits = name_hits("\n".join(text_all), names)
    if hits:
        problems.append(f"{len(hits)} private name(s) from private-names.txt appear in the PDF.")
    if foot_bad:
        problems.append(f"The '<n>   Internal' footer is missing or wrong on pages {foot_bad[:12]}.")
    if icon_bad:
        problems.append(f"The PhoenixDX mark is missing top right on pages {icon_bad[:12]}.")
    if empty:
        problems.append(f"Pages {empty} look empty.")
    if small:
        problems.append(f"Text under 7.5pt on pages {small[:12]} (something is wider than the page, or a size is below the floor).")
    odd = [f for f in fonts if not re.match(r"^(Arial|CourierNew)", f)]
    if odd:
        problems.append(f"Fonts other than Arial and Courier New were embedded ({', '.join(odd)}).")
    dests = brd_pdf.anchors(pdf)
    wrong = [a for a, p in (contents or {}).items() if a in dests and dests[a][0] != p]
    lost = [a for a in (contents or {}) if a not in dests]
    if not contents:
        problems.append("The contents page numbers were never measured (guide.json has none). Build the guide again.")
    if wrong:
        problems.append(f"The contents list wrong page numbers for {wrong[:6]}.")
    if lost:
        problems.append(f"The contents link to headings the PDF does not have: {lost[:6]}.")
    cheat = dests.get("s-cheat")
    if not cheat:
        problems.append("The cheat sheet is missing.")
    elif cheat[0] != n:
        problems.append(f"The cheat sheet starts on page {cheat[0]} of {n}: it must be exactly one page, and the last.")
    if dests.get("s-project") and dests.get("s-walk") and dests["s-walk"][0] - dests["s-project"][0] != 1:
        problems.append(f"The project page runs over {dests['s-walk'][0] - dests['s-project'][0]} pages; it must be one.")
    orphans = brd_pdf.find_orphans(pdf)
    if orphans:
        problems.append("Headings left alone at the foot of a page: " + "; ".join(orphans[:5]) + ".")
    overlaps = getattr(brd_pdf, "text_overlaps", None)
    if overlaps:
        hits = []
        with fitz.open(pdf) as d2:
            for i, page in enumerate(d2):
                hits += [f"page {i + 1}: {h}" for h in overlaps(page)[:2]]
        if hits:
            problems.append("Words printed over other words: " + "; ".join(hits[:5]) + ".")
    return problems, info


def run(root: Path, pdf: Path | None = None, guide: gl.Guide | None = None, quiet: bool = False) -> tuple[bool, dict]:
    root = Path(root).resolve()
    out = (lambda s: None) if quiet else gl.say
    problems, notes = [], []
    g = guide
    if g is None:
        g = gl.Guide(root)
        g.plan()
        g.bank.resolve(capture=False)
        g.finish()
    # show what you say: every app sentence with its screen and its pin; actions as sequences
    problems += g.problems()
    for b, w in g.bank.wants.items():
        if w["img"] is not None and not w["fresh"] and not any(w["hash"] in p for p in problems):
            notes.append(f"The picture for {w['hash']} is older than the prototype.")
    # the files
    gdir = gl.guide_dir(root)
    html_p = gdir / "guide.html"
    dest = dcstate.deliverable_path(root, g.data, "pdxGuide")
    pdf = pdf or dest
    rep = {"pages": 0, "images": 0, "htmlImages": 0, "appSentences": g.counts()["appSentences"],
           "steps": g.counts()["steps"], "sequences": g.counts()["sequences"]}
    if not html_p.is_file():
        problems.append("04_Demo/guide/guide.html is missing. Build the guide (build_guide.py).")
    else:
        page = html_p.read_text(encoding="utf-8")
        text = visible_text(page)
        rep["htmlImages"] = len(re.findall(r"<img\b", page))
        if gl.DASHES.search(text) or gl.DASHES.search(page):
            problems.append("Em or en dashes in guide.html.")
        hits = name_hits(text, g.names)
        if hits:
            problems.append(f"{len(hits)} private name(s) from private-names.txt appear in guide.html.")
        for src in re.findall(r'<img\b[^>]*\bsrc="([^"]+)"', page):
            if not (gdir / src).is_file():
                problems.append(f"guide.html shows a picture that is missing: {src}.")
                break
    long_name = sys.platform.startswith("win") and len(str(Path(pdf).resolve())) > 240
    real = Path("\\\\?\\" + str(Path(pdf).resolve())) if long_name else Path(pdf)
    if not real.is_file():
        problems.append(f"The guide PDF is missing ({Path(pdf).name}). Build the guide (build_guide.py).")
    else:
        t_pdf = real.stat().st_mtime
        newer = []
        for label, p in g.sources:
            t = g.app_changed if label == "Prototype" else gl.mtime(p)
            if t and t > t_pdf + 1:
                newer.append(label.lower())
        if newer:
            problems.append(f"The guide is older than the {', '.join(newer)}. Build it again.")
        contents = (gl.load_json(gdir / "guide.json") or {}).get("contents") or {}
        pp, info = pdf_checks(real, g.names, contents)
        problems += pp
        rep.update(info)
    rep["problems"] = problems
    rep["notes"] = notes
    ok = not problems
    out(f"Checked the For PDX Guide: {rep['pages']} pages, {rep['images']} images in the PDF "
        f"({rep['htmlImages']} pictures in the page), {rep['appSentences']} app sentences in {rep['steps']} steps, "
        f"{rep['sequences']} action sequences.")
    for n in notes:
        out("  Note: " + n)
    for p in problems:
        out("  FAIL: " + p)
    out("Result: " + ("PASS" if ok else "FAIL"))
    qa = gdir / "qa"
    qa.mkdir(parents=True, exist_ok=True)
    (qa / "check.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    return ok, rep


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Check the For PDX Guide.")
    ap.add_argument("--project", help="project folder (default: found from the current folder)")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    a = ap.parse_args(argv)
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    ok, rep = run(root, quiet=a.json)
    if a.json:
        print(json.dumps(dict(rep, result="PASS" if ok else "FAIL"), indent=1, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
