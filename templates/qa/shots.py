"""Screenshots and headless measurements of the prototype.

Modes (run from the project root, or pass --project):

  python _tools/qa/shots.py
      BRD figures. Reads 05_BRD/figures.json, opens each figure's deep link with
      &shot=1, writes 05_BRD/shots/<id>.png and <id>.jpg (1500 px wide, quality 84).
      Fails if any figure shot is missing or older than the prototype file.
      --only fig-03,fig-07   recapture just these     --check   only check freshness

  python _tools/qa/shots.py --hashes
      Writes 03_Prototype/qa/hashes.json: every role x screen, the opening page and
      every scene, read from window.DEMO in a headless browser.

  python _tools/qa/shots.py --matrix [--viewports 1366x768,375x812]
      One screenshot per entry in 03_Prototype/qa/hashes.json per viewport into
      03_Prototype/qa/matrix/<WxH>/<id>.png, then labelled contact sheets into
      03_Prototype/qa/sheets/ (6 per sheet) for Claude to read.
      --hashes-file <path>  use another list (JSON list of strings or {id, hash})

  python _tools/qa/shots.py --probe [--viewports ...] [--hash "#/board?role=x"]
      Runs qa_probe.js headlessly: a temporary copy of the prototype with the probe
      embedded walks every role x screen and scene through window.DEMO and measures
      each one. Writes 03_Prototype/qa/probe-<WxH>.json and prints a summary.
      Exit 1 when any defect is found.

hashes.json shape (the prototype skill may write it too):
  [{"id": "dispatcher-board", "hash": "#/board?role=dispatcher", "kind": "screen",
    "role": "dispatcher", "screen": "board"}, ...]
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate, browser  # noqa: E402

HERE = Path(__file__).resolve().parent
PROBE_JS = HERE / "qa_probe.js"
ALL_VIEWPORTS = "1366x768,1440x900,1920x1080,2560x1440,768x1024,375x812"
JPEG_WIDTH = 1500
JPEG_QUALITY = 84


# ---------------------------------------------------------------- helpers

def say(msg: str = "") -> None:
    print(msg, flush=True)


def project(args) -> tuple[Path, dict]:
    root = Path(args.project).resolve() if args.project else dcstate.require_root()
    return root, dcstate.normalise(dcstate.load(root))


def prototype_file(root: Path, data: dict) -> Path:
    f = (data.get("prototype") or {}).get("file")
    if f and (root / f).is_file():
        return root / f
    return dcstate.deliverable_path(root, data, "prototype")


def viewports(spec: str) -> list[tuple[int, int]]:
    out = []
    for part in spec.split(","):
        part = part.strip().lower()
        if not part:
            continue
        m = re.fullmatch(r"(\d{3,4})x(\d{3,4})", part)
        if not m:
            raise SystemExit(f"Viewport '{part}' is not WIDTHxHEIGHT, for example 1440x900.")
        out.append((int(m.group(1)), int(m.group(2))))
    return out


def add_param(hash_: str, key: str, value: str) -> str:
    h = hash_ if hash_.startswith("#") else "#" + hash_
    h = re.sub(rf"([?&]){re.escape(key)}=[^&]*&?", r"\1", h).rstrip("&?")
    return h + ("&" if "?" in h else "?") + f"{key}={value}"


def safe_id(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", str(s)).strip("-")
    return s or "shot"


def to_jpeg(png: Path, jpg: Path, width: int = JPEG_WIDTH, quality: int = JPEG_QUALITY) -> Path:
    from PIL import Image
    with Image.open(png) as im:
        im = im.convert("RGB")
        width = min(width, im.width)   # never upscale a narrow (phone) shot
        if im.width != width:
            im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
        im.save(jpg, "JPEG", quality=quality, optimize=True, progressive=True)
    return jpg


def chrome(args: list[str], timeout: int) -> subprocess.CompletedProcess:
    """Headless browser with a throwaway profile (scrollbars kept, as people see them)."""
    exe = browser.find_browser()
    if not exe:
        raise SystemExit("No Chrome or Edge found. Install Google Chrome or set DC_BROWSER to its path.")
    with tempfile.TemporaryDirectory(prefix="dc-qa-") as profile:
        base = [exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                "--allow-file-access-from-files", "--force-prefers-reduced-motion",
                f"--user-data-dir={profile}"]
        return subprocess.run(base + args, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout)


RUNNER = """<script id="dc-qa-runner">window.DC_QA_NO_AUTORUN = true;
__PROBE__
;(function () {
  var opts = __OPTS__, mode = __MODE__;
  function finish(res) {
    var j;
    try { j = JSON.stringify(res); } catch (e) { j = JSON.stringify({ error: 'result could not be serialised: ' + e.message }); }
    if (window.parent !== window) { window.parent.postMessage({ dcqa: j }, '*'); return; }
    document.documentElement.innerHTML = '<head></head><body><pre id="dc-qa-out"></pre></body>';
    document.getElementById('dc-qa-out').textContent = j;
  }
  function run() {
    var p = mode === 'targets'
      ? DC_QA.waitReady(opts.readyTimeout).then(function () { return { targets: DC_QA.targets(opts), demoVersion: window.DEMO.version || null }; })
      : DC_QA.walk(opts);
    p.then(finish, function (e) { finish({ error: String((e && e.message) || e) }); });
  }
  if (document.readyState === 'complete') setTimeout(run, 0);
  else window.addEventListener('load', function () { setTimeout(run, 0); });
})();
</script>"""


# The page under test sits in an iframe of exactly WxH CSS px. Headless Chrome's own
# window has a minimum width (about 500 px) and lays the page out smaller than
# --window-size asks for, so an iframe is the only way to get an exact viewport.
FRAME = """<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;padding:0;overflow:hidden;background:#fff}
iframe{display:block;border:0;width:__W__px;height:__H__px}</style></head><body><iframe id="f" src="__SRC__"></iframe>
<script>window.addEventListener('message', function (e) {
  if (e.data && e.data.dcqaBoot) {
    var b = document.getElementById('dc-qa-boot') || document.body.appendChild(document.createElement('pre'));
    b.id = 'dc-qa-boot'; b.textContent = JSON.stringify(e.data.dcqaBoot); return;
  }
  if (!e.data || typeof e.data.dcqa !== 'string') return;
  var f = document.getElementById('f'); if (f) f.remove();
  var pre = document.createElement('pre'); pre.id = 'dc-qa-out'; pre.textContent = e.data.dcqa; document.body.appendChild(pre);
});</script></body></html>"""

# First thing in <head>: records load errors and reports whether the app and the probe
# came up, so a run that never finishes can say why.
EARLY = """<script id="dc-qa-early">window.__dcqaErr = [];
addEventListener('error', function (e) { __dcqaErr.push(String(e.message || (e.target && e.target.src) || e.type).slice(0, 200)); }, true);
addEventListener('load', function () { setTimeout(function () {
  if (window.parent === window) return;
  parent.postMessage({ dcqaBoot: { errors: __dcqaErr.slice(0, 5), demo: !!window.DEMO,
    ready: !!(window.DEMO && window.DEMO.ready), probe: !!window.DC_QA } }, '*');
}, 3000); });</script>"""


def frame_page(src_url: str, w: int, h: int, folder: Path) -> Path:
    fd, tmp = tempfile.mkstemp(prefix="dc-qa-frame-", suffix=".html", dir=folder)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(FRAME.replace("__W__", str(w)).replace("__H__", str(h))
                .replace("__SRC__", html.escape(src_url, quote=True)))
    return Path(tmp)


def capture(url: str, out: Path, w: int, h: int, scale: float, budget_ms: int, timeout: int) -> Path:
    """browser.screenshot frames every capture at its exact viewport, phone widths included."""
    return browser.screenshot(url, out, width=w, height=h, scale=scale, budget_ms=budget_ms, timeout=timeout)


def why_unfinished(dump: str, budget_ms: int) -> str:
    b = re.search(r'<pre id="dc-qa-boot">(.*?)</pre>', dump, re.S)
    if not b:
        return "the prototype did not load in the headless browser (no sign of life within the time allowed)"
    try:
        boot = json.loads(html.unescape(b.group(1)))
    except ValueError:
        boot = {}
    errs = "; ".join(boot.get("errors") or [])
    if errs and not boot.get("demo"):
        return f"the prototype raised script errors while loading and window.DEMO was never defined: {errs}"
    if not boot.get("demo"):
        return "window.DEMO is not defined: the prototype is not built on the starter contract or its script failed"
    if not boot.get("probe"):
        return ("the probe script never ran: something before </body> swallows it (an unclosed <script>, "
                "<style> or <template> tag)" + (f"; errors: {errs}" if errs else ""))
    if not boot.get("ready"):
        return "window.DEMO.ready never became true" + (f"; errors: {errs}" if errs else "")
    return f"the walk did not finish within {budget_ms} ms of page time: pass a bigger --budget or fewer pages"


def headless_eval(proto: Path, mode: str, opts: dict, size: tuple[int, int], budget_ms: int, timeout: int) -> dict:
    """Run the probe inside a temporary copy of the prototype and read the result from the dumped DOM."""
    page = proto.read_text(encoding="utf-8")
    code = PROBE_JS.read_text(encoding="utf-8").replace("</script", "<\\/script")
    inject = (RUNNER.replace("__PROBE__", code)
              .replace("__OPTS__", json.dumps(opts))
              .replace("__MODE__", json.dumps(mode)))
    i = page.lower().rfind("</body>")
    page = page[:i] + inject + page[i:] if i >= 0 else page + inject
    head = re.search(r"<head[^>]*>", page, re.I)
    j = head.end() if head else 0
    page = page[:j] + EARLY + page[j:]
    w, h = size
    with tempfile.TemporaryDirectory(prefix="dc-qa-run-") as d:
        copy = Path(d) / "page.html"
        copy.write_text(page, encoding="utf-8", newline="\n")
        fp = frame_page(browser.file_url(copy), w, h, Path(d))
        res = chrome([f"--window-size={w + 40},{h + 160}", f"--virtual-time-budget={budget_ms}", "--dump-dom",
                      browser.file_url(fp)], timeout)
    m = re.search(r'<pre id="dc-qa-out">(.*?)</pre>', res.stdout or "", re.S)
    if not m:
        return {"error": why_unfinished(res.stdout or "", budget_ms)}
    try:
        return json.loads(html.unescape(m.group(1)))
    except json.JSONDecodeError as e:
        return {"error": f"probe result was not JSON: {e}"}


def load_hashes(path: Path) -> list[dict]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        raw = raw.get("hashes") or raw.get("targets") or []
    out, seen = [], set()
    for i, item in enumerate(raw):
        if isinstance(item, str):
            item = {"hash": item}
        h = item.get("hash")
        if not h:
            continue
        base = safe_id(item.get("id") or re.sub(r"^#/?", "", h).replace("?", "-").replace("&", "-").replace("=", "-") or f"page-{i + 1}")
        sid, n = base, 2
        while sid in seen:
            sid, n = f"{base}-{n}", n + 1
        seen.add(sid)
        out.append({**item, "id": sid, "hash": h if h.startswith("#") else "#" + h})
    return out


# ---------------------------------------------------------------- modes

def mode_hashes(root: Path, proto: Path, args) -> Path:
    say("Reading roles, screens and scenes from the prototype...")
    res = headless_eval(proto, "targets", {"readyTimeout": 20000}, (1440, 900), 60000, args.timeout)
    if res.get("error"):
        raise SystemExit(f"Could not read window.DEMO: {res['error']}")
    out = root / "03_Prototype" / "qa" / "hashes.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res["targets"], indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    kinds: dict[str, int] = {}
    for t in res["targets"]:
        kinds[t.get("kind", "?")] = kinds.get(t.get("kind", "?"), 0) + 1
    say(f"hashes.json: {len(res['targets'])} pages ({', '.join(f'{v} {k}' for k, v in kinds.items())}) -> {out}")
    return out


def ensure_hashes(root: Path, proto: Path, args) -> Path:
    if args.hashes_file:
        p = Path(args.hashes_file)
        if not p.is_file():
            raise SystemExit(f"No hashes file at {p}")
        return p
    p = root / "03_Prototype" / "qa" / "hashes.json"
    if not p.is_file() or p.stat().st_mtime < proto.stat().st_mtime:
        mode_hashes(root, proto, args)
    return p


def mode_matrix(root: Path, proto: Path, args) -> int:
    hp = ensure_hashes(root, proto, args)
    pages = load_hashes(hp)
    if args.roles:
        keep = set(args.roles.split(","))
        pages = [p for p in pages if not p.get("role") or p.get("role") in keep]
    vps = viewports(args.viewports)
    qa = root / "03_Prototype" / "qa"
    jobs = []
    for (w, h) in vps:
        folder = qa / "matrix" / f"{w}x{h}"
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.png"):
            old.unlink()
        for p in pages:
            hsh = add_param(p["hash"], "shot", "1") if args.shot else p["hash"]
            jobs.append((browser.file_url(proto, hsh), folder / f"{p['id']}.png", w, h))
    say(f"Capturing {len(pages)} pages x {len(vps)} viewports = {len(jobs)} screenshots...")
    failed = []

    def one(job):
        url, out, w, h = job
        try:
            capture(url, out, w, h, 1, args.budget or 8000, args.timeout)
        except Exception as e:  # report every failure, keep going
            failed.append(f"{out.parent.name}/{out.name}: {e}")

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        list(ex.map(one, jobs))
    say(f"Done in {time.time() - t0:.0f} s, {len(jobs) - len(failed)} ok, {len(failed)} failed.")
    for f in failed:
        say(f"  FAILED {f}")
    if not args.no_sheets:
        import contact_sheet
        labels = {p["id"]: p["hash"] for p in pages}
        for (w, h) in vps:
            folder = qa / "matrix" / f"{w}x{h}"
            sheets = contact_sheet.make_sheets(sorted(folder.glob("*.png")), qa / "sheets", prefix=f"{w}x{h}",
                                               labels=labels, title=f"{w}x{h}")
            for s in sheets:
                say(f"sheet {s}")
    return 1 if failed else 0


def summarise(results: dict[str, dict]) -> tuple[int, list[str]]:
    lines, total = [], 0
    merged: dict[tuple, dict] = {}
    for vp, res in results.items():
        if res.get("error"):
            lines.append(f"{vp}: ERROR {res['error']}")
            total += 1
            continue
        n = res.get("total", 0)
        total += n
        tops = ", ".join(f"{k} {v}" for k, v in sorted((res.get("totals") or {}).items(), key=lambda kv: -kv[1]))
        lines.append(f"{vp}: {res.get('to', 0) - res.get('from', 0)} pages, {n} defects"
                     + (f" ({tops})" if tops else ""))
        for d in res.get("defects") or []:
            key = (d.get("type"), d.get("selector"), d.get("other") or d.get("url") or d.get("term") or "")
            e = merged.setdefault(key, {"d": d, "vps": [], "pages": set()})
            e["vps"].append(vp)
            e["pages"].update(d.get("pages") or [])
    if merged:
        lines.append("")
        lines.append("Defects (type | where | what | viewports | pages):")
        for (typ, sel, _), e in sorted(merged.items(), key=lambda kv: (kv[0][0] or "", kv[0][1] or "")):
            d = e["d"]
            what = d.get("detail") or ""
            if d.get("text"):
                what += f' "{d["text"]}"'
            if d.get("url"):
                what += f" {d['url']}"
            pages = sorted(e["pages"])
            lines.append(f"- {typ} | {sel or '-'} | {what} | {','.join(e['vps'])} | "
                         f"{','.join(pages[:4])}{' +' + str(len(pages) - 4) if len(pages) > 4 else ''}")
    return total, lines


def mode_probe(root: Path, proto: Path, args) -> int:
    vps = viewports(args.viewports)
    opts: dict = {"compact": True, "readyTimeout": 20000}
    if not args.no_leaks:
        opts["leakTerms"] = True
    if args.hash:
        opts["targets"] = [{"id": safe_id(re.sub(r"^#/?", "", h)) or "page", "hash": h, "kind": "page"} for h in args.hash]
    elif args.hashes_file:
        opts["targets"] = load_hashes(Path(args.hashes_file))
    if args.roles:
        opts["roles"] = args.roles.split(",")
    if args.kinds:
        opts["kinds"] = args.kinds.split(",")
    qa = root / "03_Prototype" / "qa"
    qa.mkdir(parents=True, exist_ok=True)
    if not args.json:
        say(f"Measuring the prototype headlessly at {len(vps)} viewport(s)...")
    results: dict[str, dict] = {}

    def one(vp):
        w, h = vp
        res = headless_eval(proto, "walk", opts, vp, args.budget or 600000, args.timeout)
        (qa / f"probe-{w}x{h}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        results[f"{w}x{h}"] = res

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=min(args.workers, len(vps))) as ex:
        list(ex.map(one, vps))
    ordered = {f"{w}x{h}": results[f"{w}x{h}"] for (w, h) in vps}
    total, lines = summarise(ordered)
    if args.json:
        print(json.dumps({"total": total, "viewports": {k: {"total": v.get("total"), "totals": v.get("totals"),
                                                             "error": v.get("error")} for k, v in ordered.items()}},
                         indent=1))
    else:
        for line in lines:
            say(line)
        say(f"\n{total} defect(s) in {time.time() - t0:.0f} s. Full results: {qa}{os.sep}probe-<viewport>.json")
    return 1 if total else 0


def mode_figures(root: Path, proto: Path, args) -> int:
    figs_path = root / "05_BRD" / "figures.json"
    if not figs_path.is_file():
        raise SystemExit("No 05_BRD/figures.json yet. The BRD step writes it from the prototype's scenes.")
    figs = json.loads(figs_path.read_text(encoding="utf-8"))
    if isinstance(figs, dict):
        figs = figs.get("figures", [])
    shots = root / "05_BRD" / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    only = set(args.only.split(",")) if args.only else None
    if not args.check:
        todo = [f for f in figs if not only or f.get("id") in only]
        say(f"Capturing {len(todo)} figure(s) from {proto.name}...")
        failed = []

        def one(f):
            fid = safe_id(f["id"])
            png = shots / f"{fid}.png"
            try:
                url = browser.file_url(proto, add_param(f.get("hash") or "#/", "shot", "1"))
                capture(url, png, int(f.get("width") or 1440), int(f.get("height") or 900),
                        args.scale, args.budget or 12000, args.timeout)
                to_jpeg(png, shots / f"{fid}.jpg")
            except Exception as e:
                failed.append(f"{fid}: {e}")

        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            list(ex.map(one, todo))
        for f in failed:
            say(f"  FAILED {f}")
    # freshness: every figure needs a png and jpg no older than the prototype
    pm = proto.stat().st_mtime
    problems = []
    for f in figs:
        fid = safe_id(f["id"])
        for ext in ("png", "jpg"):
            p = shots / f"{fid}.{ext}"
            if not p.is_file():
                problems.append(f"missing {p.name}")
            elif p.stat().st_mtime < pm:
                problems.append(f"stale {p.name} (older than the prototype)")
    wanted = {safe_id(f["id"]) for f in figs}
    orphans = sorted(p.name for p in shots.glob("*.png") if p.stem not in wanted)
    bad = {p.split()[1].rsplit(".", 1)[0] for p in problems}
    say(f"{len(figs)} figure(s): {len(figs) - len(bad)} fresh, {len(bad)} missing or stale.")
    for p in problems:
        say(f"  {p}")
    if orphans:
        say(f"  note: {len(orphans)} shot(s) no longer in figures.json: {', '.join(orphans[:6])}")
    return 1 if problems else 0


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Prototype screenshots and headless QA.")
    ap.add_argument("--project", help="project root (default: found from the current folder)")
    ap.add_argument("--matrix", action="store_true", help="role x screen screenshots + contact sheets")
    ap.add_argument("--probe", action="store_true", help="headless qa_probe.js walk per viewport")
    ap.add_argument("--hashes", action="store_true", help="write 03_Prototype/qa/hashes.json from window.DEMO")
    ap.add_argument("--hashes-file", help="list of pages to use instead of 03_Prototype/qa/hashes.json")
    ap.add_argument("--hash", action="append", help="probe only this deep link (repeatable)")
    ap.add_argument("--roles", help="only these role ids, comma separated")
    ap.add_argument("--kinds", help="probe only: opening,screen,scene")
    ap.add_argument("--viewports", default=ALL_VIEWPORTS)
    ap.add_argument("--shot", action="store_true", help="matrix: add &shot=1 (hide presenter affordances)")
    ap.add_argument("--no-sheets", action="store_true")
    ap.add_argument("--no-leaks", action="store_true", help="probe: skip the audience-leak word check")
    ap.add_argument("--only", help="figures: ids to recapture, comma separated")
    ap.add_argument("--check", action="store_true", help="figures: only check freshness")
    ap.add_argument("--scale", type=float, default=1.5, help="figures: device scale factor")
    ap.add_argument("--workers", type=int, default=min(6, os.cpu_count() or 2))
    ap.add_argument("--budget", type=int, help="virtual time budget per page in ms")
    ap.add_argument("--timeout", type=int, default=300, help="real seconds before a browser run is abandoned")
    ap.add_argument("--json", action="store_true", help="probe: print a JSON summary")
    args = ap.parse_args(argv)
    root, data = project(args)
    proto = prototype_file(root, data)
    if not proto.is_file():
        raise SystemExit(f"No prototype yet at {proto}")
    if args.hashes and not (args.matrix or args.probe):
        mode_hashes(root, proto, args)
        return 0
    if args.probe:
        return mode_probe(root, proto, args)
    if args.matrix:
        return mode_matrix(root, proto, args)
    return mode_figures(root, proto, args)


if __name__ == "__main__":
    sys.exit(main())
