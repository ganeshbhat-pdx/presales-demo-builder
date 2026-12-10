#!/usr/bin/env python
"""Presenter run-sheet builder and Demo Script checker (Demo Builder stage "script").

Reads 04_Demo/presenter-script.json (docs/DESIGN.md section 9) and .demo-builder/project.json
and writes the root deliverable "<Customer> <App> - Presenter Run-Sheet.html": one offline
file in the PhoenixDX brand for the presenter's own screen.

It never parses JavaScript. The script is JSON, and the prototype's roles, screens and scenes
are read from the running page (window.DEMO) in headless Chrome or Edge. The original Optus
builder broke because it lifted a JS literal out of the prototype; this one cannot.

Run from the project root:
  python _tools/script/build_runsheet.py               check everything, then build the run-sheet
  python _tools/script/build_runsheet.py --check-only  the same checks, writes nothing
  python _tools/script/build_runsheet.py --draft-md    first draft of the Demo Script from the JSON
  python _tools/script/build_runsheet.py --dump-demo   print the prototype's roles, screens, scenes
  python _tools/script/build_runsheet.py --shot        also save 1440x900 and 1920x1080 screenshots
  python _tools/script/build_runsheet.py --pdf         also print the run-sheet to PDF (print check)

Checks: the JSON shape, minutes that add up (full and short version), no em or en dashes,
every deep link opens a real screen, role and scene in the prototype, no presenter wording
inside the prototype, and the Demo Script carrying exactly the same parts, SAY, DO, Note and
"On screen" lines, questions and recovery rows as the JSON (both ways), with no unfinished
sections.

Optional step fields shape the run-sheet (docs/DESIGN.md section 9 lists the rest; the
demo-script skill's references/presenter-script.md has the full rules):
  "look"     what the room should notice on screen. Left out, the run-sheet uses the notes of
             the scene the step's link replays (window.DEMO.scenes[].notes).
  "short"    false leaves the step out of the short version; the plan, the ribbon and the step
             count are recomputed without it. Only meaningful in a part the short version keeps.
  "viewport" "phone" when the screen is a phone screen: its picture is taken at 390x844 and
             shown in a phone frame. Also allowed on a part, for all of its steps.
  "target"   a CSS selector in the prototype: where the DO points. It is checked against the
             step's own screen, ringed on the picture, and pulsed on the shared screen when the
             run-sheet can reach the prototype window.
  "live"     true when the DO is done live in the prototype and the link shows the result.
             Drive mode then leaves the prototype where it is, and "Do it for me" (F) opens the
             link when the live move fails.
A step whose link signs in as someone other than its part's person is called out on the
stage, on the sheet and in the Demo Script draft ("Change of person").

Exit codes: 0 fine, 1 cannot run (no project or no script), 2 problems found (nothing written).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path
from urllib.parse import parse_qs, quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # the _tools folder
from common import browser, dcstate  # noqa: E402

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "runsheet.template.html"
MD_TEMPLATE = HERE / "demo-script.tmpl.md"
SCRIPT_REL = Path("04_Demo") / "presenter-script.json"
REQS_REL = Path("02_Requirements") / "reqs.json"
QA_REL = Path("04_Demo") / "qa"
# How each screen is pictured. A desktop screen is captured at 1440x900 at 1.5x and kept at
# 1600x1000, so the full-size view stays sharp up to 1600 px wide (the lightbox's widest) on a
# big second screen. A phone screen is captured at 390x844 at 2x and kept at that size.
SHOT_SPEC = {
    "desktop": {"size": (1440, 900), "scale": 1.5, "out": (1600, 1000), "q": 76},
    "phone": {"size": (390, 844), "scale": 2.0, "out": (780, 1688), "q": 80},
}
SHOT_VERSION = "v3"       # bump when the way pictures are taken changes: the cache retakes them
VIEWPORTS = tuple(SHOT_SPEC)
IGNORED_PARAMS = {"shot", "replay", "focus"}   # link parameters that never change the screen

# Em dash, en dash and their look-alikes, as characters, HTML entities or JS escapes.
DASH_RE = re.compile("[\u2012\u2013\u2014\u2015\u2212]|&[mn]dash;|&#821[12];|&#x201[34];|\\\\u201[34]", re.I)

TOP_KEYS = {"schema", "title", "minutes", "cut", "before", "parts", "questions", "recovery", "roles"}
PART_KEYS = {"id", "title", "role", "minutes", "cutMinutes", "viewport", "steps"}
STEP_KEYS = {"title", "say", "do", "at", "note", "look", "short", "viewport", "target", "live"}
STEP_FIELDS = "title, say, do, at, look, note, short, viewport, target, live"
OPENING_SCREENS = {"", "welcome"}


# ---------------------------------------------------------------- small helpers

class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


def is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def has_text(v) -> bool:
    return isinstance(v, str) and v.strip() != ""


def fmt_min(m) -> str:
    m = float(m)
    return str(int(m)) if m.is_integer() else f"{m:g}"


def human_date(s) -> str | None:
    try:
        return datetime.strptime(str(s), "%Y-%m-%d").strftime("%d %B %Y")
    except (TypeError, ValueError):
        return None


def strip_markup(s: str) -> str:
    return (s or "").replace("**", "").replace("`", "").replace("*", "")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def key(s: str) -> str:
    return norm(strip_markup(s))


def short(s: str, n: int = 90) -> str:
    s = key(s)
    return s if len(s) <= n else s[: n - 3].rstrip() + "..."


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def long_path(p: Path) -> str:
    """Windows refuses paths over 260 characters unless they carry the \\\\?\\ prefix. Project
    folders under OneDrive or a deep Documents tree plus a long deliverable name get there."""
    s = str(Path(p).resolve())
    if os.name == "nt" and len(s) >= 240 and not s.startswith("\\\\?\\"):
        return "\\\\?\\" + s
    return s


def write_text(path: Path, s: str) -> None:
    tmp = long_path(path.with_name(path.name + ".tmp"))
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)
    os.replace(tmp, long_path(path))


def part_label(n: int, part) -> str:
    t = part.get("title") if isinstance(part, dict) else None
    return f'Part {n} ("{t}")' if has_text(t) else f"Part {n}"


def step_label(n: int, part, i: int) -> str:
    return f"{part_label(n, part)}, step {n}.{i + 1}"


def iter_steps(sc: dict):
    for n, p in enumerate(sc.get("parts") or [], 1):
        if not isinstance(p, dict) or not isinstance(p.get("steps"), list):
            continue
        for i, s in enumerate(p["steps"]):
            if isinstance(s, dict):
                yield n, p, i, s


def eff_viewport(p: dict, s: dict) -> str:
    """"phone" or "desktop": the step's own viewport, else its part's, else desktop."""
    for v in (s.get("viewport"), p.get("viewport")):
        if v in VIEWPORTS:
            return v
    return "desktop"


def eff_cut(p: dict) -> float:
    if is_num(p.get("cutMinutes")):
        return float(p["cutMinutes"])
    return float(p["minutes"]) if is_num(p.get("minutes")) else 0.0


def path_label(path: list) -> str:
    """Turn a JSON path like ['parts', 1, 'steps', 2, 'say', 0] into plain words."""
    words, part_n = [], None
    i = 0
    while i < len(path):
        k = path[i]
        nxt = path[i + 1] if i + 1 < len(path) else None
        if k == "parts" and isinstance(nxt, int):
            part_n = nxt + 1
            words.append(f"Part {part_n}")
            i += 2
            continue
        if k == "steps" and isinstance(nxt, int):
            words.append(f"step {part_n}.{nxt + 1}")
            i += 2
            continue
        if k == "say" and isinstance(nxt, int):
            words.append(f"SAY line {nxt + 1}")
            i += 2
            continue
        if k in ("before", "questions", "recovery", "roles") and isinstance(nxt, int):
            names = {"before": "before-you-start item", "questions": "likely question",
                     "recovery": "recovery row", "roles": "role"}
            words.append(f"{names[k]} {nxt + 1}")
            i += 2
            continue
        names = {"do": "DO line", "note": "Note", "at": "link", "look": "'On screen' line", "q": "question", "a": "answer",
                 "if": "'if this happens'", "then": "'do this'", "target": "target", "viewport": "viewport"}
        words.append(names.get(k, str(k)))
        i += 1
    return ", ".join(words) if words else "the script"


def walk_strings(obj, path=None):
    path = path or []
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_strings(v, path + [k])
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_strings(v, path + [i])


# ---------------------------------------------------------------- loading

JSON_HINTS = [
    ("Expecting ',' delimiter", "a comma is missing, or a quote is not closed, just before this point"),
    ("Expecting property name enclosed in double quotes",
     "a field name is not in double quotes, or there is a comma after the last item"),
    ("Expecting value", "a value is missing, or there is a comma after the last item"),
    ("Illegal trailing comma", "there is a comma after the last item; remove it"),
    ("Unterminated string", "a quote is not closed"),
    ("Invalid control character", "there is a line break inside a quoted line; split it into separate SAY lines"),
    ("Extra data", "there is extra text after the end of the script"),
    ("Invalid \\escape", "there is a backslash that is not part of a valid escape"),
]


def load_script(path: Path, rep: Report):
    if not path.is_file():
        return None
    raw = path.read_text(encoding="utf-8-sig")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        hint = next((h for m, h in JSON_HINTS if e.msg.startswith(m)), e.msg)
        lines = raw.splitlines()
        line = lines[e.lineno - 1].strip() if 0 < e.lineno <= len(lines) else ""
        rep.err(f"The presenter script is not valid JSON at line {e.lineno}, column {e.colno}: {hint}. "
                f"That line reads: {line[:120]}")
        return None


def load_reqs(root: Path, rep: Report) -> dict | None:
    p = root / REQS_REL
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError:
        rep.warn("The requirements register could not be read, so role names come from the prototype only.")
        return None


# ---------------------------------------------------------------- the prototype, read live

DUMP_JS = """<script>
(function(){var M='@@D'+'CDEMO@@',t0=Date.now();
function out(o){var p=document.createElement('pre');p.textContent=M+JSON.stringify(o)+M;(document.body||document.documentElement).appendChild(p);}
function tick(){var D=window.DEMO;
if(D&&D.ready){try{out({ok:true,version:D.version==null?null:String(D.version),roles:D.roles||[],screens:D.screens||[],scenes:D.scenes||[]});}catch(e){out({ok:false,reason:'unreadable'});}return;}
if(Date.now()-t0>__WAIT__){out({ok:false,reason:D?'not-ready':'no-demo'});return;}
setTimeout(tick,100);}
if(document.readyState==='complete'){tick();}else{addEventListener('load',tick);}
})();
</script>"""

DEMO_REASONS = {
    "no-demo": "the prototype has no window.DEMO, so it does not follow the Demo Builder runtime contract",
    "not-ready": "the prototype never finished loading (DEMO.ready stayed false)",
    "unreadable": "the prototype's roles, screens and scenes could not be read",
}


def read_demo(proto: Path, wait_ms: int = 10000) -> tuple[dict | None, str]:
    """Open a throwaway copy of the prototype headless and read window.DEMO once it is ready."""
    exe = browser.find_browser()
    if not exe:
        return None, "no Chrome or Edge was found on this computer"
    src = proto.read_text(encoding="utf-8", errors="replace")
    inj = DUMP_JS.replace("__WAIT__", str(wait_ms))
    cut = src.lower().rfind("</body>")
    doc = src[:cut] + inj + src[cut:] if cut >= 0 else src + inj
    with tempfile.TemporaryDirectory(prefix="dc-runsheet-", ignore_cleanup_errors=True) as tmp:
        page = Path(tmp) / "prototype-probe.html"
        page.write_text(doc, encoding="utf-8")
        args = [exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                "--allow-file-access-from-files", "--force-prefers-reduced-motion",
                f"--user-data-dir={Path(tmp) / 'profile'}", f"--virtual-time-budget={wait_ms + 2000}",
                "--dump-dom", browser.file_url(page)]
        try:
            r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        except subprocess.TimeoutExpired:
            return None, "the browser took too long to open the prototype"
    m = re.search(r"@@DCDEMO@@(.*?)@@DCDEMO@@", r.stdout or "", re.S)
    if not m:
        return None, "the prototype did not report its roles, screens and scenes"
    try:
        data = json.loads(html.unescape(m.group(1)))
    except json.JSONDecodeError:
        return None, DEMO_REASONS["unreadable"]
    if not data.get("ok"):
        return None, DEMO_REASONS.get(data.get("reason"), "the prototype could not be read")
    return data, ""


TARGET_JS = """<script>
(function(){var M='@@D'+'CTGT@@',J=__JOBS__,t0=Date.now(),out=[];
function done(o){var p=document.createElement('pre');p.textContent=M+JSON.stringify(o)+M;(document.body||document.documentElement).appendChild(p);}
function vis(sel){try{var a=document.querySelectorAll(sel);for(var i=0;i<a.length;i++){var r=a[i].getBoundingClientRect();if(r.width>0&&r.height>0){return 2;}}return a.length?1:0;}catch(e){return -1;}}
function run(i){if(i>=J.length){done(out);return;}var j=J[i];
Promise.resolve(window.DEMO.go(j[0])).then(function(){setTimeout(function(){out.push(vis(j[1]));run(i+1);},150);},function(){out.push(-2);run(i+1);});}
function wait(){var D=window.DEMO;if(D&&D.ready&&D.go){run(0);return;}if(Date.now()-t0>__WAIT__){done(null);return;}setTimeout(wait,100);}
if(document.readyState==='complete'){wait();}else{addEventListener('load',wait);}
})();
</script>"""


def check_targets(proto: Path, jobs: list[tuple[str, str]], wait_ms: int = 10000) -> list[int] | None:
    """Open each (link, selector) in turn through DEMO.go and report, per job: 2 visible, 1 present
    but not visible, 0 not there, -1 not a valid selector, -2 the link did not open. One headless run
    for all of them. None when the prototype could not be read."""
    exe = browser.find_browser()
    if not exe or not jobs:
        return None
    src = proto.read_text(encoding="utf-8", errors="replace")
    inj = TARGET_JS.replace("__JOBS__", json.dumps(jobs).replace("<", "\\u003c")).replace("__WAIT__", str(wait_ms))
    cut = src.lower().rfind("</body>")
    doc = src[:cut] + inj + src[cut:] if cut >= 0 else src + inj
    budget = wait_ms + 600 * len(jobs) + 2000
    with tempfile.TemporaryDirectory(prefix="dc-runsheet-", ignore_cleanup_errors=True) as tmp:
        page = Path(tmp) / "prototype-targets.html"
        page.write_text(doc, encoding="utf-8")
        args = [exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                "--allow-file-access-from-files", "--force-prefers-reduced-motion", "--window-size=1440,900",
                f"--user-data-dir={Path(tmp) / 'profile'}", f"--virtual-time-budget={budget}",
                "--dump-dom", browser.file_url(page)]
        try:
            r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        except subprocess.TimeoutExpired:
            return None
    m = re.search(r"@@DCTGT@@(.*?)@@DCTGT@@", r.stdout or "", re.S)
    if not m:
        return None
    try:
        res = json.loads(html.unescape(m.group(1)))
    except json.JSONDecodeError:
        return None
    return res if isinstance(res, list) and len(res) == len(jobs) else None


def roles_table(sc: dict, demo: dict | None, reqs: dict | None) -> dict:
    """{role id: {name, persona, home}} from the prototype, else the script, else reqs.json."""
    src = None
    if demo and demo.get("roles"):
        src = demo["roles"]
    elif isinstance(sc, dict) and isinstance(sc.get("roles"), list):
        src = sc["roles"]
    elif reqs and isinstance(reqs.get("roles"), list):
        src = reqs["roles"]
    out = {}
    for r in src or []:
        if not isinstance(r, dict) or not has_text(r.get("id")):
            continue
        persona = r.get("persona")
        if isinstance(persona, dict):
            persona = persona.get("name") or persona.get("title")
        out[r["id"]] = {"name": r.get("name") if has_text(r.get("name")) else r["id"],
                        "persona": persona if has_text(persona) else None,
                        "home": r.get("home") if has_text(r.get("home")) else None}
    return out


def parse_hash(h: str) -> tuple[str, dict]:
    body = h[2:] if h.startswith("#/") else h.lstrip("#").lstrip("/")
    path, _, query = body.partition("?")
    params = {k: v[0] for k, v in parse_qs(query, keep_blank_values=True).items()}
    return path.strip("/"), params


def scene_key(c: dict) -> tuple[str, str]:
    """(screen, scene name) of a DEMO scene, read from its own hash; the id is the fallback.

    The starter names scenes "<screen>.<name>" (board.today) while the link carries only
    scene=today, so a link matches a scene by what the scene's own hash replays."""
    screen, params = parse_hash(c.get("hash") or "")
    name = params.get("scene")
    if not name:
        cid = str(c.get("id") or "")
        name = cid.split(".", 1)[1] if "." in cid and cid.split(".", 1)[0] == screen else cid
    return screen, name or ""


def find_scene(demo: dict | None, screen: str, name: str | None) -> tuple[dict | None, list]:
    """The DEMO scene a link replays, plus every scene of that name on any screen."""
    if not demo or not name:
        return None, []
    named = []
    for c in demo.get("scenes") or []:
        if not isinstance(c, dict):
            continue
        cs, cn = scene_key(c)
        if cn == name or c.get("id") == name or c.get("id") == f"{screen}.{name}":
            named.append(c)
            if cs == screen:
                return c, named
    return None, named


def link_sig(at: str) -> tuple[str, tuple]:
    """A deep link as (screen, every parameter but the ones that never change the screen), so two
    links match only when they open the same thing: #/welcome?story=1 is not #/welcome."""
    screen, params = parse_hash(at)
    screen = "welcome" if screen in OPENING_SCREENS else screen
    return screen, tuple(sorted((k, v) for k, v in params.items() if k not in IGNORED_PARAMS))


def scene_for(at: str, demo: dict | None) -> dict | None:
    """The DEMO scene a deep link replays: first a scene whose own link is exactly this one,
    parameters included; then the scene the link names (scene=...). Never a screen-only guess."""
    if not demo or not has_text(at):
        return None
    sig = link_sig(at)
    for x in demo.get("scenes") or []:
        if isinstance(x, dict) and has_text(x.get("hash")) and link_sig(x["hash"]) == sig:
            return x
    screen, params = parse_hash(at)
    c, _ = find_scene(demo, screen, params.get("scene"))
    return c


def step_look(s: dict, demo: dict | None) -> str:
    """What the room should notice on this step: the step's own "look", else the notes of the
    scene its link replays. A step with no link of its own shows only its own "look"."""
    if has_text(s.get("look")):
        return s["look"].strip()
    c = scene_for(s.get("at") or "", demo)
    return c["notes"].strip() if c and has_text(c.get("notes")) else ""


def link_role(at) -> str | None:
    if not has_text(at) or not at.startswith("#/"):
        return None
    return parse_hash(at)[1].get("role") or None


def cross_role(p: dict, s: dict) -> str | None:
    """The role a step's link signs in as when it is not the part's own role."""
    r = link_role(s.get("at"))
    return r if r and r != p.get("role") else None


def at_label(at: str, demo: dict | None, roles: dict) -> str:
    """Plain label for a deep link: the scene title, else the screen title, plus the role."""
    if not has_text(at):
        return ""
    screen, params = parse_hash(at)
    label = None
    if demo:
        c = scene_for(at, demo)
        if c and has_text(c.get("title")):
            label = c["title"]
        if not label:
            for s in demo.get("screens") or []:
                if isinstance(s, dict) and s.get("id") == screen and has_text(s.get("title")):
                    label = s["title"]
                    break
    if not label:
        label = "the opening page" if screen in OPENING_SCREENS else screen.replace("-", " ")
    role = params.get("role")
    if role:
        label += f" ({roles.get(role, {}).get('name') or role})"
    return label


# ---------------------------------------------------------------- checks

def validate(sc, role_ids: set, rep: Report) -> None:
    if not isinstance(sc, dict):
        rep.err("The presenter script must be one JSON object, starting with { and ending with }.")
        return
    for k in sc:
        if k not in TOP_KEYS:
            rep.warn(f'The field "{k}" at the top of the script is not used and is ignored.')
    if not has_text(sc.get("title")):
        rep.err('The script has no "title" (for example "Dispatch Hub demo").')
    total = sc.get("minutes")
    if not is_num(total) or total <= 0:
        rep.err('"minutes" must be the full length of the demo in minutes, for example 45.')
        total = None

    parts = sc.get("parts")
    if not isinstance(parts, list) or not parts:
        rep.err('The script has no parts. "parts" must list at least one part.')
        parts = []
    ids: dict[str, int] = {}
    part_sum, sums_ok = 0.0, True
    example_role = sorted(role_ids)[0] if role_ids else "dispatcher"
    for n, p in enumerate(parts, 1):
        if not isinstance(p, dict):
            rep.err(f"Part {n} must be an object with an id, a title, minutes and steps.")
            sums_ok = False
            continue
        pl = part_label(n, p)
        for k in p:
            if k not in PART_KEYS:
                rep.warn(f'{pl}: the field "{k}" is not used and is ignored (the fields are id, title, role, minutes, cutMinutes, steps).')
        pid = p.get("id")
        if not has_text(pid):
            rep.err(f'{pl} has no "id" (for example "p{n}").')
        elif pid in ids:
            rep.err(f'{pl} uses the id "{pid}", which Part {ids[pid]} already uses. Every part needs its own id.')
        else:
            ids[pid] = n
        if not has_text(p.get("title")):
            rep.err(f'{pl} has no "title".')
        role = p.get("role")
        if role is not None:
            if not has_text(role):
                rep.err(f'{pl}: "role" must be a role id such as "{example_role}", or null for a part where nobody signs in.')
            elif role_ids and role not in role_ids:
                rep.err(f'{pl}: "{role}" is not one of the prototype\'s roles ({", ".join(sorted(role_ids))}).')
        m = p.get("minutes")
        if not is_num(m) or m <= 0:
            rep.err(f'{pl}: "minutes" must be a number above 0.')
            sums_ok = False
        else:
            part_sum += m
        cm = p.get("cutMinutes")
        if cm is not None and (not is_num(cm) or cm <= 0):
            rep.err(f'{pl}: "cutMinutes" must be a number above 0 when it is given.')
        if p.get("viewport") is not None and p.get("viewport") not in VIEWPORTS:
            rep.err(f'{pl}: "viewport" must be "phone" or "desktop" (phone pictures every step of the part as a phone).')
        steps = p.get("steps")
        if not isinstance(steps, list) or not steps:
            rep.err(f"{pl} has no steps. Every part needs at least one step.")
            continue
        for i, s in enumerate(steps):
            sl = step_label(n, p, i)
            if not isinstance(s, dict):
                rep.err(f"{sl} must be an object with say, do, at and note.")
                continue
            for k in s:
                if k not in STEP_KEYS:
                    rep.warn(f'{sl}: the field "{k}" is not used and is ignored (the fields are {STEP_FIELDS}).')
            say = s.get("say")
            if say is None:
                say = []
            if not isinstance(say, list):
                rep.err(f'{sl}: "say" must be a list of lines, for example ["First line.", "Second line."].')
                say = []
            for j, line in enumerate(say, 1):
                if not has_text(line):
                    rep.err(f"{sl}: SAY line {j} is empty or is not text.")
            do = s.get("do")
            if do is not None and not isinstance(do, str):
                rep.err(f'{sl}: "do" must be text.')
            if not say and not has_text(do):
                rep.err(f"{sl} is empty. Every step needs at least one SAY line or a DO line.")
            for f in ("title", "note", "look"):
                v = s.get(f)
                if v is not None and not isinstance(v, str):
                    rep.err(f'{sl}: "{f}" must be text.')
            if "short" in s and not isinstance(s.get("short"), bool):
                rep.err(f'{sl}: "short" must be true or false (false leaves this step out of the short version).')
            if s.get("viewport") is not None and s.get("viewport") not in VIEWPORTS:
                rep.err(f'{sl}: "viewport" must be "phone" or "desktop" (phone takes its picture at phone size, in a phone frame).')
            tg = s.get("target")
            if tg is not None:
                if not has_text(tg):
                    rep.err(f'{sl}: "target" must be a CSS selector in the prototype, for example ".notice".')
                elif re.search(r"[\r\n]", tg) or len(tg) > 200:
                    rep.err(f'{sl}: "target" must be one short CSS selector on one line.')
                elif not has_text(s.get("at")):
                    rep.warn(f'{sl}: "target" is set but the step has no link of its own, so it is not checked or ringed.')
            if "live" in s and not isinstance(s.get("live"), bool):
                rep.err(f'{sl}: "live" must be true or false (true: the DO is done live, and the link shows the result).')
            elif s.get("live") is True and not has_text(s.get("at")):
                rep.err(f'{sl}: "live" is true but the step has no link. A live step\'s link is the result that '
                        f'"Do it for me" shows when the live move fails.')
            at = s.get("at")
            if at not in (None, ""):
                if not isinstance(at, str) or not at.startswith("#/"):
                    rep.err(f'{sl}: the link "{at}" must start with #/ (for example #/board?role={example_role}&scene=today).')
                elif re.search(r"\s", at):
                    rep.err(f'{sl}: the link "{at}" has a space in it.')
    if total is not None and sums_ok and parts and abs(part_sum - total) > 0.01:
        rep.err(f"The parts add up to {fmt_min(part_sum)} minutes but the script says {fmt_min(total)}. "
                f"Make the part minutes add up to the total.")

    cut = sc.get("cut")
    if cut is not None:
        if not isinstance(cut, dict):
            rep.err('"cut" must look like {"minutes": 15, "parts": ["p1", "p2"]}, or be left out.')
        else:
            cmin, cparts = cut.get("minutes"), cut.get("parts")
            if not is_num(cmin) or cmin <= 0:
                rep.err('The short version ("cut") needs "minutes" above 0.')
            if not isinstance(cparts, list) or not cparts:
                rep.err('The short version ("cut") needs "parts": the ids of the parts it keeps.')
            else:
                unknown = [str(c) for c in cparts if c not in ids]
                if unknown:
                    rep.err(f'The short version lists parts that do not exist: {", ".join(unknown)}. '
                            f'The part ids are: {", ".join(ids)}.')
                elif len(set(cparts)) != len(cparts):
                    rep.err("The short version lists the same part twice.")
                elif is_num(cmin):
                    kept = sum(eff_cut(parts[ids[c] - 1]) for c in cparts)
                    if abs(kept - cmin) > 0.01:
                        rep.err(f"The parts kept in the short version add up to {fmt_min(kept)} minutes but "
                                f'"cut" says {fmt_min(cmin)}. Set "cutMinutes" on the kept parts so they add up.')
                    if total is not None and cmin >= total:
                        rep.warn("The short version is not shorter than the full one.")
            for n, p in enumerate(parts, 1):
                if isinstance(p, dict) and p.get("cutMinutes") is not None and p.get("id") not in (cparts or []):
                    rep.warn(f'{part_label(n, p)} has "cutMinutes" but is not in the short version, so it is ignored.')
    cut_parts = cut.get("parts") if isinstance(cut, dict) and isinstance(cut.get("parts"), list) else []
    for n, p in enumerate(parts, 1):
        if not isinstance(p, dict) or not isinstance(p.get("steps"), list):
            continue
        steps = [s for s in p["steps"] if isinstance(s, dict)]
        skipped = [i for i, s in enumerate(steps, 1) if s.get("short") is False]
        if not skipped:
            continue
        if not cut_parts:
            rep.warn(f'{part_label(n, p)}: "short": false is set on step {n}.{skipped[0]}, but the script has no short '
                     f'version ("cut"), so it is ignored.')
        elif p.get("id") not in cut_parts:
            rep.warn(f'{part_label(n, p)} is not in the short version at all, so "short": false on its steps is ignored.')
        elif len(skipped) == len(steps):
            rep.err(f'{part_label(n, p)} is in the short version but every step says "short": false. Keep at least '
                    f'one step, or take the part out of "cut".')

    def list_of_text(name: str, label: str) -> None:
        v = sc.get(name)
        if v is None or v == []:
            rep.warn(f"There is no {label} list. The run-sheet shows an empty section.")
            return
        if not isinstance(v, list):
            rep.err(f'"{name}" must be a list.')
            return
        for i, x in enumerate(v, 1):
            if not has_text(x):
                rep.err(f"{label.capitalize()} item {i} is empty or is not text.")

    def list_of_pairs(name: str, label: str, a: str, b: str) -> None:
        v = sc.get(name)
        if v is None or v == []:
            rep.warn(f"There are no {label}. The run-sheet shows an empty section.")
            return
        if not isinstance(v, list):
            rep.err(f'"{name}" must be a list.')
            return
        for i, x in enumerate(v, 1):
            if not isinstance(x, dict) or not has_text(x.get(a)) or not has_text(x.get(b)):
                rep.err(f'{label.capitalize()} {i} needs both "{a}" and "{b}" as text.')

    list_of_text("before", "before-you-start")
    list_of_pairs("questions", "likely questions", "q", "a")
    list_of_pairs("recovery", "recovery rows", "if", "then")
    if sc.get("roles") is not None and not isinstance(sc.get("roles"), list):
        rep.err('"roles" must be a list like [{"id": "dispatcher", "name": "Dispatcher", "persona": "..."}], or be left out.')

    for path, s in walk_strings(sc):
        m = DASH_RE.search(s)
        if m:
            at = max(0, m.start() - 30)
            rep.err(f'{path_label(path)} has an em dash or en dash. Use a comma, colon or full stop instead: '
                    f'"...{s[at:m.end() + 30]}..."')


def check_links(sc: dict, demo: dict, rep: Report) -> tuple[set, int]:
    """Check every step link against the prototype. Returns (the distinct links checked, the number
    of step links), so a link used by two steps is one link, not two."""
    screens = {s.get("id"): s for s in demo.get("screens") or [] if isinstance(s, dict)}
    roles = {r.get("id") for r in demo.get("roles") or [] if isinstance(r, dict)}
    scenes = [s for s in demo.get("scenes") or [] if isinstance(s, dict)]
    checked: set = set()
    step_links = 0
    for n, p, i, s in iter_steps(sc):
        at = s.get("at")
        if not has_text(at) or not at.startswith("#/"):
            continue
        checked.add(at)
        step_links += 1
        sl = step_label(n, p, i)
        screen, params = parse_hash(at)
        if screen not in OPENING_SCREENS and screen not in screens:
            rep.err(f'{sl}: the link {at} opens a screen called "{screen}", which the prototype does not have. '
                    f'Its screens are: {", ".join(sorted(map(str, screens)))}.')
            continue
        role = params.get("role")
        if role and role not in roles:
            rep.err(f'{sl}: the link {at} signs in as "{role}", which is not a role in the prototype '
                    f'({", ".join(sorted(map(str, roles)))}).')
            role = None
        scene = params.get("scene")
        if scene:
            hit, cands = find_scene(demo, screen, scene)
            if not cands:
                names = sorted({scene_key(c)[1] for c in scenes if scene_key(c)[0] == screen})
                rep.err(f'{sl}: the link {at} replays a scene called "{scene}", which the prototype does not have'
                        + (f' (the {screen} screen has: {", ".join(names)}).' if names else "."))
            elif not hit:
                other = scene_key(cands[0])[0]
                rep.warn(f'{sl}: the scene "{scene}" belongs to the "{other}" screen, not "{screen}".')
        allowed = (screens.get(screen) or {}).get("roles")
        if role and isinstance(allowed, list) and allowed and role not in allowed:
            rep.warn(f'{sl}: the {role} role cannot see the "{screen}" screen, so this link shows a refusal. '
                     f"Fine if that is the point of the step.")
        if has_text(p.get("role")) and role and role != p.get("role"):
            rep.warn(f'{sl}: this part is for the {p["role"]} role but the link signs in as {role}. The run-sheet '
                     f"calls out the change of person on this step.")
    return checked, step_links


def check_step_targets(sc: dict, proto: Path, rep: Report) -> int:
    """Every step "target" must match something visible on the step's own screen. Returns how many
    were checked."""
    jobs, where = [], []
    for n, p, i, s in iter_steps(sc):
        if has_text(s.get("target")) and has_text(s.get("at")) and s["at"].startswith("#/"):
            jobs.append((s["at"], s["target"].strip()))
            where.append(step_label(n, p, i))
    if not jobs:
        return 0
    res = check_targets(proto, jobs)
    if res is None:
        rep.warn("The step targets could not be checked against the prototype, so no picture is ringed for sure.")
        return 0
    for (at, sel), sl, r in zip(jobs, where, res):
        if r == 0:
            rep.err(f'{sl}: the target "{sel}" matches nothing on that screen ({at}). Use a selector the screen has, '
                    f'or leave "target" out.')
        elif r == -1:
            rep.err(f'{sl}: the target "{sel}" is not a valid CSS selector.')
        elif r == -2:
            rep.err(f'{sl}: the link {at} did not open, so its target could not be checked.')
        elif r == 1:
            rep.warn(f'{sl}: the target "{sel}" is on that screen but hidden, so the picture has no ring.')
    return len(jobs)


def check_leaks(sc: dict, proto_text: str, rep: Report) -> int:
    """Presenter-only wording (SAY lines and Notes) must never be visible in the prototype."""
    flat = key(html.unescape(proto_text))
    looked = 0
    for n, p, i, s in iter_steps(sc):
        lines = [("SAY line", x) for x in (s.get("say") or []) if isinstance(x, str)]
        if has_text(s.get("note")):
            lines.append(("Note", s["note"]))
        for kind, t in lines:
            k = key(t)
            if len(k) < 30:
                continue
            looked += 1
            if k in flat:
                rep.err(f'{step_label(n, p, i)}: this {kind} also appears inside the prototype, where the customer can '
                        f'see it: "{short(t)}". Presenter wording must stay out of the prototype. Take it out of the '
                        f"prototype, or rephrase the line if it only reads out on-screen text.")
    return looked


# ---------------------------------------------------------------- the Demo Script (markdown)

PART_H = re.compile(r"^##\s+Part\s+(\d+)\.\s+(.*?)\s*(?:\((\d+(?:\.\d+)?)\s+minutes?\))?\s*$")


def md_flat(md: str) -> str:
    lines = [re.sub(r"^\s*>\s?", "", ln) for ln in md.splitlines()]
    return key("\n".join(lines).replace("\\|", "|"))


def parts_region(lines: list[str]) -> list[str]:
    out, inside = [], False
    for ln in lines:
        if PART_H.match(ln):
            inside = True
        elif inside and ln.startswith("## "):
            break
        if inside:
            out.append(ln)
    return out


def say_paragraphs(lines: list[str]):
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.lstrip().startswith(">") and "**SAY:**" in ln:
            block = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                block.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            para: list[str] = []
            for b in block + [""]:
                if b.strip() == "":
                    if para:
                        yield " ".join(para).replace("**SAY:**", "", 1)
                        para = []
                else:
                    para.append(b)
            continue
        i += 1


def tagged_paragraphs(lines: list[str], tag: str):
    i = 0
    while i < len(lines):
        if lines[i].startswith(tag):
            para = []
            while i < len(lines) and lines[i].strip():
                para.append(lines[i])
                i += 1
            text = " ".join(para)[len(tag):]
            if tag.startswith("*") and not tag.startswith("**"):
                text = text.rstrip().rstrip("*")
            yield text
            continue
        i += 1


def expected_texts(sc: dict):
    for i, b in enumerate(sc.get("before") or [], 1):
        yield f"before-you-start item {i}", b
    for n, p, i, s in iter_steps(sc):
        num = f"{n}.{i + 1}"
        for j, x in enumerate(s.get("say") or [], 1):
            yield f"SAY line {j} of step {num}", x
        if has_text(s.get("do")):
            yield f"the DO line of step {num}", s["do"]
        if has_text(s.get("note")):
            yield f"the Note of step {num}", s["note"]
        if has_text(s.get("look")):
            yield f'the "On screen" line of step {num}', s["look"]
    for i, q in enumerate(sc.get("questions") or [], 1):
        yield f"likely question {i}", q.get("q", "")
        yield f"the answer to likely question {i}", q.get("a", "")
    for i, r in enumerate(sc.get("recovery") or [], 1):
        yield f"recovery row {i}", r.get("if", "")
        yield f"recovery row {i}", r.get("then", "")


def compare_md(sc: dict, md: str, rep: Report, looks: set | None = None) -> None:
    """`looks` is every "On screen" line the run-sheet shows (a step's own look, or the notes of the
    scene its link replays). None when the prototype was not read: then only the steps' own looks
    are compared."""
    lines = md.splitlines()
    if "{{" in md:
        rep.err("The Demo Script still has template placeholders in double curly brackets. Fill them in.")
    unfinished, heading = [], "the top"
    for ln in lines:
        if ln.startswith("#"):
            heading = ln.lstrip("#").strip()
        if re.search(r"<!--\s*WRITE:", ln) and heading not in unfinished:
            unfinished.append(heading)
    if unfinished:
        rep.err("The Demo Script still has sections to write (they hold a WRITE comment): "
                + "; ".join(unfinished) + ".")
    if "TEMPLATE NOTES" in md:
        rep.err("The Demo Script still has the template notes at the top. Remove them.")
    for no, ln in enumerate(lines, 1):
        m = DASH_RE.search(ln)
        if m:
            rep.err(f'The Demo Script has an em dash or en dash on line {no}: "{short(ln, 70)}".')

    flat = md_flat(md)
    for label, t in expected_texts(sc):
        if has_text(t) and key(t) not in flat:
            rep.err(f'The Demo Script is missing {label}: "{short(t)}".')

    parts = [p for p in sc.get("parts") or [] if isinstance(p, dict)]
    heads = {}
    for ln in lines:
        m = PART_H.match(ln)
        if m:
            heads[int(m.group(1))] = (m.group(2), m.group(3))
    for n, p in enumerate(parts, 1):
        want = f'## Part {n}. {p.get("title")} ({fmt_min(p.get("minutes") or 0)} minutes)'
        h = heads.get(n)
        if not h:
            rep.err(f'The Demo Script has no heading for Part {n}. It should read: {want}')
            continue
        if key(h[0]).lower() != key(p.get("title") or "").lower():
            rep.err(f'Part {n} is called "{h[0]}" in the Demo Script but "{p.get("title")}" in the presenter script.')
        if h[1] is None or (is_num(p.get("minutes")) and abs(float(h[1]) - p["minutes"]) > 0.01):
            rep.err(f"The Demo Script heading for Part {n} should end with ({fmt_min(p.get('minutes') or 0)} minutes).")
    extra = sorted(n for n in heads if n > len(parts))
    if extra:
        rep.err(f"The Demo Script has Part {', '.join(map(str, extra))}, which the presenter script does not.")

    region = parts_region(lines)
    say_set = {key(x) for _, _, _, s in iter_steps(sc) for x in (s.get("say") or []) if isinstance(x, str)}
    do_set = {key(s.get("do")) for _, _, _, s in iter_steps(sc) if has_text(s.get("do"))}
    note_set = {key(s.get("note")) for _, _, _, s in iter_steps(sc) if has_text(s.get("note"))}
    for para in say_paragraphs(region):
        if key(para) and key(para) not in say_set:
            rep.err(f'The Demo Script has a SAY line that the presenter script does not: "{short(para)}". '
                    f"Add it to the JSON or take it out of the Demo Script.")
    for para in tagged_paragraphs(region, "**DO:**"):
        if key(para) and key(para) not in do_set:
            rep.err(f'The Demo Script has a DO line that the presenter script does not: "{short(para)}".')
    for para in tagged_paragraphs(region, "*Note:"):
        if key(para) and key(para) not in note_set:
            rep.err(f'The Demo Script has a Note that the presenter script does not: "{short(para)}".')
    look_set = {key(s.get("look")) for _, _, _, s in iter_steps(sc) if has_text(s.get("look"))}
    if looks is not None:
        look_set |= {key(x) for x in looks}
        for para in tagged_paragraphs(region, "*On screen:"):
            if key(para) and key(para) not in look_set:
                rep.err(f'The Demo Script has an "On screen" line that neither the presenter script nor the prototype '
                        f'has: "{short(para)}". Set it as "look" on the step, or take it out of the Demo Script.')


def md_cell(s: str) -> str:
    return (s or "").replace("|", "\\|").replace("\n", " ")


def render_md(sc: dict, data: dict, roles: dict, demo: dict | None, proto_name: str) -> str:
    t = MD_TEMPLATE.read_text(encoding="utf-8")
    t = re.sub(r"\A<!-- TEMPLATE NOTES.*?-->\s*", "", t, flags=re.S)
    parts = sc["parts"]
    cut = sc.get("cut")
    cut_ids = list(cut["parts"]) if cut else []
    num = {p["id"]: n for n, p in enumerate(parts, 1)}
    customer = data.get("customer") or "the customer"
    screens = {s.get("id"): s.get("title") for s in (demo or {}).get("screens") or [] if isinstance(s, dict)}

    when = human_date(data.get("demoDate"))
    audience = (data.get("audience") or "").strip() or "to be confirmed"
    for_line = f"**For:** the PhoenixDX presenter. **Audience:** {audience}."
    if when:
        for_line += f" **Demo date:** {when}."
    file_line = (f"**File:** {proto_name}. One file: double-click it and it opens in the browser, offline. "
                 f"All data in it is fictional and nothing connects to {customer}'s systems.")
    running = (f"{fmt_min(sc['minutes'])} minutes in {len(parts)} parts: "
               + ", ".join(f"{p['title']} ({fmt_min(p['minutes'])})" for p in parts) + ".")
    if cut:
        kept = [f"Part {num[c]}" for c in cut_ids]
        kept_txt = kept[0] if len(kept) == 1 else ", ".join(kept[:-1]) + " and " + kept[-1]
        running += (f" If you only have {fmt_min(cut['minutes'])} minutes, run {kept_txt} only; the timing "
                    f"table shows the minutes for each.")
    if data.get("artefacts", {}).get("runSheet", True):
        runsheet_line = (f"{dcstate.deliverable_name(data, 'runSheet')} has the same words one step at a time: the SAY "
                         f"lines large, the DO as a card, a picture of the screen each step lands on (ringed where the DO "
                         f"points, in a phone frame for a phone screen) and a link that opens the prototype there, a clock that shows whether you are ahead or behind, the short "
                         f"version on one key and a Recover panel for when something goes wrong. Keep it on your own "
                         f"screen or your phone, or print it. Never show it on the shared screen.")
    else:
        runsheet_line = "There is no run-sheet for this project. Use this document on your own screen, or print it."

    before = "\n".join(f"{i}. {b}" for i, b in enumerate(sc.get("before") or [], 1)) or "Nothing to prepare."

    if cut:
        rows = ["| Part | What | Full | Short |", "|---|---|---|---|"]
        for n, p in enumerate(parts, 1):
            short_txt = f"{fmt_min(eff_cut(p))} min" if p["id"] in cut_ids else "not in the short version"
            rows.append(f"| {n} | {md_cell(p['title'])} | {fmt_min(p['minutes'])} min | {short_txt} |")
        rows.append(f"| | **Total** | **{fmt_min(sc['minutes'])} min** | **{fmt_min(cut['minutes'])} min** |")
    else:
        rows = ["| Part | What | Minutes |", "|---|---|---|"]
        rows += [f"| {n} | {md_cell(p['title'])} | {fmt_min(p['minutes'])} min |" for n, p in enumerate(parts, 1)]
        rows.append(f"| | **Total** | **{fmt_min(sc['minutes'])} min** |")
    timing = "\n".join(rows)

    blocks = []
    for n, p in enumerate(parts, 1):
        out = [f"## Part {n}. {p['title']} ({fmt_min(p['minutes'])} minutes)", ""]
        rid = p.get("role")
        if rid:
            r = roles.get(rid, {"name": rid, "persona": None, "home": None})
            line = f"Signed in as **{r['persona']}**, {r['name']}." if r.get("persona") else f"Signed in as the {r['name']} role."
            if r.get("home"):
                home = parse_hash(r["home"])[0] if r["home"].startswith("#") else r["home"]
                line += f" Opens on **{screens.get(home) or home}**."
            out += [line, ""]
        if cut:
            out += [f"*Short version: {fmt_min(eff_cut(p))} minutes.*" if p["id"] in cut_ids
                    else "*Not in the short version.*", ""]
        for i, s in enumerate(p["steps"]):
            if has_text(s.get("title")):
                out += [f"**{n}.{i + 1} {s['title'].strip()}**", ""]
            xr = cross_role(p, s)
            if xr:
                r = roles.get(xr, {"name": xr, "persona": None})
                who = f"{r['persona']}, {r['name']}" if r.get("persona") else f"the {r['name']} role"
                out += [f"*Change of person: this link signs in as {who}.*", ""]
            if cut and p["id"] in cut_ids and s.get("short") is False:
                out += ["*Skip this step in the short version.*", ""]
            if has_text(s.get("do")):
                out += [f"**DO:** {s['do'].strip()}", ""]
            if s.get("live") is True and has_text(s.get("at")):
                out += ["*Live: do it in the prototype. If it does not work, the step's link shows the result "
                        "(Do it for me on the run-sheet).*", ""]
            look = step_look(s, demo)
            if look:
                out += [f"*On screen: {look}*", ""]
            say = [x.strip() for x in s.get("say") or []]
            if say:
                out.append(f"> **SAY:** {say[0]}")
                for x in say[1:]:
                    out += [">", f"> {x}"]
                out.append("")
            if has_text(s.get("note")):
                out += [f"*Note: {s['note'].strip()}*", ""]
        blocks.append("\n".join(out).rstrip())
    parts_md = "\n\n".join(blocks)

    questions = "\n\n".join(f"**{q['q'].strip()}**\n\n> {q['a'].strip()}" for q in sc.get("questions") or []) \
        or "None written yet."
    rec = ["| If this happens | Do this |", "|---|---|"]
    rec += [f"| {md_cell(r['if'])} | {md_cell(r['then'])} |" for r in sc.get("recovery") or []]
    recovery = "\n".join(rec)

    used = {}
    for n, p in enumerate(parts, 1):
        if p.get("role"):
            used.setdefault(p["role"], []).append(f"Part {n}")
    if roles:
        has_persona = any(r.get("persona") for r in roles.values())
        head = "| Role | Signs in as | Opens on | Shown in |" if has_persona else "| Role | Opens on | Shown in |"
        sign = [head, "|---|---|---|---|" if has_persona else "|---|---|---|"]
        for rid, r in roles.items():
            home = r.get("home") or ""
            home_id = parse_hash(home)[0] if home.startswith("#") else home
            opens = screens.get(home_id) or home_id or "its home screen"
            shown = ", ".join(used.get(rid, [])) or "not shown"
            cells = [md_cell(r["name"])] + ([md_cell(r.get("persona") or "")] if has_persona else []) + [md_cell(opens), shown]
            sign.append("| " + " | ".join(cells) + " |")
        signins = "\n".join(sign)
    else:
        signins = "The prototype's roles could not be read. List each role and its home screen here."

    links = ["| Step | Shows | Link |", "|---|---|---|"]
    for n, p, i, s in iter_steps(sc):
        if has_text(s.get("at")):
            links.append(f"| {n}.{i + 1} | {md_cell(at_label(s['at'], demo, roles))} | `{s['at']}` |")
    deeplinks = "\n".join(links) if len(links) > 2 else "No step has a deep link."

    values = {"TITLE": sc["title"], "FOR_LINE": for_line, "FILE_LINE": file_line, "RUNNING_TIME": running,
              "RUNSHEET_LINE": runsheet_line, "BEFORE": before, "TIMING": timing, "PARTS": parts_md,
              "QUESTIONS": questions, "RECOVERY": recovery, "SIGNINS": signins, "DEEPLINKS": deeplinks}
    for k, v in values.items():
        token = "{{" + k + "}}"
        if t.count(token) != 1:
            raise SystemExit(f"Template problem: {token} must appear exactly once in {MD_TEMPLATE.name}.")
        t = t.replace(token, v)
    return t.rstrip() + "\n"


# ---------------------------------------------------------------- the run-sheet (HTML)

def find_logo() -> str | None:
    """The PhoenixDX negative logo, if the BRD component ships it, scaled down and inlined."""
    assets = HERE.parent / "brd" / "assets"
    if not assets.is_dir():
        return None
    cands = sorted(p for p in assets.iterdir()
                   if p.suffix.lower() == ".png" and "logo" in p.name.lower() and "neg" in p.name.lower())
    if not cands:
        return None
    raw = cands[0].read_bytes()
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw))
        if im.width > 420:
            im = im.resize((420, max(1, round(im.height * 420 / im.width))), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "PNG", optimize=True)
            raw = buf.getvalue()
    except Exception:  # Pillow missing or the file is odd: inline it as it is
        pass
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


def shot_hash(at: str) -> str:
    """The step's deep link in screenshot mode (no presenter affordances, no motion)."""
    return at + ("&" if "?" in at else "?") + "shot=1"


def shot_key(at: str, viewport: str = "desktop", target: str | None = None) -> str:
    """One picture per link, viewport and target: two steps on the same link with different
    targets get two pictures, each ringed where its own DO points."""
    return f"{at}|{viewport}|{(target or '').strip()}"


def thumb_name(key_: str) -> str:
    return hashlib.sha1((key_ + "|" + SHOT_VERSION).encode("utf-8")).hexdigest()[:12] + ".jpg"


# Injected into a throwaway copy of the prototype for a picture with a target: once the screen
# is ready, the target is brought into view and a ring is drawn round it, above everything,
# without touching the page's own layout.
RING_JS = """<script>
(function(){var SEL=__SEL__,t0=Date.now();
function ring(){var D=window.DEMO;if(!(D&&D.ready)){if(Date.now()-t0<9000){setTimeout(ring,80);}return;}
setTimeout(function(){var el=null,a=[];try{a=document.querySelectorAll(SEL);}catch(e){return;}
for(var i=0;i<a.length;i++){var b=a[i].getBoundingClientRect();if(b.width>0&&b.height>0){el=a[i];break;}}
if(!el){return;}try{el.scrollIntoView({block:'nearest',inline:'nearest'});}catch(e){}
var r=el.getBoundingClientRect(),W=innerWidth,H=innerHeight,p=6,x=Math.max(3,r.left-p),y=Math.max(3,r.top-p),
x2=Math.min(W-3,r.right+p),y2=Math.min(H-3,r.bottom+p);if(x2-x<8||y2-y<8){return;}
var d=document.createElement('div');d.setAttribute('aria-hidden','true');
d.style.cssText='position:fixed;z-index:2147483647;pointer-events:none;box-sizing:border-box;left:'+x+'px;top:'+y+'px;width:'+(x2-x)+'px;height:'+(y2-y)+'px;border-radius:10px;border:3px solid #F2A900;box-shadow:0 0 0 2px #fff,0 0 0 7px rgba(242,169,0,.32),0 6px 24px rgba(0,0,0,.18)';
document.body.appendChild(d);},160);}
if(document.readyState==='complete'){ring();}else{addEventListener('load',ring);}
})();
</script>"""


def capture_thumbs(root: Path, proto: Path, jobs: list[tuple[str, str, str | None]], proto_sha: str, rep: Report,
                   capture: bool = True, workers: int = 4) -> tuple[dict, int]:
    """One picture per (link, viewport, target): the screen each step lands on, from the real
    prototype. A phone screen is taken at phone size; a target gets a ring round it.

    Kept in 04_Demo/qa/thumbs/ with a manifest naming the prototype they were taken from, so a
    rebuild for the same prototype reuses them and a changed prototype retakes all of them.
    Returns ({shot key: jpeg path}, number newly captured)."""
    folder = root / QA_REL / "thumbs"
    man_p = folder / "thumbs.json"
    try:
        man = json.loads(man_p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        man = {}
    if (not isinstance(man, dict) or man.get("prototype") != proto_sha or man.get("size") != SHOT_VERSION
            or not isinstance(man.get("items"), dict)):
        man = {"prototype": proto_sha, "size": SHOT_VERSION, "items": {}}
    items = man["items"]
    out, todo = {}, []
    for at, vp, tg in dict.fromkeys(jobs):
        k = shot_key(at, vp, tg)
        f = folder / thumb_name(k)
        if items.get(k) == f.name and f.is_file() and f.stat().st_size:
            out[k] = f
        elif capture:
            todo.append((k, at, vp, tg, f))
    current = {shot_key(at, vp, tg) for at, vp, tg in jobs}
    man["items"] = items = {k: v for k, v in items.items() if k in current}

    def prune() -> None:
        keep = set(items.values())
        for old in folder.glob("*.jpg"):  # pictures of an older prototype or an older script: no longer used
            if old.name not in keep:
                try:
                    old.unlink()
                except OSError:
                    pass

    if not todo:
        if folder.is_dir() and capture:
            prune()
        return out, 0
    folder.mkdir(parents=True, exist_ok=True)
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from PIL import Image
    src_text = proto.read_text(encoding="utf-8", errors="replace") if any(j[3] for j in todo) else ""

    def one(job):
        k, at, vp, tg, f = job
        spec = SHOT_SPEC[vp]
        with tempfile.TemporaryDirectory(prefix="dc-thumb-", ignore_cleanup_errors=True) as d:
            page = proto
            if tg:
                inj = RING_JS.replace("__SEL__", json.dumps(tg.strip()).replace("<", "\\u003c"))
                cut = src_text.lower().rfind("</body>")
                page = Path(d) / "prototype-ring.html"
                page.write_text(src_text[:cut] + inj + src_text[cut:] if cut >= 0 else src_text + inj, encoding="utf-8")
            png = Path(d) / "s.png"
            browser.screenshot(browser.file_url(page, shot_hash(at)), png, spec["size"][0], spec["size"][1],
                               scale=spec["scale"])
            with Image.open(png) as im:
                im = im.convert("RGB")
                if im.size != spec["out"]:
                    im = im.resize(spec["out"], Image.LANCZOS)
                im.save(long_path(f), "JPEG", quality=spec["q"], optimize=True, progressive=True)
        return f

    done = 0
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(todo)))) as ex:
        futs = {ex.submit(one, j): j for j in todo}
        for fu in as_completed(futs):
            k, at, vp, tg, f = futs[fu]
            try:
                fu.result()
            except Exception as e:  # reported, and the step shows its screen name instead of a picture
                rep.warn(f"No picture for the link {at}: {e}")
                continue
            out[k], items[k] = f, f.name
            done += 1
    write_text(man_p, json.dumps(man, indent=1, ensure_ascii=False))
    prune()
    return out, done


def data_uri(p: Path) -> str:
    with open(long_path(p), "rb") as f:
        return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode("ascii")


def link_key(at) -> tuple[str, str, str] | None:
    """(screen, role, scene) of a deep link, so a step and a requirement can be matched."""
    if not has_text(at) or not at.startswith("#/"):
        return None
    screen, params = parse_hash(at)
    return (screen if screen not in OPENING_SCREENS else "welcome"), params.get("role") or "", params.get("scene") or ""


def req_index(reqs: dict | None) -> dict:
    idx: dict = {}
    for r in (reqs or {}).get("requirements") or []:
        if isinstance(r, dict) and has_text(r.get("id")) and has_text(r.get("scene")):
            k = link_key(r["scene"])
            if k:
                idx.setdefault(k, []).append(r)
    return idx


def coverage(sc: dict, reqs: dict | None, rep: Report | None = None) -> dict:
    """Which requirements with a scene in the prototype the script actually opens."""
    idx = req_index(reqs)
    linked = {link_key(s.get("at")) for _, _, _, s in iter_steps(sc)} - {None}
    allr = [r for lst in idx.values() for r in lst]
    missing = [r for k, lst in idx.items() if k not in linked for r in lst]
    if rep is not None:
        for r in missing:
            rep.warn(f'{r["id"]} ({r.get("title") or "untitled"}) has a scene in the prototype that no step '
                     f'opens ({r["scene"]}). Add a step for it, or leave it out on purpose.')
    return {"withScene": len(allr), "shown": len(allr) - len(missing), "missing": [r["id"] for r in missing]}


def open_decisions(reqs: dict | None) -> list:
    out = []
    for d in (reqs or {}).get("decisions") or []:
        if isinstance(d, dict) and has_text(d.get("question")) and d.get("answer") in (None, ""):
            opts = [o for o in d.get("options") or [] if has_text(o)]
            out.append({"id": d.get("id") or "", "q": d["question"].strip(), "options": opts,
                        "suggest": d.get("recommendation") if has_text(d.get("recommendation")) else None})
    return out


def say_words(s: dict) -> int:
    return sum(len(str(x).split()) for x in s.get("say") or [] if isinstance(x, str))


def build_html(sc: dict, data: dict, roles: dict, demo: dict | None, proto_name: str,
               proto_found: bool, proto_sha: str, script_sha: str, reqs: dict | None = None,
               thumbs: dict | None = None, links_checked: set | None = None, targets_checked: int = 0,
               links_ran: bool = True) -> str:
    cut = sc.get("cut")
    cut_ids = set(cut["parts"]) if cut else set()
    idx = req_index(reqs)
    thumbs = thumbs or {}
    thumb_ids: dict[str, str] = {}
    thumb_data: dict[str, str] = {}
    for k, f in thumbs.items():
        tid = "t" + str(len(thumb_ids) + 1)
        thumb_ids[k] = tid
        thumb_data[tid] = data_uri(f)
    screen_titles = {s.get("id"): s.get("title") for s in (demo or {}).get("screens") or []
                     if isinstance(s, dict) and has_text(s.get("title"))}
    parts = []
    for n, p in enumerate(sc["parts"], 1):
        role_label = None
        if has_text(p.get("role")):
            r = roles.get(p["role"])
            name = r["name"] if r else p["role"]
            role_label = f"{name}, signed in as {r['persona']}" if r and r.get("persona") else name
        steps = []
        for i, s in enumerate(p["steps"]):
            at = s.get("at") or ""
            matched = idx.get(link_key(at), []) if at else []
            xr = cross_role(p, s)
            xrr = roles.get(xr) if xr else None
            lr = link_role(at)
            lrr = roles.get(lr) if lr else None
            vp = eff_viewport(p, s)
            tg = (s.get("target") or "").strip() or None
            steps.append({
                "key": f"{p['id']}:{i}", "viewport": vp, "target": tg if at else None,
                "live": bool(s.get("live")) and bool(at),
                "title": (s.get("title") or "").strip(), "say": [x.strip() for x in s.get("say") or []],
                "do": (s.get("do") or "").strip(), "at": at, "atLabel": at_label(at, demo, roles),
                "atWho": ((lrr.get("persona") + ", " + lrr["name"]) if lrr and lrr.get("persona")
                          else (lrr["name"] if lrr else (lr or None))) if at else None,
                "role": xr, "roleName": (xrr["name"] if xrr else xr) if xr else None,
                "persona": xrr.get("persona") if xrr else None,
                "look": step_look(s, demo), "skipShort": s.get("short") is False and p["id"] in cut_ids,
                "note": (s.get("note") or "").strip(), "thumb": thumb_ids.get(shot_key(at, vp, tg)) if at else None,
                "w": 15 + say_words(s) + (10 if has_text(s.get("do")) else 0),
                "reqs": [{"id": r["id"], "title": (r.get("title") or "").strip(), "cls": r.get("class") or "",
                          "phase": r.get("phase")} for r in matched],
                "ask": [r["openQuestion"].strip() for r in matched if has_text(r.get("openQuestion"))]})
        r = roles.get(p.get("role")) if has_text(p.get("role")) else None
        sees = []
        if r and demo:
            sees = [s.get("title") for s in demo.get("screens") or [] if isinstance(s, dict)
                    and has_text(s.get("title")) and p.get("role") in (s.get("roles") or [])]
        home = None
        if r and r.get("home"):
            hid = parse_hash(r["home"])[0] if r["home"].startswith("#") else r["home"]
            home = screen_titles.get(hid) or hid
        parts.append({"id": p["id"], "n": n, "title": p["title"], "role": p.get("role"), "roleLabel": role_label,
                      "roleName": (r["name"] if r else p.get("role")) if has_text(p.get("role")) else None,
                      "persona": r.get("persona") if r else None, "sees": sees, "home": home,
                      "minutes": p["minutes"], "inCut": p["id"] in cut_ids,
                      "cutMinutes": eff_cut(p) if p["id"] in cut_ids else 0, "steps": steps})
    page_title = dcstate.deliverable_name(data, "runSheet")[:-len(".html")]
    version = (demo or {}).get("version") or (data.get("prototype") or {}).get("version") or None
    step_ats = [s.get("at") for _, _, _, s in iter_steps(sc) if has_text(s.get("at"))]
    n_links = len(set(step_ats))
    n_checked = len(links_checked or set())
    if n_checked > n_links:  # never print "13 of 12": the page refuses to be written instead
        raise SystemExit(f"Internal check failed: {n_checked} links checked but only {n_links} distinct links exist.")
    payload = {
        "key": script_sha[:16] + "-" + hashlib.sha1(page_title.encode("utf-8")).hexdigest()[:8],
        "pageTitle": page_title, "title": sc["title"], "customer": data.get("customer") or "",
        "demoDate": human_date(data.get("demoDate")), "generated": date.today().strftime("%d %B %Y"),
        "minutes": sc["minutes"], "cut": {"minutes": cut["minutes"], "parts": list(cut["parts"])} if cut else None,
        "before": sc.get("before") or [], "parts": parts,
        "questions": sc.get("questions") or [], "recovery": sc.get("recovery") or [],
        "prototype": {"name": proto_name, "href": quote(proto_name), "found": proto_found,
                      "version": str(version) if version is not None else None},
        "checks": {"links": n_checked, "linksTotal": n_links, "linksRan": bool(links_ran), "stepLinks": len(step_ats), "pictures": len(thumb_data),
                   "targets": targets_checked, "coverage": coverage(sc, reqs) if reqs else None},
        "decisions": open_decisions(reqs),
        "thumbs": thumb_data,
        "logo": find_logo(),
    }
    assert payload["checks"]["links"] <= payload["checks"]["linksTotal"], "links checked exceeds distinct links"
    blob = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e")
    page = TEMPLATE.read_text(encoding="utf-8")
    for token, value in (("__DC_TITLE__", html.escape(page_title)), ("__DC_PROTO_SHA__", proto_sha),
                         ("__DC_SCRIPT_SHA__", script_sha), ("/*__DC_DATA__*/", blob)):
        if page.count(token) != 1:
            raise SystemExit(f"Template problem: {token} must appear exactly once in {TEMPLATE.name}.")
        page = page.replace(token, value)
    return page


def meta_value(page: str, name: str) -> str | None:
    m = re.search(r'<meta name="' + re.escape(name) + r'" content="([^"]*)">', page)
    return m.group(1) if m else None


# ---------------------------------------------------------------- main

def print_report(rep: Report, header: str) -> None:
    if rep.errors:
        print(f"{header}: {len(rep.errors)} problem{'s' if len(rep.errors) != 1 else ''} to fix.")
        for i, e in enumerate(rep.errors, 1):
            print(f"  {i}. {e}")
    if rep.warnings:
        print(f"Worth a look ({len(rep.warnings)}):")
        for w in rep.warnings:
            print(f"  - {w}")


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description="Build the presenter run-sheet and check the Demo Script.")
    ap.add_argument("--project", help="project root (default: the folder holding .demo-builder above here)")
    ap.add_argument("--script", help="presenter script JSON (default: 04_Demo/presenter-script.json)")
    ap.add_argument("--check-only", action="store_true", help="run every check, write nothing")
    ap.add_argument("--draft-md", action="store_true", help="write a first draft of the Demo Script from the JSON")
    ap.add_argument("--force", action="store_true",
                    help="with --draft-md replace an existing Demo Script; otherwise build even if the run-sheet is switched off")
    ap.add_argument("--dump-demo", action="store_true", help="print the prototype's roles, screens and scenes as JSON")
    ap.add_argument("--no-browser", action="store_true", help="do not open the prototype (links are not checked)")
    ap.add_argument("--shot", action="store_true", help="also save screenshots to 04_Demo/qa/")
    ap.add_argument("--pdf", action="store_true", help="also print the run-sheet to 04_Demo/qa/runsheet-print.pdf")
    ap.add_argument("--no-thumbs", action="store_true",
                    help="do not take new pictures of the screens (pictures already taken for this prototype are reused)")
    args = ap.parse_args(argv)

    root = Path(args.project).resolve() if args.project else dcstate.require_root()
    if not dcstate.state_path(root).is_file():
        print(f"Not a Demo Builder project: no .demo-builder/project.json in {root}.")
        return 1
    data = dcstate.normalise(dcstate.load(root))
    proto_name = (data.get("prototype") or {}).get("file") or dcstate.deliverable_name(data, "prototype")
    proto = root / proto_name

    if args.dump_demo:
        if not proto.is_file():
            print(f"The prototype is not there yet ({proto_name}).")
            return 1
        demo, why = read_demo(proto)
        if not demo:
            print(f"Could not read the prototype: {why}.")
            return 1
        print(json.dumps({k: demo.get(k) for k in ("version", "roles", "screens", "scenes")}, indent=2, ensure_ascii=False))
        return 0

    rep = Report()
    script_path = Path(args.script).resolve() if args.script else root / SCRIPT_REL
    if not script_path.is_file():
        print(f"There is no presenter script yet. It belongs at {SCRIPT_REL.as_posix()} in the project.")
        return 1
    sc = load_script(script_path, rep)
    if sc is None:
        print_report(rep, "The presenter script could not be read")
        print("Nothing was written.")
        return 2
    if not isinstance(sc, dict):
        print("The presenter script must be one JSON object, starting with { and ending with }. Nothing was written.")
        return 2
    script_sha = sha256_file(script_path)

    reqs = load_reqs(root, rep)
    demo, demo_why = None, "the prototype file is not there yet"
    if args.no_browser:
        demo_why = "the prototype was not opened (--no-browser)"
    elif proto.is_file():
        demo, demo_why = read_demo(proto)
    if proto.is_file() and not demo and not args.no_browser:
        if browser.find_browser():
            rep.err(f"The step links could not be checked against the prototype: {demo_why}.")
        else:
            rep.warn(f"The step links could not be checked: {demo_why}.")
    roles = roles_table(sc, demo, reqs)
    validate(sc, set(roles), rep)

    links, step_links, n_targets = set(), 0, 0
    if not rep.errors and demo:
        links, step_links = check_links(sc, demo, rep)
        if not rep.errors:
            n_targets = check_step_targets(sc, proto, rep)
    proto_text = proto.read_text(encoding="utf-8", errors="replace") if proto.is_file() else None
    leak_lines = check_leaks(sc, proto_text, rep) if (proto_text and not rep.errors) else 0

    md_path = dcstate.deliverable_path(root, data, "demoScript")
    if args.draft_md:
        if rep.errors:
            print_report(rep, "The presenter script")
            print("No draft was written.")
            return 2
        if md_path.exists() and not args.force:
            print(f"The Demo Script already exists ({md_path.name}) and was not replaced. "
                  f"Edit it directly, or add --force to start again from a fresh draft.")
            return 1
        write_text(md_path, render_md(sc, data, roles, demo, proto_name))
        dcstate.log(root, f"build_runsheet: drafted {md_path.name}")
        print(f"Draft written: {md_path}")
        print("Next: replace each WRITE comment with plain prose, then run this again without --draft-md.")
        print_report(rep, "The presenter script")
        return 0

    shape_ok = not rep.errors
    md_state = "switched off for this project"
    if not shape_ok:
        md_state = "not compared until the presenter script is fixed"
    elif data["artefacts"].get("demoScript", True):
        if md_path.is_file():
            before = len(rep.errors)
            looks = ({step_look(s, demo) for _, _, _, s in iter_steps(sc)} - {""}) if demo else None
            compare_md(sc, md_path.read_text(encoding="utf-8-sig"), rep, looks)
            md_state = "matches the presenter script (every part, SAY, DO, Note, On screen line, question and recovery row)" \
                if len(rep.errors) == before else "does not match yet"
        else:
            md_state = "not written yet"
            rep.warn(f"The Demo Script ({md_path.name}) has not been written yet.")

    out = dcstate.deliverable_path(root, data, "runSheet")
    proto_sha = sha256_file(proto) if proto.is_file() else "none"
    if shape_ok and args.check_only and out.is_file() and data["artefacts"].get("runSheet", True):
        page = out.read_text(encoding="utf-8", errors="replace")
        if meta_value(page, "dc-script-sha256") != script_sha:
            rep.err("The run-sheet was built from an older presenter script. Rebuild it.")
        if meta_value(page, "dc-prototype-sha256") != proto_sha:
            rep.err("The run-sheet was built for an older version of the prototype. Check the links and rebuild it "
                    "(the screen pictures are retaken).")

    n_steps = sum(len(p["steps"]) for p in sc.get("parts") or [] if isinstance(p, dict) and isinstance(p.get("steps"), list))
    if rep.errors:
        print_report(rep, "Checked the presenter script, the prototype and the Demo Script")
        print("Nothing was written. Fix these and run this again.")
        dcstate.log(root, f"build_runsheet: {len(rep.errors)} problems, nothing written")
        return 2

    cut = sc.get("cut")
    lines = [f"  Parts: {len(sc['parts'])}, steps: {n_steps}, full version {fmt_min(sc['minutes'])} minutes" +
             (f", short version {fmt_min(cut['minutes'])} minutes (Parts " +
              ", ".join(str(i) for i, p in enumerate(sc["parts"], 1) if p["id"] in cut["parts"]) + ")" if cut else "")]
    if demo:
        lines.append(f"  Links: {len(links)} distinct links ({step_links} step links) checked, every one opens a real "
                     f"screen, role and scene (prototype version {demo.get('version') or 'not stamped'})")
        if n_targets:
            lines.append(f"  Targets: {n_targets} step target{'s' if n_targets != 1 else ''} found on their own screens")
    else:
        lines.append(f"  Links: NOT checked, because {demo_why}. Check them another way before handover.")
    lines.append(f"  Prototype: no presenter wording found in it ({leak_lines} lines looked for)" if proto_text
                 else "  Prototype: not there yet, so it was not searched for presenter wording")
    lines.append(f"  Demo Script: {md_state}")
    cov = coverage(sc, reqs, rep) if reqs else None
    if cov and cov["withScene"]:
        lines.append(f"  Requirements: {cov['shown']} of {cov['withScene']} with a scene in the prototype are "
                     f"opened by a step" + (f" (not opened: {', '.join(cov['missing'])})" if cov["missing"] else ""))

    if args.check_only:
        print("All checks passed. Nothing was written.")
        print("\n".join(lines))
        print_report(rep, "")
        return 0

    if not data["artefacts"].get("runSheet", True) and not args.force:
        print("The run-sheet is switched off for this project, so it was not built. The checks passed.")
        print("\n".join(lines))
        print_report(rep, "")
        return 0

    thumbs, fresh = {}, 0
    jobs = [(s["at"], eff_viewport(p, s), (s.get("target") or "").strip() or None)
            for _, p, _, s in iter_steps(sc) if has_text(s.get("at"))]
    if proto.is_file() and jobs:
        can = bool(demo) and not args.no_thumbs and not args.no_browser
        try:
            thumbs, fresh = capture_thumbs(root, proto, jobs, proto_sha, rep, capture=can)
        except (ImportError, RuntimeError, OSError) as e:
            rep.warn(f"The screen pictures could not be taken: {e}. The run-sheet shows screen names instead.")
        n_jobs = len(set(jobs))
        n_phone = len({j for j in jobs if j[1] == "phone"})
        n_ring = len({j for j in jobs if j[2]})
        lines.append(f"  Pictures: {len(thumbs)} of {n_jobs}" +
                     (f" ({fresh} taken now, {len(thumbs) - fresh} reused; {n_phone} at phone size, "
                      f"{n_ring} ringed where the DO points)" if thumbs else
                      " (none: " + ("--no-thumbs" if args.no_thumbs else "the prototype could not be opened") + ")"))
    page = build_html(sc, data, roles, demo, proto_name, proto.is_file(), proto_sha, script_sha,
                      reqs=reqs, thumbs=thumbs, links_checked=links, targets_checked=n_targets, links_ran=bool(demo))
    if DASH_RE.search(page):
        print("Stopped: the built page would contain an em dash or en dash. Nothing was written.")
        return 2
    write_text(out, page)
    print(f"Run-sheet built: {out}")
    print("\n".join(lines))
    print(f"  Size: {len(page.encode('utf-8')) // 1024} KB, one offline file")

    if args.shot or args.pdf:
        qa = root / QA_REL
        qa.mkdir(parents=True, exist_ok=True)
        try:
            if args.shot:
                # The stage on a step part-way in, with the clock paused at that step's planned start
                # plus a minute, so the pace ribbon shows; then the whole sheet, then a phone.
                pn = 2 if len(sc["parts"]) > 1 else 1
                frag = f"#stage&step={pn}.1&t=late"
                for name, w, h, fr in (("runsheet-1440x900", 1440, 900, frag), ("runsheet-1920x1080", 1920, 1080, frag),
                                       ("runsheet-1366x768", 1366, 768, frag), ("runsheet-375x812", 375, 812, frag),
                                       ("runsheet-sheet-1440x900", 1440, 900, f"#sheet&step={pn}.1")):
                    shot = browser.screenshot(browser.file_url(out, fr), qa / f"{name}.png", w, h, scale=1.0)
                    print(f"  Screenshot: {shot}")
            if args.pdf:
                pdf = browser.print_pdf(out, qa / "runsheet-print.pdf")
                pages = ""
                try:
                    import fitz
                    with fitz.open(pdf) as d:
                        pages = f", {d.page_count} pages"
                except ImportError:
                    pass
                print(f"  Print check: {pdf}{pages}")
        except RuntimeError as e:
            print(f"  Could not take screenshots or print: {e}")
    print_report(rep, "")
    dcstate.log(root, f"build_runsheet: wrote {out.name}, {len(sc['parts'])} parts, {n_steps} steps, "
                      f"{len(links)} distinct links checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
