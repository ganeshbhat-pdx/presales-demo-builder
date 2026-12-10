"""Check a Demo Builder prototype file before anyone sees it.

    python _tools/prototype/check_proto.py                 # the project's prototype
    python _tools/prototype/check_proto.py <file.html>     # any file
    python _tools/prototype/check_proto.py --scenes        # also boot every scene in a headless browser
    python _tools/prototype/check_proto.py --no-browser    # static checks only

Static checks: every script parses (node --check, each one and all together, so two
scripts declaring the same name are caught), JSON blocks are valid, no external URLs
(src/href/@import/url() over http, https or //), no type=module or import/export, no
network calls, no em or en dashes (literal or escaped), window.DEMO is defined, the
three briefing slots exist exactly once, the credit line, PROTOTYPE chip and "All data
is fictional" are present, size is under 16 MB, and no private name appears.
Runtime check (when Chrome or Edge is found): the page boots, sets data-demo-ready and
raises no script errors, and every scene named in 02_Requirements/reqs.json exists in
window.DEMO.scenes; with --scenes, every scene deep link is opened and must land on the
right screen as the right person with no errors. The live previews (the opening's hero and
every still inside the story) are measured too: their text must reach 4.5:1 against what is
behind it, so a preview can never inherit light text from the dark story around it. QA's
probe skips previews (they are inert), so this is the only place they are measured.

Provenance (inside a project): every "What you gave us" card on the opening must name its
file in 00_Inputs (DATA.opening.gave[].file, a name or glob, or a list of them), and the
hero's old side must either name its screenshot there (legacy.file) or be marked
illustrative, with a caption that does not claim a screenshot was sent. Either failing is a
FAIL: the opening may never claim material the customer did not give. While the sources are
still exactly the starter's own sample (straight after splice.py --init) they are warnings, so
early splices are not refused; once edited, a mismatch fails. Inputs with no card are a warning.

With --scenes, every scene and every role's home is also opened at 375 x 812 and 1440 x 900
and each text cell is measured against its own text: a cell squeezed narrower than its text
(text spilling out over its neighbours, or a cell a few pixels wide) fails.

New build (project.json projectType "new-build", DESIGN.md 16.3): the opening must tell what you
told us, the day today and the day with the app; it fails when the opening labels or counts anything as
kept or fixed, when DATA.opening.journey has no before or after, when the counted steps, hand-offs and
waits differ from the brief's "Before and after" line (02_Requirements/brief.md), when an illustrative
step or wait carries no visible "Illustrative" mark, or when a step of the day with the app names a
scene the prototype does not have. A modernisation is checked exactly as before.

Exit code 0 when nothing failed. Warnings never fail the check.
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate, browser  # noqa: E402

LIMIT = 16 * 1024 * 1024
WARN_SIZE = 12 * 1024 * 1024

DASH_CHARS = "\u2012\u2013\u2014\u2015"
DASH_PATTERNS = [
    (re.compile("[" + DASH_CHARS + "]"), "dash character"),
    (re.compile(r"\\u201[2-5]", re.I), "escaped dash (\\u2013 or \\u2014)"),
    (re.compile(r"\\u\{201[2-5]\}", re.I), "escaped dash (\\u{2014})"),
    (re.compile(r"&(?:mdash|ndash|horbar);", re.I), "HTML dash entity"),
    (re.compile(r"&#(?:821[0-3]|x201[2-5]);", re.I), "numeric dash entity"),
    (re.compile(r"\\201[2-5](?![0-9a-f])", re.I), "CSS escaped dash (\\2014)"),
]
SCRIPT_RE = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.I | re.S)
ATTR_RE = re.compile(r"""([\w:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?""")
EXTERNAL = [
    (re.compile(r"""\b(?:src|href|xlink:href|action|poster|srcset|data)\s*=\s*["']?\s*(?:https?:)?//""", re.I), "external link in an attribute"),
    (re.compile(r"""url\(\s*["']?\s*(?:https?:)?//""", re.I), "external url() in CSS"),
    (re.compile(r"@import\b", re.I), "@import in CSS"),
    (re.compile(r"""\bfetch\s*\(\s*["'`]\s*(?:https?:)?//""", re.I), "fetch() to the network"),
    (re.compile(r"\bXMLHttpRequest\b"), "XMLHttpRequest"),
    (re.compile(r"\bnew\s+WebSocket\b"), "WebSocket"),
    (re.compile(r"\bnew\s+EventSource\b"), "EventSource"),
    (re.compile(r"\bsendBeacon\s*\("), "navigator.sendBeacon"),
    (re.compile(r"""\bimport\s*\(\s*["'`]"""), "dynamic import()"),
]
MODULE_SYNTAX = re.compile(r"^\s*(?:import\s+[\w{*'\"]|export\s+(?:default|const|let|var|function|class|\{|\*))", re.M)
PLATFORM = re.compile(r"\b(?:OutSystems|ODC|Developer Cloud|Mendix|Power Apps|Appian)\b")
SLOTS = {
    "dc-briefing-css": ("style", None),
    "dc-briefing-data": ("script", "application/json"),
    "dc-briefing-js": ("script", ""),
}


class Report:
    def __init__(self, quiet: bool = False):
        self.fails: list[str] = []
        self.warns: list[str] = []
        self.quiet = quiet

    def ok(self, msg: str) -> None:
        if not self.quiet:
            print(f"  OK    {msg}")

    def fail(self, msg: str) -> None:
        self.fails.append(msg)
        print(f"  FAIL  {msg}")

    def warn(self, msg: str) -> None:
        self.warns.append(msg)
        print(f"  WARN  {msg}")


def attrs_of(s: str) -> dict:
    out = {}
    for m in ATTR_RE.finditer(s or ""):
        name = m.group(1).lower()
        val = next((g for g in m.group(2, 3, 4) if g is not None), "")
        out[name] = val
    return out


def line_of(text: str, idx: int) -> int:
    return text.count("\n", 0, idx) + 1


def human(n: int) -> str:
    return f"{n / 1024 / 1024:.1f} MB" if n >= 1024 * 1024 else f"{n / 1024:.0f} KB"


def strip_tags(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]{0,400}>", "", text))


def find_target(arg: str | None, project: str | None) -> tuple[Path, Path | None]:
    if arg:
        p = Path(arg).resolve()
        return p, dcstate.find_root(p.parent)
    root = Path(project).resolve() if project else dcstate.require_root()
    data = dcstate.normalise(dcstate.load(root))
    name = (data.get("prototype") or {}).get("file") or dcstate.deliverable_name(data, "prototype")
    return root / name, root


def node_check(code: str, label: str, rep: Report, first_line: int | None = None) -> bool:
    """node --check on one script. .cjs so Node never treats it as a module."""
    node = shutil.which("node")
    if not node:
        return True
    with tempfile.TemporaryDirectory(prefix="dc-check-") as d:
        f = Path(d) / "script.cjs"
        f.write_text(code, encoding="utf-8")
        r = subprocess.run([node, "--check", str(f)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            err = (r.stderr or r.stdout).strip().splitlines()
            m = next((re.search(r"script\.cjs:(\d+)", x) for x in err if re.search(r"script\.cjs:(\d+)", x)), None)
            why = next((x for x in err if "Error" in x), err[-1] if err else "syntax error").strip()
            where = ""
            if m and first_line is not None:
                where = f" at line {first_line + int(m.group(1)) - 1} of the file"
            elif m:
                where = f" at line {m.group(1)} of the joined scripts"
            rep.fail(f"{label} does not parse{where}: {why}")
            return False
    return True


def without_comments(text: str) -> str:
    """HTML comments blanked out (newlines kept, so line numbers still match)."""
    return re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)


def static_checks(path: Path, root: Path | None, rep: Report) -> dict:
    raw = path.read_bytes()
    text = raw.decode("utf-8", errors="replace")
    markup = without_comments(text)
    info: dict = {"text": text}

    # size
    n = len(raw)
    if n > LIMIT:
        rep.fail(f"size {human(n)} is over the 16 MB limit")
    elif n > WARN_SIZE:
        rep.warn(f"size {human(n)}, close to the 16 MB limit")
    else:
        rep.ok(f"size {human(n)} (limit 16 MB)")

    # dashes, in the content and in the file name
    hits = []
    for rx, what in DASH_PATTERNS:
        for m in rx.finditer(text):
            hits.append((m.start(), what))
    if any(c in path.name for c in DASH_CHARS):
        rep.fail("the file name contains an em or en dash")
    if hits:
        hits.sort()
        where = ", ".join(f"line {line_of(text, i)} ({w})" for i, w in hits[:6])
        rep.fail(f"{len(hits)} em or en dash(es) found: {where}{' ...' if len(hits) > 6 else ''}")
    else:
        rep.ok("no em or en dashes")

    # scripts
    scripts = [(attrs_of(m.group(1)), m.group(2), m.start()) for m in SCRIPT_RE.finditer(markup)]
    classic, jsons, bad, starts = [], 0, False, {}
    for a, body, at in scripts:
        typ = (a.get("type") or "").strip().lower()
        sid = a.get("id") or f"script at line {line_of(text, at)}"
        if "src" in a:
            rep.fail(f"{sid} loads an external file (src=); everything must be inline")
            bad = True
            continue
        if typ == "module":
            rep.fail(f"{sid} is type=module; classic scripts only")
            bad = True
            continue
        if typ in ("application/json", "application/ld+json"):
            try:
                json.loads(body.strip() or "null")
                jsons += 1
            except ValueError as e:
                rep.fail(f"{sid} is not valid JSON: {e}")
                bad = True
            continue
        if typ not in ("", "text/javascript", "application/javascript"):
            continue
        if MODULE_SYNTAX.search(body):
            rep.fail(f"{sid} uses import or export; classic scripts only")
            bad = True
        classic.append((sid, body))
        starts[sid] = line_of(markup, at) + (markup[at:at + 2000].split(">", 1)[0].count("\n"))
    parsed = all([node_check(b, s, rep, starts.get(s)) for s, b in classic if b.strip()])
    if classic and parsed and len([b for _, b in classic if b.strip()]) > 1:
        parsed = node_check("\n;\n".join(b for _, b in classic if b.strip()), "the scripts together (a name declared twice?)", rep)
    if not shutil.which("node"):
        rep.warn("node was not found, so script syntax was not checked")
    elif parsed and not bad:
        rep.ok(f"scripts: {len(classic)} classic script(s) parse, {jsons} JSON block(s) valid")

    # module scripts anywhere (belt and braces: attribute order varies)
    if re.search(r"<script[^>]*\btype\s*=\s*[\"']?module", markup, re.I):
        if not bad:
            rep.fail("a script has type=module")

    # external references and network calls
    ext = []
    for rx, what in EXTERNAL:
        for m in rx.finditer(text):
            ext.append(f"line {line_of(text, m.start())} ({what})")
    if ext:
        rep.fail(f"{len(ext)} external reference(s): {', '.join(ext[:6])}{' ...' if len(ext) > 6 else ''}")
    else:
        rep.ok("no external URLs, imports or network calls")
    if re.search(r"\bfetch\s*\(", text) and not any("fetch" in e for e in ext):
        rep.warn("fetch() is used; make sure it only reads data: URLs")

    # window.DEMO
    if re.search(r"window\.DEMO\s*=", "\n".join(b for _, b in classic)):
        rep.ok("window.DEMO is defined")
    else:
        rep.fail("window.DEMO is not defined (QA, screenshots and the run-sheet need it)")

    # briefing slots, exact ids, exactly once, right tags
    for sid, (tag, typ) in SLOTS.items():
        found = []
        for m in re.finditer(r"<(style|script)\b([^>]*)>", markup, re.I):
            a = attrs_of(m.group(2))
            if a.get("id") == sid:
                found.append((m.group(1).lower(), (a.get("type") or "").lower()))
        if len(found) != 1:
            rep.fail(f'briefing slot id="{sid}" found {len(found)} times (needs exactly one)')
        elif found[0][0] != tag or (typ is not None and found[0][1] != typ):
            rep.fail(f'briefing slot id="{sid}" must be a <{tag}{" type=" + typ if typ else ""}>')
    if not any(f.startswith("briefing slot") for f in rep.fails):
        rep.ok("the three briefing slots are in place")

    # honesty markers: searched with comments removed, so a comment that mentions them can't count
    plain = strip_tags(re.sub(r"/\*.*?\*/", " ", markup, flags=re.S))
    missing = []
    if not re.search(r"prepared by phoenixdx for", plain, re.I):
        missing.append('"Prepared by PhoenixDX for <Customer>"')
    if "PROTOTYPE" not in plain:
        missing.append("the PROTOTYPE chip")
    if not re.search(r"all data is fictional", plain, re.I):
        missing.append('"All data is fictional"')
    if missing:
        rep.fail("missing " + ", ".join(missing))
    else:
        rep.ok("credit line, PROTOTYPE chip and 'All data is fictional' present")

    m = PLATFORM.search(plain)
    if m:
        rep.warn(f'mentions "{m.group(0)}" (line {line_of(text, text.find(m.group(0)))}); never claim the prototype was built on a platform')

    # leftovers from the starter
    if path.name != "starter.html":
        if re.search(r"\bstarter\s*:\s*true\b", text):
            rep.warn("DATA.meta.starter is still true: the sample content may not be fully replaced")
        leg = re.search(r'<script\s+id="dc-legacy"[^>]*>(.*?)</script>', markup, re.S)
        if leg and '"sample": true' in leg.group(1).replace('"sample":true', '"sample": true'):
            rep.warn("the legacy screenshot slot still holds the starter's sample image")

    # private names (real people found in the inputs)
    if root:
        pn = Path(root) / ".demo-builder" / "private-names.txt"
        if pn.is_file():
            names = [x.strip() for x in pn.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]
            found = [nm for nm in names if re.search(r"(?<![\w])" + re.escape(nm) + r"(?![\w])", text, re.I)]
            if found:
                rep.fail(f"{len(found)} real person's name(s) from the inputs appear in the prototype: {', '.join(found[:5])}")
            else:
                rep.ok(f"none of the {len(names)} private name(s) appear")
    return info


def dump_dom(url: str, budget_ms: int = 6000, timeout: int = 60) -> str:
    exe = browser.find_browser()
    if not exe:
        raise RuntimeError("no browser")
    with tempfile.TemporaryDirectory(prefix="dc-check-") as profile:
        args = [exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                "--allow-file-access-from-files", "--force-prefers-reduced-motion", f"--user-data-dir={profile}",
                "--window-size=1440,900", f"--virtual-time-budget={budget_ms}", "--dump-dom", url]
        r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return r.stdout or ""


def html_attrs(dom: str) -> dict:
    m = re.search(r"<html\b([^>]*)>", dom, re.I)
    return {k: htmllib.unescape(v) for k, v in attrs_of(m.group(1)).items()} if m else {}


def scene_key(h: str) -> tuple:
    """(screen, scene, role) from a deep link, whatever the parameter order."""
    m = re.match(r"#/([\w-]*)(?:\?(.*))?$", (h or "").strip())
    if not m:
        return ("", "", "")
    q = dict(x.split("=", 1) for x in (m.group(2) or "").split("&") if "=" in x)
    return (m.group(1) or "welcome", q.get("scene", ""), q.get("role", ""))


def reqs_scenes(root: Path | None) -> list[tuple[str, str]]:
    """Every scene deep link the requirement register expects: [(req id, hash)]."""
    if not root:
        return []
    p = Path(root) / "02_Requirements" / "reqs.json"
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return []
    return [(r.get("id", "?"), r["scene"]) for r in data.get("requirements", []) if r.get("scene")]


# Measures the text inside every live preview (.pv): the hero and each story beat that holds one.
PREVIEW_PROBE = r"""<script>
(function(){
  function parse(c){ c=String(c||"").trim(); let m=c.match(/^rgba?\(([^)]+)\)/i);
    if(m){ const p=m[1].split(/[\s,\/]+/).filter(Boolean).map(parseFloat); return [p[0],p[1],p[2],p.length>3?p[3]:1]; }
    m=c.match(/^color\(srgb\s+([^)]+)\)/i);
    if(m){ const p=m[1].split(/[\s\/]+/).filter(Boolean).map(parseFloat); return [p[0]*255,p[1]*255,p[2]*255,p.length>3?p[3]:1]; }
    return null; }
  function lum(c){ const f=v=>{ v/=255; return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4); }; return 0.2126*f(c[0])+0.7152*f(c[1])+0.0722*f(c[2]); }
  function over(top,bot){ const a=top[3]; return [top[0]*a+bot[0]*(1-a),top[1]*a+bot[1]*(1-a),top[2]*a+bot[2]*(1-a),1]; }
  function bgOf(el){ const layers=[]; for(let n=el;n&&n.nodeType===1;n=n.parentElement){ const c=parse(getComputedStyle(n).backgroundColor); if(c&&c[3]>0){ layers.push(c); if(c[3]>=1) break; } }
    let b=[255,255,255,1]; for(let i=layers.length-1;i>=0;i--) b=over(layers[i],b); return b; }
  function measure(where){ const out=[]; document.querySelectorAll(where+" .pv").forEach(pv=>{
      pv.querySelectorAll("*").forEach(el=>{ if(el.closest(".nofit")) return;
        const own=[...el.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()); if(!own) return;
        const cs=getComputedStyle(el); if(cs.visibility!=="visible"||!el.getClientRects().length) return;
        let op=1; for(let n=el;n&&n!==pv.parentElement;n=n.parentElement) op*=parseFloat(getComputedStyle(n).opacity); if(op<0.99) return;
        const fg=parse(cs.color); if(!fg) return; const bg=bgOf(el), f=over(fg,bg);
        const l1=lum(f), l2=lum(bg), r=(Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05);
        out.push({r:Math.round(r*100)/100,t:el.textContent.trim().slice(0,40),where}); }); }); return out; }
  async function run(){
    const all=[];
    await DEMO.go("#/welcome?shot=1"); await new Promise(r=>setTimeout(r,300)); all.push(...measure(".ba-stage"));
    if(typeof storyOpen==="function"&&typeof storyBeats==="function"){ const n=storyBeats().length;
      for(let i=0;i<n;i++){ storyOpen(i); await new Promise(r=>setTimeout(r,250)); all.push(...measure("#story")); } storyClose(true); }
    const bad=all.filter(x=>x.r<4.5).sort((a,b)=>a.r-b.r), h=document.documentElement;
    h.setAttribute("data-pv-n",String(all.length)); h.setAttribute("data-pv-min",String(all.length?Math.min(...all.map(x=>x.r)):0));
    h.setAttribute("data-pv-bad",JSON.stringify(bad.slice(0,5))); h.setAttribute("data-pv-badn",String(bad.length));
  }
  (function go(){ if(!(window.DEMO&&window.DEMO.ready)) return setTimeout(go,50); run().catch(e=>document.documentElement.setAttribute("data-pv-error",String(e))); })();
})();
</script>"""


def preview_contrast(path: Path, rep: Report) -> None:
    """Text inside live previews, measured in a headless browser on a temporary copy."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if "</body>" not in text:
        return
    with tempfile.TemporaryDirectory(prefix="dc-check-") as d:
        tmp = Path(d) / "preview-probe.html"
        tmp.write_text(text.replace("</body>", PREVIEW_PROBE + "\n</body>", 1), encoding="utf-8")
        try:
            a = html_attrs(dump_dom(browser.file_url(tmp, "#/"), budget_ms=20000, timeout=120))
        except Exception as e:
            rep.warn(f"the live previews could not be measured: {e}")
            return
    if a.get("data-pv-error"):
        rep.warn(f"the live previews could not be measured: {a['data-pv-error'][:120]}")
        return
    if "data-pv-n" not in a:
        rep.warn("the live previews could not be measured (the measuring script did not finish)")
        return
    n, badn = int(a.get("data-pv-n") or 0), int(a.get("data-pv-badn") or 0)
    if not n:
        rep.ok("no live previews to measure")
        return
    if badn:
        try:
            worst = json.loads(a.get("data-pv-bad") or "[]")
        except ValueError:
            worst = []
        where = "; ".join(f'"{w.get("t", "")}" {w.get("r")}:1' for w in worst[:3])
        rep.fail(f"{badn} of {n} text element(s) inside live previews fall below 4.5:1 (lowest {a.get('data-pv-min')}:1): {where}")
    else:
        rep.ok(f"live previews: {n} text elements measured, lowest {float(a.get('data-pv-min') or 0):.2f}:1 (4.5:1 needed)")


BRIEF_BA = re.compile(r"Before and after:\**\s*today\s+(\d+)\s+steps?,\s*(\d+)\s+hand-offs?\s+and\s+(\d+)\s+waits?;\s*with\s+.+?\s+(\d+)\s+steps?,\s*(\d+)\s+hand-offs?\s+and\s+(\d+)\s+waits?", re.I | re.S)


def project_type(root: Path | None) -> str:
    if not root:
        return ""
    try:
        return str(dcstate.load(root).get("projectType") or "")
    except Exception:
        return ""


def newbuild_checks(a: dict, dom: str, root: Path | None, rep: Report) -> None:
    """A new build's opening (DESIGN.md 16.3): no kept or fixed, the two days present and counted
    the same as the brief, illustrative steps marked, every step of the new day a real scene."""
    kind = a.get("data-demo-type", "")
    if kind != "new-build":
        rep.fail(f'project.json says this is a new build, but the prototype tells a {kind or "modernisation"} opening: set DATA.projectType = "new-build"')
        return
    op = dom[dom.find('class="op"'):] if 'class="op"' in dom else dom
    op = re.sub(r"<(script|style)\b.*?</\1>", " ", op, flags=re.S | re.I)
    hits = re.findall(r'class="tr-tag">\s*(kept|fixed)\s*<', op, re.I) + re.findall(r">\s*(Kept|Fixed)\s*<b>", op)
    plain = re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", op)))
    hits += re.findall(r"\b(kept, fixed|kept and fixed|what we kept|what we fixed)\b", plain, re.I)
    if hits:
        rep.fail(f"a new build's opening labels things as kept or fixed ({', '.join(sorted(set(h.lower() for h in hits)))}); everything in a new build is new")
    else:
        rep.ok("new build: nothing on the opening is labelled kept or fixed")
    try:
        J = json.loads(a.get("data-demo-journey") or "null")
    except ValueError:
        J = None
    if not J or not J.get("before") or not J.get("after"):
        rep.fail("a new build needs DATA.opening.journey.before (the day today) and .after (the day with the app)")
        return
    b, w = J["before"], J["after"]
    line = f'today {b["steps"]} steps, {b["handoffs"]} hand-offs, {b["waits"]} waits; with the app {w["steps"]}, {w["handoffs"]}, {w["waits"]}'
    brief = Path(root) / "02_Requirements" / "brief.md" if root else None
    if brief and brief.is_file():
        m = BRIEF_BA.search(brief.read_text(encoding="utf-8", errors="replace"))
        if not m:
            rep.warn("02_Requirements/brief.md has no \"Before and after\" line to hold the opening's counts to")
        else:
            want = tuple(int(x) for x in m.groups())
            have = (b["steps"], b["handoffs"], b["waits"], w["steps"], w["handoffs"], w["waits"])
            if want != have:
                rep.fail(f"the opening counts {line}, but the brief says today {want[0]}, {want[1]}, {want[2]}; with the app {want[3]}, {want[4]}, {want[5]}")
            else:
                rep.ok(f"new build: the two days count the same as the brief ({line})")
    else:
        rep.warn("no 02_Requirements/brief.md, so the opening's counts were not compared with it")
    sec = dom[dom.find('id="op-today"'):dom.find('id="op-withapp"')] if 'id="op-today"' in dom else ""
    marks = len(re.findall(r'class="pc-ill"', sec))
    if b.get("illustrative") and marks < b["illustrative"]:
        rep.fail(f'{b["illustrative"]} step(s) or wait(s) of the day today are illustrative, but the page marks only {marks}')
    elif b.get("illustrative"):
        rep.ok(f'new build: {b["illustrative"]} illustrative step(s) or wait(s), each marked "Illustrative"')
    have = {tuple(scene_key(h)[:2]) for h in (a.get("data-demo-scenes") or "").split()}
    missing = [s for s in (w.get("scenes") or []) if tuple(s.split(".", 1)) not in have]
    if missing:
        rep.fail(f"{len(missing)} step(s) of the day with the app name a scene the prototype does not have: {', '.join(missing[:5])}")
    elif w.get("scenes"):
        rep.ok(f'new build: every step of the day with the app opens its scene ({len(w["scenes"])})')


def input_files(root: Path) -> list[Path]:
    """Everything the customer supplied: 00_Inputs without its README and the _extracted dumps."""
    base = Path(root) / "00_Inputs"
    out = []
    for p in sorted(base.rglob("*")):
        rel = p.relative_to(base)
        if not p.is_file() or rel.parts[0] == "_extracted" or (len(rel.parts) == 1 and p.name.lower() == "readme.md"):
            continue
        out.append(p)
    return out


def matches(pattern: str, files: list[Path], base: Path) -> list[Path]:
    """Files in 00_Inputs matching a name or glob, compared case-insensitively (Windows)."""
    import fnmatch
    pat = pattern.replace("\\", "/").strip().lstrip("./").lower()
    if pat.startswith("00_inputs/"):
        pat = pat[len("00_inputs/"):]
    return [f for f in files if fnmatch.fnmatchcase(f.relative_to(base).as_posix().lower(), pat)
            or ("/" not in pat and fnmatch.fnmatchcase(f.name.lower(), pat))]


GAVE_RE = re.compile(r"\n\s*gave:\s*\[(.*?)\n\s*\],", re.S)
LEGACY_RE = re.compile(r"\n\s*legacy:\s*\{[^\n]*")


def starter_sources_untouched(text: str) -> bool:
    """True while the opening's sources are still exactly the starter's sample (straight after
    splice.py --init, before the data region is replaced). Then a mismatch is a warning, so
    tokens and other early splices are not refused; any edit makes it a failure."""
    starter = Path(__file__).resolve().parent / "starter.html"
    if not starter.is_file():
        return False
    st = starter.read_text(encoding="utf-8", errors="replace")
    a, b = GAVE_RE.search(text), GAVE_RE.search(st)
    la, lb = LEGACY_RE.search(text), LEGACY_RE.search(st)
    return bool(a and b and a.group(1) == b.group(1) and (la.group(0) if la else "") == (lb.group(0) if lb else ""))


def provenance_checks(a: dict, root: Path | None, rep: Report, text: str = "") -> None:
    """The opening may only claim material that is really in 00_Inputs."""
    if not root:
        return
    base = Path(root) / "00_Inputs"
    if not base.is_dir():
        rep.warn("no 00_Inputs folder, so the opening's sources were not checked")
        return
    try:
        gave = json.loads(a.get("data-demo-gave") or "null")
        legacy = json.loads(a.get("data-demo-legacy") or "null")
    except ValueError:
        rep.fail("the opening's sources could not be read (data-demo-gave or data-demo-legacy is not JSON)")
        return
    if gave is None:
        rep.warn("the page does not publish its opening sources (data-demo-gave); provenance was not checked")
        return
    files = input_files(root)
    used: set = set()
    bad = []
    for g in gave:
        name = g.get("name") or g.get("kind") or "a card"
        pats = g.get("file")
        pats = [pats] if isinstance(pats, str) else (pats or [])
        if not pats:
            bad.append(f'"What you gave us" card "{name}" does not name its file in 00_Inputs (set file)')
            continue
        for pat in pats:
            hit = matches(pat, files, base)
            if not hit:
                bad.append(f'"What you gave us" card "{name}" names "{pat}", which is not in 00_Inputs')
            used.update(hit)
    if legacy and legacy.get("shot"):
        cap = legacy.get("caption") or ""
        if legacy.get("file"):
            if not matches(legacy["file"], files, base):
                bad.append(f'the hero\'s old side names "{legacy["file"]}", which is not in 00_Inputs')
            else:
                used.update(matches(legacy["file"], files, base))
        elif not legacy.get("illustrative"):
            bad.append("the hero shows an old screen as the customer's own, but legacy.file names no screenshot in 00_Inputs: set file, or mark it illustrative: true and say so in the caption")
        if legacy.get("illustrative") and re.search(r"\b(?:screenshots?|screens?) (?:you|your team) (?:sent|gave)|you sent us", cap, re.I):
            bad.append(f'the hero\'s caption claims a screenshot was sent, but the old side is marked illustrative: "{cap[:80]}"')
    sample = bool(bad) and starter_sources_untouched(text)
    for b in bad:
        if sample:
            rep.warn(b + " (still the starter's sample sources: replace DATA.opening.gave and legacy with the customer's own; once edited this fails)")
        else:
            rep.fail(b)
    if not bad:
        rep.ok(f"opening sources: {len(gave)} card(s), each one a file in 00_Inputs" + (", the hero's old side marked illustrative" if legacy and legacy.get("shot") and legacy.get("illustrative") else ""))
    left = [f.relative_to(base).as_posix() for f in files if f not in used]
    if left:
        rep.warn(f"{len(left)} input file(s) have no card on the opening: {', '.join(left[:5])}{' ...' if len(left) > 5 else ''}")


# Opens every scene and every role's home in one page and measures each text cell against its
# own text: a cell squeezed narrower than its text (spilling over its neighbours) or only a few
# pixels wide. Previews, visually hidden text, SVG and deliberate ellipses are left out.
SQUEEZE_PROBE = r"""<script>
(function(){
  const wait=ms=>new Promise(r=>setTimeout(r,ms));
  function scan(where){ const out=[], rg=document.createRange();
    document.querySelectorAll(".app *,.overlay *,.toasts *,.wc *").forEach(el=>{
      if(el.closest(".pv,.vh,svg,.nofit,.fit")) return;
      const own=[...el.childNodes].filter(n=>n.nodeType===3&&n.textContent.trim()); if(!own.length) return;
      const cs=getComputedStyle(el); if(cs.display==="inline"||cs.display==="contents"||cs.visibility!=="visible"||cs.textOverflow==="ellipsis") return;
      const r=el.getBoundingClientRect(); if(!r.height||r.bottom<0||r.right<0) return;
      let L=1e9,R=-1e9; own.forEach(n=>{ rg.selectNodeContents(n); [...rg.getClientRects()].forEach(q=>{ if(q.width){ L=Math.min(L,q.left); R=Math.max(R,q.right); } }); });
      if(R<L) return;
      const inner=r.width-parseFloat(cs.paddingLeft)-parseFloat(cs.paddingRight)-parseFloat(cs.borderLeftWidth)-parseFloat(cs.borderRightWidth);
      const spill=Math.max(0,R-(r.right-parseFloat(cs.paddingRight)-parseFloat(cs.borderRightWidth)),(r.left+parseFloat(cs.paddingLeft)+parseFloat(cs.borderLeftWidth))-L);
      if(R-L>inner+3||spill>3) out.push({where,t:el.textContent.trim().slice(0,40),w:Math.round(inner),spill:Math.round(spill),cls:String(el.className||el.tagName).slice(0,40)}); });
    return out; }
  async function run(){
    const hs=[...new Set(DEMO.scenes.map(s=>s.hash).filter(h=>!/^#\/welcome/.test(h)).concat(DEMO.roles.map(r=>"#/"+r.home+"?role="+r.id)))], all=[];
    for(const h of hs){ try{ await DEMO.go(h); await wait(350); all.push(...scan(h)); }catch(e){ all.push({where:h,t:"error: "+e}); } }
    const p=document.createElement("pre"); p.id="sq-out"; p.textContent=JSON.stringify({n:hs.length,bad:all}); document.body.appendChild(p);
    if(window.parent!==window) window.parent.postMessage({sq:{n:hs.length,bad:all}},"*");
  }
  (function go(){ if(!(window.DEMO&&window.DEMO.ready)) return setTimeout(go,50); run().catch(e=>document.documentElement.setAttribute("data-sq-error",String(e))); })();
})();
</script>"""
SQUEEZE_FRAME = ('<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;overflow:hidden}iframe{display:block;border:0;'
                 'width:%dpx;height:%dpx}</style></head><body><iframe src="%s"></iframe><script>addEventListener("message",e=>{ if(e.data&&e.data.sq)'
                 '{ const p=document.createElement("pre"); p.id="sq-out"; p.textContent=JSON.stringify(e.data.sq); document.body.appendChild(p); } });</script></body></html>')


def squeeze_check(path: Path, rep: Report) -> None:
    """Text cells narrower than their own text, at a phone and a laptop size, on every scene."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if "</body>" not in text:
        return
    bad_all, n_all = [], 0
    with tempfile.TemporaryDirectory(prefix="dc-check-") as d:
        page = Path(d) / "squeeze-probe.html"
        page.write_text(text.replace("</body>", SQUEEZE_PROBE + "\n</body>", 1), encoding="utf-8")
        for w, h in ((375, 812), (1440, 900)):
            frame = Path(d) / f"frame-{w}.html"
            frame.write_text(SQUEEZE_FRAME % (w, h, htmllib.escape(browser.file_url(page, "#/welcome"), quote=True)), encoding="utf-8")
            try:
                dom = dump_dom_sized(browser.file_url(frame), w + 40, h + 160, budget_ms=40000, timeout=150)
            except Exception as e:
                rep.warn(f"text cells at {w} x {h} could not be measured: {e}")
                continue
            m = re.search(r'<pre id="sq-out"[^>]*>(.*?)</pre>', dom, re.S)
            if not m:
                rep.warn(f"text cells at {w} x {h} could not be measured (the measuring script did not finish)")
                continue
            res = json.loads(htmllib.unescape(m.group(1)))
            n_all += res.get("n", 0)
            bad_all += [dict(b, vp=f"{w}") for b in res.get("bad", [])]
    if bad_all:
        where = "; ".join(f'{b["vp"]} {b["where"]} "{b["t"]}" {b.get("w")} px wide, {b.get("spill")} px over' for b in bad_all[:4])
        rep.fail(f"{len(bad_all)} text cell(s) narrower than their text: {where}{' ...' if len(bad_all) > 4 else ''}")
        if os.environ.get("DC_CHECK_VERBOSE"):
            for b in bad_all[:60]:
                print("        ", b)
    elif n_all:
        rep.ok(f"text cells: {n_all} screen states at 375 and 1440 wide, none narrower than its text")


def dump_dom_sized(url: str, w: int, h: int, budget_ms: int = 6000, timeout: int = 60) -> str:
    exe = browser.find_browser()
    if not exe:
        raise RuntimeError("no browser")
    with tempfile.TemporaryDirectory(prefix="dc-check-") as profile:
        args = [exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--hide-scrollbars",
                "--allow-file-access-from-files", "--force-prefers-reduced-motion", f"--user-data-dir={profile}",
                f"--window-size={w},{h}", f"--virtual-time-budget={budget_ms}", "--dump-dom", url]
        r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return r.stdout or ""


def runtime_checks(path: Path, rep: Report, scenes: bool, root: Path | None = None) -> None:
    if not browser.find_browser():
        rep.warn("no Chrome or Edge found, so the page was not opened")
        if reqs_scenes(root):
            rep.warn("so the scenes in reqs.json were not checked against the prototype either")
        return
    try:
        dom0 = dump_dom(browser.file_url(path, "#/"))
        a = html_attrs(dom0)
    except Exception as e:  # a browser that hangs or crashes is reported, not hidden
        rep.fail(f"the page could not be opened in a headless browser: {e}")
        return
    if a.get("data-demo-ready") != "1":
        rep.fail("the page did not finish starting (window.DEMO.ready never became true)")
        return
    if a.get("data-demo-errors", "0") != "0":
        rep.fail(f"the opening page raised {a.get('data-demo-errors')} script error(s)")
    else:
        rep.ok("opens in a headless browser, ready, no script errors")
    provenance_checks(a, root, rep, path.read_text(encoding="utf-8", errors="replace"))
    if project_type(root) == "new-build":
        newbuild_checks(a, dom0, root, rep)
    preview_contrast(path, rep)
    hashes = [h for h in (a.get("data-demo-scenes") or "").split() if h]
    wanted = reqs_scenes(root)
    if wanted:
        have = {scene_key(h) for h in hashes}
        have2 = {k[:2] for k in have}
        missing = [f"{rid} {h}" for rid, h in wanted if scene_key(h)[:2] not in have2]
        other_role = [f"{rid} {h}" for rid, h in wanted if scene_key(h)[:2] in have2 and scene_key(h) not in have]
        if other_role:
            rep.warn(f"{len(other_role)} reqs.json scene(s) name a different role than the prototype's scene: {'; '.join(other_role[:3])}")
        if missing:
            rep.fail(f"{len(missing)} scene(s) named in reqs.json do not exist in the prototype: {'; '.join(missing[:5])}{' ...' if len(missing) > 5 else ''}")
        else:
            rep.ok(f"all {len(wanted)} scene(s) named in reqs.json exist in the prototype")
    if not scenes:
        return
    if not hashes:
        rep.warn("no scenes listed (data-demo-scenes is empty)")
        return
    bad = []
    for h in hashes:
        b = html_attrs(dump_dom(browser.file_url(path, h)))
        m = re.match(r"#/([\w-]+)(?:\?(.*))?", h)
        screen = m.group(1) if m else ""
        params = dict(x.split("=", 1) for x in (m.group(2) or "").split("&") if "=" in x) if m else {}
        problems = []
        if b.get("data-demo-ready") != "1":
            problems.append("not ready")
        if b.get("data-demo-errors", "0") != "0":
            problems.append(f"{b.get('data-demo-errors')} script error(s)")
        if screen and screen != "welcome" and b.get("data-demo-route") != screen:
            problems.append(f"landed on '{b.get('data-demo-route')}' instead of '{screen}'")
        if params.get("scene") and b.get("data-demo-scene") != params["scene"]:
            problems.append("scene did not run")
        if params.get("role") and b.get("data-demo-role") != params["role"]:
            problems.append(f"signed in as '{b.get('data-demo-role')}' instead of '{params['role']}'")
        if problems:
            bad.append(f"{h}: {', '.join(problems)}")
    if bad:
        for x in bad:
            rep.fail("scene " + x)
    else:
        rep.ok(f"all {len(hashes)} scene deep links open on the right screen, as the right person, with no errors")
    squeeze_check(path, rep)


def run(path: Path, root: Path | None = None, use_browser: bool = True, scenes: bool = False, quiet: bool = False) -> bool:
    rep = Report(quiet=quiet)
    if not path.is_file():
        print(f"Checking: {path}")
        rep.fail("file not found")
        print("Result: FAIL")
        return False
    print(f"Checking: {path.name}")
    static_checks(path, root, rep)
    if use_browser and not rep.fails:
        runtime_checks(path, rep, scenes, root)
    elif use_browser:
        print("  ..    browser check skipped until the failures above are fixed")
    verdict = "PASS" if not rep.fails else "FAIL"
    print(f"Result: {verdict} ({len(rep.fails)} failure(s), {len(rep.warns)} warning(s))")
    return not rep.fails


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Check a Demo Builder prototype file.")
    ap.add_argument("file", nargs="?", help="prototype HTML (default: the project's prototype)")
    ap.add_argument("--project", help="project root (default: found from the current folder)")
    ap.add_argument("--no-browser", action="store_true", help="static checks only")
    ap.add_argument("--scenes", action="store_true", help="also open every scene deep link")
    ap.add_argument("--quiet", action="store_true", help="print only failures, warnings and the result")
    a = ap.parse_args()
    path, root = find_target(a.file, a.project)
    return 0 if run(path, root, use_browser=not a.no_browser, scenes=a.scenes, quiet=a.quiet) else 1


if __name__ == "__main__":
    sys.exit(main())
