"""Make a review copy of an HTML artefact with the feedback overlay in it (docs/DESIGN.md 17.2).

  python _tools/refine/make_review.py --artefact prototype            the demo app
  python _tools/refine/make_review.py --artefact expert               the Instant Expert pack
  python _tools/refine/make_review.py --artefact blueprint            the Solution Blueprint
  python _tools/refine/make_review.py --artefact runsheet             the presenter run-sheet
  python _tools/refine/make_review.py --artefact studio               the Demo Studio page
  python _tools/refine/make_review.py --artefact "<path to .html>"    any other HTML page in the project
  options: --project <root>  --hash "board?role=x" (a screen; "#jargon" for a section)  --stage <id>  --json
  python _tools/refine/make_review.py --check                         fail if any deliverable carries the overlay

The copy goes beside the stage's own outputs, never into the project root:
  prototype (and briefing) 03_Prototype/review/   expert 04_Demo/expert/review/
  blueprint 02_Requirements/review/                runsheet 04_Demo/review/
  studio (and research, plan) .demo-builder/studio/review/   any other page <its folder>/review/
The overlay (review_overlay.js and .css, beside this script) is inlined before </body>, the page
title gains "Review copy:", and a REVIEW COPY tag shows bottom right. Relative links and pictures
are re-pointed so they still resolve from the review folder.

Prints the file and the address on the project's preview server (project.json preview.port, the
path relative to the project root, with ?v=<stamp> so a reload always fetches the new copy).
Refuses to write into the project root, over a deliverable, or into a page that already carries
the overlay. Exit 0 on success, 1 on a plain refusal or a missing file.
"""
from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from refine_log import xp, route_arg  # noqa: E402
OVERLAY_JS = HERE / "review_overlay.js"
OVERLAY_CSS = HERE / "review_overlay.css"
MARKER_RE = re.compile(r"<!-- dc-review-copy|<script id=\"dcr-script\"|<script id=\"dcr-config\"|window\.DCReviewConfig\s*=")

# artefact name -> where the source is and where its review copy goes
ARTEFACTS = {
    "prototype": {"kind": "prototype", "dir": "03_Prototype/review", "stage": "prototype", "what": "the demo app"},
    "briefing": {"kind": "prototype", "dir": "03_Prototype/review", "stage": "briefing", "what": "the For PDX briefing inside the demo app"},
    "expert": {"kind": "instantExpert", "dir": "04_Demo/expert/review", "stage": "expert", "what": "the Instant Expert pack"},
    "blueprint": {"kind": "solutionBlueprint", "dir": "02_Requirements/review", "stage": "plan", "what": "the Solution Blueprint"},
    "runsheet": {"kind": "runSheet", "dir": "04_Demo/review", "stage": "script", "what": "the presenter run-sheet"},
    "studio": {"file": ".demo-builder/studio/index.html", "dir": ".demo-builder/studio/review", "stage": None, "what": "the Demo Studio"},
    "research": {"file": ".demo-builder/studio/index.html", "dir": ".demo-builder/studio/review", "stage": "research", "what": "the research wall in the Demo Studio"},
    "plan": {"file": ".demo-builder/studio/index.html", "dir": ".demo-builder/studio/review", "stage": "plan", "what": "the plan in the Demo Studio"},
}
ALIASES = {"run-sheet": "runsheet", "runSheet": "runsheet", "instantExpert": "expert", "solutionBlueprint": "blueprint",
           "studio-page": "studio", "pdx": "briefing", "forPdxBriefing": "briefing"}

URL_ATTRS = {"src", "href", "poster", "action", "background"}
FILE_LIKE = re.compile(r"\.(html?|png|jpe?g|webp|gif|svg|pdf|md|xlsx|json|mp3|mp4|css|js)([?#].*)?$", re.I)
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*:")
BLOCK = re.compile(r"(<script\b[^>]*>)(.*?)(</script\s*>)|(<style\b[^>]*>)(.*?)(</style\s*>)", re.I | re.S)
ATTR = re.compile(r"(?P<pre>\s)(?P<name>[a-zA-Z_:][a-zA-Z0-9_:.\-]*)=(?P<q>[\"'])(?P<val>.*?)(?P=q)", re.S)
CSS_URL = re.compile(r"url\(\s*(?P<q>[\"']?)(?P<val>[^)\"']+)(?P=q)\s*\)", re.I)


class Refusal(SystemExit):
    pass


def refuse(msg: str):
    raise Refusal(msg)


# ---------------------------------------------------------------- locating things
def load_project(root: Path) -> dict:
    try:
        return dcstate.normalise(dcstate.load(root))
    except FileNotFoundError:
        refuse("Not a Demo Builder project: no .demo-builder/project.json here. Pass --project <folder>.")
    except json.JSONDecodeError as e:
        refuse(f"project.json cannot be read ({e}).")


def deliverable_paths(root: Path, data: dict) -> set[Path]:
    out = set()
    for kind in dcstate.DELIVERABLES:
        try:
            out.add(dcstate.deliverable_path(root, data, kind).resolve())
        except Exception:
            pass
    pf = (data.get("prototype") or {}).get("file")
    if pf:
        out.add((root / pf).resolve())
    return out


def resolve_source(root: Path, data: dict, artefact: str) -> tuple[Path, Path, dict]:
    """(source file, review folder, info) for an artefact name or a path."""
    name = ALIASES.get(artefact, artefact)
    if name in ARTEFACTS:
        info = dict(ARTEFACTS[name], name=name)
        if "kind" in info:
            if info["kind"] == "prototype" and (data.get("prototype") or {}).get("file"):
                src = root / data["prototype"]["file"]
            else:
                src = dcstate.deliverable_path(root, data, info["kind"])
        else:
            src = root / info["file"]
        if not xp(src).is_file():
            what = info["what"][4:] if info["what"].startswith("the ") else info["what"]
            refuse(f"There is no {what} yet ({src.name} is missing), so there is nothing to review.")
        return src.resolve(), (root / info["dir"]).resolve(), info
    p = Path(artefact)
    src = (p if p.is_absolute() else root / p).resolve()
    if not xp(src).is_file():
        refuse(f"No such file: {artefact}")
    if src.suffix.lower() not in (".html", ".htm"):
        refuse(f"Only HTML pages take review pins; {src.name} is not one. Show it as a picture or a PDF instead.")
    try:
        src.relative_to(root)
    except ValueError:
        refuse("That page is outside this project folder.")
    for nm, info in ARTEFACTS.items():
        if nm in ("briefing", "research", "plan"):
            continue
        try:
            s2, d2, i2 = resolve_source(root, data, nm)
        except SystemExit:
            continue
        if s2 == src:
            return src, d2, i2
    folder = src.parent / "review" if src.parent != root else root / ".demo-builder" / "review"
    return src, folder.resolve(), {"name": "page", "stage": None, "what": src.name}


def check_target(root: Path, data: dict, src: Path, out: Path) -> None:
    root = root.resolve()
    try:
        rel = out.relative_to(root)
    except ValueError:
        refuse("The review copy must stay inside the project folder.")
    if out.parent == root:
        refuse("Refusing to write a review copy into the project root, where the deliverables live.")
    if out == src or out in deliverable_paths(root, data):
        refuse("Refusing to write over a deliverable. Review copies go in a review folder.")
    if rel.parts and rel.parts[0] in ("_superseded", "_tools", "00_Inputs"):
        refuse(f"Refusing to write a review copy into {rel.parts[0]}.")
    if "review" not in rel.parts[:-1]:
        refuse("A review copy must sit in a folder called review.")


# ---------------------------------------------------------------- rewriting relative links
def is_relative(val: str) -> bool:
    v = val.strip()
    if not v or v.startswith(("#", "/", "?", "$", "{", "\\")) or SCHEME.match(v):
        return False
    return not any(c in v for c in "'\"<>{}`\n\r")


def rebase(val: str, prefix: str) -> str:
    """'thumbs/a.jpg' seen from the review folder: '<prefix>/thumbs/a.jpg', tidied."""
    lead = len(val) - len(val.lstrip())
    v = val.strip()
    path, sep, rest = v, "", ""
    m = re.search(r"[?#]", v)
    if m:
        path, rest = v[:m.start()], v[m.start():]
    joined = posixpath.normpath(posixpath.join(prefix, path)) if path else posixpath.normpath(prefix) + "/"
    if path.endswith("/") and not joined.endswith("/"):
        joined += "/"
    return val[:lead] + joined + sep + rest


def rewrite(doc: str, prefix: str, siblings: list[str]) -> tuple[str, int]:
    """Re-point relative URLs in markup and CSS, and sibling file names quoted in scripts."""
    if prefix in ("", "."):
        return doc, 0
    n = 0

    def css(text: str) -> str:
        nonlocal n

        def one(m):
            nonlocal n
            v = m.group("val")
            if is_relative(v):
                n += 1
                return f"url({m.group('q')}{rebase(v, prefix)}{m.group('q')})"
            return m.group(0)
        return CSS_URL.sub(one, text)

    def markup(text: str) -> str:
        nonlocal n

        def one(m):
            nonlocal n
            name, val = m.group("name").lower(), m.group("val")
            if name == "style":
                new = css(val) if "url(" in val else val
                return m.group(0) if new == val else f"{m.group('pre')}{m.group('name')}={m.group('q')}{new}{m.group('q')}"
            if name == "srcset":
                parts = []
                changed = False
                for item in val.split(","):
                    bits = item.strip().split(None, 1)
                    if bits and is_relative(bits[0]):
                        bits[0] = rebase(bits[0], prefix)
                        changed = True
                    parts.append(" ".join(bits))
                if changed:
                    n += 1
                    return f"{m.group('pre')}{m.group('name')}={m.group('q')}{', '.join(parts)}{m.group('q')}"
                return m.group(0)
            if (name in URL_ATTRS or (name.startswith("data-") and FILE_LIKE.search(val.strip()))) and is_relative(val):
                n += 1
                return f"{m.group('pre')}{m.group('name')}={m.group('q')}{rebase(val, prefix)}{m.group('q')}"
            return m.group(0)
        # only inside tags, never in text between them
        return re.sub(r"<[a-zA-Z][^<>]*>", lambda t: ATTR.sub(one, t.group(0)), text)

    quoted = [s for s in siblings if quote(s) != s]

    def script(text: str) -> str:
        nonlocal n
        for s in quoted:
            q = quote(s)
            pat = re.compile(r"(?P<q>[\"'])(?P<name>" + re.escape(q) + r")(?=[\"'#?])")
            new_text, k = pat.subn(lambda m: m.group("q") + rebase(m.group("name"), prefix), text)
            if k:
                n += k
                text = new_text
        return text

    out, last = [], 0
    for m in BLOCK.finditer(doc):
        out.append(markup(doc[last:m.start()]))
        if m.group(1) is not None:
            open_tag = markup(m.group(1))
            out.append(open_tag + script(m.group(2)) + m.group(3))
        else:
            out.append(markup(m.group(4)) + css(m.group(5)) + m.group(6))
        last = m.end()
    out.append(markup(doc[last:]))
    return "".join(out), n


# ---------------------------------------------------------------- injection
def overlay_block(config: dict) -> str:
    js = OVERLAY_JS.read_text(encoding="utf-8")
    css = OVERLAY_CSS.read_text(encoding="utf-8")
    for label, text, bad in (("review_overlay.js", js, "</script"), ("review_overlay.css", css, "</style")):
        if bad in text.lower():
            refuse(f"{label} contains {bad}, which would end its block early.")
    cfg = json.dumps(config, ensure_ascii=False).replace("</", "<\\/")
    return ("\n<!-- dc-review-copy: made by _tools/refine/make_review.py. A review copy, never a deliverable. -->\n"
            f'<style id="dcr-style">\n{css}</style>\n'
            f'<script id="dcr-config">window.DCReviewConfig = {cfg};</script>\n'
            f'<script id="dcr-script">\n{js}</script>\n')


def inject(doc: str, block: str) -> str:
    low = doc.lower()
    i = low.rfind("</body")
    if i < 0:
        i = low.rfind("</html")
    if i < 0:
        return doc + block
    return doc[:i] + block + doc[i:]


def retitle(doc: str) -> str:
    m = re.search(r"<title>(.*?)</title>", doc, re.I | re.S)
    if not m:
        return doc
    t = m.group(1).strip()
    if t.lower().startswith("review copy"):
        return doc
    return doc[:m.start(1)] + "Review copy: " + t + doc[m.end(1):]


def has_overlay(text: str) -> bool:
    return bool(MARKER_RE.search(text))


# ---------------------------------------------------------------- serving
def preview_port(root: Path, data: dict) -> int | None:
    port = (data.get("preview") or {}).get("port")
    if isinstance(port, int):
        return port
    try:
        cfg = json.loads((root / ".claude" / "launch.json").read_text(encoding="utf-8"))
        for c in cfg.get("configurations", []):
            if isinstance(c.get("port"), int):
                return c["port"]
    except (OSError, json.JSONDecodeError, AttributeError):
        pass
    return None


def http_url(root: Path, out: Path, port: int | None, stamp: str, hash_: str) -> str | None:
    if not port:
        return None
    rel = out.relative_to(root.resolve()).as_posix()
    h = hash_ or ""
    if h and not h.startswith("#"):
        h = "#" + h
    return f"http://127.0.0.1:{port}/{quote(rel)}?v={stamp}{h}"


def current_round(root: Path, stage: str | None) -> int | None:
    try:
        sys.path.insert(0, str(HERE))
        import refine_log  # noqa: E402
        loop = refine_log.open_loop(root, stage)
        return loop["round"] if loop else None
    except Exception:
        return None


# ---------------------------------------------------------------- commands
def review_name(src: Path, info: dict) -> str:
    """A short name keeps the address readable and the path under Windows' 260 character limit."""
    name = info.get("name")
    if name and name != "page":
        return f"{name}.html"
    slug = re.sub(r"[^a-z0-9]+", "-", src.stem.lower()).strip("-")[:40].strip("-")
    return f"{slug or 'page'}.html"


def make(root: Path, artefact: str, hash_: str, stage: str | None) -> dict:
    data = load_project(root)
    src, folder, info = resolve_source(root, data, artefact)
    out = (folder / review_name(src, info)).resolve()
    check_target(root, data, src, out)
    try:
        text = xp(src).read_text(encoding="utf-8", errors="strict")
    except UnicodeDecodeError:
        refuse(f"{src.name} is not a UTF-8 text page, so it cannot take the overlay.")
    if has_overlay(text):
        refuse(f"{src.name} already carries the review overlay. Make the review copy from the real file.")
    prefix = Path(os.path.relpath(src.parent, out.parent)).as_posix() if src.parent != out.parent else "."
    siblings = sorted(p.name for p in xp(src.parent).iterdir() if p.is_file())
    text, moved = rewrite(text, prefix, siblings)
    stg = stage or info.get("stage")
    who = dcstate.deliverable_name(data, "prototype").rsplit(" - ", 1)[0]
    config = {"artefact": info.get("name"), "stage": stg, "label": "REVIEW COPY",
              "project": re.sub(r"[^a-z0-9]+", "-", who.lower()).strip("-")[:48] or "project",
              "source": src.relative_to(root.resolve()).as_posix(),
              "round": current_round(root, stg), "madeAt": dcstate.now_iso()}
    text = inject(retitle(text), overlay_block(config))
    xp(out.parent).mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    with open(xp(tmp), "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(xp(tmp), xp(out))
    stamp = format(int(xp(out).stat().st_mtime * 1000), "x")
    port = preview_port(root, data)
    try:
        dcstate.log(root, f"refine review copy {out.relative_to(root.resolve()).as_posix()} from {src.name}")
    except OSError:
        pass
    return {"file": str(out), "source": str(src), "artefact": info.get("name"), "what": info.get("what"),
            "stage": stg, "port": port, "url": http_url(root, out, port, stamp, hash_),
            "fileUrl": out.as_uri() + ((hash_ if hash_.startswith("#") else "#" + hash_) if hash_ else ""),
            "linksRepointed": moved, "round": config["round"], "longPath": len(str(out)) > 250}


def check(root: Path) -> list[str]:
    """Every root file, _superseded and the real Studio page: none may carry the overlay."""
    root = root.resolve()
    bad = []
    places = [p for p in root.iterdir() if p.is_file()]
    sup = root / "_superseded"
    if sup.is_dir():
        # walk from the long-path form, so a superseded copy whose own path passes 260 characters is
        # still seen (without the prefix Windows reports it as not a file and it would slip through)
        pre = chr(92) * 2 + "?" + chr(92)
        places += [Path(str(p).replace(pre, "", 1)) for p in xp(sup, force=True).rglob("*") if p.is_file()]
    studio = root / ".demo-builder" / "studio" / "index.html"
    if studio.is_file():
        places.append(studio)
    for p in places:
        if p.suffix.lower() not in (".html", ".htm", ".md", ".json", ".js", ".css", ".txt"):
            continue
        try:
            if has_overlay(xp(p).read_text(encoding="utf-8", errors="replace")):
                bad.append(p.relative_to(root).as_posix())
        except OSError:
            continue
    return bad


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Make a review copy of an HTML artefact with the feedback overlay.")
    ap.add_argument("--project", help="project folder (default: found from here)")
    ap.add_argument("--artefact", help="prototype, briefing, expert, blueprint, runsheet, studio, research, plan, or a path to an .html page")
    ap.add_argument("--hash", default="", help="screen to open, for example board?role=dispatcher (or #jargon for a section)")
    ap.add_argument("--stage", help="stage this review belongs to (default: the artefact's own stage)")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    ap.add_argument("--check", action="store_true", help="fail if any deliverable carries the overlay")
    a = ap.parse_args(argv)
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    try:
        if a.check:
            bad = check(root)
            if a.json:
                print(json.dumps({"ok": not bad, "withOverlay": bad}))
            else:
                for b in bad:
                    print(f"Overlay found in: {b}")
                print("Result: PASS (no deliverable carries the review overlay)" if not bad else "Result: FAIL")
            return 0 if not bad else 1
        if not a.artefact:
            ap.error("--artefact is required (or --check)")
        res = make(root, a.artefact, route_arg(a.hash), a.stage)
    except Refusal as r:
        if a.json:
            print(json.dumps({"ok": False, "refused": str(r)}))
        else:
            print(f"Refused: {r}")
        return 1
    if a.json:
        print(json.dumps(dict(res, ok=True), ensure_ascii=False))
        return 0
    print(f"Review copy: {res['file']}")
    if res["url"]:
        print(f"In the browser pane: {res['url']}")
    else:
        print("No preview server is recorded for this project; open the file address instead.")
    print(f"File address: {res['fileUrl']}")
    print(f"Of: {res['what']} ({Path(res['source']).name}); stage {res['stage'] or 'none'}"
          + (f", round {res['round']}" if res['round'] else "")
          + (f"; {res['linksRepointed']} relative link{'s' if res['linksRepointed'] != 1 else ''} re-pointed"
             if res['linksRepointed'] else ""))
    if res["longPath"]:
        print("Note: this folder sits very deep on the disk, so the preview server may not open the copy. "
              "Use the file address, or move the project to a shorter folder.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
