"""Build the PhoenixDX-branded Business Requirements Document (stage "brd").

Reads (project root):
  .demo-builder/project.json   customer, project, toggles, prototype version
  02_Requirements/reqs.json    the requirement register; every count comes from it
  05_BRD/brd.json              the prose (schema: skills/brd/references/brd-json.md)
  05_BRD/figures.json          figure list (DESIGN.md section 8)
  05_BRD/shots/<id>.jpg|png    screenshots captured by _tools/qa/shots.py
Writes:
  05_BRD/build/brd.html, brd-print.pdf, brd.pdf
  05_BRD/build/regions.json   where each figure's scene asks the eye to look, measured in the prototype
                              (storyboard thumbnails crop to it; reused until the prototype changes)
  05_BRD/qa/page-NN.png, contact-N.png, report.json
  <root>/<Customer> <Project> - Business Requirements Document.pdf
  (a previous version moves to _superseded/ first)

Usage:
  python _tools/brd/build_brd.py --check     validate everything, build nothing
  python _tools/brd/build_brd.py             build, check and deliver
  options: --project ROOT, --draft (placeholders for missing or stale screenshots,
           never delivered), --no-deliver, --open, --skip-reqs-check
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))   # the _tools folder
sys.path.insert(0, str(HERE))
from common import dcstate, browser  # noqa: E402
import brd_doc  # noqa: E402
import brd_pdf  # noqa: E402

MAX_PASSES = 24


def say(msg=""):
    print(msg, flush=True)


def load_json(p: Path, what: str):
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"{what} is not valid JSON ({p.name}, line {e.lineno}): {e.msg}")


def run_reqs_check(root: Path) -> tuple[bool, str]:
    """Run the plan component's register check when it is installed."""
    tool = HERE.parent / "plan" / "reqs_check.py"
    if not tool.is_file():
        return True, "reqs_check.py not installed; counts computed here from reqs.json."
    r = subprocess.run([sys.executable, str(tool), "--project", str(root)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-15:])
    return r.returncode == 0, tail


# counts.json key (written by _tools/plan/reqs_check.py) -> key computed here
COUNT_MAP = {"requirements": "requirements", "areas": "areas", "roles": "roles", "rules": "rules",
             "integrations": "integrations", "nonFunctional": "nfr", "workPackages": "workPackages",
             "demoed": "withScene", "openQuestions.count": "openQuestions", "decisions.total": "decisions",
             "decisions.open": "openDecisions", "decisions.answered": "answeredDecisions"}
COUNT_GROUPS = {"byClass": "{}", "byMoscow": "{}", "byPhase": "phase{}", "bySize": "size{}"}


def compare_counts(root: Path, counts: dict) -> tuple[list[str], list[str]]:
    """counts.json must come from the current reqs.json and agree with the counts computed here."""
    errors, warnings = [], []
    rp, cp = root / "02_Requirements" / "reqs.json", root / "02_Requirements" / "counts.json"
    stored = load_json(cp, "counts.json")
    if not isinstance(stored, dict):
        return errors, warnings
    if stored.get("reqsSha256") and stored["reqsSha256"] != hashlib.sha256(rp.read_bytes()).hexdigest():
        warnings.append("counts.json was written from an older reqs.json; the requirements check should run again.")
        return errors, warnings
    flat = {}
    for k, v in stored.items():
        if isinstance(v, dict):
            for k2, v2 in v.items():
                flat[f"{k}.{k2}"] = v2
        flat[k] = v
    pairs = [(a, b) for a, b in COUNT_MAP.items()]
    for grp, pat in COUNT_GROUPS.items():
        for k2 in (stored.get(grp) or {}):
            pairs.append((f"{grp}.{k2}", pat.format(k2)))
    for a, b in pairs:
        v = flat.get(a)
        if isinstance(v, int) and not isinstance(v, bool) and b in counts and counts[b] != v:
            errors.append(f"counts.json says {a} = {v} but the register has {counts[b]}.")
    return errors, warnings


def private_names(root: Path) -> list[str]:
    p = root / dcstate.STATE_DIR / "private-names.txt"
    if not p.is_file():
        return []
    return [ln.strip() for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]


def lp(p: Path) -> str:
    """Path string that survives Windows' 260 character limit (deliverable names are long)."""
    s = str(Path(p).resolve())
    prefix = "\\\\?\\"
    if sys.platform.startswith("win") and len(s) > 240 and not s.startswith(prefix):
        s = prefix + s
    return s


def pdf_version(p: Path) -> str | None:
    try:
        import fitz
        with fitz.open(lp(p)) as d:
            kw = (d.metadata or {}).get("keywords") or ""
        for part in kw.split(";"):
            if part.strip().startswith("brd-version:"):
                return part.split(":", 1)[1].strip()
    except Exception:
        return None
    return None


def deliver(root: Path, proj: dict, pdf: Path, version: str) -> tuple[Path, Path | None]:
    dest = dcstate.deliverable_path(root, proj, "brd")
    moved = None
    if os.path.exists(lp(dest)):
        old = pdf_version(dest)
        if old != version:
            sup = root / "_superseded"
            sup.mkdir(exist_ok=True)
            label = f"v{old}" if old else "previous"
            target = sup / f"{dest.stem} ({label} superseded){dest.suffix}"
            k = 2
            while os.path.exists(lp(target)):
                target = sup / f"{dest.stem} ({label} superseded {k}){dest.suffix}"
                k += 1
            shutil.move(lp(dest), lp(target))
            moved = target
        else:
            # same version rebuilt: keep the replaced file one step back, outside the deliverables
            shutil.copyfile(lp(dest), lp(pdf.parent / "previous-build.pdf"))
    shutil.copyfile(lp(pdf), lp(dest))
    return dest, moved


def open_file(p: Path):
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(p) if len(str(p)) < 250 else lp(p))  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p)])
    except OSError as e:
        say(f"Could not open the PDF automatically ({e}).")


def report_problems(errors, warnings) -> None:
    errors = list(dict.fromkeys(errors))
    warnings = list(dict.fromkeys(warnings))
    for w in warnings:
        say(f"  warning: {w}")
    for e in errors:
        say(f"  ERROR: {e}")


# Where each figure's scene asks the eye to look, measured inside the prototype (the scene's `look` selector,
# and any journey step's `focus`), so storyboard thumbnails crop to it. One headless Chrome run per viewport
# size: a frame page loads each figure's deep link into an iframe of exactly the screenshot's size (as
# browser.screenshot does) and reads, for every match, the ink box (the union of text, images and controls)
# and the element box (its whole bounding box). It also reads where each kind of overlay a journey step may
# name sits (a toast, a dialog, a notice), and the box of every visible word and picture, so a storyboard
# crop can be moved until no edge cuts through a line of text or leaves a sliver of a picture.
REGION_VERSION = 6
REGION_KINDS = {
    "toast": ".toast, .toasts > *, .toast-slot > *, .snackbar, [role=status] > *",
    "dialog": "[role=dialog], [role=alertdialog], dialog[open], .dlg, .modal",
    "notice": ".notice, [role=alert], .banner",
}
REGION_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;padding:0;overflow:hidden;background:#fff}
iframe{display:block;border:0;width:%(w)dpx;height:%(h)dpx}</style></head><body><script>
var JOBS = %(jobs)s, KINDS = %(kinds)s, OUT = {}, K = 0;
function r1(v) { return Math.round(v * 10) / 10; }
function union(a, b) { return a ? [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0] + a[2], b[0] + b[2]) - Math.min(a[0], b[0]), Math.max(a[1] + a[3], b[1] + b[3]) - Math.min(a[1], b[1])] : b; }
function clipbox(x0, y0, x1, y1, W, H) { x0 = Math.max(0, x0); y0 = Math.max(0, y0); x1 = Math.min(W, x1); y1 = Math.min(H, y1);
  return x1 - x0 > 1 && y1 - y0 > 1 ? [x0, y0, x1 - x0, y1 - y0] : null; }
function ink(el, W, H) {
  var d = el.ownerDocument, xs = [], add = function (r) { if (r.width > 0.5 && r.height > 0.5 && r.right > 0 && r.bottom > 0 && r.left < W && r.top < H) xs.push(r); };
  var tw = d.createTreeWalker(el, NodeFilter.SHOW_TEXT, null), n;
  while ((n = tw.nextNode())) { if (n.nodeValue.trim()) { var rg = d.createRange(); rg.selectNodeContents(n); Array.prototype.forEach.call(rg.getClientRects(), add); } }
  Array.prototype.forEach.call(el.querySelectorAll("img,svg,canvas,button,input,select,textarea,[role=img]"), function (e) { add(e.getBoundingClientRect()); });
  if (!xs.length) add(el.getBoundingClientRect());
  if (!xs.length) return null;
  var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  xs.forEach(function (r) { x0 = Math.min(x0, r.left); y0 = Math.min(y0, r.top); x1 = Math.max(x1, r.right); y1 = Math.max(y1, r.bottom); });
  return clipbox(x0, y0, x1, y1, W, H);
}
/* the part of the viewport an element can paint in: inside every ancestor that clips its overflow */
function clipOf(el, W, H, memo) {
  if (!el || el.nodeType !== 1) return [0, 0, W, H];
  if (memo.has(el)) return memo.get(el);
  var c = clipOf(el.parentElement, W, H, memo), cs = el.ownerDocument.defaultView.getComputedStyle(el);
  if (cs.overflowX !== "visible" || cs.overflowY !== "visible") {
    var b = el.getBoundingClientRect();
    c = [Math.max(c[0], b.left), Math.max(c[1], b.top), Math.min(c[2], b.right), Math.min(c[3], b.bottom)];
  }
  memo.set(el, c); return c;
}
/* every visible word and picture, clipped to what can actually be seen */
function inventory(d, W, H) {
  var words = [], pics = [], memo = new Map(), win = d.defaultView, modal = d.querySelector("[aria-modal=true]");
  function keep(list, r, c, min, el, bold) {
    var x0 = Math.max(r.left, c[0], 0), y0 = Math.max(r.top, c[1], 0), x1 = Math.min(r.right, c[2], W), y1 = Math.min(r.bottom, c[3], H);
    if (x1 - x0 > min && y1 - y0 > min) {
      var b = [Math.round(x0), Math.round(y0), Math.round(x1 - x0), Math.round(y1 - y0)];
      var dim = modal && el && !modal.contains(el) ? 1 : 0;   /* dimmed behind an open modal dialog */
      if (list === words) { b.push(dim, bold ? 1 : 0); } else if (dim) { b.push(1); }
      list.push(b);
    }
  }
  var tw = d.createTreeWalker(d.body, NodeFilter.SHOW_TEXT, null), n, re = /\S+/g;
  while ((n = tw.nextNode())) {
    var el = n.parentElement; if (!el || !n.nodeValue.trim()) continue;
    var cs = win.getComputedStyle(el);
    if (cs.visibility === "hidden" || parseFloat(cs.fontSize) < 4 || /rgba\(.*,\s*0\)$|transparent/.test(cs.color)) continue;
    var c = clipOf(el, W, H, memo); if (c[2] <= c[0] || c[3] <= c[1]) continue;
    var bold = parseInt(cs.fontWeight, 10) >= 600 || /^H[1-6]$/.test(el.tagName);
    var m; re.lastIndex = 0;
    while ((m = re.exec(n.nodeValue))) {
      var rg = d.createRange(); rg.setStart(n, m.index); rg.setEnd(n, m.index + m[0].length);
      Array.prototype.forEach.call(rg.getClientRects(), function (r) { keep(words, r, c, 1.5, el, bold); });
    }
  }
  Array.prototype.forEach.call(d.body.querySelectorAll("*"), function (el) {
    var tag = el.tagName.toLowerCase(), pic = /^(img|canvas|video|svg)$/.test(tag) || el.getAttribute("role") === "img";
    if (!pic) { var bg = win.getComputedStyle(el).backgroundImage; pic = !!bg && bg.indexOf("url(") >= 0; }
    if (!pic || (tag !== "svg" && el.closest("svg"))) return;
    keep(pics, el.getBoundingClientRect(), clipOf(el.parentElement, W, H, memo), 8);
  });
  return { words: words, pics: pics };
}
function next() {
  if (K >= JOBS.length) { var p = document.createElement("pre"); p.id = "dc-regions"; p.textContent = JSON.stringify(OUT); document.body.appendChild(p); return; }
  var j = JOBS[K++], f = document.createElement("iframe"), t = 0;
  f.src = j.url; document.body.appendChild(f);
  (function wait() {
    var w = null, ok = false;
    try { w = f.contentWindow; ok = !!(w && w.DEMO && w.DEMO.ready); } catch (e) { OUT[j.id] = { error: String(e) }; f.remove(); next(); return; }
    if (!ok && t++ < 200) { setTimeout(wait, 50); return; }
    setTimeout(function () {
      var res = { rects: {}, boxes: {}, parts: {}, kinds: {}, look: j.look || null };
      try {
        var d = f.contentDocument, W = %(w)d, H = %(h)d;
        if (!res.look) { var sc = null; try { sc = w.eval("typeof SCENES !== 'undefined' ? SCENES : null"); } catch (e) {}
          var m = (sc || []).filter(function (s) { return s.screen === j.screen && s.id === j.scene; })[0]; if (m && m.look) res.look = m.look; }
        [res.look].concat(j.focus || []).forEach(function (sel) {
          if (!sel) return;
          var box = null, whole = null, parts = [];
          try { Array.prototype.forEach.call(d.querySelectorAll(sel), function (el) { var b = ink(el, W, H); if (!b) return;
            box = union(box, b);
            var e = el.getBoundingClientRect(), c = clipbox(e.left, e.top, e.right, e.bottom, W, H);
            if (c) { whole = union(whole, c); if (parts.length < 8) parts.push(c.map(r1)); } }); } catch (e) {}
          if (box) res.rects[sel] = box.map(r1);
          if (whole) res.boxes[sel] = whole.map(r1);
          if (parts.length) res.parts[sel] = parts;
        });
        Object.keys(KINDS).forEach(function (k) {
          var whole = null, label = null;
          try { Array.prototype.forEach.call(d.querySelectorAll(KINDS[k]), function (el) {
            if (!ink(el, W, H) || !(el.innerText || "").trim()) return;
            if (label === null) { var t = el.getAttribute("aria-label") || ""; var lb = el.getAttribute("aria-labelledby");
              if (!t && lb) { var te = d.getElementById(lb.split(" ")[0]); t = te ? te.textContent : ""; }
              if (!t) { var hh = el.querySelector("h1,h2,h3,h4"); t = hh ? hh.textContent : (el.innerText || "").split("\n")[0]; }
              label = String(t || "").replace(/\s+/g, " ").trim().slice(0, 90); }
            var e = el.getBoundingClientRect(), c = clipbox(e.left, e.top, e.right, e.bottom, W, H); if (c) whole = union(whole, c); }); } catch (e) {}
          if (whole) res.kinds[k] = whole.map(r1);
          if (whole && k === "dialog") res.dialogLabel = label || "";
        });
        var inv = inventory(d, W, H); res.words = inv.words; res.pics = inv.pics;
      } catch (e) { res.error = String(e); }
      res.ready = ok; OUT[j.id] = res; f.remove(); next();
    }, 500);
  })();
}
next();
</script></body></html>"""


def dump_scaled(url: str, width: int, height: int, budget_ms: int, timeout: int, scale: float = 1.5) -> str:
    """browser.dump_dom at the device scale the screenshots are taken at (qa/shots.py, 1.5): text is laid out a
    little differently at each scale, so words are measured where the screenshot actually draws them."""
    run = getattr(browser, "_run", None)
    if run is None:
        return browser.dump_dom(url, width, height, budget_ms=budget_ms, timeout=timeout)
    res = run([f"--window-size={width},{height}", f"--force-device-scale-factor={scale}",
               f"--virtual-time-budget={budget_ms}", "--dump-dom", url], timeout)
    return res.stdout or ""


def locate_regions(root: Path, proj: dict, doc) -> dict:
    """{figure id: {"vw", "vh", "look", "rects": {selector: [x, y, w, h]}}}, cached in 05_BRD/build/regions.json
    until the prototype, the figures or the selectors change. Empty when the prototype cannot be opened."""
    import html as _html
    import tempfile
    from urllib.parse import parse_qsl
    proto = doc.prototype_path()
    if not proto or not proto.is_file():
        return {}
    model = {}
    dm = doc.build_dir / "demo-model.json"
    if dm.is_file():
        try:
            model = json.loads(dm.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            model = {}
    looks = {}       # by the scene's link, and by screen and scene so a role figure finds its scene's look too
    for sc in model.get("scenes") or []:
        if isinstance(sc, dict) and sc.get("look") and sc.get("hash"):
            looks[sc["hash"].split("&shot")[0]] = sc["look"]
            route, _, q = sc["hash"].lstrip("#").lstrip("/").partition("?")
            looks.setdefault((route, dict(parse_qsl(q)).get("scene")), sc["look"])
    focus = {}
    for j in doc.brd.get("journeys") or []:
        for st in j.get("steps") or []:
            if st.get("focus"):
                f = doc.step_figure(st, j.get("role"))
                if f:
                    focus.setdefault(f["id"], []).append(st["focus"])
    sizes = {f.get("id"): (int(f.get("width") or 1440), int(f.get("height") or 900)) for f in doc.figs_in}
    jobs = {}
    for f in doc.figures:
        if f["kind"] != "screen" or f["src"] is None or not f.get("hash"):
            continue
        h = f["hash"]
        route, _, q = h.lstrip("#").lstrip("/").partition("?")
        params = dict(parse_qsl(q))
        url = browser.file_url(proto, h + ("&" if "?" in h else "?") + "shot=1")
        w, hgt = sizes.get(f["id"], (1440, 900))
        base = h.split("&shot")[0]
        look = looks.get(base) or looks.get((route, params.get("scene")))
        jobs.setdefault((w, hgt), []).append({"id": f["id"], "url": url, "look": look, "screen": route,
                                              "scene": params.get("scene"), "focus": focus.get(f["id"], [])})
    st = proto.stat()
    key = hashlib.sha256(json.dumps([REGION_VERSION, st.st_mtime_ns, st.st_size, sorted((list(k), v) for k, v in jobs.items())],
                                    default=str).encode()).hexdigest()
    cache = doc.build_dir / "regions.json"
    if cache.is_file():
        try:
            old = json.loads(cache.read_text(encoding="utf-8"))
            if old.get("key") == key:
                return old.get("figures") or {}
        except (json.JSONDecodeError, OSError):
            pass
    out = {}
    for (w, hgt), lst in jobs.items():
        with tempfile.TemporaryDirectory(prefix="dc-regions-") as tmp:
            page = Path(tmp) / "regions.html"
            page.write_text(REGION_PAGE % {"w": w, "h": hgt, "jobs": json.dumps(lst), "kinds": json.dumps(REGION_KINDS)},
                            encoding="utf-8")
            try:
                dom = dump_scaled(browser.file_url(page), max(w, 520) + 60, hgt + 200,
                                  budget_ms=6000 + 1500 * len(lst), timeout=180)
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                say(f"  note: could not measure the storyboard regions ({e}); thumbnails crop by comparison.")
                return {}
        m = re.search(r'<pre id="dc-regions">(.*?)</pre>', dom, re.S)
        if not m:
            say("  note: the prototype did not report where its scenes look; thumbnails crop by comparison.")
            continue
        for fid, r in json.loads(_html.unescape(m.group(1))).items():
            r.update({"vw": w, "vh": hgt})
            out[fid] = r
    cache.write_text(json.dumps({"key": key, "figures": out}, separators=(",", ":")), encoding="utf-8")
    return out


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Build the PhoenixDX Business Requirements Document.")
    ap.add_argument("--project", help="project root (default: found from the current folder)")
    ap.add_argument("--check", action="store_true", help="validate the inputs and stop")
    ap.add_argument("--draft", action="store_true", help="allow missing or stale screenshots; never delivered")
    ap.add_argument("--no-deliver", action="store_true", help="build and check, but leave the root deliverable alone")
    ap.add_argument("--open", action="store_true", help="open the delivered PDF when done")
    ap.add_argument("--open-only", action="store_true", help="open the delivered PDF without building")
    ap.add_argument("--skip-reqs-check", action="store_true", help="do not run _tools/plan/reqs_check.py")
    a = ap.parse_args()

    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    proj = dcstate.normalise(dcstate.load(root))
    if a.open_only:
        dest = dcstate.deliverable_path(root, proj, "brd")
        if not os.path.exists(lp(dest)):
            say("The BRD has not been built yet.")
            return 1
        open_file(dest)
        say(f"Opened: {dest}")
        return 0
    if not proj["artefacts"].get("brd", True):
        say("The BRD is switched off for this project (artefacts.brd is false). Nothing to build.")
        return 0
    brd_dir = root / "05_BRD"
    build = brd_dir / "build"
    qa = brd_dir / "qa"
    build.mkdir(parents=True, exist_ok=True)

    reqs = load_json(root / "02_Requirements" / "reqs.json", "reqs.json")
    if reqs is None:
        raise SystemExit("02_Requirements/reqs.json is missing. The plan stage writes it.")
    brd = load_json(brd_dir / "brd.json", "brd.json")
    if brd is None:
        raise SystemExit("05_BRD/brd.json is missing. Write it first (skills/brd/references/brd-json.md).")
    figures = load_json(brd_dir / "figures.json", "figures.json")
    pre_err, pre_warn = [], []
    if figures is None:
        figures = []
        pre_warn.append("05_BRD/figures.json is missing; the BRD will have no screenshots.")
    if not isinstance(figures, list):
        raise SystemExit("05_BRD/figures.json must be a JSON list.")

    if not a.skip_reqs_check:
        ok, out = run_reqs_check(root)
        if not ok:
            pre_err.append("The requirement register failed its check. Fix reqs.json first:\n" + out)
        else:
            say("register check passed")

    doc = brd_doc.Doc(root, proj, reqs, brd, figures, brd_dir / "shots", build, draft=a.draft)
    blob = json.dumps(brd, ensure_ascii=False)
    for name in private_names(root):
        if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", blob, re.I):
            pre_err.append(f"brd.json names a real person ('{name}', from private-names.txt). Describe them by role.")
    ce, cw = compare_counts(root, doc.counts)
    pre_err += ce
    pre_warn += cw
    css = (HERE / "brd.css").read_text(encoding="utf-8")
    doc.render({}, css)  # a dry run touches every field and records every problem
    errors, warnings = pre_err + doc.errors, pre_warn + doc.warnings
    c = doc.counts
    say(f"register: {c['requirements']} requirements ("
        + ("all new, a new build" if doc.new_build else f"{c['kept']} kept, {c['fixed']} fixed, {c['new']} new") + "), "
        f"{c['rules']} rules, {c['integrations']} integrations, {c['workPackages']} work packages, "
        f"{c['openDecisions']} open decisions; {c['screens']} screens, {c['figures']} figures, {c['overlays']} overlays"
        + (f" ({c['shellOverlays']} in the app shell)" if c.get("shellOverlays") else "")
        + (f"; sample day {doc.sample_day()}" if doc.sample_day() else "")
        + ("; components, entities and work package builds from blueprint.json" if doc.blueprint else ""))
    report_problems(errors, warnings)
    if errors:
        say(f"{len(set(errors))} problem(s) to fix before the BRD can be built.")
        return 1
    if a.check:
        say("check passed")
        return 0

    # ---- render, measure, write the page numbers back, until they settle.
    # Each pass also measures how full every page is: a section that would open a new page after a
    # mostly empty one flows on instead (doc.flow_candidates); a figure that left a gap shrinks into it
    # (fit_candidates); a screen whose main figure still would not fit prints its parts first
    # (parts_candidates); a follow-on section opens a page to share a nearly empty one with the section
    # after it (balance_candidates); a heading alone at the foot of a page moves on. Page numbers come from
    # the PDF's named destinations (brd_pdf.anchors). Every set only grows, so the loop ends.
    t0 = time.time()
    html_path = build / "brd.html"
    pass_pdf = build / "brd-print.pdf"
    targets = doc.toc_targets()
    regions = locate_regions(root, proj, doc)
    if regions:
        doc.regions = regions
        doc.regions_fresh = True
        doc._crops = {}           # crops cut in the dry run used the regions measured last time
        say(f"storyboard: {sum(1 for r in regions.values() if r.get('rects'))} of {len(regions)} figures have a "
            "measured place to look")
    pages, missing, passes, stable = {}, [], 0, False
    for passes in range(1, MAX_PASSES + 1):
        doc.errors, doc.warnings = [], []
        html_path.write_text(doc.render(pages, css), encoding="utf-8")
        try:
            browser.print_pdf(html_path, pass_pdf)
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            say(f"  ERROR: Chrome could not print the PDF ({e}).")
            return 1
        found, missing = brd_pdf.discover(pass_pdf, targets, len(doc.figures))
        fills = brd_pdf.page_fills(pass_pdf) if not missing else []
        flow = doc.flow_candidates(found, fills) if fills else set()
        fit = doc.fit_candidates(found, fills) if fills and not flow else {}
        parts = doc.parts_candidates(found, fills) if fills and not flow else set()
        anch = brd_pdf.anchors(pass_pdf) if fills and not flow else {}
        strand = doc.strand_candidates(found, fills, anch) if anch and not fit and not parts else set()
        toc = doc.toc_candidate(found, fills) if fills and not doc.tight_toc else False
        glance = doc.glance_candidate(found) if fills and doc.glance_level < doc.GLANCE_LEVELS else False
        settle = bool(fills) and not flow and not fit and not parts and not strand and not toc and not glance
        balance = doc.balance_candidates(found, fills, brd_pdf.anchors(pass_pdf)) if settle else set()
        orphans = set(brd_pdf.find_orphans(pass_pdf)) - doc.push_heads if settle and not balance else set()
        say(f"pass {passes}: {len(found)} positions measured"
            + (f"; {', '.join(sorted(flow))} will follow on from the page before" if flow else "")
            + (f"; figure {', '.join(str(k) for k in sorted(fit))} resized to close a gap" if fit else "")
            + (f"; {', '.join(sorted(parts))} will print the named parts above the screenshot" if parts else "")
            + (f"; {', '.join(sorted(strand))} will open a page instead of leaving the header at a page foot"
               if strand else "")
            + ("; the contents will set closer to fit their page" if toc else "")
            + (f"; At a glance ran onto a second page and sets closer (level {doc.glance_level + 1})" if glance else "")
            + (f"; {', '.join(sorted(balance))} will open a page to share it with the section after" if balance else "")
            + (f"; {len(orphans)} heading(s) moved off the foot of a page" if orphans else ""))
        if found == pages and not flow and not fit and not parts and not balance and not orphans and not strand \
                and not toc and not glance:
            stable = True
            break
        doc.flow_keys |= flow
        doc.fig_fit.update(fit)
        doc.parts_first |= parts
        doc.page_keys |= balance
        doc.push_heads |= orphans
        doc.scr_newpage |= strand
        doc.tight_toc = doc.tight_toc or toc
        doc.glance_level += 1 if glance else 0
        pages = found
    if missing:
        say(f"  ERROR: headings not found in the render: {missing}")
        return 1
    if not stable:
        say(f"  ERROR: contents page numbers did not settle after {MAX_PASSES} passes.")
        return 1
    if doc.errors:
        # problems only the measured prototype shows (a dialog in a figure that no overlay names)
        report_problems(doc.errors, [])
        say(f"{len(set(doc.errors))} problem(s) found once the prototype's scenes were measured.")
        return 1

    version = doc.version()
    title = f"{doc.customer()} {doc.project()} - Business Requirements Document"
    meta = {"title": title, "author": "PhoenixDX", "subject": f"Business Requirements Document for {doc.customer()}",
            "keywords": f"brd-version: {version}; prepared by PhoenixDX", "creator": "PhoenixDX Demo Builder",
            "producer": "PhoenixDX Demo Builder"}
    outline = [[1, "At a glance", pages["s:glance"]]] if "s:glance" in pages else []
    for key, num, ttl, _, app in doc.sections:
        outline.append([1, f"{'Appendix ' + num if app else num} {ttl}", pages[f"s:{key}"]])
        if key == "screens":
            for s in doc.screens:
                outline.append([2, f"{doc.scrnum[s['id']]} {html.unescape(doc.screen_title(s['id']))}",
                                pages[f"scr:{s['id']}"]])
    final = brd_pdf.optimise(pass_pdf, build / "brd.pdf", meta, outline)

    # ---- QA: measured checks, page renders, contact sheets
    figinfo = {"pages": {int(k[2:]): v for k, v in pages.items() if k.startswith("f:")},
               "screens": pages.get("s:screens"),
               "screenFigures": [f["n"] for f in doc.figures if f["kind"] == "screen"]}
    rep = brd_pdf.checks(final, private_names(root), {v for k, v in pages.items() if not k.startswith("f:")}, figinfo)
    # the printed words may name only capture sizes the figures were taken at (generated text included)
    rep["sizeClaims"] = [f"page {i} says \"{said}\" ({size})"
                         for i, text in enumerate(brd_pdf.page_texts(final), 1)
                         for said, size in brd_doc.size_claims(text, doc.capture_sizes())]
    if rep["sizeClaims"]:
        rep["problems"].append("A capture size no figure was taken at: " + "; ".join(rep["sizeClaims"][:6])
                               + ". The figures were captured at " + ", ".join(
                                   f"{w} by {h}" for w, h in sorted(doc.capture_sizes())) + ".")
    pngs = brd_pdf.render_pages(final, qa)
    sheets = brd_pdf.contact_sheets(pngs, qa)
    # the dry run saw every field; the last pass adds what needs the fresh measurements (storyboard crops)
    warnings = list(dict.fromkeys(list(warnings) + doc.warnings))
    if rep["thinPages"]:
        warnings.append(f"Pages {rep['thinPages']} end a section less than a fifth full (an orphaned row or card). "
                        "Look at them in the contact sheet.")
    rep.update({"version": version, "passes": passes, "contents": {k: v for k, v in pages.items() if not k.startswith("f:")},
                "figurePages": {k: v for k, v in pages.items() if k.startswith("f:")},
                "contactSheets": [p.name for p in sheets], "seconds": round(time.time() - t0, 1),
                "flowed": sorted(doc.flow_keys), "figuresFitted": {str(k): v for k, v in sorted(doc.fig_fit.items())},
                "pageOpened": sorted(doc.page_keys), "partsFirst": sorted(doc.parts_first),
                "screensReopened": sorted(doc.scr_newpage), "contentsTight": doc.tight_toc,
                "glanceLevel": doc.glance_level,
                "storyboardRegions": sum(1 for r in (doc.regions or {}).values() if r.get("rects")),
                "storyboardFaded": doc.faded_steps,
                "storyboardTrimmed": doc.trimmed_steps,
                "warnings": list(dict.fromkeys(warnings))})
    (qa / "report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    mb = rep["bytes"] / 1048576
    say(f"PDF: {rep['pages']} pages, {mb:.1f} MB, contents settled in {passes} passes, "
        f"{len(rep['figurePages'])} figures placed, {rep['links']['internal']} internal and "
        f"{rep['links']['external']} external links, {rep['figuresTagged']} tagged figures "
        f"({rep['figuresWithoutAlt']} without alt text)")
    say(f"QA: {len(pngs)} page renders and {len(sheets)} contact sheet(s) in 05_BRD/qa")
    report_problems([], warnings)
    if rep["problems"]:
        for p in rep["problems"]:
            say(f"  ERROR: {p}")
        return 1

    if a.draft or a.no_deliver:
        say(f"Not delivered ({'draft' if a.draft else '--no-deliver'}). Built file: {final}")
        return 0
    try:
        dest, moved = deliver(root, proj, final, version)
    except PermissionError:
        say("  ERROR: the BRD PDF is open in another program. Close it, then build again.")
        return 1
    if moved:
        say(f"previous version moved to {moved}")
    dcstate.log(root, f"brd v{version} built: {rep['pages']} pages, {mb:.1f} MB, {passes} passes")
    dcstate.stamp_built(root, "brd", dest, "build_brd.py")
    say(f"DELIVERED: {dest}")
    if a.open:
        open_file(dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
