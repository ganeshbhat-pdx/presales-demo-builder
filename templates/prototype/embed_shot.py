"""Embed a real legacy screenshot in the prototype (for the opening's before / after).

    python _tools/prototype/embed_shot.py "00_Inputs/_extracted/screens/Home.png" --id legacy-home
    python _tools/prototype/embed_shot.py --list
    python _tools/prototype/embed_shot.py --remove legacy-home

The image is resized to at most --max-width pixels wide (default 1600), saved as JPEG
(quality 84) or PNG, whichever is smaller, and stored as a data: URL in the <script id="dc-legacy"> JSON slot, so the
prototype stays one offline file. Then set DATA.opening.legacy.shot to the same id.
The starter's sample image is removed the first time a real one goes in. The write goes
through splice.py, so it is snapshotted and checked like every other change.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import splice  # noqa: E402

SLOT_TAG = '<script id="dc-legacy" type="application/json">'


def slot_span(text: str) -> tuple[int, int]:
    """Start and end of the slot's content. Tag text inside an HTML comment is ignored,
    so a comment that mentions the slot can never be mistaken for it."""
    comments = [(m.start(), m.end()) for m in re.finditer(r"<!--.*?-->", text, re.S)]
    starts = [m.start() for m in re.finditer(re.escape(SLOT_TAG), text)
              if not any(a <= m.start() < b for a, b in comments)]
    if len(starts) != 1:
        raise splice.SpliceError(f"the dc-legacy JSON slot was found {len(starts)} time(s); it must appear exactly once")
    a = starts[0] + len(SLOT_TAG)
    b = text.find("</script>", a)
    if b < 0:
        raise splice.SpliceError("the dc-legacy slot has no closing </script>")
    return a, b


def read_slot(text: str) -> list:
    a, b = slot_span(text)
    try:
        data = json.loads(text[a:b].strip() or "[]")
    except ValueError as e:
        raise splice.SpliceError(f"the legacy slot is not valid JSON: {e}")
    return data if isinstance(data, list) else []


def write_slot(text: str, shots: list) -> str:
    a, b = slot_span(text)
    body = json.dumps(shots, ensure_ascii=True, separators=(",", ":"))
    return text[:a] + body + text[b:]


def encode(image: Path, max_width: int, quality: int) -> tuple[str, int, int]:
    """Smaller of JPEG and PNG: screenshots of flat UI are often smaller and sharper as PNG."""
    from PIL import Image
    im = Image.open(image)
    im = im.convert("RGB")
    if im.width > max_width:
        im = im.resize((max_width, round(im.height * max_width / im.width)), Image.LANCZOS)
    jpg, png = io.BytesIO(), io.BytesIO()
    im.save(jpg, "JPEG", quality=quality, optimize=True, progressive=True)
    im.save(png, "PNG", optimize=True)
    kind, buf = ("png", png) if png.tell() < jpg.tell() else ("jpeg", jpg)
    return f"data:image/{kind};base64," + base64.b64encode(buf.getvalue()).decode("ascii"), im.width, im.height


def masked_or_refuse(root: Path, img: Path) -> Path:
    """A customer screenshot from 00_Inputs goes in only once it has been checked for real names:
    the masked copy when names were found, the original when it was cleared (qa/mask_names.py)."""
    try:
        r = img.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return img
    if not r.startswith("00_Inputs/"):
        return img
    rec_p = root / ".demo-builder" / "private" / "name-masks.json"
    try:
        files = json.loads(rec_p.read_text(encoding="utf-8")).get("files", {}) if rec_p.is_file() else {}
    except ValueError:
        files = {}
    e = files.get(r)
    if e is None:
        raise splice.SpliceError(f"{r} has not been checked for real names yet: look at it, then run "
                                 "python _tools/qa/mask_names.py clear (no names) or flag, box and apply")
    if e.get("clear"):
        return img
    sys.path.insert(0, str(HERE.parent / "qa"))
    import mask_names  # noqa: E402
    out = mask_names.masked_path(root, r)
    if not out.is_file():
        raise splice.SpliceError(f"{r} shows real names and has no masked copy yet: "
                                 "python _tools/qa/mask_names.py box ... then apply")
    print(f"Using the masked copy: {out.name}")
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Embed a legacy screenshot in the prototype.")
    ap.add_argument("image", nargs="?", help="PNG or JPG of the customer's current system")
    ap.add_argument("--id", help="name for this screenshot, e.g. legacy-home")
    ap.add_argument("--label", default="", help="short description kept with the image")
    ap.add_argument("--max-width", type=int, default=1600)
    ap.add_argument("--quality", type=int, default=84)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--remove", metavar="ID")
    ap.add_argument("--project")
    ap.add_argument("--file")
    a = ap.parse_args()
    try:
        root = splice.project_root(a.project)
        proto = splice.prototype_path(root, a.file)
        text = splice.read(proto)
        shots = read_slot(text)
        if a.list:
            if not shots:
                print("No legacy screenshots embedded.")
            for s in shots:
                print(f"  {s.get('id')}: {s.get('w')} x {s.get('h')} px, {len(s.get('src', '')) // 1024} KB"
                      f"{'  (starter sample)' if s.get('sample') else ''}")
            return 0
        if a.remove:
            left = [s for s in shots if s.get("id") != a.remove]
            if len(left) == len(shots):
                raise splice.SpliceError(f"no screenshot called {a.remove}")
            return 0 if splice.commit(root, proto, write_slot(text, left), f"remove-shot-{a.remove}") else 1
        if not a.image or not a.id:
            ap.print_help()
            return 2
        img = Path(a.image)
        img = img if img.is_absolute() else root / img
        if not img.is_file():
            raise splice.SpliceError(f"image not found: {a.image}")
        img = masked_or_refuse(root, img)
        src, w, h = encode(img, a.max_width, a.quality)
        entry = {"id": a.id, "src": src, "w": w, "h": h, "label": a.label}
        shots = [s for s in shots if s.get("id") != a.id and not s.get("sample")] + [entry]
        print(f"Encoded {img.name}: {w} x {h} px, {len(src) // 1024} KB in the file")
        ok = splice.commit(root, proto, write_slot(text, shots), f"shot-{a.id}")
        if ok:
            print(f'Now set DATA.opening.legacy.shot to "{a.id}" if it is not already.')
        return 0 if ok else 1
    except splice.SpliceError as e:
        print(f"Not changed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
