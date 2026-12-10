"""PDF side of the BRD: contents page discovery, optimisation and visual QA.

Chrome has no CSS target-counter, so contents page numbers come from measuring a
render and writing the numbers back (build_brd.py repeats until they settle).
The measurement is the PDF's named destinations: Chrome writes one for every element
id a link points at, so "s-roles", "scr-board" and "fig-3" land exactly where the
contents and List of Figures links land. Text matching is the fallback (only h1 and
h2 headings are set above 13pt, which separates a real heading from the same words
sitting in the contents list).
"""
from __future__ import annotations

import re
from pathlib import Path

import fitz  # PyMuPDF

# The cover is printed in the same pass as the body, so PDF page index + 1 is
# the printed page number. If a cover is ever prepended after printing, set
# this to the number of prepended pages.
COVER_OFFSET = 0
HEAD_MIN_PT = 13.0
PREFIX = 48          # long wrapped titles match on their first characters
MM = 72 / 25.4
FIG_RE = re.compile(r"^Figure\s+(\d+)$")
DASHES = re.compile("[" + "".join(chr(c) for c in (0x2012, 0x2013, 0x2014, 0x2015, 0x2212)) + "]")


def _nospace(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def _is_red(color: int) -> bool:
    r, g, b = (color >> 16) & 255, (color >> 8) & 255, color & 255
    return r > 170 and g < 90 and b < 90


def anchors(pdf: Path) -> dict:
    """Every named destination Chrome wrote for an element id that something links to:
    {"s-glance": (printed page, top in mm from the top of the page), "fig-3": (...), ...}.
    These are where a link actually lands, so they are the truth for page numbers."""
    out = {}
    doc = fitz.open(pdf)
    try:
        names = doc.resolve_names() if hasattr(doc, "resolve_names") else {}
        for name, d in (names or {}).items():
            pg = d.get("page") if isinstance(d, dict) else None
            if pg is None or pg < 0:
                continue
            h = doc[pg].rect.height
            to = d.get("to") or (0, h)
            y = to[1] if isinstance(to, (tuple, list)) else getattr(to, "y", h)
            out[name] = (pg + 1 + COVER_OFFSET, round((h - float(y)) / MM, 1))
    finally:
        doc.close()
    return out


def discover(pdf: Path, targets: list, figures: int = 0) -> tuple[dict, list]:
    """Return ({page key: printed page}, [missing keys]).

    targets: [(key, heading text)] in document order ("s:<section>" and "scr:<screen>" keys). Each is found
    by the named destination of its anchor ("s-<section>", "scr-<screen>"), which is where its link in the
    contents lands; a heading without one is found by its text (only h1 and h2 are set above 13pt).
    Figures 1 to `figures` are keyed "f:N" from their "fig-N" destinations. Without destinations a caption
    is found by its red "Figure N" label followed on the same line by its bold title (a storyboard's "Fig. N"
    link never matches).
    """
    dests = anchors(pdf)
    doc = fitz.open(pdf)
    heads, found = [], {}
    for n in range(1, figures + 1):
        if f"fig-{n}" in dests:
            found[f"f:{n}"] = dests[f"fig-{n}"][0]
    # every heading and figure has the destination its link lands on (the usual case): nothing to search for
    if len(found) == figures and all(key.replace(":", "-", 1) in dests for key, _ in targets):
        for key, _ in targets:
            found[key] = dests[key.replace(":", "-", 1)][0]
        doc.close()
        return found, []
    for i, page in enumerate(doc):
        big = []
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                spans = line["spans"]
                for k, span in enumerate(spans):
                    txt = span["text"]
                    if span["size"] > HEAD_MIN_PT:
                        big.append(txt)
                    m = FIG_RE.match(txt.strip())
                    if not (m and _is_red(span["color"]) and span["size"] < HEAD_MIN_PT):
                        continue
                    rest = [x for x in spans[k + 1:] if x["text"].strip()]
                    bold = bool(rest) and (rest[0]["flags"] & 16 or "Bold" in rest[0]["font"])
                    if bold:
                        found.setdefault(f"f:{int(m.group(1))}", i + 1 + COVER_OFFSET)
        heads.append(_nospace("".join(big)))
    n = len(doc)
    doc.close()
    missing = []
    start = 1  # page index 0 is the cover
    for key, text in targets:
        anchor = key.replace(":", "-", 1)
        if anchor in dests:
            found[key] = dests[anchor][0]
            start = max(start, dests[anchor][0] - 1 - COVER_OFFSET)
            continue
        want = _nospace(text)[:PREFIX]
        hit = next((i for i in range(start, n - 1) if want and want in heads[i]), None)
        if hit is None:
            missing.append(key)
            continue
        found[key] = hit + 1 + COVER_OFFSET
        start = hit
    return found, missing


def optimise(src: Path, dst: Path, meta: dict, outline: list) -> Path:
    """Metadata, bookmarks, then a compacting save (PyMuPDF rejects subset_fonts here)."""
    doc = fitz.open(src)
    doc.set_metadata(meta)
    if outline:
        doc.set_toc(outline)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    doc.save(dst, garbage=4, deflate=True, clean=True)
    doc.close()
    return dst


def render_pages(pdf: Path, qa_dir: Path, dpi: int = 100) -> list[Path]:
    qa_dir.mkdir(parents=True, exist_ok=True)
    for old in list(qa_dir.glob("page-*.png")) + list(qa_dir.glob("contact-*.png")):
        old.unlink()
    out = []
    doc = fitz.open(pdf)
    for i, page in enumerate(doc, 1):
        p = qa_dir / f"page-{i:02d}.png"
        page.get_pixmap(dpi=dpi).save(p)
        out.append(p)
    doc.close()
    return out


def contact_sheets(pngs: list[Path], qa_dir: Path, cols: int = 4, rows: int = 3, thumb_w: int = 300) -> list[Path]:
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype("arial.ttf", 15)
    except OSError:
        try:
            font = ImageFont.truetype("Arial.ttf", 15)
        except OSError:
            font = ImageFont.load_default()
    pad, label = 16, 22
    thumb_h = int(thumb_w * 297 / 210)
    per = cols * rows
    sheets = []
    for s in range(0, len(pngs), per):
        chunk = pngs[s:s + per]
        r = (len(chunk) + cols - 1) // cols
        W = cols * thumb_w + (cols + 1) * pad
        H = r * (thumb_h + label) + (r + 1) * pad
        sheet = Image.new("RGB", (W, H), (226, 230, 236))
        d = ImageDraw.Draw(sheet)
        for k, p in enumerate(chunk):
            x = pad + (k % cols) * (thumb_w + pad)
            y = pad + (k // cols) * (thumb_h + label + pad)
            with Image.open(p) as im:
                im = im.convert("RGB")
                im.thumbnail((thumb_w, thumb_h))
                sheet.paste(im, (x, y + label))
            d.text((x, y + 2), f"page {s + k + 1}", fill=(5, 19, 39), font=font)
        out = qa_dir / f"contact-{s // per + 1}.png"
        sheet.save(out)
        sheets.append(out)
    return sheets


def _fill(page) -> float:
    """How far down the body area (inside the 20 mm top and bottom margins) the content reaches, 0 to 1."""
    h = page.rect.height
    top, bottom = 20 * MM, h - 20 * MM
    imgs = [b for b in page.get_image_info() if b["bbox"][3] > top]
    ys = [b[3] for b in page.get_text("blocks") if b[1] >= top - 1 and b[3] <= bottom + 1] + [b["bbox"][3] for b in imgs]
    ys += [d["rect"].y1 for d in page.get_drawings() if d["rect"].y0 >= top - 1 and d["rect"].y1 <= bottom + 1
           and d["rect"].width > 20]
    return max(0.0, min(1.0, (max(ys) - top) / (bottom - top))) if ys else 0.0


def page_fills(pdf: Path) -> list[float]:
    """The fill of every page, in order (the navy cover and closing pages read as full)."""
    doc = fitz.open(pdf)
    n = len(doc)
    out = [1.0 if i in (0, n - 1) else _fill(p) for i, p in enumerate(doc)]
    doc.close()
    return out


def orphan_headings(page) -> list[str]:
    """Headings (bold, 10.5pt or larger) that are the last thing in the body area of a page."""
    h = page.rect.height
    top, bottom = 20 * MM, h - 20 * MM
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = [s for s in line["spans"] if s["text"].strip()]
            if spans and line["bbox"][1] >= top - 1 and line["bbox"][3] <= bottom + 1:
                lines.append((line["bbox"][3], spans))
    if not lines:
        return []
    imgs = [b["bbox"][3] for b in page.get_image_info() if top < b["bbox"][3] <= bottom + 1]
    y, spans = max(lines, key=lambda x: x[0])
    if imgs and max(imgs) > y:
        return []
    big = all(s["size"] >= 10.5 and (s["flags"] & 16 or "Bold" in s["font"]) for s in spans)
    return [" ".join(s["text"].strip() for s in spans)] if big else []


def find_orphans(pdf: Path) -> list[str]:
    """Text of every heading left alone at the foot of an interior page."""
    doc = fitz.open(pdf)
    n = len(doc)
    out = [t for i, p in enumerate(doc) if 0 < i < n - 1 for t in orphan_headings(p)]
    doc.close()
    return out


SPARSE = 0.4      # a page that does not end a section must be at least this full
THIN = 0.2        # a section's last page under this is worth a look (warning)
NEARLY_EMPTY = 0.1  # no body page, wherever it falls, may be less full than this (a few lines run over)


def text_overlaps(page) -> list[str]:
    """Words printed on top of other words: a heading too long for its column runs into the next one, a label
    over a figure. Words of the same line never count, nor the 1pt screen-reader words."""
    ws = sorted((w for w in page.get_text("words") if (w[3] - w[1]) >= 4 and w[4].strip()), key=lambda w: w[1])
    hits = []
    for i, a in enumerate(ws):
        for b in ws[i + 1:]:
            if b[1] >= a[3]:
                break
            if (a[5], a[6]) == (b[5], b[6]):
                continue
            ox = min(a[2], b[2]) - max(a[0], b[0])
            oy = min(a[3], b[3]) - max(a[1], b[1])
            if ox > 1.0 and oy > 0.5 * min(a[3] - a[1], b[3] - b[1]):
                hits.append(f'"{a[4]}" over "{b[4]}"')
    return hits


def page_texts(pdf: Path) -> list[str]:
    """The text of every page, whitespace collapsed (for claims the printed words make)."""
    doc = fitz.open(pdf)
    try:
        return [" ".join(p.get_text().split()) for p in doc]
    finally:
        doc.close()


def tagged_figures(doc) -> tuple[int, int]:
    """(figures in the structure tree, figures without alternative text). PDF/UA wants every /Figure to
    carry /Alt; a wrapper tagged /Figure around an image that has its own alt text fails it."""
    total = bad = 0
    for x in range(1, doc.xref_length()):
        try:
            if doc.xref_get_key(x, "S") != ("name", "/Figure"):
                continue
        except Exception:  # not a dictionary
            continue
        total += 1
        if doc.xref_get_key(x, "Alt")[0] == "null":
            bad += 1
    return total, bad


def checks(pdf: Path, private_names: list[str], starts: set | None = None, figures: dict | None = None) -> dict:
    """Measured facts about the final PDF. Anything in 'problems' must be fixed.

    figures: {"pages": {figure number: page printed in the List of Figures}, "screens": first page of the
    screen specifications, "screenFigures": [numbers of the screenshots of the prototype]}. A listed page
    that is not the page the figure's own link lands on, or a screenshot listed before the screen
    specifications start, is a problem ('figurePagesBad').

    Any body page less than a tenth full ('nearlyEmptyPages') is a problem wherever it falls, a section's end
    included: a few lines that ran onto a page of their own.

    starts: printed page numbers where a section or screen begins. A body page whose next page continues
    the same section (it does not end a section) and that is less than 40 percent full is a problem
    ('sparsePages'): a figure or table pushed over, leaving a hole. A page that ends a section and is less
    than a fifth full is reported in 'thinPages' for a look at the contact sheet.
    """
    starts = starts or set()
    first_body = min(starts) if starts else 2
    doc = fitz.open(pdf)
    n = len(doc)
    rep = {"pages": n, "bytes": pdf.stat().st_size, "footerBad": [], "iconMissing": [], "emptyPages": [],
           "dashPages": [], "privateNames": [], "fonts": [], "sparsePages": [], "thinPages": [], "fills": {},
           "nearlyEmptyPages": [],
           "orphanHeadings": [], "smallText": [], "textOverlaps": [], "problems": []}
    fonts = set()
    full = []
    for i, page in enumerate(doc):
        pno = i + 1
        text = page.get_text()
        full.append(text)
        if DASHES.search(text):
            rep["dashPages"].append(pno)
        # nothing visible under 7.5pt (the 1pt screen-reader words excepted): a smaller span means a size was set
        # below the floor, or something is wider than the page and Chrome shrank the whole print to fit it
        if any(2.0 <= sp["size"] < 7.495 and sp["text"].strip() for b in page.get_text("dict")["blocks"]
               for ln in b.get("lines", []) for sp in ln["spans"]):
            rep["smallText"].append(pno)
        for f in page.get_fonts():
            fonts.add(re.sub(r"^[A-Z]{6}\+", "", f[3]))
        for hit in text_overlaps(page)[:3]:
            rep["textOverlaps"].append(f"page {pno}: {hit}")
        if not 1 < pno < n:
            continue  # cover and closing page carry no footer
        w, h = page.rect.width, page.rect.height
        foot = " ".join(page.get_text(clip=fitz.Rect(0, h - 20 * MM, w, h)).split())
        if not (re.search(rf"(^|\s){pno}(\s|$)", foot) and "Confidential" in foot and "PhoenixDX" in foot):
            rep["footerBad"].append(pno)
        if not any(b["bbox"][0] > w * 0.75 and b["bbox"][3] < 20 * MM for b in page.get_image_info()):
            rep["iconMissing"].append(pno)
        body = page.get_text(clip=fitz.Rect(0, 20 * MM, w, h - 20 * MM)).strip()
        imgs = [b for b in page.get_image_info() if b["bbox"][3] > 20 * MM]
        if len(body) < 15 and not imgs:
            rep["emptyPages"].append(pno)
            continue
        fill = _fill(page)
        rep["fills"][pno] = round(fill, 2)
        ends = (pno + 1) in starts or pno + 1 >= n
        if fill < NEARLY_EMPTY:
            rep["nearlyEmptyPages"].append(pno)
        if pno >= first_body and not ends and fill < SPARSE:
            rep["sparsePages"].append(pno)
        elif pno >= first_body and ends and fill < THIN and pno not in starts:
            rep["thinPages"].append(pno)
        for head in orphan_headings(page):
            rep["orphanHeadings"].append({"page": pno, "heading": head})
    rep["figuresTagged"], rep["figuresWithoutAlt"] = tagged_figures(doc)
    rep["figurePagesBad"] = []
    if figures:
        dests = anchors(pdf)
        scr, shots = figures.get("screens"), set(figures.get("screenFigures") or [])
        for num, pg in sorted((figures.get("pages") or {}).items()):
            d = dests.get(f"fig-{num}")
            if not d:
                rep["figurePagesBad"].append(f"Figure {num} has no link target in the PDF")
            elif d[0] != pg:
                rep["figurePagesBad"].append(f"Figure {num} is listed on page {pg} but the figure and its caption "
                                             f"are on page {d[0]}")
            if scr and num in shots and pg < scr:
                rep["figurePagesBad"].append(f"Figure {num} is listed on page {pg}, before the screen specifications "
                                             f"start on page {scr}")
    rep["links"] = {"internal": sum(1 for p in doc for l in p.get_links() if l.get("kind") in (fitz.LINK_GOTO, fitz.LINK_NAMED)),
                    "external": sum(1 for p in doc for l in p.get_links() if l.get("kind") == fitz.LINK_URI)}
    doc.close()
    alltext = "\n".join(full)
    for name in private_names:
        if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", alltext, re.I):
            rep["privateNames"].append(name)
    rep["fonts"] = sorted(fonts)
    P = rep["problems"]
    if rep["dashPages"]:
        P.append(f"Long dashes on pages {rep['dashPages']}.")
    if rep["privateNames"]:
        P.append(f"{len(rep['privateNames'])} real name(s) from private-names.txt appear in the PDF.")
    if rep["footerBad"]:
        P.append(f"Footer missing or wrong on pages {rep['footerBad']}.")
    if rep["iconMissing"]:
        P.append(f"Brand icon missing top-right on pages {rep['iconMissing']}.")
    if rep["emptyPages"]:
        P.append(f"Pages {rep['emptyPages']} look empty.")
    if rep["orphanHeadings"]:
        P.append("Headings left alone at the foot of a page: "
                 + "; ".join(f"page {o['page']} '{o['heading']}'" for o in rep["orphanHeadings"]) + ".")
    if rep["sparsePages"]:
        P.append(f"Pages {rep['sparsePages']} are less than {int(SPARSE * 100)} percent full but the section carries on "
                 "over the page: something was pushed over and left a hole. Look at them in the contact sheet.")
    if rep["nearlyEmptyPages"]:
        P.append(f"Pages {rep['nearlyEmptyPages']} are less than {int(NEARLY_EMPTY * 100)} percent full: a few lines ran "
                 "onto a page of their own (a list, a table's last rows or a figure). Wherever it falls, that is a "
                 "page wasted; set the block closer or let the section before it flow.")
    if rep["figurePagesBad"]:
        P.append("The List of Figures is wrong: " + "; ".join(rep["figurePagesBad"]) + ".")
    if rep["smallText"]:
        P.append(f"Text under 7.5pt on pages {rep['smallText'][:12]}: something is wider than the page (Chrome then "
                 "shrinks every page to fit it), or a size is set below the floor.")
    if rep["textOverlaps"]:
        P.append("Words printed over other words: " + "; ".join(rep["textOverlaps"][:6]) + ". A heading too long for "
                 "its column runs into the next one; shorten it or let it break.")
    if rep["figuresWithoutAlt"]:
        P.append(f"{rep['figuresWithoutAlt']} of {rep['figuresTagged']} tagged figures have no alternative text.")
    odd = [f for f in rep["fonts"] if not re.match(r"^(Arial(MT|-BoldMT|-ItalicMT|-BoldItalicMT)|CourierNew)", f)]
    if odd:
        P.append(f"Fonts other than Arial and Courier New were embedded ({', '.join(odd)}): a symbol or weight fell back.")
    if rep["bytes"] > 15 * 1024 * 1024:
        P.append(f"The PDF is {rep['bytes'] / 1048576:.1f} MB; screenshots should be JPEG.")
    return rep
