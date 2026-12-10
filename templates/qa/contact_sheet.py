"""Labelled contact sheets: screenshots in a grid, 6 per sheet, for Claude to read.

  python _tools/qa/contact_sheet.py 03_Prototype/qa/matrix/1366x768
  python _tools/qa/contact_sheet.py a.png b.png c.png --out 03_Prototype/qa/sheets --prefix review
  python _tools/qa/contact_sheet.py 05_BRD/qa --per 6 --cols 3 --labels 03_Prototype/qa/hashes.json

Each tile carries its file name (and the deep link when --labels maps ids to hashes),
so a defect seen on a sheet can be traced back to one page. Sheets are JPEG,
about 2000 px wide: small enough to read in one go, sharp enough to spot clipping.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}


def _font(size: int):
    from PIL import ImageFont
    for name in ("arial.ttf", "Arial.ttf", "segoeui.ttf", "DejaVuSans.ttf", "Helvetica.ttc",
                 "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _fit(text: str, font, width: int, draw) -> str:
    if draw.textlength(text, font=font) <= width:
        return text
    while text and draw.textlength(text + "...", font=font) > width:
        text = text[:-1]
    return text + "..."


def make_sheets(images: list[Path], out_dir: Path, prefix: str = "sheet", per: int = 6, cols: int = 3,
                tile_w: int = 640, labels: dict | None = None, title: str | None = None,
                quality: int = 80) -> list[Path]:
    """Write <out_dir>/<prefix>-NN.jpg sheets; returns their paths."""
    from PIL import Image, ImageDraw
    images = [Path(p) for p in images if Path(p).suffix.lower() in IMAGE_EXT and Path(p).is_file()]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob(f"{prefix}-*.jpg"):
        old.unlink()
    if not images:
        return []
    labels = labels or {}
    pad, label_h, head_h = 12, 52, 40 if title else 0
    f_label, f_small, f_head = _font(20), _font(16), _font(24)
    sheets = []
    groups = [images[i:i + per] for i in range(0, len(images), per)]
    for gi, group in enumerate(groups, 1):
        ims = []
        for p in group:
            with Image.open(p) as im:
                ims.append(im.convert("RGB"))
        ratio = max(im.height / im.width for im in ims)
        tile_h = min(int(tile_w * ratio), int(tile_w * 2.4))
        rows = (len(ims) + cols - 1) // cols
        ncols = min(cols, len(ims))
        W = pad + ncols * (tile_w + pad)
        H = head_h + pad + rows * (label_h + tile_h + pad)
        sheet = Image.new("RGB", (W, H), (236, 239, 243))
        d = ImageDraw.Draw(sheet)
        if title:
            d.text((pad, 8), f"{title}  (sheet {gi} of {len(groups)})", fill=(20, 28, 40), font=f_head)
        for k, (p, im) in enumerate(zip(group, ims)):
            r, c = divmod(k, cols)
            x = pad + c * (tile_w + pad)
            y = head_h + pad + r * (label_h + tile_h + pad)
            d.rectangle([x, y, x + tile_w, y + label_h - 2], fill=(20, 28, 40))
            d.text((x + 8, y + 3), _fit(f"{gi}.{k + 1}  {p.stem}", f_label, tile_w - 16, d), fill=(255, 255, 255), font=f_label)
            sub = labels.get(p.stem) or f"{im.width}x{im.height}"
            d.text((x + 8, y + 28), _fit(str(sub), f_small, tile_w - 16, d), fill=(190, 200, 212), font=f_small)
            scale = min(tile_w / im.width, tile_h / im.height)
            t = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)
            ty = y + label_h
            sheet.paste(t, (x, ty))
            d.rectangle([x - 1, ty - 1, x + t.width, ty + t.height], outline=(150, 160, 172))
        out = out_dir / f"{prefix}-{gi:02d}.jpg"
        sheet.save(out, "JPEG", quality=quality, optimize=True)
        sheets.append(out)
    return sheets


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Labelled contact sheets from screenshots.")
    ap.add_argument("inputs", nargs="+", help="image files and/or folders")
    ap.add_argument("--out", help="output folder (default: <first folder>/../sheets)")
    ap.add_argument("--prefix", help="sheet file prefix (default: the folder name)")
    ap.add_argument("--per", type=int, default=6)
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--tile", type=int, default=640, help="tile width in px")
    ap.add_argument("--labels", help="JSON file: list of {id, hash} or {id: label}")
    ap.add_argument("--title", help="heading printed on each sheet")
    args = ap.parse_args(argv)
    files: list[Path] = []
    first_dir = None
    for i in args.inputs:
        p = Path(i)
        if p.is_dir():
            first_dir = first_dir or p
            files += sorted(x for x in p.iterdir() if x.suffix.lower() in IMAGE_EXT)
        elif p.is_file():
            files.append(p)
        else:
            print(f"skipped (not found): {p}")
    labels = {}
    if args.labels:
        raw = json.loads(Path(args.labels).read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            labels = {str(k): str(v) for k, v in raw.items()}
        else:
            labels = {str(x.get("id")): str(x.get("hash", "")) for x in raw if isinstance(x, dict)}
    base = first_dir or (files[0].parent if files else Path("."))
    out = Path(args.out) if args.out else base.parent / "sheets"
    prefix = args.prefix or base.name or "sheet"
    sheets = make_sheets(files, out, prefix=prefix, per=args.per, cols=args.cols, tile_w=args.tile,
                         labels=labels, title=args.title or prefix)
    for s in sheets:
        print(s)
    print(f"{len(files)} image(s) on {len(sheets)} sheet(s)")
    return 0 if sheets else 1


if __name__ == "__main__":
    sys.exit(main())
