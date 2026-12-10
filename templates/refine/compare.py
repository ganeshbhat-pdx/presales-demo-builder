"""Before and after, side by side, for one refine round (docs/DESIGN.md 17.2).

  python _tools/refine/compare.py --stage prototype --before snapshot --after current \\
         --hash "board?role=dispatcher" [--viewport 1440x900] [--pins pins.json] [--out file.png]
  python _tools/refine/compare.py --before old.html --after new.html --hash "welcome" --out cmp.png
  python _tools/refine/compare.py --stage brd --before snapshot --after current --pdf-pages 3,7
  python _tools/refine/compare.py --stage briefing --before old.png --after new.png

HTML: both pages are captured with common/browser.screenshot at the same route and an exact
viewport (default 1440x900), then composed with Pillow into one labelled picture: "Before" and
"After", the round number, the view. Areas that changed are outlined on the After side (turn off
with --no-diff); pins (the READ snippet's result saved to a file, or a list of pins) are drawn
where they were dropped, on both sides, when they belong to this route and window width.
PDF (--pdf-pages): each listed page of the two PDFs side by side, one picture per page.
Pictures (.png or .jpg on both sides): composed as they are, with the changed areas outlined.

--before snapshot  the stage's newest refine snapshot of the same file (refine_log.py snapshot);
                   for the prototype, the newest 03_Prototype/snapshots/proto-*-before-*.html
                   when no refine snapshot exists
--after current    the stage's own artefact (default)
A snapshot is captured from a temporary copy beside the live file, so its relative pictures
resolve the same way; the copy is removed straight after.

Prints "Compare: <png>" (one line per picture) and "Changed: ..." per picture. Exit 0, or 1 with a
plain message when a file is missing.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate, browser  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import refine_log  # noqa: E402
from refine_log import xp, route_arg  # noqa: E402

NAVY = (5, 19, 39)
RED = (216, 31, 38)
GREEN = (30, 122, 76)
AMBER = (232, 160, 0)
INK = (14, 27, 44)
MUTED = (79, 91, 107)
PAPER = (244, 246, 249)
LINE = (221, 226, 233)
MAIN = {"prototype": "@prototype", "briefing": "@prototype", "expert": "@instantExpert",
        "blueprint": "@solutionBlueprint", "script": "@runSheet", "brd": "@brd", "sizing": "@sizingWorkbook",
        "research": ".demo-builder/studio/index.html", "plan": ".demo-builder/studio/index.html",
        "studio": ".demo-builder/studio/index.html"}
NOISE = {"shot", "replay", "focus", "r", "v", "dcr"}
IMAGES = (".png", ".jpg", ".jpeg", ".webp")
FRIENDLY = {"prototype": "The demo app", "briefing": "The For PDX briefing",
            "brd": "The requirements document", "sizing": "The sizing workbook", "script": "The run-sheet",
            "expert": "The Instant Expert pack", "blueprint": "The Solution Blueprint", "research": "The Demo Studio",
            "plan": "The Demo Studio", "studio": "The Demo Studio"}


def fail(msg: str):
    raise SystemExit(f"Cannot compare: {msg}")


# ---------------------------------------------------------------- fonts
def font(size: int, bold: bool = False):
    from PIL import ImageFont
    names = (["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"] if bold
             else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "Arial.ttf"])
    dirs = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", Path("/Library/Fonts"),
            Path("/System/Library/Fonts/Supplemental"), Path("/usr/share/fonts/truetype/dejavu")]
    for d in dirs:
        for n in names:
            p = d / n
            if p.is_file():
                try:
                    return ImageFont.truetype(str(p), size)
                except OSError:
                    continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


# ---------------------------------------------------------------- resolving files
def project_rel(root: Path, p: Path) -> str | None:
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return None


def main_file(root: Path, stage: str | None) -> Path:
    if not stage or stage not in MAIN:
        fail("say which file with --after, or which stage with --stage.")
    item = MAIN[stage]
    if item.startswith("@"):
        data = dcstate.normalise(dcstate.load(root))
        kind = item[1:]
        if kind == "prototype" and (data.get("prototype") or {}).get("file"):
            return root / data["prototype"]["file"]
        return dcstate.deliverable_path(root, data, kind)
    return root / item


def resolve(root: Path, value: str, stage: str | None, after: Path | None, rnd: int | None) -> Path:
    if value in ("current", ""):
        return main_file(root, stage)
    if value == "snapshot":
        if after is None:
            fail("--before snapshot needs the after file first.")
        rel = project_rel(root, after)
        snap = refine_log.snapshot_file(root, stage, rel, rnd) if (stage and rel) else None
        if snap:
            return snap
        if stage in ("prototype", "briefing", None):
            snaps = sorted((root / "03_Prototype" / "snapshots").glob("proto-*-before-*.html"),
                           key=lambda p: p.stat().st_mtime, reverse=True)
            if snaps:
                return snaps[0]
        fail(f"there is no snapshot of {after.name} yet. Take one with refine_log.py snapshot before the changes.")
    p = Path(value)
    p = p if p.is_absolute() else root / p
    if not xp(p).is_file():
        fail(f"no such file: {value}")
    return p


# ---------------------------------------------------------------- capturing
def capture(page: Path, beside: Path, hash_: str, w: int, h: int, scale: float, out: Path, budget: int) -> Path:
    """Screenshot `page` at `hash_`. A page that is not `beside` is copied next to it first."""
    tmp = None
    target = page
    try:
        if page.resolve() != beside.resolve() and page.parent.resolve() != beside.parent.resolve():
            fd, name = tempfile.mkstemp(prefix=".dcr-before-", suffix=page.suffix, dir=beside.parent)
            os.close(fd)
            tmp = Path(name)
            shutil.copyfile(xp(page), xp(tmp))
            target = tmp
        browser.screenshot(browser.file_url(target, hash_), out, w, h, scale, budget)
    finally:
        if tmp is not None:
            try:
                tmp.unlink()
            except OSError:
                pass
    return out


def pdf_page(pdf: Path, number: int, zoom: float):
    import fitz
    from PIL import Image
    with fitz.open(str(xp(pdf))) as doc:
        if number < 1 or number > doc.page_count:
            return None, doc.page_count
        pix = doc[number - 1].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples), doc.page_count


# ---------------------------------------------------------------- pins and differences
def route_key(h: str) -> str:
    h = unquote(h or "")
    if not re.match(r"^#!?/", h):
        return ""
    m = re.match(r"^#!?/([^?]*)(?:\?(.*))?$", h)
    if not m:
        return h
    parts = [kv for kv in (m.group(2) or "").split("&") if kv and kv.split("=")[0] not in NOISE]
    return "#/" + m.group(1).rstrip("/") + ("?" + "&".join(parts) if parts else "")


def load_pins(path: str | None) -> list[dict]:
    if not path:
        return []
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        fail(f"the pins file cannot be read ({e}).")
    if isinstance(data, dict) and isinstance(data.get("open"), list):
        return [dict(p, status=p.get("status", "open")) for p in data["open"] if isinstance(p, dict)]
    if isinstance(data, dict) and isinstance(data.get("pins"), list):
        data = data["pins"]
    return [p for p in data if isinstance(p, dict)] if isinstance(data, list) else []


def changed_boxes(a, b, cell: int = 16, threshold: int = 24):
    """Boxes (in a's pixels) around areas that differ, merged on a coarse grid."""
    from PIL import Image, ImageChops
    if a.size != b.size:
        return [(0, 0, b.size[0], b.size[1])], 1.0
    diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).convert("L").point(lambda v: 255 if v > threshold else 0)
    w, h = diff.size
    gw, gh = (w + cell - 1) // cell, (h + cell - 1) // cell
    small = diff.resize((gw, gh), resample=Image.Resampling.BOX)  # a changed pixel lifts its whole cell
    px = small.load()
    on = {(x, y) for y in range(gh) for x in range(gw) if px[x, y] > 1}
    if not on:
        return [], 0.0
    share = len(on) / float(gw * gh)
    seen, boxes = set(), []
    for start in sorted(on):
        if start in seen:
            continue
        stack, x0, y0, x1, y1 = [start], start[0], start[1], start[0], start[1]
        seen.add(start)
        while stack:
            x, y = stack.pop()
            x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
            for dx in (-2, -1, 0, 1, 2):
                for dy in (-2, -1, 0, 1, 2):
                    n = (x + dx, y + dy)
                    if n in on and n not in seen:
                        seen.add(n)
                        stack.append(n)
        bx = (x0 * cell, y0 * cell, min(w, (x1 + 1) * cell), min(h, (y1 + 1) * cell))
        tight = diff.crop(bx).getbbox()   # the changed pixels themselves, not the whole grid cells
        if tight:
            pad = 5
            bx = (max(0, bx[0] + tight[0] - pad), max(0, bx[1] + tight[1] - pad),
                  min(w, bx[0] + tight[2] + pad), min(h, bx[1] + tight[3] + pad))
        boxes.append(bx)
    boxes.sort(key=lambda bx: (bx[2] - bx[0]) * (bx[3] - bx[1]), reverse=True)
    return boxes[:12], share


# ---------------------------------------------------------------- composing
def compose(before, after, title: str, subtitle: str, out: Path, boxes, pins_before, pins_after, note: str,
            max_panel: int = 1440):
    from PIL import Image, ImageDraw
    scale = min(1.0, max_panel / float(max(before.size[0], after.size[0])))
    if scale < 1.0:
        before = before.resize((round(before.size[0] * scale), round(before.size[1] * scale)), Image.LANCZOS)
        after = after.resize((round(after.size[0] * scale), round(after.size[1] * scale)), Image.LANCZOS)
    pw = max(before.size[0], after.size[0])
    ph = max(before.size[1], after.size[1])
    unit = max(1.0, pw / 1100.0)
    pad, gap = round(28 * unit), round(28 * unit)
    head, cap, foot = round(92 * unit), round(46 * unit), round(40 * unit) if note else round(18 * unit)
    W = pad * 2 + pw * 2 + gap
    H = head + cap + ph + foot + pad
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, head), fill=NAVY)
    d.rectangle((0, head - round(4 * unit), round(120 * unit), head), fill=RED)
    d.text((pad, round(18 * unit)), title, font=font(round(30 * unit), True), fill=(255, 255, 255))
    d.text((pad, round(56 * unit)), subtitle, font=font(round(17 * unit)), fill=(196, 206, 220))
    f_cap = font(round(19 * unit), True)
    for i, (label, colour, im) in enumerate((("Before", MUTED, before), ("After", RED, after))):
        x = pad + i * (pw + gap)
        y = head + round(12 * unit)
        tw = d.textlength(label, font=f_cap)
        d.rounded_rectangle((x, y, x + tw + round(28 * unit), y + round(30 * unit)), radius=round(15 * unit), fill=colour)
        d.text((x + round(14 * unit), y + round(4 * unit)), label, font=f_cap, fill=(255, 255, 255))
        top = head + cap
        d.rectangle((x - 1, top - 1, x + im.size[0], top + im.size[1]), outline=LINE, width=1)
        img.paste(im, (x, top))
    top = head + cap
    ax = pad + pw + gap
    if boxes:
        # a soft wash with a clear edge: the change stays readable under its outline
        wash = Image.new("RGBA", img.size, (0, 0, 0, 0))
        wd = ImageDraw.Draw(wash)
        for (x0, y0, x1, y1) in boxes:
            x0, y0, x1, y1 = (round(v * scale) for v in (x0, y0, x1, y1))
            wd.rounded_rectangle((ax + x0 - 3, top + y0 - 3, ax + x1 + 3, top + y1 + 3), radius=round(4 * unit),
                                 fill=AMBER + (34,), outline=AMBER + (255,), width=max(2, round(2.5 * unit)))
        img.paste(Image.alpha_composite(img.convert("RGBA"), wash).convert("RGB"))
        d = ImageDraw.Draw(img)
    f_pin = font(round(14 * unit), True)
    for side, pins in ((0, pins_before), (1, pins_after)):
        ox = pad + side * (pw + gap)
        for p in pins:
            r = p["rect"]
            x0, y0 = round(r["x"] * p["_k"]), round(r["y"] * p["_k"])
            x1, y1 = round((r["x"] + r["w"]) * p["_k"]), round((r["y"] + r["h"]) * p["_k"])
            colour = GREEN if p.get("status") == "done" else RED
            for k in range(round(2 * unit)):
                d.rectangle((ox + x0 - k, top + y0 - k, ox + x1 + k, top + y1 + k), outline=colour)
            cx, cy, rad = ox + x0, top + y0, round(13 * unit)
            d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=colour, outline=(255, 255, 255), width=max(2, round(2 * unit)))
            txt = str(p.get("n", ""))
            tw = d.textlength(txt, font=f_pin)
            d.text((cx - tw / 2, cy - round(9 * unit)), txt, font=f_pin, fill=(255, 255, 255))
    if note:
        d.text((pad, top + ph + round(10 * unit)), note, font=font(round(15 * unit)), fill=MUTED)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, optimize=True)
    return out


def view_label(hash_: str) -> str:
    h = unquote(hash_ or "")
    m = re.match(r"^#!?/([^?]*)(?:\?(.*))?$", h)
    if not m:
        return "The page" if not h else f"The page at {h}"
    screen = (m.group(1) or "welcome").replace("-", " ").replace("_", " ")
    role = re.search(r"(?:^|&)role=([^&]+)", m.group(2) or "")
    return f"The {screen} screen" + (f", as {role.group(1).replace('-', ' ')}" if role else "")


# ---------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Before and after, side by side, for one refine round.")
    ap.add_argument("--project")
    ap.add_argument("--stage", help="the refine checkpoint (prototype, expert, blueprint, script, brd, research, plan, briefing)")
    ap.add_argument("--before", default="snapshot", help="an .html or .pdf file, or 'snapshot' (default)")
    ap.add_argument("--after", default="current", help="an .html or .pdf file, or 'current' (default)")
    ap.add_argument("--hash", default="", help="screen for HTML pages, for example board?role=dispatcher (or #jargon for a section)")
    ap.add_argument("--viewport", default="1440x900", help="WIDTHxHEIGHT in CSS pixels")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--budget", type=int, default=9000, help="ms the page gets to settle before the capture")
    ap.add_argument("--round", type=int, help="round number in the title (default: the open loop's round)")
    ap.add_argument("--snapshot-round", type=int, help="take --before snapshot from this round")
    ap.add_argument("--pins", help="pins to draw: the READ snippet's result saved to a file, or a list of pins")
    ap.add_argument("--title", help="the headline (default: 'Round n: before and after')")
    ap.add_argument("--subtitle", help="the line under the headline (default: the view)")
    ap.add_argument("--pdf-pages", help="PDF pages to compare, for example 3,7 or 2-4")
    ap.add_argument("--no-diff", action="store_true", help="do not outline the areas that changed")
    ap.add_argument("--out", help="PNG to write (several pages add -p<N>)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    a.hash = route_arg(a.hash)
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    loop = refine_log.open_loop(root, a.stage) if a.stage else refine_log.open_loop(root)
    stage = a.stage or (loop or {}).get("stage")
    rnd = a.round or ((loop or {}).get("round"))
    after = resolve(root, a.after, stage, None, None)
    before = resolve(root, a.before, stage, after, a.snapshot_round)
    out = Path(a.out) if a.out else root / dcstate.STATE_DIR / "refine" / (stage or "page") / f"compare-round-{rnd or 0}.png"
    out = out if out.is_absolute() else root / out
    title = a.title or (f"Round {rnd}: before and after" if rnd else "Before and after")
    results = []
    from PIL import Image

    if before.suffix.lower() in IMAGES and after.suffix.lower() in IMAGES:
        # two pictures made elsewhere (for example check_briefing.py --shot before and after)
        with Image.open(xp(before)) as bi, Image.open(xp(after)) as ai:
            b_img, a_img = bi.convert("RGB"), ai.convert("RGB")
        boxes, share = ([], 0.0) if a.no_diff else changed_boxes(b_img, a_img)
        compose(b_img, a_img, title, a.subtitle or FRIENDLY.get(stage, "The page"), out, boxes, [], [],
                (f"Outlined in amber: {len(boxes)} area{'s' if len(boxes) != 1 else ''} that changed." if boxes
                 else "No visible change.") if not a.no_diff else "")
        results.append({"png": str(out), "changedAreas": len(boxes), "changedShare": round(share, 4)})
    elif a.pdf_pages or after.suffix.lower() == ".pdf":
        if before.suffix.lower() != ".pdf" or after.suffix.lower() != ".pdf":
            fail("PDF pages need a PDF on both sides.")
        pages = []
        for part in (a.pdf_pages or "1").split(","):
            part = part.strip()
            if re.match(r"^\d+-\d+$", part):
                lo, hi = (int(x) for x in part.split("-"))
                pages += list(range(lo, hi + 1))
            elif part.isdigit():
                pages.append(int(part))
        if not pages:
            fail("--pdf-pages should list page numbers, for example 3,7 or 2-4.")
        for n in pages:
            b_img, b_count = pdf_page(before, n, 1.4)
            a_img, a_count = pdf_page(after, n, 1.4)
            if a_img is None and b_img is None:
                fail(f"neither PDF has a page {n} (before has {b_count}, after has {a_count}).")
            ref = a_img or b_img
            blank = Image.new("RGB", ref.size, (255, 255, 255))
            boxes, share = ([], 0.0) if (a.no_diff or a_img is None or b_img is None) else changed_boxes(b_img, a_img)
            target = out if len(pages) == 1 else out.with_name(f"{out.stem}-p{n:02d}{out.suffix}")
            note = ("" if b_img is not None else f"Page {n} did not exist before. ") + \
                   ("" if a_img is not None else f"Page {n} is gone now. ")
            compose(b_img or blank, a_img or blank, title, f"{FRIENDLY.get(stage, after.name)}, page {n}", target, boxes, [], [],
                    note.strip() or (f"Outlined in amber: {len(boxes)} area{'s' if len(boxes) != 1 else ''} that changed." if boxes else
                                     ("No visible change on this page." if not a.no_diff else "")))
            results.append({"png": str(target), "page": n, "changedAreas": len(boxes), "changedShare": round(share, 4)})
    else:
        m = re.match(r"^(\d+)x(\d+)$", a.viewport.strip())
        if not m:
            fail("--viewport should look like 1440x900.")
        w, h = int(m.group(1)), int(m.group(2))
        with tempfile.TemporaryDirectory(prefix="dcr-cmp-") as td:
            bshot = capture(before, after, a.hash, w, h, a.scale, Path(td) / "before.png", a.budget)
            ashot = capture(after, after, a.hash, w, h, a.scale, Path(td) / "after.png", a.budget)
            with Image.open(bshot) as bi, Image.open(ashot) as ai:
                b_img, a_img = bi.convert("RGB"), ai.convert("RGB")
        boxes, share = ([], 0.0) if a.no_diff else changed_boxes(b_img, a_img)
        pins_b, pins_a, skipped = [], [], []
        anchored = bool(a.hash) and not re.match(r"^#!?/", a.hash)
        for p in ([] if anchored else load_pins(a.pins)):
            # on a page opened at a section anchor the capture is scrolled, so page positions do not apply
            if not isinstance(p.get("rect"), dict):
                continue
            if route_key(p.get("route", "")) != route_key(a.hash):
                continue
            vw = (p.get("viewport") or {}).get("w")
            if vw and abs(int(vw) - w) > 2:
                skipped.append(str(p.get("n")))
                continue
            q = dict(p, _k=a.scale)
            if p["rect"]["y"] * a.scale > b_img.size[1]:
                skipped.append(str(p.get("n")))
                continue
            pins_b.append(q)
        note_bits = []
        if not a.no_diff:
            note_bits.append(f"Outlined in amber: {len(boxes)} area{'s' if len(boxes) != 1 else ''} that changed."
                             if boxes else "No visible change at this view.")
        if pins_b:
            ns = [str(p.get("n")) for p in pins_b]
            note_bits.append(f"Pin{'s' if len(ns) > 1 else ''} {', '.join(ns)} on the left mark{'' if len(ns) > 1 else 's'} what you pointed at.")
        if skipped:
            note_bits.append(f"Pin{'s' if len(skipped) > 1 else ''} {', '.join(skipped)} {'sit' if len(skipped) > 1 else 'sits'} outside this view.")
        subtitle = a.subtitle or (f"{view_label(a.hash)}, {w} x {h}" if a.hash and re.match(r"^#!?/", a.hash)
                                  else f"{FRIENDLY.get(stage, 'The page')}, {w} x {h}")
        compose(b_img, a_img, title, subtitle, out, boxes, pins_b, pins_a, "  ".join(note_bits))
        results.append({"png": str(out), "hash": a.hash, "viewport": f"{w}x{h}", "changedAreas": len(boxes),
                        "changedShare": round(share, 4), "pins": [p.get("n") for p in pins_b]})

    if a.json:
        print(json.dumps({"before": str(before), "after": str(after), "round": rnd, "results": results}))
    else:
        for r in results:
            print(f"Compare: {r['png']}")
            print(f"Changed: {r['changedAreas']} area{'s' if r['changedAreas'] != 1 else ''}, "
                  f"{r['changedShare'] * 100:.1f}% of the view" + (f" (page {r['page']})" if 'page' in r else ""))
        print(f"Before: {before}")
        print(f"After: {after}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
