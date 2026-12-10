"""For PDX Guide: the model behind the reading copy of the For PDX walkthrough.

The guide is made from exactly what the walkthrough plays from, so the two can never disagree:
04_Demo/briefing/briefing.json (every sentence, in order), the screen pictures and measured pins
embed_briefing.py --capture wrote to 04_Demo/briefing/shots/, 04_Demo/presenter-script.json,
04_Demo/expert/expert.json, 02_Requirements/reqs.json and .demo-builder/project.json.

Every sentence of a chapter about the app (a screen or steps picture, a chapter naming a demo part,
or a chapter that gives frames) is an "app sentence". It becomes a numbered step with the exact
screen the walkthrough shows while it is spoken, and the element it names pinned. A picture the
walkthrough has not captured is captured here, from the prototype at the same deep link and size,
into 04_Demo/guide/shots/ (with the same <key>.pins.json measurements), never into the briefing's
own folder. Actions (search, filter, drag, drop, approve, assign, submit) get a short sequence:
before, during (the element you act on, lit on the screen before), after.

Freshness. A walkthrough picture is current when it was taken after the app last changed; the app
is the prototype with the three briefing slots emptied (embedding the briefing changes the file but
not the app). When the app changed is read from 03_Prototype/snapshots (see app_changed_at). A
picture the guide took itself carries the app's fingerprint in shots/manifest.json, so it is
current exactly when the fingerprint matches.
"""
from __future__ import annotations

import hashlib
import html as htmllib
import json
import re
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate, browser  # noqa: E402
from briefing import brieflib as bl  # noqa: E402
from briefing import embed_briefing as eb  # noqa: E402

GUIDE_DIR = Path("04_Demo") / "guide"
EXPERT = Path("04_Demo") / "expert" / "expert.json"
SNAPSHOTS = Path("03_Prototype") / "snapshots"
PHONE_W = 800                     # a capture narrower than this is a phone picture

# words that say a sentence is about something on screen (docs/judging/briefing-visual-coverage.md)
UI_WORDS = re.compile(
    r"\b(search\w*|find|finds|filter\w*|click\w*|press\w*|open|opens|opened|opening|type|types|typed|"
    r"drag\w*|drop|drops|dropped|dropping|select\w*|screen|screens|button\w*|list|board|dashboard|"
    r"approv\w*|assign\w*|result\w*|tap|taps|tapped|hover\w*|scroll\w*|tile|tiles|panel|tab|menu|form|"
    r"submit\w*|choose|chooses|switch|switches)\b", re.I)
# an action in a DO line is an imperative ("Drag", "click Approve"); in a sentence, also "-s" and "-ing" forms.
# Past forms ("Overtime approved", "22 assigned") describe a state, not an action.
ACTION_DO = re.compile(r"\b(search|filter|drag|drop|approve|assign|submit)\b", re.I)
ACTION_SAY = re.compile(r"\b(search|searches|searching|filter|filters|filtering|drag|drags|dragging|drop|drops|dropping|"
                        r"approve|approves|approving|assign|assigns|assigning|submit|submits|submitting)\b", re.I)
ACTION_NAMES = {"search": "search", "filter": "filter", "drag": "drag", "drop": "drag", "approv": "approve",
                "assign": "assign", "submit": "submit"}
DASHES = re.compile("[" + "".join(map(chr, (0x2012, 0x2013, 0x2014, 0x2015, 0x2212))) + "]|&[mn]dash;|&#821[12];")   # figure, en, em dash, bar, minus
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
APP_KINDS = ("screen", "steps")


# ---------------------------------------------------------------- small helpers

def say(msg: str = "") -> None:
    print(msg, flush=True)


def text_of(s) -> str:
    """A sentence: a plain string, or {"text": ...} in a briefing that gives frames per sentence."""
    if isinstance(s, str):
        return s
    if isinstance(s, dict):
        return str(s.get("text") or s.get("say") or "")
    return ""


def at_of(item, i: int, count: int, n_say: int) -> int:
    """The sentence (from 0) an item appears with: the player's own rule (brief.js atOf)."""
    if isinstance(item, dict) and isinstance(item.get("at"), int) and not isinstance(item.get("at"), bool):
        return max(0, min(n_say - 1, item["at"]))
    if n_say <= 1:
        return 0
    return min(n_say - 1, 1 + (i * (n_say - 1)) // max(1, count))


def until_of(item, s: int, n_say: int) -> int:
    u = item.get("until") if isinstance(item, dict) else None
    return min(n_say - 1, u) if isinstance(u, int) and not isinstance(u, bool) and u > s else s


def split_selectors(sel) -> list[str]:
    """A comma list of CSS selectors, split at its top-level commas only."""
    out, depth, cur, q = [], 0, "", None
    for c in str(sel or ""):
        if q:
            cur += c
            if c == q:
                q = None
            continue
        if c in "\"'":
            q = c
        elif c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
        elif c == "," and depth == 0:
            if cur.strip():
                out.append(cur.strip())
            cur = ""
            continue
        cur += c
    if cur.strip():
        out.append(cur.strip())
    return out


def clean_hash(h) -> str:
    """A deep link as the prototype takes it, without the screenshot, replay and focus switches."""
    s = str(h or "").strip()
    if not s:
        return ""
    if not s.startswith("#"):
        s = "#" + s
    path, _q, query = s.partition("?")
    keep = [p for p in query.split("&") if p and p.split("=")[0] not in ("shot", "replay", "focus", "r")]
    return path + ("?" + "&".join(keep) if keep else "")


def params(h) -> dict:
    _p, _q, query = str(h or "").partition("?")
    out = {}
    for p in query.split("&"):
        if p:
            k, _e, v = p.partition("=")
            out[k] = v
    return out


def screen_of(h) -> str:
    path = str(h or "").partition("?")[0]
    return path.lstrip("#").strip("/").split("/")[0] if path else ""


def role_of(h) -> str:
    return params(h).get("role", "")


def base_hash(h) -> str | None:
    """The same screen, signed in as the same person, before the scene ran (a scene replays from
    the seed, so its screen without the scene is the state before the action). None when the link
    names no scene."""
    p = params(h)
    if "scene" not in p and "story" not in p:
        return None
    scr = screen_of(h)
    if not scr:
        return None
    role = p.get("role")
    return f"#/{scr}" + (f"?role={role}" if role else "")


def fmt_date(s) -> str:
    """'2026-10-20' or an ISO time as '20 October 2026'."""
    if not s:
        return ""
    try:
        d = datetime.fromisoformat(str(s)[:19]) if "T" in str(s) else datetime.strptime(str(s)[:10], "%Y-%m-%d")
    except ValueError:
        return str(s)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def fmt_time(t: float | None) -> str:
    if not t:
        return ""
    d = datetime.fromtimestamp(t)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}, {d:%H:%M}"


def mtime(p: Path | None) -> float | None:
    try:
        return Path(p).stat().st_mtime if p else None
    except OSError:
        return None


def load_json(p: Path):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def action_in(do: str, sentences: str = "") -> str | None:
    """The action a step shows (drag, approve, ...): from its DO line when it has one, else its sentences."""
    m = ACTION_DO.search(str(do)) if do else ACTION_SAY.search(str(sentences or ""))
    if not m:
        return None
    w = m.group(1).lower()
    return next((name for stem, name in ACTION_NAMES.items() if w.startswith(stem)), w)


def guide_dir(root: Path) -> Path:
    return Path(root) / GUIDE_DIR


# ---------------------------------------------------------------- the app, and when it last changed

def app_text(html: str) -> str:
    """The prototype without the contents of its three briefing slots: the app itself."""
    slots = {i for _t, i in eb.SLOTS}
    spans = sorted(((a, b) for t, i, a, b in eb.raw_elements(html) if i in slots), reverse=True)
    for a, b in spans:
        html = html[:a] + html[b:]
    return html


def fingerprint_of(html: str) -> str:
    return hashlib.sha256(app_text(html).encode("utf-8")).hexdigest()[:16]


CAPTURE_WINDOW = 300     # seconds: embed_briefing.py takes its pictures just before it writes its snapshot


def app_changed_at(root: Path, proto: Path, fp: str) -> float:
    """The time after which a walkthrough picture shows today's app (see the module notes).

    Snapshots in 03_Prototype/snapshots hold the file as it was just before a write. When the newest
    one already holds today's app, the last writes only embedded the briefing: today's app existed
    when the first snapshot of that run was written, and the pictures embed_briefing.py took for it
    were taken in the minutes before (CAPTURE_WINDOW). Otherwise the last write changed the app, at
    the prototype's own modification time."""
    snaps = sorted((p for p in (Path(root) / SNAPSHOTS).glob("*.html") if p.is_file()), key=lambda p: p.stat().st_mtime)
    same = []
    for p in snaps:
        try:
            same.append(fingerprint_of(p.read_text(encoding="utf-8", errors="replace")) == fp)
        except OSError:
            same.append(False)
    if not snaps or not same[-1]:
        return mtime(proto) or 0.0
    first = snaps[-1]
    for p, eq in zip(reversed(snaps), reversed(same)):
        if not eq:
            break
        first = p
    return first.stat().st_mtime - CAPTURE_WINDOW


DEMO_PROBE = """<script>(function(){var n=0;function w(){var D=window.DEMO;if(D&&D.ready||++n>120){try{var o=D?{roles:D.roles,
screens:D.screens,scenes:D.scenes,version:D.version}:{};var e=document.createElement("pre");e.id="dc-guide-demo";
e.textContent=JSON.stringify(o);document.body.appendChild(e);}catch(x){}}else setTimeout(w,100);}
addEventListener("load",w);})();</script>"""


def read_demo(root: Path, proto: Path, fp: str) -> dict:
    """window.DEMO (roles, screens, scenes) read from the running prototype, cached per app fingerprint."""
    cache = guide_dir(root) / "demo.json"
    old = load_json(cache)
    if isinstance(old, dict) and old.get("fp") == fp and isinstance(old.get("demo"), dict):
        return old["demo"]
    tmp = Path(tempfile.mkdtemp(prefix="dc-guide-"))
    demo = {}
    try:
        page = proto.read_text(encoding="utf-8")
        i = page.lower().rfind("</body>")
        copy = tmp / "proto.html"
        copy.write_text(page[:i] + DEMO_PROBE + page[i:] if i >= 0 else page + DEMO_PROBE, encoding="utf-8", newline="")
        dom = browser.dump_dom(browser.file_url(copy, "#/welcome?shot=1"), 1440, 900, budget_ms=12000)
        m = re.search(r'<pre id="dc-guide-demo">(.*?)</pre>', dom, re.S)
        if m:
            demo = json.loads(htmllib.unescape(m.group(1)))
    except (OSError, RuntimeError, json.JSONDecodeError) as e:
        say(f"Note: the prototype's roles and scenes could not be read ({e}).")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if demo:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"fp": fp, "demo": demo}, ensure_ascii=False), encoding="utf-8")
    return demo


# ---------------------------------------------------------------- the pictures

class ShotBank:
    """Every screen picture the guide shows, one per deep link and size. A walkthrough picture is
    used when it exists (04_Demo/briefing/shots/<key>.jpg and its pins); anything else is captured
    from the prototype into 04_Demo/guide/shots/<id>.jpg, with the same kind of pins file."""

    def __init__(self, guide: "Guide"):
        self.g = guide
        self.bshots = bl.shots_dir(guide.root)
        self.gshots = guide_dir(guide.root) / "shots"
        self.wants: dict[str, dict] = {}
        self.bindex: dict[tuple, list[str]] = {}
        if guide.briefing:
            for key, h, _sels, vp in eb.shot_jobs(guide.briefing):
                self.bindex.setdefault((clean_hash(h), "phone" if vp[0] < PHONE_W else "desktop"), []).append(key)
        self.manifest_path = self.gshots / "manifest.json"
        self.manifest = load_json(self.manifest_path) or {}
        self.captured: list[str] = []
        self.measured: list[str] = []
        self.cands: dict[str, set] = {}      # selectors tried only to find what you act on: a miss is expected

    @staticmethod
    def bid(h: str, vp: str) -> str:
        return ("p-" if vp == "phone" else "d-") + hashlib.sha1(h.encode("utf-8")).hexdigest()[:10]

    def want(self, h, vp: str = "desktop", sels=(), key: str | None = None, cand: bool = False) -> str | None:
        h = clean_hash(h)
        if not h:
            return None
        b = self.bid(h, vp)
        w = self.wants.setdefault(b, {"hash": h, "vp": vp, "sels": set(), "keys": [], "img": None, "src": None,
                                      "bkey": None, "pins": {}, "fresh": False, "missing": False})
        for s in sels or ():
            if s and str(s).strip():
                w["sels"].add(str(s).strip())
                if cand:
                    self.cands.setdefault(b, set()).add(str(s).strip())
        if key and key not in w["keys"]:
            w["keys"].append(key)
        return b

    def mark_pinned(self, b: str | None, sels) -> None:
        if b and b in self.wants:
            self.wants[b].setdefault("pinned", set()).update(x for x in sels or () if x)

    # -- resolve: find or take every picture, then measure what is missing
    def resolve(self, capture: bool = True, retake: bool = False) -> None:
        g = self.g
        for b, w in self.wants.items():
            w["img"], w["src"] = None, None
            if not retake:
                for k in w["keys"] + self.bindex.get((w["hash"], w["vp"]), []):
                    jpg = self.bshots / f"{k}.jpg"
                    if jpg.is_file():
                        w["img"], w["src"], w["bkey"] = jpg, "briefing", k
                        break
            if w["img"] is None:
                jpg = self.gshots / f"{b}.jpg"
                m = self.manifest.get(b) or {}
                if jpg.is_file() and m.get("fp") == g.fp and m.get("hash") == w["hash"] and not (retake and b not in self.captured):
                    w["img"], w["src"] = jpg, "guide"
                elif capture and g.proto_ok:
                    self._take(b, w)
                    w["img"], w["src"] = jpg, "guide"
                elif jpg.is_file():
                    w["img"], w["src"] = jpg, "guide"
            w["missing"] = w["img"] is None or not Path(w["img"]).is_file()
        if capture and g.proto_ok:
            self._measure()
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        self.manifest_path.write_text(json.dumps(self.manifest, indent=1, ensure_ascii=False), encoding="utf-8")
        for b, w in self.wants.items():
            w["pins"] = self._pins(b, w)
            w["fresh"] = self._fresh(b, w)

    def _take(self, b: str, w: dict) -> None:
        from PIL import Image
        vw, vh, ratio = eb.VIEWPORTS[w["vp"]]
        self.gshots.mkdir(parents=True, exist_ok=True)
        png, jpg = self.gshots / f"{b}.png", self.gshots / f"{b}.jpg"
        browser.screenshot(browser.file_url(self.g.proto, eb.shot_hash(w["hash"])), png, width=vw, height=vh, scale=ratio)
        with Image.open(png) as im:
            im = im.convert("RGB")
            if im.width > 1800:
                im = im.resize((1800, round(im.height * 1800 / im.width)), Image.LANCZOS)
            im.save(jpg, "JPEG", quality=78, optimize=True, progressive=True)
        png.unlink()
        self.manifest[b] = {"hash": w["hash"], "vp": w["vp"], "fp": self.g.fp, "takenAt": dcstate.now_iso()}
        self.captured.append(b)
        say(f"  captured {w['hash']} ({w['vp']})")

    def _bpins(self, w: dict) -> dict:
        if w["src"] != "briefing" or not w["bkey"]:
            return {}
        f = load_json(self.bshots / f"{w['bkey']}.pins.json") or {}
        return f if clean_hash(f.get("hash")) == w["hash"] else {}

    def _measure(self) -> None:
        jobs, fresh = [], set()
        for b, w in self.wants.items():
            if not w["sels"] or w["img"] is None:
                continue
            have = (self._bpins(w).get("boxes") or {})
            need = sorted(s for s in w["sels"] if s not in have)
            if not need:
                continue
            m = self.manifest.setdefault(b, {"hash": w["hash"], "vp": w["vp"]})
            if m.get("pinsFp") != self.g.fp or b in self.captured:
                fresh.add(b)
            jobs.append((b, w["hash"], need, eb.VIEWPORTS[w["vp"]]))
        if not jobs:
            return
        self.gshots.mkdir(parents=True, exist_ok=True)
        before = {b: mtime(eb.pins_file(self.gshots, b)) for b, *_ in jobs}
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            eb.measure_pins(self.g.proto, jobs, self.gshots, fresh)
        for line in buf.getvalue().splitlines():
            m = re.search(r"on ([dp]-[0-9a-f]{10})\b", line)
            b = m.group(1) if m else ""
            ms = re.search(r"selector '(.+?)' matched nothing", line) or re.search(r'selector "(.+?)" matched nothing', line)
            if ms and ms.group(1) in self.cands.get(b, set()) and ms.group(1) not in self._pinned(b):
                continue
            say(line.replace(b, self.wants[b]["hash"]) if b in self.wants else line)
        for b, *_ in jobs:
            if mtime(eb.pins_file(self.gshots, b)) != before[b]:
                self.manifest[b]["pinsFp"] = self.g.fp
                self.measured.append(b)

    def _pinned(self, b: str) -> set:
        """Selectors on this picture that are real pins (not only candidates)."""
        w = self.wants.get(b) or {}
        return set(w.get("sels") or ()) - self.cands.get(b, set()) | set(w.get("pinned") or ())

    def _pins(self, b: str, w: dict) -> dict:
        """The measured boxes for this picture: the walkthrough's pins file, then the guide's own."""
        out = {"boxes": {}, "ink": {}, "text": {}}
        for f in (load_json(eb.pins_file(self.gshots, b)) or {}, self._bpins(w)):
            if clean_hash(f.get("hash")) != w["hash"]:
                continue
            for k in out:
                out[k].update(f.get(k) or {})
        return out

    def _fresh(self, b: str, w: dict) -> bool:
        if w["img"] is None or not Path(w["img"]).is_file():
            return False
        if w["src"] == "guide":
            return (self.manifest.get(b) or {}).get("fp") == self.g.fp
        t = mtime(w["img"])
        return t is not None and t >= self.g.app_changed - 2

    # -- lookups
    def img(self, b: str | None) -> Path | None:
        w = self.wants.get(b or "")
        return w["img"] if w else None

    def frame(self, b: str | None, sel: str | None) -> dict:
        """{"box": [x, y, w, h] per cent, "near": [...]} for a selector on a picture; {} when it
        matched nothing, {"unmeasured": True} when it was never measured."""
        w = self.wants.get(b or "")
        if not w or not sel:
            return {}
        boxes = w["pins"].get("boxes") or {}
        if sel not in boxes:
            return {"unmeasured": True}
        return eb.frame_of(w["pins"], sel)

    def first_match(self, b: str | None, sels) -> tuple[str | None, dict]:
        for s in sels or ():
            fr = self.frame(b, s)
            if fr.get("box"):
                return s, fr
        return None, {}


# ---------------------------------------------------------------- the guide

class Guide:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.data = dcstate.normalise(dcstate.load(self.root))
        self.proto = eb.find_prototype(self.root, self.data, None)
        self.proto_ok = self.proto.is_file()
        self.html = self.proto.read_text(encoding="utf-8") if self.proto_ok else ""
        self.fp = fingerprint_of(self.html) if self.proto_ok else ""
        self.app_changed = app_changed_at(self.root, self.proto, self.fp) if self.proto_ok else 0.0
        bp = bl.briefing_path(self.root)
        self.briefing = load_json(bp) if bp.is_file() else None
        if self.briefing is not None and not isinstance(self.briefing.get("chapters"), list):
            self.briefing = None
        self.script = bl.load_script(self.root)
        ex = load_json(self.root / EXPERT)
        self.expert = ex if isinstance(ex, dict) else None
        self.reqs = bl.load_reqs(self.root) or {}
        self.names = bl.private_names(self.root)
        self.people = eb.prototype_people(self.html)[0] if self.proto_ok else {}
        self.demo: dict = {}
        self.bank = ShotBank(self)
        self.walk: list[dict] = []
        self.run: list[dict] = []
        self.extras: dict = {}
        self.notices: list[str] = []
        self.sources: list[tuple[str, Path]] = []

    # -- names and places
    def customer(self) -> str:
        return str(self.data.get("customer") or "Customer")

    def app(self) -> str:
        return str(self.data.get("appName") or self.data.get("project") or "the app")

    def persona(self, role_id: str) -> tuple[str, str]:
        """(persona, role name) for a role id, from the prototype (its ROLES, else window.DEMO)."""
        p = self.people.get(role_id) or {}
        if not p:
            for r in self.demo.get("roles") or []:
                if r.get("id") == role_id:
                    p = {"name": r.get("name", ""), "persona": r.get("persona", "")}
        if not p:
            for r in self.reqs.get("roles") or []:
                if r.get("id") == role_id:
                    p = {"name": r.get("name", ""), "persona": r.get("persona", "")}
        return str(p.get("persona") or ""), str(p.get("name") or role_id)

    def scene_title(self, h: str) -> str:
        h = clean_hash(h)
        for s in self.demo.get("scenes") or []:
            if clean_hash(s.get("hash")) == h:
                return str(s.get("title") or "")
        scr = screen_of(h)
        for s in self.demo.get("screens") or self.reqs.get("screens") or []:
            if s.get("id") == scr:
                return str(s.get("title") or "")
        return "The opening page" if scr in ("", "welcome") else scr

    def known_hash(self, h: str) -> bool:
        scenes = {clean_hash(s.get("hash")) for s in self.demo.get("scenes") or []}
        screens = {s.get("id") for s in self.demo.get("screens") or []}
        h = clean_hash(h)
        if not self.demo:
            return True
        p = params(h)
        if h in scenes or bl.norm_link(h) in {bl.norm_link(x) for x in scenes}:
            return True
        return "scene" not in p and (screen_of(h) in screens or screen_of(h) in ("", "welcome"))

    # -- the script, by deep link
    def script_steps(self) -> list[tuple[dict, dict]]:
        out = []
        for p in (self.script or {}).get("parts") or []:
            if isinstance(p, dict):
                for s in p.get("steps") or []:
                    if isinstance(s, dict):
                        out.append((p, s))
        return out

    def targets_for(self, h: str) -> list[str]:
        out = []
        for _p, s in self.script_steps():
            if clean_hash(s.get("at")) == clean_hash(h) and s.get("target"):
                out += [x for x in split_selectors(s["target"]) if x not in out]
        return out

    def part_vp(self, part: dict, step: dict | None = None) -> str:
        v = (step or {}).get("viewport") or part.get("viewport")
        return "phone" if v == "phone" else "desktop"

    # ------------------------------------------------------------ plan
    def plan(self) -> None:
        if self.proto_ok:
            self.demo = read_demo(self.root, self.proto, self.fp)
        if not self.proto_ok:
            self.notices.append("The prototype file was not found, so no screen could be captured.")
        if self.briefing:
            self.walk = [self.chapter(ch, n) for n, ch in enumerate(self.briefing["chapters"], 1)]
        else:
            self.notices.append("There is no For PDX briefing yet (04_Demo/briefing/briefing.json), so this guide "
                                "was built from the presenter script and the requirements register alone. Each "
                                "demo step below is the script's own step, with its screen and the element it points at.")
            self.walk = self.walk_from_script()
        self.run = self.run_model()
        self.extras = self.extra_wants()
        for label, rel in (("For PDX briefing", bl.briefing_path(self.root)), ("Presenter script", self.root / bl.SCRIPT),
                           ("Instant Expert pack", self.root / EXPERT), ("Requirements register", self.root / bl.REQS),
                           ("Prototype", self.proto)):
            if rel.is_file():
                self.sources.append((label, rel))

    # -- one briefing chapter
    def chapter_frames(self, ch: dict) -> list[list[dict]]:
        """For each sentence, the frames the walkthrough shows while it is spoken (several frames on
        one sentence are a sequence)."""
        say_ = ch.get("say") or []
        n = len(say_)
        out: list[list[dict]] = [[] for _ in range(n)]
        if not n:
            return out
        v = ch.get("visual") or {}
        d = v.get("data") or {}
        kind = v.get("kind")
        cid = ch.get("id")
        vp = "phone" if d.get("device") == "phone" else "desktop"

        def add(i0, i1, fr):
            for i in range(i0, i1 + 1):
                if 0 <= i < n:
                    out[i].append(fr)

        if kind == "screen" and d.get("hash"):
            pins = [p for p in d.get("pins") or [] if isinstance(p, dict)]
            groups: dict = {}
            for k, p in enumerate(pins):
                s = at_of(p, k, len(pins), n)
                u = until_of(p, s, n)
                fr = groups.get((s, u))
                if not fr:
                    fr = groups[(s, u)] = {"hash": d["hash"], "key": cid if d.get("image") == "auto" else None,
                                           "image": d.get("image") if d.get("image") not in (None, "auto") else None,
                                           "pins": [], "vp": vp, "label": p.get("label") or "", "note": p.get("note") or "",
                                           "title": p.get("label") or "", "do": "", "say": "", "src": f"{cid} pin {k + 1}"}
                    add(s, u, fr)
                if p.get("selector"):
                    fr["pins"].append(str(p["selector"]))
        elif kind == "steps":
            raw = d.get("items") or []
            items = [(ri, it) for ri, it in enumerate(raw) if isinstance(it, dict) and (it.get("do") or it.get("title"))]
            for fi, (ri, it) in enumerate(items):
                s = at_of(it, fi, len(items), n)
                u = until_of(it, s, n)
                own = it.get("image") == "auto" and it.get("hash")
                if own:
                    h, key = it["hash"], f"{cid}-s{ri}"
                elif d.get("image") == "auto" and d.get("hash"):
                    h, key = d["hash"], cid
                else:
                    h, key = it.get("hash") or d.get("hash"), None
                img = it.get("image") if it.get("image") not in (None, "auto") else (
                    d.get("image") if d.get("image") not in (None, "auto") and not own else None)
                fr = {"hash": h, "key": key, "image": img, "pins": [str(it["pin"])] if it.get("pin") else [],
                      "vp": vp, "title": it.get("title") or "", "do": it.get("do") or "", "say": it.get("say") or "",
                      "label": it.get("label") or "", "note": it.get("note") or "", "src": f"{cid} step {fi + 1}"}
                for sub in it.get("frames") or []:     # an item may carry its own sequence
                    if isinstance(sub, dict):
                        fr.setdefault("seq", []).append(self._frame_spec(sub, vp, cid))
                add(s, u, fr)
        # frames given explicitly, for any kind: chapter "frames", data "frames", or per-sentence objects
        for src in (ch.get("frames"), d.get("frames")):
            lst = [f for f in src or [] if isinstance(f, dict)]
            for k, f in enumerate(lst):
                s = at_of(f, k, len(lst), n)
                add(s, until_of(f, s, n), self._frame_spec(f, vp, cid))
        for i, s in enumerate(say_):
            if isinstance(s, dict):
                if s.get("frame") or s.get("hash"):
                    out[i].append(self._frame_spec(s, vp, cid))
                for f in s.get("frames") or []:
                    if isinstance(f, dict):
                        out[i].append(self._frame_spec(f, vp, cid))
        return out

    @staticmethod
    def _frame_spec(f: dict, vp: str, cid: str) -> dict:
        pins = f.get("pins") if isinstance(f.get("pins"), list) else ([f["pin"]] if f.get("pin") else [])
        return {"hash": f.get("frame") or f.get("hash"), "key": None,
                "image": f.get("image") if f.get("image") not in (None, "auto") else None,
                "pins": [str(p if isinstance(p, str) else (p or {}).get("selector") or "") for p in pins if p],
                "vp": "phone" if f.get("device") == "phone" else vp, "title": f.get("title") or "",
                "do": f.get("do") or "", "say": "", "label": f.get("label") or "", "note": f.get("note") or "",
                "src": f"{cid} frame"}

    def use(self, fr: dict) -> dict:
        """Register a frame's picture and pins with the bank; returns the frame with its picture id."""
        b = self.bank.want(fr.get("hash"), fr.get("vp") or "desktop", fr.get("pins") or [], fr.get("key"))
        self.bank.mark_pinned(b, fr.get("pins") or [])
        return dict(fr, bid=b, hash=clean_hash(fr.get("hash")))

    def chapter(self, ch: dict, n: int) -> dict:
        v = json.loads(json.dumps(ch.get("visual") or {}))
        kind = v.get("kind") or ""
        d = v.setdefault("data", {})
        if kind in ("kpi", "jargon"):
            try:
                eb.resolve(self.root, self.briefing, v)
            except Exception as e:  # a count the register cannot answer: shown as written
                say(f"Note: {ch.get('id')}: a number could not be counted ({e}).")
        texts = [text_of(s) for s in ch.get("say") or []]
        frames = self.chapter_frames(ch)
        has_frames = any(frames)
        is_app = kind in APP_KINDS or bool(ch.get("part")) or has_frames
        c = {"id": str(ch.get("id")), "n": n, "title": str(ch.get("title") or ""), "kind": kind, "visual": v,
             "sentences": texts, "app": is_app, "part": ch.get("part"), "flow": [], "steps": [], "uncovered": [],
             "thumbs": {}}
        if not is_app:
            c["thumbs"] = self.visual_thumbs(v)
            return c
        # app chapter: numbered steps, lead sentences, and app sentences with no frame (a problem)
        used = [[self.use(fr) for fr in fl] for fl in frames]
        last = None
        k = 0
        for i, t in enumerate(texts):
            fl = used[i]
            if fl:
                ident = tuple(id(f) for f in frames[i])
                if c["flow"] and c["flow"][-1]["type"] == "step" and c["flow"][-1]["ident"] == ident:
                    st = c["flow"][-1]
                    st["sentences"].append(t)
                    st["idx"].append(i)
                    continue
                k += 1
                st = self.make_step(k, [t], [i], fl, c)
                st["ident"] = ident
                c["flow"].append(st)
                c["steps"].append(st)
                last = st
            elif UI_WORDS.search(t):
                # an app sentence the walkthrough shows no screen for: the camera holds the frame before
                # it (or the next one); the guide shows that, unpinned, and the check fails
                hold = last["frame"] if last else next((self.use(f) for f in sum(frames[i + 1:], [])[:1]), None)
                k += 1
                st = self.make_step(k, [t], [i], [dict(hold, pins=[])] if hold else [], c)
                st["problems"].append("The walkthrough shows no screen for this sentence" if not hold else
                                      "The walkthrough pins nothing for this sentence")
                st["ident"] = None
                c["flow"].append(st)
                c["steps"].append(st)
                c["uncovered"].append(i)
            else:
                c["flow"].append({"type": "lead", "text": t, "idx": i})
        return c

    def make_step(self, k: int, texts: list, idx: list, frames: list[dict], c: dict | None) -> dict:
        main = frames[-1] if frames else None
        st = {"type": "step", "n": k, "sentences": texts, "idx": idx, "frame": main, "frames": frames,
              "title": (main or {}).get("title", ""), "do": (main or {}).get("do", ""), "say": (main or {}).get("say", ""),
              "label": (main or {}).get("label", ""), "note": (main or {}).get("note", ""), "problems": [],
              "action": None, "seq": None, "seqSpec": None, "chapter": (c or {}).get("id")}
        st["action"] = action_in(st["do"], " ".join(texts))
        if not main:
            return st
        explicit = [self.use(f) for f in main.get("seq") or []] if main.get("seq") else (frames if len(frames) > 1 else [])
        if explicit:
            st["seqSpec"] = {"explicit": explicit}
        elif st["action"]:
            bh = base_hash(main["hash"])
            if bh and bh != main["hash"]:
                cands = self.targets_for(main["hash"]) + [p for p in main.get("pins") or [] if p]
                bb = self.bank.want(bh, main.get("vp") or "desktop", cands, cand=True)
                st["seqSpec"] = {"before": {"hash": bh, "bid": bb, "vp": main.get("vp") or "desktop"}, "cands": cands}
        return st

    def visual_thumbs(self, v: dict) -> dict:
        """Small pictures for the scenes a non-app picture links to (a process step's or a card's "See it")."""
        d = v.get("data") or {}
        out = {}
        hashes = []
        for key in ("steps", "items"):
            for it in d.get(key) or []:
                if isinstance(it, dict) and it.get("hash"):
                    hashes.append(it["hash"])
        if isinstance(d.get("branch"), dict) and d["branch"].get("hash"):
            hashes.append(d["branch"]["hash"])
        for lane in ("today", "withApp"):
            for it in (d.get(lane) or {}).get("steps") or []:
                if isinstance(it, dict) and it.get("hash"):
                    hashes.append(it["hash"])
        if v.get("kind") in ("timeline",):
            return {}
        for h in hashes:
            out[clean_hash(h)] = self.bank.want(h, "desktop")
        return out

    # -- without a briefing: the walkthrough is the presenter script, part by part
    def walk_from_script(self) -> list[dict]:
        out = []
        parts = [p for p in (self.script or {}).get("parts") or [] if isinstance(p, dict)]
        for n, p in enumerate(parts, 1):
            c = {"id": f"p-{p.get('id')}", "n": n, "title": f"Part {n}: {p.get('title') or ''}", "kind": "steps",
                 "visual": {"kind": "steps", "data": {}}, "sentences": [], "app": True, "part": p.get("id"),
                 "flow": [], "steps": [], "uncovered": [], "thumbs": {}}
            k = 0
            for s in p.get("steps") or []:
                if not isinstance(s, dict):
                    continue
                texts = [x for x in (s.get("say") or []) if isinstance(x, str)] or [str(s.get("do") or "")]
                vp = self.part_vp(p, s)
                fr = None
                if s.get("at"):
                    fr = self.use({"hash": s["at"], "key": None, "image": None, "vp": vp,
                                   "pins": [s["target"]] if s.get("target") else [], "title": s.get("title") or "",
                                   "do": s.get("do") or "", "say": "", "label": "", "note": s.get("note") or "",
                                   "src": f"{p.get('id')} step"})
                k += 1
                st = self.make_step(k, texts, list(range(len(c["sentences"]), len(c["sentences"]) + len(texts))),
                                    [fr] if fr else [], c)
                st["title"], st["do"], st["note"] = s.get("title") or "", s.get("do") or "", s.get("note") or ""
                st["action"] = action_in(st["do"], " ".join(texts))
                if fr and st["action"] and not st["seqSpec"]:
                    bh = base_hash(fr["hash"])
                    if bh and bh != fr["hash"]:
                        cands = split_selectors(s.get("target"))
                        st["seqSpec"] = {"before": {"hash": bh, "bid": self.bank.want(bh, vp, cands, cand=True), "vp": vp}, "cands": cands}
                if not fr:
                    st["problems"].append("This step has no deep link, so no screen can be shown")
                    c["uncovered"] += st["idx"]
                c["sentences"] += texts
                c["flow"].append(st)
                c["steps"].append(st)
            out.append(c)
        return out

    # -- the run of the demo (section 3)
    def run_model(self) -> list[dict]:
        out = []
        t = 0.0
        for n, p in enumerate((self.script or {}).get("parts") or [], 1):
            if not isinstance(p, dict):
                continue
            steps = []
            for s in p.get("steps") or []:
                if not isinstance(s, dict):
                    continue
                vp = self.part_vp(p, s)
                b = self.bank.want(s.get("at"), vp, [s["target"]] if s.get("target") else []) if s.get("at") else None
                if b and s.get("target"):
                    self.bank.mark_pinned(b, [s["target"]])
                    self.bank.want(s["at"], vp, split_selectors(s["target"]), cand=True)
                steps.append({"step": s, "bid": b, "vp": vp, "target": s.get("target")})
            persona, rname = self.persona(p.get("role") or "") if p.get("role") else ("", "")
            out.append({"part": p, "n": n, "steps": steps, "start": t, "persona": persona, "roleName": rname})
            t += float(p.get("minutes") or 0)
        return out

    def extra_wants(self) -> dict:
        """Pictures for the expert pack's process steps that link a scene."""
        out = {}
        for pr in (self.expert or {}).get("processes") or []:
            for s in pr.get("steps") or []:
                if isinstance(s, dict) and s.get("prototypeScene"):
                    out[clean_hash(s["prototypeScene"])] = self.bank.want(s["prototypeScene"], "desktop")
        return out

    # ------------------------------------------------------------ after the pictures exist
    def finish(self) -> None:
        """Sequences and problems, once every picture and pin is known."""
        for c in self.walk:
            for st in c["steps"]:
                self.finish_step(st)

    def finish_step(self, st: dict) -> None:
        fr = st["frame"]
        bank = self.bank
        st["pin"], st["box"] = None, None
        if not fr:
            if not st["problems"]:
                st["problems"].append("No screen for this step")
            return
        if not fr.get("bid") or bank.img(fr["bid"]) is None:
            st["problems"].append(f"The screen for {fr.get('hash') or 'this step'} is missing (build the guide again to capture it)")
        elif not bank.wants[fr["bid"]]["fresh"]:
            st["problems"].append(f"The screen picture for {fr['hash']} is older than the prototype")
        if fr.get("hash") and not self.known_hash(fr["hash"]):
            st["problems"].append(f"{fr['hash']} is not one of the prototype's scenes")
        pins = [p for p in fr.get("pins") or [] if p]
        if pins and fr.get("bid"):
            sel, f1 = bank.first_match(fr["bid"], [x for p in pins for x in ([p] + split_selectors(p))])
            if sel:
                st["pin"], st["box"], st["near"] = sel, f1["box"], f1.get("near")
            else:
                why = "was never measured" if all(bank.frame(fr["bid"], p).get("unmeasured") for p in pins) else "matches nothing visible on the screen"
                st["problems"].append(f"The pin {pins[0]} {why}, so it cannot be drawn")
        elif not st["problems"]:
            st["problems"].append("Nothing is pinned for this step")
        # the sequence: given frames, or before (the screen before the scene), during, after
        spec = st.get("seqSpec")
        seq = []
        if spec and spec.get("explicit"):
            ex = spec["explicit"]
            names = (["Before", "After"] if len(ex) == 2 else ["Before", "During", "After"] if len(ex) == 3
                     else [f"Moment {i + 1}" for i in range(len(ex))])
            for i, f in enumerate(ex):
                sel, f1 = bank.first_match(f.get("bid"), f.get("pins") or [])
                seq.append({"bid": f.get("bid"), "hash": f.get("hash"), "label": f.get("label") or names[i],
                            "pin": sel, "box": f1.get("box"), "vp": f.get("vp")})
                if not f.get("bid") or bank.img(f["bid"]) is None:
                    st["problems"].append(f"The screen for {f.get('hash') or 'a frame'} is missing (build the guide again to capture it)")
                elif not bank.wants[f["bid"]]["fresh"]:
                    st["problems"].append(f"The screen picture for {f['hash']} is older than the prototype")
                if f.get("hash") and not self.known_hash(f["hash"]):
                    st["problems"].append(f"{f['hash']} is not one of the prototype's scenes")
                if f.get("pins") and not sel:
                    st["problems"].append(f"The pin {f['pins'][0]} on {f.get('hash')} cannot be drawn")
        elif spec and spec.get("before"):
            bf = spec["before"]
            if bank.img(bf["bid"]) is not None:
                seq.append({"bid": bf["bid"], "hash": bf["hash"], "label": "Before", "pin": None, "box": None, "vp": bf["vp"]})
                # what you act on: the step's target as it shows before the scene (never the after's own pin,
                # which on the screen before would be some other record's copy of it)
                after_pins = set(pins) | {st["pin"]}
                sel, f1 = bank.first_match(bf["bid"], [c for c in spec.get("cands") or [] if c not in after_pins])
                if sel:
                    seq.append({"bid": bf["bid"], "hash": bf["hash"], "label": "During", "pin": sel, "box": f1["box"], "vp": bf["vp"]})
                ends = bool(st["pin"] and bank.frame(bf["bid"], st["pin"]).get("box"))
                seq.append({"bid": fr["bid"], "hash": fr["hash"], "label": "After", "pin": st["pin"], "box": st["box"],
                            "vp": fr.get("vp"), "ends": ends})
                if not bank.wants[bf["bid"]]["fresh"]:
                    st["problems"].append(f"The screen picture for {bf['hash']} is older than the prototype")
        st["seq"] = seq if len(seq) >= 2 else None
        if st["action"] and not st["seq"]:
            st["problems"].append(f"An action ({st['action']}) needs at least a before and an after frame; "
                                  "give the step its own frames, or a deep link to the scene it ends on")

    # ------------------------------------------------------------ problems, for the check
    def problems(self) -> list[str]:
        out, stale = [], []
        for c in self.walk:
            for st in c["steps"]:
                for p in dict.fromkeys(st["problems"]):
                    if p.endswith("is older than the prototype"):
                        h = p[len("The screen picture for "):-len(" is older than the prototype")]
                        if h not in stale:
                            stale.append(h)
                        continue
                    words = " ".join(st["sentences"])
                    out.append(f"{c['title']}, step {st['n']}: {p}. (\"{words[:90]}{'...' if len(words) > 90 else ''}\")")
        if stale:
            out.insert(0, f"{len(stale)} screen picture(s) are older than the prototype ({', '.join(stale[:4])}"
                          f"{', ...' if len(stale) > 4 else ''}). Retake the walkthrough's pictures with "
                          "python _tools/briefing/embed_briefing.py --capture, then build the guide again.")
        for r in self.run:
            for k, s in enumerate(r["steps"], 1):
                if s["bid"] and self.bank.img(s["bid"]) is None:
                    out.append(f"Demo part {r['n']}, step {k}: the screen for {s['step'].get('at')} is missing.")
                elif s["bid"] and s["target"] and not self.run_pin(s)[1]:
                    out.append(f"Demo part {r['n']}, step {k}: its target {s['target']} matches nothing visible on "
                               f"{s['step'].get('at')}, so it cannot be drawn.")
        return out

    def run_pin(self, s: dict) -> tuple[str | None, list | None]:
        """The element a presenter-script step points at on the screen its link lands on: the last
        selector of its target list that shows there (a live step names the thing before and after the move)."""
        if not s.get("bid") or not s.get("target"):
            return None, None
        for sel in reversed(split_selectors(s["target"])):
            fr = self.bank.frame(s["bid"], sel)
            if fr.get("box"):
                return sel, fr["box"]
        fr = self.bank.frame(s["bid"], s["target"])
        return (s["target"], fr["box"]) if fr.get("box") else (None, None)

    def counts(self) -> dict:
        steps = [st for c in self.walk for st in c["steps"]]
        return {"chapters": len(self.walk), "appChapters": sum(1 for c in self.walk if c["app"]),
                "appSentences": sum(len(st["idx"]) for st in steps), "steps": len(steps),
                "sequences": sum(1 for st in steps if st.get("seq")),
                "pictures": sum(1 for w in self.bank.wants.values() if w["img"] is not None),
                "captured": len(self.bank.captured)}
