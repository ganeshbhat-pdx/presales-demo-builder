"""Extract every file in 00_Inputs into 00_Inputs/_extracted so Claude and the
input-digester agents can read them. Never modifies, moves or renames a file in
00_Inputs: everything written goes under 00_Inputs/_extracted.

Usage, from the project root:
  python _tools/intake/extract_inputs.py             delta run: only new or changed files
  python _tools/intake/extract_inputs.py --force     re-extract everything
  python _tools/intake/extract_inputs.py --json      print the run summary as JSON

Output layout (X is a path relative to 00_Inputs):
  _extracted/X.txt                  text dump of X, with page / slide / sheet markers
  _extracted/X.pages/page-NNN.png   pages with no text layer, rendered at 150 dpi
  _extracted/X.media/...            pictures found inside X (possible legacy screenshots)
  _extracted/X.unpacked/...         an archive's or an email's contents, each extracted in turn
                                    (their own dumps sit beside them: member.ext.txt)
  _extracted/manifest.json          one entry per file: kind, pages, chars, scanned, outputs, sha1
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

sys.dont_write_bytecode = True                                  # keep _tools free of __pycache__
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

MANIFEST_SCHEMA = 1
EXTRACTOR_VERSION = 1          # bump to force re-extraction of everything after a change here
SCAN_DPI = 150
SCAN_MIN_CHARS = 40            # a page with fewer non-space characters is treated as scanned
MAX_RENDER_PAGES = 300
MAX_MEDIA = 200
MIN_MEDIA_PX = (300, 200)      # pictures smaller than this are icons, not screenshots
MAX_SHEET_ROWS = 3000
MAX_DEPTH = 4                  # archives inside archives
MAX_ARCHIVE_FILES = 5000
MAX_ARCHIVE_BYTES = 2 * 1024 ** 3
SMALL_CHARS = 3000             # files with less text than this are digested together in one batch

EXT = {
    ".pdf": "pdf",
    ".docx": "docx", ".docm": "docx", ".dotx": "docx",
    ".pptx": "pptx", ".pptm": "pptx", ".ppsx": "pptx", ".potx": "pptx",
    ".xlsx": "xlsx", ".xlsm": "xlsx", ".xltx": "xlsx",
    ".odt": "odf", ".odp": "odf", ".ods": "odf",
    ".eml": "eml", ".mht": "eml", ".mhtml": "eml",
    ".html": "html", ".htm": "html", ".xhtml": "html",
    ".md": "text", ".markdown": "text", ".txt": "text", ".csv": "text", ".tsv": "text",
    ".json": "text", ".xml": "text", ".yaml": "text", ".yml": "text", ".log": "text",
    ".vtt": "text", ".srt": "text", ".ini": "text",
    ".rtf": "rtf",
    ".zip": "zip",
    ".7z": "archive", ".rar": "archive", ".tar": "archive", ".tgz": "archive", ".gz": "archive",
    ".bz2": "archive", ".xz": "archive", ".cab": "archive",
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".gif": "image", ".bmp": "image",
    ".webp": "image", ".tif": "image", ".tiff": "image", ".heic": "image", ".heif": "image",
    ".svg": "svg",
    ".mp3": "audio", ".wav": "audio", ".m4a": "audio", ".aac": "audio", ".ogg": "audio",
    ".flac": "audio", ".wma": "audio", ".opus": "audio", ".amr": "audio",
    ".mp4": "video", ".mov": "video", ".avi": "video", ".mkv": "video", ".webm": "video",
    ".wmv": "video", ".m4v": "video", ".mpg": "video", ".mpeg": "video", ".3gp": "video",
}
CODE_EXT = {
    ".cs", ".vb", ".aspx", ".ascx", ".asax", ".asmx", ".cshtml", ".vbhtml", ".master", ".config",
    ".js", ".ts", ".tsx", ".jsx", ".java", ".py", ".php", ".rb", ".go", ".sql", ".ps1", ".sh",
    ".bat", ".cmd", ".css", ".scss", ".less", ".kt", ".swift", ".c", ".cpp", ".h", ".hpp",
    ".pls", ".pks", ".pkb", ".prc", ".bas", ".cls", ".frm", ".jsp", ".cfm", ".vue",
}
ASK_FOR = {
    ".doc": "This is an old Word format. Ask for it saved as .docx or PDF.",
    ".xls": "This is an old Excel format. Ask for it saved as .xlsx or CSV.",
    ".ppt": "This is an old PowerPoint format. Ask for it saved as .pptx or PDF.",
    ".msg": "This is an Outlook message. Ask for it saved as PDF, or dragged out of Outlook as .eml.",
    ".pages": "This is an Apple Pages file. Ask for a PDF or Word export.",
    ".numbers": "This is an Apple Numbers file. Ask for an Excel or CSV export.",
    ".key": "This is an Apple Keynote file. Ask for a PDF or PowerPoint export.",
    ".one": "This is a OneNote section. Ask for a PDF export.",
    ".vsd": "This is a Visio drawing. Ask for a PDF export.",
    ".vsdx": "This is a Visio drawing. Ask for a PDF export.",
    ".pub": "This is a Publisher file. Ask for a PDF export.",
    ".mpp": "This is a Microsoft Project plan. Ask for a PDF or Excel export.",
}
READABLE = {"pdf", "docx", "pptx", "xlsx", "odf", "html", "text", "rtf", "svg", "eml"}
JUNK_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}
SCREEN_WIDTHS = {1024, 1152, 1280, 1360, 1366, 1440, 1536, 1600, 1680, 1920, 2048, 2560,
                 2736, 2880, 3000, 3024, 3200, 3440, 3840}
SCREENSHOT_WORDS = re.compile(
    r"(screen[\s_-]?shot|screenshot|screen|capture|snip|legacy|as[\s_-]?is|current[\s_-]?state|existing)",
    re.I)
LOGO_WORDS = re.compile(r"(logo|brandmark|wordmark|lockup|favicon)", re.I)
DATA_URI = re.compile(r"data:image/(png|jpe?g|gif|webp|bmp|svg\+xml);base64,([A-Za-z0-9+/=\s]{200,})")

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
W = "{%s}" % NS["w"]
A = "{%s}" % NS["a"]
PNS = "{%s}" % NS["p"]
CORE_PROPS = {"title": "Title", "creator": "Author", "lastModifiedBy": "Last edited by"}


# --------------------------------------------------------------------------- long-path safe I/O
# Project folders often sit deep inside OneDrive or Documents. Unpacked archives then go past
# Windows' 260-character limit, so every OS call goes through L(), which adds the \\?\ prefix
# when needed. Path objects in the program stay plain.

_LONG = "\\\\?\\"


def L(p, tree: bool = False) -> str:
    """OS-call form of a path. tree=True for recursive calls (walk, rmtree), whose children
    can pass the limit even when the folder itself does not."""
    s = os.path.abspath(str(p))
    if os.name == "nt" and (tree or len(s) > 240) and not s.startswith(_LONG) and not s.startswith("\\\\"):
        s = _LONG + s
    return s


def unL(s: str) -> Path:
    return Path(s[4:] if s.startswith(_LONG) else s)


def read_bytes(p: Path) -> bytes:
    with open(L(p), "rb") as f:
        return f.read()


def file_size(p: Path) -> int:
    return os.stat(L(p)).st_size


def is_link(p: Path) -> bool:
    return os.path.islink(L(p))


def exists(p: Path) -> bool:
    return os.path.exists(L(p))


class Ctx:
    """Run-wide paths. Every write goes through guard() so nothing lands outside _extracted."""

    def __init__(self, root: Path):
        self.root = Path(os.path.abspath(root))
        self.inputs = self.root / "00_Inputs"
        self.out = self.inputs / "_extracted"
        self.today = datetime.now().astimezone()

    def rel(self, p: Path) -> str:
        return Path(os.path.abspath(p)).relative_to(self.root).as_posix()

    def guard(self, p: Path) -> Path:
        p = Path(os.path.abspath(p))
        if p != self.out and self.out not in p.parents:
            raise RuntimeError(f"Refusing to write outside _extracted: {p}")
        return p

    def mkdirs(self, p: Path) -> Path:
        p = self.guard(p)
        os.makedirs(L(p), exist_ok=True)
        return p

    def write_bytes(self, p: Path, data: bytes) -> Path:
        p = self.guard(p)
        os.makedirs(L(p.parent), exist_ok=True)
        with open(L(p), "wb") as f:
            f.write(data)
        return p

    def write_text(self, p: Path, text: str) -> Path:
        return self.write_bytes(p, text.encode("utf-8"))

    def remove(self, rel_path: str) -> None:
        p = Path(os.path.abspath(self.root / rel_path))
        if p == self.out or self.out not in p.parents:
            return                       # never delete anything outside _extracted
        if os.path.isdir(L(p)) and not is_link(p):
            shutil.rmtree(L(p, tree=True), ignore_errors=True)
        elif os.path.lexists(L(p)):
            os.unlink(L(p))


def sha1_of(p: Path) -> str:
    h = hashlib.sha1()
    with open(L(p), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def human_date(d: datetime) -> str:
    return f"{d.day:02d} {d.strftime('%B')} {d.year}"


def safe_component(name: str) -> str:
    """One path component that is legal on Windows and macOS."""
    name = re.sub(r'[<>:"|?*\x00-\x1f]', "_", name).strip().rstrip(". ")
    if not name:
        name = "_"
    if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", name):
        name = "_" + name
    return name[:120]


def decode_text(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError:
            pass
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def tidy(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{4,}", "\n\n\n", text).strip() + "\n"


def count_chars(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def compress_ranges(nums: list[int]) -> str:
    out, start, prev = [], None, None
    for n in nums:
        if start is None:
            start = prev = n
        elif n == prev + 1:
            prev = n
        else:
            out.append(f"{start}-{prev}" if start != prev else str(start))
            start = prev = n
    if start is not None:
        out.append(f"{start}-{prev}" if start != prev else str(start))
    return ", ".join(out)


def digest_words(chars: int, scanned_pages: int) -> int:
    """Suggested word cap for the input-digester agent."""
    if chars < 3000:
        w = 250
    elif chars < 15000:
        w = 400
    elif chars < 60000:
        w = 600
    elif chars < 200000:
        w = 800
    else:
        w = 1000
    return min(1000, w + 50 * scanned_pages)


def sniff(p: Path) -> str | None:
    """Guess a kind from the first bytes, for files with no or an unknown extension."""
    try:
        with open(L(p), "rb") as f:
            head = f.read(4096)
    except OSError:
        return None
    if not head:
        return "empty"
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(L(p)) as z:
                names = set(z.namelist())
        except zipfile.BadZipFile:
            return "zip"
        if "word/document.xml" in names:
            return "docx"
        if "ppt/presentation.xml" in names:
            return "pptx"
        if "xl/workbook.xml" in names:
            return "xlsx"
        if "content.xml" in names and "mimetype" in names:
            return "odf"
        return "zip"
    if head.startswith(b"7z\xbc\xaf\x27\x1c") or head.startswith(b"Rar!") or head.startswith(b"\x1f\x8b"):
        return "archive"
    if head.startswith((b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"BM")) or head[8:12] == b"WEBP":
        return "image"
    if head.startswith(b"\xd0\xcf\x11\xe0"):
        return "ole"
    if head.lstrip().lower().startswith((b"<!doctype html", b"<html")):
        return "html"
    try:
        s = head.decode("utf-8")
    except UnicodeDecodeError:
        s = head.decode("cp1252", errors="replace")
    printable = sum(ch.isprintable() or ch in "\n\r\t" for ch in s)
    return "text" if printable / max(1, len(s)) > 0.97 else None


def kind_of(p: Path) -> str:
    ext = p.suffix.lower()
    if p.name.lower().endswith((".tar.gz", ".tar.bz2", ".tar.xz")):
        return "archive"
    if ext in EXT:
        return EXT[ext]
    if ext in CODE_EXT:
        return "code"
    if ext in ASK_FOR:
        return "unsupported"
    guessed = sniff(p)
    if guessed == "ole":
        return "unsupported"
    return guessed or "other"


# --------------------------------------------------------------------------- pictures

def image_info(p: Path | None = None, data: bytes | None = None, name: str = "") -> dict:
    """Pixel size plus a screenshot / photo / logo guess. Never raises."""
    from PIL import Image
    info: dict = {}
    w = h = 0
    fmt = ""
    camera = False
    try:
        with Image.open(io.BytesIO(data) if data is not None else L(p)) as im:
            w, h = im.size
            fmt = (im.format or "").upper()
            try:
                exif = im.getexif()
                camera = bool(exif.get(0x010F) or exif.get(0x0110))     # camera Make / Model
            except Exception:
                camera = False
        info.update(width=w, height=h, format=fmt)
    except Exception as e:  # unreadable or unsupported here (HEIC, EMF on macOS)
        info.update(width=None, height=None, format=None,
                    note=f"Could not open the picture ({type(e).__name__}).")
    stem = Path(name or (p.name if p else "")).stem
    by_name = bool(SCREENSHOT_WORDS.search(stem))
    by_size = bool(w and h and w >= 800 and h >= 450 and 1.2 <= w / h <= 2.6)
    exact_screen = w in SCREEN_WIDTHS and h >= 500
    info["photo"] = camera
    info["likelyScreenshot"] = bool(not camera and (by_name or exact_screen or (by_size and fmt in ("PNG", "BMP", "GIF", "WEBP"))))
    info["possibleLogo"] = bool(LOGO_WORDS.search(stem))
    return info


def save_media(ctx: Ctx, entry: dict, folder: Path, name: str, data: bytes) -> None:
    """Keep a picture found inside a document if it is big enough to be a screenshot."""
    media = entry.setdefault("media", [])
    if len(media) >= MAX_MEDIA:
        entry["mediaCapped"] = True
        return
    info = image_info(data=data, name=name)
    w, h = info.get("width") or 0, info.get("height") or 0
    if w and h and (w < MIN_MEDIA_PX[0] or h < MIN_MEDIA_PX[1]):
        return
    target = ctx.write_bytes(folder / safe_component(name), data)
    media.append({"file": ctx.rel(target), "width": info.get("width"), "height": info.get("height"),
                  "likelyScreenshot": bool(info.get("likelyScreenshot") or (w >= 600 and h >= 350 and not info.get("photo"))),
                  "possibleLogo": info.get("possibleLogo", False)})


def scrub_data_uris(ctx: Ctx, entry: dict, base: Path, text: str) -> str:
    """Base64 pictures pasted into markdown or HTML: save them, leave a short marker."""
    n = [0]

    def repl(m: re.Match) -> str:
        n[0] += 1
        ext = {"jpeg": "jpg", "svg+xml": "svg"}.get(m.group(1), m.group(1))
        try:
            data = base64.b64decode(re.sub(r"\s+", "", m.group(2)), validate=False)
        except Exception:
            return f"[embedded picture {n[0]}: could not decode]"
        name = f"embedded-{n[0]:03d}.{ext}"
        save_media(ctx, entry, Path(str(base) + ".media"), name, data)
        return f"[embedded picture {n[0]}: {name}]"

    return DATA_URI.sub(repl, text)


# --------------------------------------------------------------------------- extractors

def dump_header(ctx: Ctx, entry: dict, extra: list[str] | None = None) -> str:
    lines = [f"# Source: {entry['label']}", f"# Kind: {entry['kind']}, extracted {human_date(ctx.today)}"]
    lines += [f"# {x}" for x in (extra or [])]
    return "\n".join(lines) + "\n\n"


def do_pdf(ctx: Ctx, src: Path, base: Path, entry: dict) -> str | None:
    import fitz
    doc = fitz.open(stream=read_bytes(src), filetype="pdf")
    try:
        if doc.needs_pass and not doc.authenticate(""):
            entry["ask"] = "The PDF is password protected. Ask for an unlocked copy."
            entry["pages"] = doc.page_count
            return None
        entry["pages"] = doc.page_count
        parts, scanned, blank, rendered = [], [], [], []
        pages_dir = Path(str(base) + ".pages")
        media_dir = Path(str(base) + ".media")
        seen_xref: set[int] = set()
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            n = count_chars(text)
            images = page.get_images(full=True)
            if n < SCAN_MIN_CHARS and (images or len(page.get_drawings()) > 10):
                scanned.append(i)
                if len(rendered) < MAX_RENDER_PAGES:
                    png = ctx.write_bytes(pages_dir / f"page-{i:03d}.png",
                                          page.get_pixmap(dpi=SCAN_DPI).tobytes("png"))
                    rendered.append(ctx.rel(png))
                parts.append(f"=== Page {i} (no text layer: read {pages_dir.name}/page-{i:03d}.png) ===\n{text.strip()}\n")
                continue
            if n == 0:
                blank.append(i)
            parts.append(f"=== Page {i} ===\n{text.strip()}\n")
            for img in images:
                xref = img[0]
                if xref in seen_xref or img[2] < MIN_MEDIA_PX[0] or img[3] < MIN_MEDIA_PX[1]:
                    continue
                seen_xref.add(xref)
                try:
                    x = doc.extract_image(xref)
                except Exception:
                    continue
                if x and x.get("image"):
                    save_media(ctx, entry, media_dir, f"p{i:03d}-img{xref}.{x.get('ext', 'png')}", x["image"])
        if len(scanned) > MAX_RENDER_PAGES:
            entry["note"] = f"Only the first {MAX_RENDER_PAGES} pages with no text layer were rendered."
        entry["scanned"] = bool(scanned)
        entry["scannedPages"] = scanned
        entry["outputs"].extend(rendered)
        if blank:
            entry["blankPages"] = blank
        meta = doc.metadata or {}
        extra = [f"{doc.page_count} pages"]
        if scanned:
            extra.append("Pages with no text layer (read the PNGs): " + compress_ranges(scanned))
        for key, label in (("title", "Title"), ("author", "Author")):
            val = (meta.get(key) or "").strip()
            if val and val.lower() not in ("untitled", "anonymous", "(anonymous)", "unknown"):
                extra.append(f"{label}: {val}")
        return dump_header(ctx, entry, extra) + "\n".join(parts)
    finally:
        doc.close()


_PICS: dict[str, str] = {}      # rId -> media file name, for the document being read


def _w_text(el) -> str:
    """Text of a Word element: every w:t (so insertions and hyperlinks count), tabs, breaks and
    a [picture: name] marker where a picture sits."""
    out = []
    for node in el.iter():
        if node.tag == W + "t" and node.text:
            out.append(node.text)
        elif node.tag == W + "tab":
            out.append("\t")
        elif node.tag in (W + "br", W + "cr"):
            out.append("\n")
        elif node.tag == A + "blip":
            rid = node.get("{%s}embed" % NS["r"])
            if rid in _PICS:
                out.append(f" [picture: {_PICS[rid]}] ")
    return "".join(out)


def _w_block(el, styles: dict, out: list[str]) -> None:
    if el.tag == W + "p":
        text = _w_text(el).strip()
        if not text:
            return
        ps = el.find(f"{W}pPr/{W}pStyle")
        sid = ps.get(W + "val") if ps is not None else ""
        style = (styles.get(sid, sid) or "").lower()
        m = re.match(r"heading\s*(\d)", style)
        if m:
            out.append("#" * min(6, int(m.group(1)) + 1) + " " + text)
        elif style == "title":
            out.append("# " + text)
        elif el.find(f"{W}pPr/{W}numPr") is not None or "list" in style:
            out.append("- " + text)
        else:
            out.append(text)
    elif el.tag == W + "tbl":
        out.append("")
        for tr in el.findall(f"{W}tr"):
            cells = [" ".join(_w_text(p).strip() for p in tc.iter(W + "p")).strip() for tc in tr.findall(f"{W}tc")]
            if any(cells):
                out.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
        out.append("")
    elif el.tag == W + "sdt":
        content = el.find(f"{W}sdtContent")
        for child in (content if content is not None else []):
            _w_block(child, styles, out)


def do_docx(ctx: Ctx, src: Path, base: Path, entry: dict) -> str:
    with zipfile.ZipFile(L(src)) as z:
        names = z.namelist()
        doc = ET.fromstring(z.read("word/document.xml"))
        styles = {}
        if "word/styles.xml" in names:
            for s in ET.fromstring(z.read("word/styles.xml")).findall(f"{W}style"):
                nm = s.find(f"{W}name")
                styles[s.get(W + "styleId")] = nm.get(W + "val") if nm is not None else s.get(W + "styleId")
        _PICS.clear()
        _PICS.update({rid: Path(t).name for rid, (typ, t) in _rels(z, "word/document.xml").items() if typ == "image"})
        body = doc.find(f"{W}body")
        out: list[str] = []
        for el in (body if body is not None else []):
            _w_block(el, styles, out)
        tables = len(doc.findall(f".//{W}tbl"))
        extra = []
        if "docProps/core.xml" in names:
            for el in ET.fromstring(z.read("docProps/core.xml")):
                local = el.tag.split("}")[-1]
                if local in CORE_PROPS and (el.text or "").strip():
                    extra.append(f"{CORE_PROPS[local]}: {el.text.strip()}")
        headers = []
        for n in sorted(x for x in names if re.match(r"word/(header|footer)\d*\.xml$", x)):
            t = _w_text(ET.fromstring(z.read(n))).strip()
            if t and t not in headers:
                headers.append(t)
        comments = []
        if "word/comments.xml" in names:
            for c in ET.fromstring(z.read("word/comments.xml")).findall(f"{W}comment"):
                t = _w_text(c).strip()
                if t:
                    comments.append(f"- [{c.get(W + 'author', 'reviewer')}] {t}")
        for n in names:
            if n.startswith("word/media/"):
                save_media(ctx, entry, Path(str(base) + ".media"), Path(n).name, z.read(n))
    entry["tables"] = tables
    text = "\n".join(out)
    if headers:
        text = "Header and footer text: " + " / ".join(headers) + "\n\n" + text
    if comments:
        text += "\n\n=== Review comments ===\n" + "\n".join(comments)
    extra.append(f"{tables} tables")
    return dump_header(ctx, entry, extra) + text


def _a_block(el, out: list[str]) -> None:
    """Slide text in document order; table rows become one line each."""
    if el.tag == A + "tr":
        cells = [" ".join("".join(t.text or "" for t in p.iter(A + "t")) for p in tc.iter(A + "p")).strip()
                 for tc in el.findall(A + "tc")]
        if any(cells):
            out.append("| " + " | ".join(cells) + " |")
        return
    if el.tag == A + "p":
        t = "".join(x.text or "" for x in el.iter(A + "t")).strip()
        if t:
            out.append(t)
        return
    for child in el:
        _a_block(child, out)


def _rels(z: zipfile.ZipFile, part: str) -> dict:
    d, f = part.rsplit("/", 1)
    rp = f"{d}/_rels/{f}.rels"
    if rp not in z.namelist():
        return {}
    out = {}
    for r in ET.fromstring(z.read(rp)):
        target = r.get("Target", "")
        if r.get("TargetMode") == "External":
            continue
        full = target.lstrip("/") if target.startswith("/") else os.path.normpath(os.path.join(d, target)).replace("\\", "/")
        out[r.get("Id")] = (r.get("Type", "").rsplit("/", 1)[-1], full)
    return out


def do_pptx(ctx: Ctx, src: Path, base: Path, entry: dict) -> str:
    with zipfile.ZipFile(L(src)) as z:
        names = set(z.namelist())
        order: list[str] = []
        if "ppt/presentation.xml" in names:
            rels = _rels(z, "ppt/presentation.xml")
            for sid in ET.fromstring(z.read("ppt/presentation.xml")).iter(PNS + "sldId"):
                rid = sid.get("{%s}id" % NS["r"])
                if rid in rels:
                    order.append(rels[rid][1])
        if not order:
            order = sorted((n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                           key=lambda n: int(re.findall(r"\d+", n)[-1]))
        parts = []
        for i, part in enumerate(order, start=1):
            if part not in names:
                continue
            sx = ET.fromstring(z.read(part))
            out: list[str] = []
            _a_block(sx, out)
            notes: list[str] = []
            for typ, target in _rels(z, part).values():
                if typ == "notesSlide" and target in names:
                    for sp in ET.fromstring(z.read(target)).iter(PNS + "sp"):
                        ph = sp.find(f".//{PNS}ph")
                        if ph is not None and ph.get("type") in ("sldNum", "sldImg", "hdr", "ftr", "dt"):
                            continue
                        _a_block(sp, notes)
            body = "\n".join(out)
            if notes:
                body += "\nSpeaker notes: " + " ".join(notes)
            parts.append(f"=== Slide {i}{' (hidden)' if sx.get('show') == '0' else ''} ===\n{body}\n")
        for n in sorted(names):
            if n.startswith("ppt/media/"):
                save_media(ctx, entry, Path(str(base) + ".media"), Path(n).name, z.read(n))
    entry["pages"] = len(parts)
    return dump_header(ctx, entry, [f"{len(parts)} slides"]) + "\n".join(parts)


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d") if (v.hour, v.minute, v.second) == (0, 0, 0) else v.isoformat(sep=" ")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).replace("\n", " ").replace("|", "/").strip()


def do_xlsx(ctx: Ctx, src: Path, base: Path, entry: dict) -> str:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(read_bytes(src)), read_only=True, data_only=True)
    try:
        parts, sheets = [], []
        for ws in wb.worksheets:
            rows, ncols, truncated = [], 0, False
            for row in ws.iter_rows(values_only=True):
                cells = [_cell(v) for v in row]
                while cells and cells[-1] == "":
                    cells.pop()
                if not cells:
                    continue
                if len(rows) >= MAX_SHEET_ROWS:
                    truncated = True
                    break
                ncols = max(ncols, len(cells))
                rows.append("| " + " | ".join(cells) + " |")
            hidden = getattr(ws, "sheet_state", "visible") != "visible"
            sheets.append({"name": ws.title, "rows": len(rows), "cols": ncols, "hidden": hidden, "truncated": truncated})
            head = f"=== Sheet \"{ws.title}\" ({len(rows)} rows x {ncols} columns{', hidden' if hidden else ''}) ==="
            if truncated:
                head += f"\n(first {MAX_SHEET_ROWS} rows only)"
            parts.append(head + "\n" + "\n".join(rows) + "\n")
    finally:
        wb.close()
    entry["sheets"] = sheets
    entry["pages"] = len(sheets)
    return dump_header(ctx, entry, [f"{len(sheets)} sheets"]) + "\n".join(parts)


def do_odf(ctx: Ctx, src: Path, base: Path, entry: dict) -> str:
    with zipfile.ZipFile(L(src)) as z:
        root = ET.fromstring(z.read("content.xml"))
        for n in z.namelist():
            if n.startswith("Pictures/"):
                save_media(ctx, entry, Path(str(base) + ".media"), Path(n).name, z.read(n))
    out = []
    for el in root.iter():
        local = el.tag.split("}")[-1]
        if local in ("h", "p"):
            t = "".join(el.itertext()).strip()
            if t:
                out.append(("## " if local == "h" else "") + t)
    return dump_header(ctx, entry) + "\n".join(out)


class _HTMLText(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article",
             "header", "footer", "table", "ul", "ol", "blockquote", "pre", "hr", "dt", "dd", "form", "nav"}
    SKIP = {"script", "style", "noscript", "svg", "template"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip = 0
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._in_title = True
        if tag in self.SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in self.BLOCK:
            self.out.append("\n")
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.out.append("#" * int(tag[1]) + " ")
        elif tag == "li":
            self.out.append("- ")
        elif tag in ("td", "th"):
            self.out.append(" | ")
        elif tag == "img":
            alt = dict(attrs).get("alt") or ""
            self.out.append(f"[picture{': ' + alt if alt else ''}]")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if not self.skip and tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.out.append(data)


def html_to_text(raw: str) -> tuple[str, str]:
    p = _HTMLText()
    p.feed(raw)
    p.close()
    text = re.sub(r"[ \t\u00a0]+", " ", "".join(p.out))
    return p.title.strip(), re.sub(r" *\n *", "\n", text)


def read_html_bytes(data: bytes) -> str:
    m = re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", data[:4096], re.I)
    if m:
        try:
            return data.decode(m.group(1).decode("ascii"), errors="replace")
        except LookupError:
            pass
    return decode_text(data)


def do_html(ctx: Ctx, src: Path, base: Path, entry: dict) -> str:
    raw = scrub_data_uris(ctx, entry, base, read_html_bytes(read_bytes(src)))
    title, text = html_to_text(raw)
    return dump_header(ctx, entry, [f"Title: {title}"] if title else None) + text


def do_text(ctx: Ctx, src: Path, base: Path, entry: dict) -> str:
    return dump_header(ctx, entry) + scrub_data_uris(ctx, entry, base, decode_text(read_bytes(src)))


def do_code(ctx: Ctx, src: Path, base: Path, entry: dict) -> str:
    text = decode_text(read_bytes(src))
    entry["lines"] = text.count("\n") + 1
    return dump_header(ctx, entry, [f"{entry['lines']} lines of source code"]) + text


def do_rtf(ctx: Ctx, src: Path, base: Path, entry: dict) -> str:
    raw = decode_text(read_bytes(src))
    raw = re.sub(r"\{\\(?:fonttbl|colortbl|stylesheet|info|listtable|listoverridetable)(?:[^{}]|\{[^{}]*\})*\}", "", raw)
    raw = re.sub(r"\{\\\*[^{}]*\}", "", raw)
    raw = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: bytes([int(m.group(1), 16)]).decode("cp1252", "replace"), raw)
    raw = re.sub(r"\\u(-?\d+)\??", lambda m: chr(int(m.group(1)) % 65536), raw)
    raw = re.sub(r"\\(par|line|row)\b ?", "\n", raw)
    raw = re.sub(r"\\cell\b ?", " | ", raw)
    raw = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", raw)
    return dump_header(ctx, entry) + raw.replace("{", "").replace("}", "")


def do_svg(ctx: Ctx, src: Path, base: Path, entry: dict) -> str | None:
    raw = decode_text(read_bytes(src))
    texts = re.findall(r"<text[^>]*>(.*?)</text>", raw, re.S | re.I)
    text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", t)).strip() for t in texts).strip()
    entry["possibleLogo"] = bool(LOGO_WORDS.search(src.stem))
    if count_chars(text) < 20:
        entry["note"] = "Vector picture with little or no text."
        return None
    return dump_header(ctx, entry, ["Text found in the drawing"]) + text


def do_eml(ctx: Ctx, src: Path, base: Path, entry: dict, depth: int) -> tuple[str, list[dict]]:
    """Headers (addresses reduced to their domain), body, and attachments extracted in turn."""
    from email import policy
    from email.parser import BytesParser
    from email.utils import getaddresses
    msg = BytesParser(policy=policy.default).parsebytes(read_bytes(src))

    def people(h: str) -> str:
        out = []
        for name, addr in getaddresses([str(v) for v in (msg.get_all(h) or [])]):
            domain = addr.split("@", 1)[1] if "@" in addr else ""
            out.append((name or "(no name)") + (f" <...@{domain}>" if domain else ""))
        return ", ".join(out)

    lines = []
    for h in ("Subject", "Date", "From", "To", "Cc"):
        v = str(msg.get(h) or "") if h in ("Subject", "Date") else people(h)
        if v:
            lines.append(f"{h}: {v}")
    body = ""
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is not None:
        try:
            content = part.get_content()
        except Exception:
            content = decode_text(part.get_payload(decode=True) or b"")
        if part.get_content_subtype() == "html":
            content = html_to_text(scrub_data_uris(ctx, entry, base, content))[1]
        body = content
    att_dir = Path(str(base) + ".unpacked")
    saved = []
    for i, att in enumerate(msg.iter_attachments(), start=1):
        data = att.get_payload(decode=True)
        if data is None:
            continue
        fname = att.get_filename() or f"attachment-{i:02d}.{att.get_content_subtype()}"
        saved.append(ctx.write_bytes(att_dir / safe_component(fname), data).name)
    children: list[dict] = []
    if saved:
        lines.append("Attachments: " + ", ".join(saved))
        entry["outputs"].append(ctx.rel(att_dir))
        children = walk_folder(ctx, att_dir, parent=entry, depth=depth + 1)
    return dump_header(ctx, entry) + "\n".join(lines) + "\n\n" + body, children


# --------------------------------------------------------------------------- archives

def tar_exe() -> str | None:
    """bsdtar opens 7z, rar and cab. Windows 10+ ships it as System32/tar.exe; macOS tar is bsdtar."""
    if os.name == "nt":
        p = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "tar.exe"
        if p.is_file():
            return str(p)
    return shutil.which("bsdtar") or shutil.which("tar")


def _copy_tree(ctx: Ctx, tmp: Path, dest: Path, problems: list[str]) -> None:
    """Move a short-path temporary extraction into dest, skipping links and unsafe names."""
    count = 0
    for dirpath, dirnames, filenames in os.walk(tmp, followlinks=False):
        d = Path(dirpath)
        dirnames[:] = [n for n in dirnames if not (d / n).is_symlink() and n != "__MACOSX"]
        for fn in filenames:
            src = d / fn
            if src.is_symlink():
                problems.append(f"Skipped a link inside the archive: {fn}")
                continue
            count += 1
            if count > MAX_ARCHIVE_FILES:
                problems.append(f"Stopped after {MAX_ARCHIVE_FILES} files; unpack the rest by hand.")
                return
            rel_parts = src.relative_to(tmp).parts
            target = ctx.guard(dest.joinpath(*[safe_component(p) for p in rel_parts]))
            os.makedirs(L(target.parent), exist_ok=True)
            shutil.copyfile(str(src), L(target))


def unpack(ctx: Ctx, src: Path, dest: Path, kind: str) -> list[str]:
    """Unpack into dest. Returns plain descriptions of anything that went wrong (empty when fine)."""
    problems: list[str] = []
    ctx.guard(dest)
    if exists(dest):
        shutil.rmtree(L(dest, tree=True), ignore_errors=True)
    ctx.mkdirs(dest)
    name = src.name.lower()
    try:
        if kind == "zip":
            total, encrypted, unsafe = 0, 0, 0
            with zipfile.ZipFile(L(src)) as z:
                infos = [i for i in z.infolist() if not i.is_dir()]
                if len(infos) > MAX_ARCHIVE_FILES:
                    return [f"The archive holds {len(infos)} files, more than {MAX_ARCHIVE_FILES}; unpack it by hand."]
                for info in infos:
                    parts = [p for p in re.split(r"[\\/]+", info.filename) if p not in ("", ".")]
                    if not parts or parts[0] == "__MACOSX" or is_junk(Path(parts[-1])):
                        continue
                    if ".." in parts or re.match(r"^([A-Za-z]:|[\\/])", info.filename):
                        unsafe += 1
                        continue
                    if info.flag_bits & 0x1:
                        encrypted += 1
                        continue
                    total += info.file_size
                    if total > MAX_ARCHIVE_BYTES:
                        problems.append("The archive is larger than 2 GB once unpacked; the rest was skipped.")
                        break
                    target = ctx.guard(dest.joinpath(*[safe_component(p) for p in parts]))
                    try:
                        os.makedirs(L(target.parent), exist_ok=True)
                        with z.open(info) as s, open(L(target), "wb") as d:
                            shutil.copyfileobj(s, d)
                    except (OSError, zipfile.BadZipFile, RuntimeError) as e:
                        problems.append(f"Could not unpack {info.filename} ({getattr(e, 'strerror', None) or e}).")
            if encrypted:
                problems.append(f"{encrypted} file(s) in the archive are password protected. Ask for an unlocked copy.")
            if unsafe:
                problems.append(f"Skipped {unsafe} file(s) whose paths pointed outside the archive.")
            return problems
        if name.endswith(".gz") and not name.endswith(".tar.gz") and not tarfile.is_tarfile(L(src)):
            with gzip.open(L(src), "rb") as s:
                ctx.write_bytes(dest / safe_component(src.stem), s.read())
            return problems
        with tempfile.TemporaryDirectory(prefix="dc-unpack-") as tmp:
            tmp = Path(tmp)
            if tarfile.is_tarfile(L(src)):
                with tarfile.open(L(src)) as t:
                    t.extractall(tmp, filter="data")
            else:
                exe = tar_exe()
                if not exe:
                    return ["No archive tool found to open this file. Ask for a .zip instead."]
                staged = tmp / ("archive" + "".join(src.suffixes[-1:]))
                shutil.copyfile(L(src), str(staged))
                out = tmp / "out"
                out.mkdir()
                r = subprocess.run([exe, "-xf", str(staged), "-C", str(out)], capture_output=True, text=True,
                                   timeout=600)
                if r.returncode != 0:
                    msg = (r.stderr or r.stdout or "").strip().splitlines()
                    return ["Could not unpack the archive. It may be password protected or damaged; "
                            "ask for an unlocked .zip." + (f" ({msg[-1][:160]})" if msg else "")]
                tmp = out
            _copy_tree(ctx, tmp, dest, problems)
        return problems
    except (zipfile.BadZipFile, tarfile.TarError, OSError, subprocess.TimeoutExpired, EOFError) as e:
        return problems + [f"Could not unpack the archive ({type(e).__name__}: {e})."]


# --------------------------------------------------------------------------- the walk

def is_junk(p: Path) -> bool:
    n = p.name
    return (n.lower() in JUNK_NAMES or n.startswith("~$") or n.startswith("._") or n.startswith(".")
            or "__MACOSX" in p.parts)


def is_scaffold_readme(ctx: Ctx, p: Path) -> bool:
    """The README.md the scaffold puts in 00_Inputs ('Drop the customer's files here')."""
    if p.parent != ctx.inputs or p.name.lower() != "readme.md" or file_size(p) > 4000:
        return False
    return bool(re.search(r"drop\b.*\bfiles?\b.*\bhere", decode_text(read_bytes(p)), re.I | re.S))


def list_files(folder: Path, skip_dir: Path | None = None) -> list[Path]:
    """Every real file under folder, sorted, collected BEFORE anything is written beside them."""
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(L(folder, tree=True), followlinks=False):
        d = unL(dirpath)
        dirnames[:] = sorted(n for n in dirnames
                             if not is_link(d / n) and n != "__MACOSX" and not n.startswith(".")
                             and not (skip_dir is not None and Path(os.path.abspath(d / n)) == skip_dir))
        for fn in sorted(filenames):
            p = d / fn
            if not is_link(p) and not is_junk(p):
                found.append(p)
    return found


def walk_folder(ctx: Ctx, folder: Path, parent: dict, depth: int) -> list[dict]:
    """Extract every file in an unpacked archive or an email's attachments folder."""
    entries: list[dict] = []
    if os.path.isdir(L(folder)):
        for p in list_files(folder):
            entries.extend(process(ctx, p, parent, depth, container=folder))
    return entries


def label_for(ctx: Ctx, p: Path, parent: dict | None, container: Path | None) -> str:
    """Human label: path inside 00_Inputs, or 'bundle.zip > inner/path.pdf' for contents."""
    if parent is None:
        return Path(os.path.abspath(p)).relative_to(ctx.inputs).as_posix()
    try:
        inner = Path(os.path.abspath(p)).relative_to(Path(os.path.abspath(container))).as_posix()
    except (ValueError, TypeError):
        inner = p.name
    return f"{parent['label']} > {inner}"


def out_base(ctx: Ctx, p: Path, parent: dict | None) -> Path:
    """Where X.txt, X.pages/, X.media/ and X.unpacked/ go for this file."""
    if parent is None:
        return ctx.out / Path(os.path.abspath(p)).relative_to(ctx.inputs)
    return Path(os.path.abspath(p))     # contents already live inside _extracted: outputs go beside them


def process(ctx: Ctx, src: Path, parent: dict | None, depth: int, container: Path | None = None) -> list[dict]:
    """Extract one file. Returns its manifest entry followed by any children (archive or email contents)."""
    kind = kind_of(src)
    entry: dict = {
        "file": ctx.rel(src),
        "label": label_for(ctx, src, parent, container),
        "kind": kind,
        "bytes": file_size(src),
        "sha1": sha1_of(src),
        "pages": None,
        "chars": 0,
        "scanned": False,
        "outputs": [],
        "parent": parent["file"] if parent else None,
        "depth": depth,
        "extractor": EXTRACTOR_VERSION,
        "extractedAt": dcstate.now_iso(),
    }
    if kind == "empty" or entry["bytes"] == 0:
        entry["kind"] = "empty"
        entry["note"] = "Empty file (0 bytes): nothing to read."
        entry["toRead"], entry["small"], entry["digestWords"] = False, False, 0
        return [entry]
    base = out_base(ctx, src, parent)
    children: list[dict] = []
    text: str | None = None
    try:
        if kind == "pdf":
            text = do_pdf(ctx, src, base, entry)
        elif kind == "docx":
            text = do_docx(ctx, src, base, entry)
        elif kind == "pptx":
            text = do_pptx(ctx, src, base, entry)
        elif kind == "xlsx":
            text = do_xlsx(ctx, src, base, entry)
        elif kind == "odf":
            text = do_odf(ctx, src, base, entry)
        elif kind == "html":
            text = do_html(ctx, src, base, entry)
        elif kind == "text":
            text = do_text(ctx, src, base, entry)
        elif kind == "code":
            if parent is None:
                text = do_code(ctx, src, base, entry)
            else:   # source inside an archive is already plain text in _extracted: no copy
                entry["lines"] = decode_text(read_bytes(src)).count("\n") + 1
                entry["chars"] = entry["bytes"]
        elif kind == "rtf":
            text = do_rtf(ctx, src, base, entry)
        elif kind == "svg":
            text = do_svg(ctx, src, base, entry)
        elif kind == "eml":
            text, children = do_eml(ctx, src, base, entry, depth)
        elif kind in ("zip", "archive"):
            if depth >= MAX_DEPTH:
                entry["note"] = "Archive nested too deeply; not unpacked."
            else:
                dest = Path(str(base) + ".unpacked")
                problems = unpack(ctx, src, dest, kind)
                entry["outputs"].append(ctx.rel(dest))
                asks = [x for x in problems if not x.startswith("Skipped")]
                notes = [x for x in problems if x.startswith("Skipped")]
                if asks:
                    entry["ask"] = " ".join(asks)
                if notes:
                    entry["note"] = " ".join(notes)
                children = walk_folder(ctx, dest, parent=entry, depth=depth + 1)
                entry["members"] = sum(1 for c in children if c.get("parent") == entry["file"])
                code = sum(1 for c in children if c["kind"] == "code")
                if code:
                    entry["codeFiles"] = code
        elif kind == "image":
            entry.update(image_info(p=src))
            if entry.get("possibleLogo"):
                entry["note"] = "Possible logo. Never use the customer's logo in anything we make."
        elif kind in ("audio", "video"):
            sibling = [s for s in src.parent.glob(src.stem + ".*")
                       if s != src and s.suffix.lower() in (".txt", ".vtt", ".srt", ".docx", ".pdf", ".md")]
            if sibling:
                entry["note"] = f"Recording, not transcribed. A transcript or notes file sits beside it: {sibling[0].name}."
            else:
                entry["ask"] = ("Recording, not transcribed. Ask for the meeting transcript or notes "
                                "(Teams, Zoom and Google Meet can all export one).")
        elif kind == "unsupported":
            entry["ask"] = ASK_FOR.get(src.suffix.lower(), "This file type cannot be read here. Ask for a PDF copy.")
        else:
            entry["note"] = "Unknown file type; not read. Ask what it is if it matters."
    except Exception as e:      # one bad file must not stop the run
        entry["error"] = f"{type(e).__name__}: {e}"[:300]
        entry["ask"] = entry.get("ask") or "Could not read this file. Ask for a PDF copy."
        text = None
    if text is not None:
        text = tidy(text)
        dump = Path(str(base) + ".txt")
        if parent is not None and exists(dump):
            dump = Path(str(base) + ".dc.txt")      # an archive already held a file with that name
        ctx.write_text(dump, text)
        entry["outputs"].insert(0, ctx.rel(dump))
        body = text.split("\n\n", 1)[1] if "\n\n" in text else text
        entry["chars"] = count_chars("\n".join(x for x in body.splitlines() if not x.startswith("=== ")))
        entry["lines"] = entry.get("lines") or text.count("\n") + 1
    if entry.get("media"):
        entry["outputs"].append(ctx.rel(Path(str(base) + ".media")))
    scanned_n = len(entry.get("scannedPages") or [])
    readable = kind in READABLE or (kind == "code" and parent is None)
    # toRead: there is text (or a page picture) for a digester to read. small: batch it with others.
    entry["toRead"] = bool(readable and not entry.get("error") and (entry["chars"] > 0 or scanned_n))
    entry["small"] = bool(entry["toRead"] and not scanned_n and entry["chars"] < SMALL_CHARS)
    entry["digestWords"] = digest_words(entry["chars"], scanned_n) if entry["toRead"] else 0
    return [entry] + children


# --------------------------------------------------------------------------- delta run

def outputs_exist(ctx: Ctx, e: dict) -> bool:
    return exists(ctx.root / e["file"]) and all(exists(ctx.root / o) for o in e.get("outputs", []))


def descendants(entries: list[dict], top: str) -> list[dict]:
    """Entries whose parent chain reaches `top`."""
    by_parent: dict[str, list[dict]] = {}
    for e in entries:
        if e.get("parent"):
            by_parent.setdefault(e["parent"], []).append(e)
    out, stack = [], [top]
    while stack:
        for c in by_parent.get(stack.pop(), []):
            out.append(c)
            stack.append(c["file"])
    return out


def remove_outputs(ctx: Ctx, entries: list[dict]) -> None:
    for e in entries:
        for o in e.get("outputs", []):
            ctx.remove(o)
        for m in e.get("media") or []:
            ctx.remove(m["file"])


def run(root: Path, force: bool = False) -> dict:
    ctx = Ctx(root)
    if not os.path.isdir(L(ctx.inputs)):
        raise SystemExit(f"No 00_Inputs folder in {ctx.root}.")
    ctx.mkdirs(ctx.out)
    manifest_path = ctx.out / "manifest.json"
    prev: dict = {}
    if exists(manifest_path):
        try:
            prev = json.loads(read_bytes(manifest_path).decode("utf-8"))
        except (ValueError, OSError):
            prev = {}
    prev_entries = prev.get("files", []) if prev.get("schema") == MANIFEST_SCHEMA else []
    prev_top = {e["file"]: e for e in prev_entries if not e.get("parent")}

    entries: list[dict] = []
    ignored: list[str] = []
    tops: list[Path] = []
    for p in list_files(ctx.inputs, skip_dir=ctx.out):
        if is_scaffold_readme(ctx, p):
            ignored.append(ctx.rel(p))
        else:
            tops.append(p)

    seen: set[str] = set()
    for p in tops:
        rel = ctx.rel(p)
        seen.add(rel)
        old = prev_top.get(rel)
        kids = descendants(prev_entries, rel) if old else []
        if (not force and old and old.get("sha1") == sha1_of(p) and old.get("extractor") == EXTRACTOR_VERSION
                and all(outputs_exist(ctx, e) for e in [old] + kids)):
            for e in [old] + kids:
                e["status"] = "unchanged"
            entries.extend([old] + kids)
            continue
        if old:
            remove_outputs(ctx, [old] + kids)
        for e in process(ctx, p, None, 0):
            e["status"] = "changed" if old else "new"
            entries.append(e)

    removed = []
    for rel, old in prev_top.items():
        if rel not in seen:
            remove_outputs(ctx, [old] + descendants(prev_entries, rel))
            removed.append(rel)

    manifest = {
        "schema": MANIFEST_SCHEMA,
        "generatedAt": dcstate.now_iso(),
        "inputs": "00_Inputs",
        "extractor": EXTRACTOR_VERSION,
        "summary": summarise(entries, removed),
        "removed": removed,
        "ignored": ignored,
        "files": entries,
    }
    tmp = manifest_path.with_suffix(".json.tmp")
    ctx.write_text(tmp, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    os.replace(L(tmp), L(manifest_path))
    if os.path.isdir(L(ctx.root / dcstate.STATE_DIR)):
        c = manifest["summary"]["counts"]
        dcstate.log(ctx.root, f"extract_inputs: {c['files']} files ({c['new']} new, {c['changed']} changed, "
                              f"{c['unchanged']} unchanged, {len(removed)} removed)")
    return manifest


def summarise(entries: list[dict], removed: list[str]) -> dict:
    top = [e for e in entries if not e.get("parent")]
    counts = {"files": len(top), "all": len(entries),
              "new": sum(e["status"] == "new" for e in top),
              "changed": sum(e["status"] == "changed" for e in top),
              "unchanged": sum(e["status"] == "unchanged" for e in top),
              "removed": len(removed)}
    by_kind: dict[str, int] = {}
    for e in entries:
        by_kind[e["kind"]] = by_kind.get(e["kind"], 0) + 1
    shots = [{"file": e["file"], "label": e["label"], "width": e.get("width"), "height": e.get("height")}
             for e in entries if e["kind"] == "image" and e.get("likelyScreenshot")]
    for e in entries:
        for m in e.get("media") or []:
            if m.get("likelyScreenshot"):
                shots.append({"file": m["file"], "label": f"{e['label']} > {Path(m['file']).name}",
                              "width": m.get("width"), "height": m.get("height")})
    logos = [e["label"] for e in entries if e.get("possibleLogo")]
    logos += [f"{e['label']} > {Path(m['file']).name}" for e in entries for m in (e.get("media") or [])
              if m.get("possibleLogo")]
    return {
        "counts": counts,
        "byKind": by_kind,
        "toRead": sum(1 for e in entries if e.get("toRead")),
        "toDigest": [{"file": e["file"], "label": e["label"], "kind": e["kind"], "chars": e["chars"],
                      "pages": e.get("pages"), "words": e["digestWords"], "small": e["small"],
                      "status": e["status"]}
                     for e in entries if e.get("toRead") and e["status"] in ("new", "changed")],
        "scanned": [{"file": e["file"], "label": e["label"], "pages": e.get("scannedPages")}
                    for e in entries if e.get("scanned")],
        "screenshots": shots,
        "logos": logos,
        "askFor": [{"label": e["label"], "ask": e["ask"]} for e in entries if e.get("ask")],
        "notes": [{"label": e["label"], "note": e["note"]} for e in entries if e.get("note")],
        "errors": [{"label": e["label"], "error": e["error"]} for e in entries if e.get("error")],
        "codeFiles": sum(1 for e in entries if e["kind"] == "code"),
    }


def print_plain(m: dict) -> None:
    s = m["summary"]
    c = s["counts"]
    print(f"Inputs: {c['files']} files ({c['new']} new, {c['changed']} changed, {c['unchanged']} unchanged, "
          f"{c['removed']} removed); {c['all']} including archive and email contents.")
    if not c["files"]:
        print("No input files yet: 00_Inputs holds nothing but its README.")
        return
    print("Kinds: " + ", ".join(f"{k} {v}" for k, v in sorted(s["byKind"].items())))
    if s["toDigest"]:
        print("To digest (new or changed, with enough text):")
        for t in s["toDigest"]:
            unit = {"pptx": "slides", "xlsx": "sheets"}.get(t["kind"], "pages")
            pages = f", {t['pages']} {unit}" if t.get("pages") else ""
            small = ", small: batch it" if t.get("small") else ""
            print(f"  - {t['label']} [{t['kind']}{pages}, {t['chars']:,} chars, cap {t['words']} words{small}]")
    else:
        print("To digest: nothing new or changed.")
    if s["scanned"]:
        print("Read visually (pages with no text layer):")
        for t in s["scanned"]:
            print(f"  - {t['label']}: pages {compress_ranges(t['pages'] or [])}")
    if s["screenshots"]:
        print("Likely legacy screenshots:")
        for t in s["screenshots"][:40]:
            print(f"  - {t['label']} ({t['width']}x{t['height']})")
    if s["logos"]:
        print("Possible logos (never use): " + "; ".join(s["logos"][:20]))
    if s["codeFiles"]:
        print(f"Source code files: {s['codeFiles']} (digest them as one batch per archive).")
    if s["askFor"]:
        print("Ask the salesperson for:")
        for t in s["askFor"]:
            print(f"  - {t['label']}: {t['ask']}")
    if s["notes"]:
        print("Notes:")
        for t in s["notes"][:40]:
            print(f"  - {t['label']}: {t['note']}")
    if s["errors"]:
        print("Errors:")
        for t in s["errors"]:
            print(f"  - {t['label']}: {t['error']}")
    if m["removed"]:
        print("Removed since last run (their extracted copies were cleared): " + "; ".join(m["removed"]))
    print("Manifest: 00_Inputs/_extracted/manifest.json")


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description="Extract 00_Inputs into 00_Inputs/_extracted (delta by sha1).")
    ap.add_argument("--project", help="project root (default: the Demo Builder project around the current folder)")
    ap.add_argument("--force", action="store_true", help="re-extract every file, ignoring the previous manifest")
    ap.add_argument("--json", action="store_true", help="print the summary as JSON instead of plain lines")
    a = ap.parse_args(argv)
    root = Path(a.project) if a.project else dcstate.require_root()
    m = run(root, force=a.force)
    if a.json:
        print(json.dumps({"summary": m["summary"], "removed": m["removed"], "ignored": m["ignored"]},
                         indent=2, ensure_ascii=False))
    else:
        print_plain(m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
