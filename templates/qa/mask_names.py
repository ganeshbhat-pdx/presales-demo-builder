"""Hide real people's names in the customer's screenshots before any of them is shown.

Customer screenshots often carry real staff names (a signed-in user, an "assigned to" column, an
audit trail). Those names must never reach a deliverable, so every screenshot that shows one is
masked first, and only the masked copy is ever used.

  python _tools/qa/mask_names.py flag "00_Inputs/_extracted/screens/Jobs.png" --where "Assigned to column"
  python _tools/qa/mask_names.py clear "00_Inputs/_extracted/screens/Home.png"      no names on it (checked)
  python _tools/qa/mask_names.py grid  "00_Inputs/_extracted/screens/Jobs.png"      a copy with a labelled
                                                                                   10 x 10 grid, to read boxes from
  python _tools/qa/mask_names.py box   "00_Inputs/_extracted/screens/Jobs.png" 0.62,0.18,0.80,0.94 [more boxes]
  python _tools/qa/mask_names.py apply                                             write every masked copy
  python _tools/qa/mask_names.py status [--json]                                   what is flagged, boxed, masked
  python _tools/qa/mask_names.py check                                             exit 1 while a flagged screenshot
                                                                                   has no masked copy, or a deliverable
                                                                                   source still points at an original
  python _tools/qa/mask_names.py masked "00_Inputs/.../Jobs.png"                   print the path to use instead

Boxes are fractions of the picture's width and height (left, top, right, bottom), so they hold
at any size. Each box is padded a little and then pixelated and blurred until nothing in it can
be read back. Masked copies go to .demo-builder/masked/ (never into 00_Inputs, which stays as the
customer sent it). The record is .demo-builder/private/name-masks.json (private: it names files,
never people).

After `apply`, always look at every masked copy yourself: a name that slipped past a box means
another `box` and `apply`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

RECORD = Path(dcstate.STATE_DIR) / "private" / "name-masks.json"
OUT_DIR = Path(dcstate.STATE_DIR) / "masked"
GRID_DIR = Path(dcstate.STATE_DIR) / "masked" / "grids"
PAD = 0.006            # padding round each box, as a fraction of the picture
BLOCK = 14             # pixelation block, in pixels at the original size
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}


def rel(root: Path, p: str | Path) -> str:
    q = Path(p)
    if q.is_absolute():
        try:
            q = q.resolve().relative_to(root)
        except ValueError:
            pass
    return q.as_posix()


def load(root: Path) -> dict:
    p = root / RECORD
    try:
        data = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except (OSError, ValueError):
        data = {}
    data.setdefault("files", {})
    return data


def save(root: Path, data: dict) -> None:
    p = root / RECORD
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def masked_path(root: Path, src: str) -> Path:
    tag = hashlib.sha1(src.encode("utf-8")).hexdigest()[:6]
    return root / OUT_DIR / f"{Path(src).stem}-masked-{tag}.png"


def parse_box(text: str) -> list[float]:
    try:
        vals = [float(v) for v in text.replace(" ", "").split(",")]
    except ValueError:
        raise SystemExit(f"A box is four numbers: left,top,right,bottom (got '{text}').")
    if len(vals) != 4 or not all(0 <= v <= 1 for v in vals) or vals[0] >= vals[2] or vals[1] >= vals[3]:
        raise SystemExit(f"A box is four fractions from 0 to 1, left < right and top < bottom (got '{text}').")
    return vals


def apply_one(root: Path, src: str, boxes: list[list[float]]) -> Path:
    from PIL import Image, ImageFilter
    im = Image.open(root / src).convert("RGB")
    w, h = im.size
    for l, t, r, b in boxes:
        x0, y0 = max(0, int((l - PAD) * w)), max(0, int((t - PAD) * h))
        x1, y1 = min(w, int((r + PAD) * w) + 1), min(h, int((b + PAD) * h) + 1)
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        region = im.crop((x0, y0, x1, y1))
        small = region.resize((max(1, (x1 - x0) // BLOCK), max(1, (y1 - y0) // BLOCK)), Image.BILINEAR)
        region = small.resize(region.size, Image.NEAREST).filter(ImageFilter.GaussianBlur(BLOCK / 2))
        im.paste(region, (x0, y0))
    out = masked_path(root, src)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "PNG", optimize=True)
    return out


def grid(root: Path, src: str) -> Path:
    from PIL import Image, ImageDraw
    im = Image.open(root / src).convert("RGB")
    w, h = im.size
    d = ImageDraw.Draw(im)
    for i in range(1, 10):
        x, y = int(w * i / 10), int(h * i / 10)
        d.line([(x, 0), (x, h)], fill=(255, 0, 140), width=max(1, w // 900))
        d.line([(0, y), (w, y)], fill=(255, 0, 140), width=max(1, h // 900))
        d.text((x + 3, 3), f"{i / 10:.1f}", fill=(255, 0, 140))
        d.text((3, y + 3), f"{i / 10:.1f}", fill=(255, 0, 140))
    out = root / GRID_DIR / f"{Path(src).stem}-grid.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "PNG")
    return out


def sources_pointing_at(root: Path, originals: set[str]) -> list[str]:
    """Deliverable sources that still name an original (unmasked) screenshot."""
    hits = []
    figs = root / "05_BRD" / "figures.json"
    brd = root / "05_BRD" / "brd.json"
    for f in (figs, brd):
        if f.is_file():
            text = f.read_text(encoding="utf-8", errors="replace")
            for o in originals:
                if o in text:
                    hits.append(f"{f.relative_to(root).as_posix()} uses {o}")
    return hits


def status(root: Path) -> dict:
    data = load(root)
    rows = []
    for src, e in sorted(data["files"].items()):
        out = masked_path(root, src)
        state = "clear" if e.get("clear") else (
            "needs boxes" if not e.get("boxes") else
            "masked" if out.is_file() and out.stat().st_mtime >= e.get("boxedAt", 0) else "needs apply")
        rows.append({"file": src, "state": state, "where": e.get("where", ""), "boxes": len(e.get("boxes") or []),
                     "masked": out.relative_to(root).as_posix() if out.is_file() else None})
    return {"files": rows}


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Mask real names in customer screenshots.")
    ap.add_argument("command", choices=["flag", "clear", "grid", "box", "apply", "status", "check", "masked"])
    ap.add_argument("file", nargs="?")
    ap.add_argument("boxes", nargs="*")
    ap.add_argument("--where", default="", help="flag: where on the screen the names are (no names here)")
    ap.add_argument("--project")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    data = load(root)

    if a.command in ("flag", "clear", "grid", "box", "masked"):
        if not a.file:
            ap.error(f"{a.command} needs the screenshot's path")
        src = rel(root, a.file)
        if a.command != "masked" and not (root / src).is_file():
            raise SystemExit(f"No such file: {src}")
        e = data["files"].setdefault(src, {}) if a.command != "masked" else data["files"].get(src, {})
        if a.command == "flag":
            e.pop("clear", None)
            e["where"] = " ".join(a.where.split())[:160]
            save(root, data)
            print(f"Flagged: {src}. Next: grid, then box, then apply.")
        elif a.command == "clear":
            e.clear()
            e["clear"] = True
            save(root, data)
            print(f"Recorded as checked, no names: {src}")
        elif a.command == "grid":
            print(grid(root, src).relative_to(root).as_posix())
        elif a.command == "box":
            if not a.boxes:
                ap.error("box needs at least one left,top,right,bottom")
            e.pop("clear", None)
            e.setdefault("boxes", []).extend(parse_box(b) for b in a.boxes)
            import time
            e["boxedAt"] = time.time()
            save(root, data)
            print(f"{len(e['boxes'])} box(es) on {src}. Run apply, then look at the masked copy.")
        else:   # masked
            if e.get("clear") or not e:
                print(src)
            else:
                out = masked_path(root, src)
                if not out.is_file():
                    print(f"NOT MASKED YET: {src}", file=sys.stderr)
                    return 1
                print(out.relative_to(root).as_posix())
        return 0

    if a.command == "apply":
        n = 0
        for src, e in data["files"].items():
            if e.get("boxes") and (root / src).is_file():
                out = apply_one(root, src, e["boxes"])
                print(f"masked: {out.relative_to(root).as_posix()}")
                n += 1
        print(f"{n} screenshot(s) masked. Look at each one before it is used.")
        return 0

    st = status(root)
    if a.command == "status":
        if a.json:
            print(json.dumps(st, indent=2, ensure_ascii=False))
        else:
            for r in st["files"]:
                print(f"{r['state']:<12} {r['file']}" + (f"  ({r['where']})" if r["where"] else ""))
            if not st["files"]:
                print("No screenshots flagged or cleared yet.")
        return 0

    # check
    bad = [r for r in st["files"] if r["state"] in ("needs boxes", "needs apply")]
    originals = {r["file"] for r in st["files"] if r["state"] != "clear"}
    pointing = sources_pointing_at(root, originals)
    for r in bad:
        print(f"FAIL  {r['file']}: {r['state']}")
    for p in pointing:
        print(f"FAIL  {p}: use the masked copy (mask_names.py masked <file>)")
    print("Result: " + ("PASS" if not bad and not pointing else "FAIL"))
    return 0 if not bad and not pointing else 1


if __name__ == "__main__":
    sys.exit(main())
