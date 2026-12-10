"""Put the For PDX briefing inside the prototype.

Usage (from the project folder):
    python _tools/briefing/embed_briefing.py            embed (snapshots the prototype first)
    python _tools/briefing/embed_briefing.py --check    check the script and slots; writes nothing
    python _tools/briefing/embed_briefing.py --capture  retake the screen pictures (and measure pin
                                                        selectors), then embed
    python _tools/briefing/embed_briefing.py --clear    empty the slots (briefing switched off)

Fills the three slots the prototype provides, by element id, replacing their
contents and keeping the tags (docs/DESIGN.md section 8):
    <style id="dc-briefing-css">            brief.css
    <script id="dc-briefing-data" ...>      briefing.json, plus recorded voice clips
                                            (base64) and word timings when they exist
    <script id="dc-briefing-js">            brief.js
Also fills, so the player tells the truth about this engagement: the customer, app and
demo date from project.json; each roles picture's persona, initials and avatar colour from
the prototype's own ROLES (matched by role id, else by name); each demo chapter's part
number, minutes and signed-in persona from 04_Demo/presenter-script.json; screen pins and
step pins that name a CSS selector get the element's box, measured in the prototype at
capture time; and the PhoenixDX mark for the title card.
Refuses a briefing that runs under 12 minutes or leaves a presenter-script part without a
chapter (--check says so too). Running it twice gives the same file. Refuses if the result
would exceed 16 MB.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate, browser  # noqa: E402
from briefing import brieflib as bl  # noqa: E402

HERE = Path(__file__).resolve().parent
ICON = HERE.parent / "brd" / "assets" / "pdx-icon.png"   # the PhoenixDX mark (templates/brd/assets)
SLOTS = [("style", "dc-briefing-css"), ("script", "dc-briefing-data"), ("script", "dc-briefing-js")]


_OPEN = re.compile(r"<(script|style)\b([^>]*)>", re.I)
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_ID_ATTR = re.compile(r"\bid\s*=\s*[\"']([^\"']*)[\"']", re.I)


def raw_elements(html: str) -> list[tuple[str, str, int, int]]:
    """(tag, id, content start, content end) for every <script> and <style> element.

    Scans the way a browser does: an element's content runs to its own closing tag,
    so text inside one script (including the briefing player's own source) can never
    be mistaken for another slot. HTML comments are skipped.
    """
    out, pos = [], 0
    while True:
        m = _OPEN.search(html, pos)
        if not m:
            return out
        c = _COMMENT.search(html, pos)
        if c and c.start() < m.start() < c.end():
            pos = c.end()
            continue
        tag = m.group(1).lower()
        end = re.compile(r"</" + tag + r"\s*>", re.I).search(html, m.end())
        if not end:
            return out
        idm = _ID_ATTR.search(m.group(2))
        out.append((tag, idm.group(1) if idm else "", m.end(), end.start()))
        pos = end.end()


def find_prototype(root: Path, data: dict, override: str | None) -> Path:
    if override:
        p = Path(override)
        return p if p.is_absolute() else (root / p)
    name = (data.get("prototype") or {}).get("file") or dcstate.deliverable_name(data, "prototype")
    return root / name


def check_slots(html: str) -> list[str]:
    els = raw_elements(html)
    problems = []
    for tag, el_id in SLOTS:
        n = sum(1 for t, i, _a, _b in els if t == tag and i == el_id)
        if n != 1:
            problems.append(f'<{tag} id="{el_id}"> appears {n} times (needs exactly 1)')
    return problems


def fill(html: str, css: str, data_json: str, js: str) -> str:
    """Replace each slot's contents, keeping its tags. Later slots first, so offsets stay valid."""
    bodies = dict(zip([s[1] for s in SLOTS], (css, data_json, js)))
    spans = sorted(((a, b, bodies[i]) for t, i, a, b in raw_elements(html)
                    if i in bodies and (t, i) in SLOTS), reverse=True)
    for a, b, body in spans:
        html = html[:a] + body + html[b:]
    return html


def assets() -> tuple[str, str]:
    css = (HERE / "brief.css").read_text(encoding="utf-8")
    js = (HERE / "brief.js").read_text(encoding="utf-8")
    if re.search(r"</style|<!--", css, re.I) or re.search(r"</script|<!--", js, re.I):
        raise SystemExit("brief.css or brief.js contains a closing tag or comment opener and cannot be embedded safely.")
    return "\n" + css.strip() + "\n", "\n" + js.strip() + "\n"


def voice_clips(root: Path, b: dict, use_audio: bool) -> tuple[dict, int, int]:
    """Embedded clips keyed <chapterId>-<n>, plus counts (with voice, recorded but out of date)."""
    if not use_audio:
        return {}, 0, 0
    out, audio, stale = bl.tts_dir(root), {}, 0
    voice, rate, pron = bl.voice_of(b), bl.rate_of(b), b.get("pronounce") or {}
    import base64
    for key, _cid, _n, text in bl.sentences(b):
        meta_p, mp3_p = out / f"{key}.json", out / f"{key}.mp3"
        if not (meta_p.is_file() and mp3_p.is_file()):
            continue
        with open(meta_p, encoding="utf-8") as f:
            meta = json.load(f)
        spoken, _owner = bl.speak(text, pron)
        if meta.get("hash") != bl.clip_hash(spoken, voice, rate) or meta.get("text") != text:
            stale += 1
            continue
        toks = len(text.split())
        t = meta.get("tokens") or []
        audio[key] = {
            "b": base64.b64encode(mp3_p.read_bytes()).decode("ascii"),
            "d": round(float(meta["dur"]), 3),
            "t": [round(float(x), 3) for x in t] if len(t) == toks else [],
        }
    return audio, len(audio), stale


def shot_hash(hash_: str) -> str:
    h = str(hash_)
    return h + ("&" if "?" in h else "?") + "shot=1"


VIEWPORTS = {"desktop": (1440, 900, 1.5), "phone": (390, 844, 2)}   # CSS px and pixel ratio of a capture


def shot_jobs(b: dict) -> list[tuple[str, str, list[str], tuple]]:
    """Every picture to capture, as (key, deep link, pin selectors measured on it, viewport). The key
    names the files in 04_Demo/briefing/shots/: <chapter id> for a screen chapter's picture (or a
    steps chapter's own picture), <chapter id>-s<n> for step n's own picture. A picture with
    "device": "phone" is taken at phone size (390 x 844), every other at 1440 x 900."""
    jobs = []
    for ch in b.get("chapters") or []:
        v = ch.get("visual") or {}
        d = v.get("data") or {}
        cid = ch.get("id")
        vp = VIEWPORTS["phone" if d.get("device") == "phone" else "desktop"]
        if v.get("kind") == "screen" and d.get("image") == "auto" and d.get("hash"):
            sels = [p["selector"] for p in d.get("pins") or [] if isinstance(p, dict) and isinstance(p.get("selector"), str) and p["selector"].strip()]
            jobs.append((cid, str(d["hash"]), sorted(set(sels)), vp))
        elif v.get("kind") == "steps":
            items = [it for it in d.get("items") or [] if isinstance(it, dict)]
            if d.get("image") == "auto" and d.get("hash"):
                sels = [it["pin"] for it in items if it.get("image") != "auto" and isinstance(it.get("pin"), str) and it["pin"].strip()]
                jobs.append((cid, str(d["hash"]), sorted(set(sels)), vp))
            for i, it in enumerate(d.get("items") or []):
                if isinstance(it, dict) and it.get("image") == "auto" and it.get("hash"):
                    sels = [it["pin"]] if isinstance(it.get("pin"), str) and it["pin"].strip() else []
                    jobs.append((f"{cid}-s{i}", str(it["hash"]), sels, vp))
    return jobs


def capture(root: Path, proto: Path, b: dict, force: bool) -> list[str]:
    """Screenshot each picture marked 'auto' (screen chapters, steps chapters and steps) into
    04_Demo/briefing/shots/<key>.jpg, then measure the pins that name a selector (see measure_pins)."""
    from PIL import Image
    done = []
    shots = bl.shots_dir(root)
    shots.mkdir(parents=True, exist_ok=True)
    jobs = shot_jobs(b)
    taken: dict = {}   # one screenshot per deep link and size; the same screen is copied, not taken again
    for key, h, _sels, (vw, vh, ratio) in jobs:
        jpg = shots / f"{key}.jpg"
        same = taken.get((h, vw, vh))
        if jpg.is_file() and not force:
            taken.setdefault((h, vw, vh), jpg)
            continue
        if same is not None and same.is_file():
            jpg.write_bytes(same.read_bytes())
            done.append(key)
            continue
        taken[(h, vw, vh)] = jpg
        png = shots / f"{key}.png"
        # extra pixels (1.5x, kept at 1800 wide): the player's camera moves in up to 1.8 times on a pin
        browser.screenshot(browser.file_url(proto, shot_hash(h)), png, width=vw, height=vh, scale=ratio)
        with Image.open(png) as im:
            im = im.convert("RGB")
            if im.width > 1800:
                im = im.resize((1800, round(im.height * 1800 / im.width)), Image.LANCZOS)
            im.save(jpg, "JPEG", quality=78, optimize=True, progressive=True)
        png.unlink()
        done.append(key)
    measure_pins(proto, jobs, shots, None if force else set(done))
    return done


PIN_PROBE = r"""<script>
(function(){ var q=new URLSearchParams(location.search), id=q.get("dcid"); if(!id) return;
  var sels=[], tries=0; try{ sels=JSON.parse(q.get("dcsel")||"[]"); }catch(e){}
  var W=innerWidth, H=innerHeight;
  function pc(r){ return [r.left/W*100,r.top/H*100,r.width/W*100,r.height/H*100]; }
  function seen(e){ for(var n=e;n&&n.nodeType===1;n=n.parentElement){ var cs=getComputedStyle(n); if(cs.visibility==="hidden"||cs.display==="none"||+cs.opacity===0) return false; } return true; }
  /* the boxes of the words (and pictures) inside an element: where its content really is */
  function ink(e,r){ var x0=1e9,y0=1e9,x1=-1e9,y1=-1e9, rg=document.createRange(), w=document.createTreeWalker(e,NodeFilter.SHOW_TEXT), t;
    function add(q){ if(!q.width||!q.height) return; var a=Math.max(q.left,r.left,0), b=Math.max(q.top,r.top,0), c=Math.min(q.right,r.right,W), d=Math.min(q.bottom,r.bottom,H); if(c<=a||d<=b) return; x0=Math.min(x0,a); y0=Math.min(y0,b); x1=Math.max(x1,c); y1=Math.max(y1,d); }
    while((t=w.nextNode())){ if(!t.nodeValue.trim()||!seen(t.parentElement)) continue; rg.selectNodeContents(t); [].forEach.call(rg.getClientRects(),add); }
    [].forEach.call(e.querySelectorAll("img,svg,canvas,input,select,textarea,button,[role=img]"),function(m){ if(seen(m)) add(m.getBoundingClientRect()); });
    if(x1<=x0) return null; var pad=6, L=Math.max(r.left,x0-pad), T=Math.max(r.top,y0-pad);
    return pc({left:L,top:T,width:Math.min(r.right,x1+pad)-L,height:Math.min(r.bottom,y1+pad)-T}); }
  /* the words around an element, so the numbered badge in the briefing can sit where it covers none */
  function near(r){ var z={l:r.left-280,t:r.top-110,r:r.right+280,b:r.bottom+110}, out=[], rg=document.createRange(), w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT), t;
    while((t=w.nextNode())&&out.length<90){ if(!t.nodeValue.trim()||!t.parentElement||!seen(t.parentElement)) continue; rg.selectNodeContents(t);
      [].forEach.call(rg.getClientRects(),function(q){ if(!q.width||!q.height||q.right<z.l||q.left>z.r||q.bottom<z.t||q.top>z.b||q.bottom<0||q.top>H) return;
        out.push(pc(q).map(function(v){ return Math.round(v*100)/100; })); }); }
    return out; }
  function done(){ var out=sels.map(function(s){ try{ var e=document.querySelector(s); if(!e) return null; var r=e.getBoundingClientRect();
      if(!r.width||!r.height) return null; return {box:pc(r), ink:ink(e,r), near:near(r)}; }catch(x){ return null; } });
    parent.postMessage({dcPins:out,id:id},"*"); }
  function wait(){ if(document.documentElement.getAttribute("data-demo-ready")==="1"||++tries>80) setTimeout(done,700); else setTimeout(wait,100); }
  addEventListener("load",wait);
})();
</script>"""

PIN_FRAMES = """<!doctype html><html><head><meta charset="utf-8"></head><body style="margin:0">
<script>
var jobs=%s, got={};
addEventListener("message",function(e){ if(e.data&&e.data.dcPins){ got[e.data.id]=e.data.dcPins;
  document.documentElement.setAttribute("data-dc-pins",JSON.stringify(got)); } });
jobs.forEach(function(j){ var f=document.createElement("iframe"); f.width=j.w; f.height=j.h; f.style.cssText="border:0;display:block";
  f.src=j.src; document.body.appendChild(f); });
</script></body></html>"""


def pins_file(shots: Path, cid: str) -> Path:
    return shots / f"{cid}.pins.json"


def measure_pins(proto: Path, all_jobs: list, shots: Path, fresh: set | None) -> None:
    """For pictures whose pins name a CSS selector, measure each element's box in the prototype
    at the capture size (1440x900, or 390x844 for a phone picture; shot=1) and keep it beside the picture as
    shots/<key>.pins.json: {"hash": ..., "boxes": {selector: [x, y, w, h] in per cent, or null}}.
    Measured again when the picture was just taken (fresh; None means every one), the file is
    missing, or a selector is new. Pins then land on the element, not on typed percentages."""
    import html as htmllib
    import shutil
    from urllib.parse import quote
    jobs = []
    for key, h, sels, vp in all_jobs:
        if not sels:
            continue
        old = {}
        pf = pins_file(shots, key)
        if pf.is_file():
            try:
                old = json.loads(pf.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                old = {}
        if (fresh is None or key in fresh or old.get("hash") != h or "text" not in old
                or any(sel not in (old.get("boxes") or {}) for sel in sels)):
            jobs.append((key, h, sels, vp))
    if not jobs:
        return
    tmp = Path(tempfile.mkdtemp(prefix="dc-pins-"))
    try:
        page = proto.read_text(encoding="utf-8")
        i = page.lower().rfind("</body>")
        copy = tmp / "proto.html"
        copy.write_text(page[:i] + PIN_PROBE + page[i:] if i >= 0 else page + PIN_PROBE, encoding="utf-8", newline="")
        base = browser.file_url(copy)
        spec = [{"src": base + "?dcid=" + quote(cid) + "&dcsel=" + quote(json.dumps(sels)) + shot_hash(h), "w": vp[0], "h": vp[1]}
                for cid, h, sels, vp in jobs]
        frames = tmp / "frames.html"
        frames.write_text(PIN_FRAMES % json.dumps(spec), encoding="utf-8", newline="")
        dom = browser.dump_dom(browser.file_url(frames), width=1480, height=1000, budget_ms=20000 + 2000 * len(jobs))
        m = re.search(r'data-dc-pins="([^"]*)"', dom)
        got = json.loads(htmllib.unescape(m.group(1))) if m else {}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for cid, h, sels, vp in jobs:
        res = got.get(cid)
        if not isinstance(res, list):
            print(f"Note: the pins on {cid} could not be measured; pins without x and y are left out.")
            continue
        boxes, inks, texts = {}, {}, {}
        for sel, got1 in zip(sels, res):
            box = clip_box(got1.get("box") if isinstance(got1, dict) else None)
            boxes[sel] = box
            if box is None:
                print(f"Note: on {cid}, the pin selector {sel!r} matched nothing visible in the first {vp[0]}x{vp[1]} of the screen.")
                continue
            ink = clip_box(got1.get("ink"))
            if ink:
                inks[sel] = ink
            texts[sel] = [b for b in (clip_box(t) for t in got1.get("near") or []) if b]
        pins_file(shots, cid).write_text(json.dumps({"hash": h, "boxes": boxes, "ink": inks, "text": texts},
                                                    separators=(",", ":")), encoding="utf-8")


def clip_box(bx) -> list | None:
    """[x, y, w, h] in per cent of the picture, cut to the picture, or None when nothing of it shows."""
    if not (isinstance(bx, list) and len(bx) == 4 and all(isinstance(v, (int, float)) for v in bx)):
        return None
    if bx[0] >= 100 or bx[1] >= 100:
        return None
    x, y = max(0.0, bx[0]), max(0.0, bx[1])
    w, hh = min(bx[0] + bx[2], 100.0) - x, min(bx[1] + bx[3], 100.0) - y
    return [round(x, 2), round(y, 2), round(w, 2), round(hh, 2)] if w > 0.2 and hh > 0.2 else None


def pin_file(root: Path, cid: str) -> dict:
    pf = pins_file(bl.shots_dir(root), cid)
    try:
        return json.loads(pf.read_text(encoding="utf-8")) if pf.is_file() else {}
    except (OSError, json.JSONDecodeError):
        return {}


def pin_boxes(root: Path, cid: str) -> dict:
    return pin_file(root, cid).get("boxes") or {}


def frame_of(f: dict, sel: str) -> dict:
    """What the camera frames for a pin: the element's box or, for a wide element whose words fill only
    part of it (a banner, a row), the box around its words; and the words nearby ("near"), so the pin's
    numbered badge sits where it covers none of them."""
    box = (f.get("boxes") or {}).get(sel)
    if not box:
        return {}
    ink = (f.get("ink") or {}).get(sel)
    out = {"box": box}
    if ink and box[2] > 45 and ink[2] < box[2] * 0.85:
        out["box"] = ink
    near = (f.get("text") or {}).get(sel)
    if near:
        out["near"] = near
    return out


# ---------------------------------------------------------------- the prototype's people

def _objects(src: str) -> list[str]:
    """Top-level {...} objects in a JavaScript array body, skipping strings and comments."""
    out, depth, start, i, q = [], 0, -1, 0, None
    while i < len(src):
        c = src[i]
        if q:
            if c == "\\":
                i += 2
                continue
            if c == q:
                q = None
        elif c in "\"'`":
            q = c
        elif src.startswith("//", i):
            j = src.find("\n", i)
            i = len(src) if j < 0 else j
            continue
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            i = len(src) if j < 0 else j + 2
            continue
        elif c == "{":
            if depth == 0:
                start = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0 and start >= 0:
                out.append(src[start:i + 1])
        i += 1
    return out


def prototype_people(html: str) -> tuple[dict, str, str]:
    """({role id: {name, persona, initials}}, avatar colour, avatar text colour) read from the
    prototype's ROLES block and its --accent tokens. Empty when the prototype has none."""
    roles = {}
    m = re.search(r"\bconst\s+ROLES\s*=\s*\[", html)
    if m:
        end = html.find("];", m.end())
        for obj in _objects(html[m.end():end if end > 0 else len(html)]):
            f = {k: v for k, _q, v in re.findall(r"\b(\w+)\s*:\s*([\"'])((?:\\.|(?!\2).)*)\2", obj)}
            if f.get("id"):
                roles[f["id"]] = {"name": f.get("name", ""), "persona": f.get("persona", ""), "initials": f.get("initials", "")}
    acc = re.search(r"--accent\s*:\s*(#[0-9A-Fa-f]{3,8})\b", html)
    acc_t = re.search(r"--accent-text\s*:\s*(#[0-9A-Fa-f]{3,8})\b", html)
    return roles, acc.group(1) if acc else "", acc_t.group(1) if acc_t else ""


def fill_roles(v: dict, cid: str, people: tuple[dict, str, str], notes: list) -> None:
    """Persona, initials and avatar colour for each role on a roles picture, from the prototype."""
    roles, av, av_t = people
    if not roles:
        return
    for r in (v.get("data") or {}).get("roles") or []:
        if not isinstance(r, dict) or not r.get("name"):
            continue
        rid = r.get("id") if r.get("id") in roles else next(
            (k for k, p in roles.items() if p["name"].strip().lower() == str(r["name"]).strip().lower()), None)
        if not rid:
            notes.append(f"{cid}: the role {r['name']!r} is not one of the prototype's roles ({', '.join(p['name'] for p in roles.values())}).")
            continue
        p = roles[rid]
        if r.get("id") and r["id"] != rid:
            notes.append(f"{cid}: role id {r['id']!r} is not in the prototype; matched {r['name']!r} by name.")
        if p["name"] and p["name"] != r["name"]:
            notes.append(f"{cid}: role {r['name']!r} is called {p['name']!r} in the prototype; using the prototype's name.")
            r["name"] = p["name"]
        given = str(r.get("persona") or "")
        if p["persona"]:
            if given and not given.lower().startswith(p["persona"].split()[0].lower()) and given.strip().lower() != "fictional":
                notes.append(f"{cid}: {r['name']} is played by {p['persona']!r} in the prototype, not {given!r}; using the prototype's.")
            r["persona"] = p["persona"]
            r["fictional"] = True
        r["id"] = rid
        if p["initials"]:
            r["initials"] = p["initials"]
        if av:
            r["av"] = av
        if av_t:
            r["avText"] = av_t


def resolve(root: Path, b: dict, v: dict) -> None:
    """Fill what the player shows but the script leaves to the data, in place:
    kpi items with a "count" get their number counted from 02_Requirements/reqs.json
    (and "of" turns into a bar), and jargon terms without "say" take their spoken
    form from the pronunciation map."""
    d = v.get("data") or {}
    if v.get("kind") == "kpi":
        reqs = None
        for it in d.get("items") or []:
            if not isinstance(it, dict):
                continue
            if "count" in it and (bl.parse_count(it["count"]) or ("",))[0] == "day":
                # a new build's day, counted from the two tables in brief.md (the prototype's opening tells the same day)
                it["value"] = bl.day_count(root, it["count"]) or 0
                it.setdefault("source", "Counted from " + bl.BRIEF.name)
            elif "count" in it:
                reqs = reqs if reqs is not None else (bl.load_reqs(root) or {})
                it["value"] = bl.count_of(reqs, it["count"])
                it.setdefault("source", "Counted from " + bl.REQS.name)
            if "of" in it and "bar" not in it:
                reqs = reqs if reqs is not None else (bl.load_reqs(root) or {})
                whole = bl.count_of(reqs, it["of"])
                it["bar"] = round(float(it.get("value") or 0) / whole, 4) if whole else 0
    elif v.get("kind") == "jargon":
        pron = b.get("pronounce") or {}
        for it in d.get("terms") or []:
            if isinstance(it, dict) and not it.get("say") and pron.get(it.get("term")):
                it["say"] = pron[it["term"]]


def brand_icon() -> str:
    """The PhoenixDX mark as a small PNG data URI (about 200 px), or "" when the asset is missing."""
    if not ICON.is_file():
        return ""
    try:
        import base64
        import io
        from PIL import Image
        with Image.open(ICON) as im:
            im = im.convert("RGBA")
            im.thumbnail((200, 200), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "PNG", optimize=True)
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except ImportError:   # no Pillow: the full-size mark still works, it is only larger
        return bl.image_data_uri(ICON)


def place_pins(root: Path, cid: str, d: dict, notes: list) -> None:
    """Pins that name a selector take the element's measured box (centre x, y and size w, h)."""
    pins = d.get("pins")
    if not isinstance(pins, list):
        return
    f = pin_file(root, cid) if any(isinstance(p, dict) and p.get("selector") for p in pins) else {}
    keep = []
    for p in pins:
        if isinstance(p, dict) and p.get("selector"):
            fr = frame_of(f, p["selector"])
            bx = fr.get("box")
            if bx:
                p.update(x=round(bx[0] + bx[2] / 2, 2), y=round(bx[1] + bx[3] / 2, 2), w=bx[2], h=bx[3])
                if fr.get("near"):
                    p["near"] = fr["near"]
            elif not isinstance(p.get("x"), (int, float)) or not isinstance(p.get("y"), (int, float)):
                notes.append(f"{cid}: pin {p.get('label')!r} has no measured box (run with --capture) and no x and y, so it is left out.")
                continue
        keep.append(p)
    d["pins"] = keep


def embed_image(root: Path, d: dict, key: str) -> None:
    """d["image"]: "auto" becomes the captured shots/<key>.jpg (left out when not captured yet), a
    project file becomes a data URI."""
    img = d.get("image")
    if img == "auto":
        jpg = bl.shots_dir(root) / f"{key}.jpg"
        if jpg.is_file():
            d["image"] = bl.image_data_uri(jpg)
        else:
            d.pop("image")
    elif img and not str(img).startswith("data:"):
        d["image"] = bl.image_data_uri(root / img)


def place_step_pins(root: Path, cid: str, d: dict, notes: list) -> None:
    """Each step's "pin" (a selector) takes the element's box on the picture it is shown on: its own
    capture (<id>-s<n>) or the chapter's. The player frames that box while the step is talked about."""
    chapter_file = None
    for i, it in enumerate(d.get("items") or []):
        if not isinstance(it, dict) or not isinstance(it.get("pin"), str) or not it["pin"].strip():
            continue
        own = it.get("image") == "auto"
        if own:
            f = pin_file(root, f"{cid}-s{i}")
        else:
            chapter_file = chapter_file if chapter_file is not None else pin_file(root, cid)
            f = chapter_file
        fr = frame_of(f, it["pin"])
        bx = fr.get("box")
        if bx:
            it["box"] = bx
            if fr.get("near"):
                it["near"] = fr["near"]
        else:
            notes.append(f"{cid}: step {i + 1}'s pin {it['pin']!r} has no measured box (run with --capture), so the step is shown without one.")


def part_info(script: dict | None, people: tuple[dict, str, str]) -> dict:
    """{part id: {n, of, title, minutes, role, persona}} from 04_Demo/presenter-script.json, so a demo
    chapter's kicker says which part it is, how long it runs and who is signed in."""
    if not script:
        return {}
    parts = [p for p in script.get("parts") or [] if isinstance(p, dict) and p.get("id")]
    roles = people[0]
    out = {}
    for n, p in enumerate(parts, 1):
        r = roles.get(p.get("role") or "") or {}
        out[str(p["id"])] = {"n": n, "of": len(parts), "title": str(p.get("title") or ""),
                             "minutes": p.get("minutes") if isinstance(p.get("minutes"), (int, float)) else None,
                             "role": r.get("name") or "", "persona": (r.get("persona") or "").split(" ")[0],
                             "roleId": str(p.get("role") or "")}
    return out


def people_map(people: tuple[dict, str, str]) -> dict:
    """{role id: {name, persona (first name), initials, av, avText}} for the player's "As ..." chip, which
    names the person signed in at each step of a demo chapter from the role in that step's deep link."""
    roles, av, av_t = people
    out = {}
    for rid, p in roles.items():
        out[rid] = {"name": p.get("name") or "", "persona": (p.get("persona") or "").split(" ")[0],
                    "initials": p.get("initials") or "", "av": av or "", "avText": av_t or ""}
    return out


def share_images(chapters: list) -> dict:
    """A picture used more than once (the same screen on several chapters or steps) is embedded
    once, in "images", and referred to as "@<n>"."""
    seen: dict = {}
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "image" and isinstance(v, str) and v.startswith("data:"):
                    seen[v] = seen.get(v, 0) + 1
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(chapters)
    shared = {uri: f"@{i}" for i, uri in enumerate(u for u, n in seen.items() if n > 1)}
    def swap(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "image" and isinstance(v, str) and v in shared:
                    o[k] = shared[v]
                else:
                    swap(v)
        elif isinstance(o, list):
            for v in o:
                swap(v)
    swap(chapters)
    return {ref[1:]: uri for uri, ref in shared.items()}


def payload(root: Path, b: dict, audio: dict, data: dict | None = None, html: str = "", notes: list | None = None) -> dict:
    data = data or {}
    notes = notes if notes is not None else []
    people = prototype_people(html) if html else ({}, "", "")
    parts = part_info(bl.load_script(root), people)
    chapters = []
    for ch in b["chapters"]:
        c = {"id": ch["id"], "title": ch["title"], "say": ch["say"]}
        if ch.get("part") in parts:
            c["part"] = dict(parts[ch["part"]], id=ch["part"])
        v = ch.get("visual")
        if v:
            v = json.loads(json.dumps(v))
            resolve(root, b, v)
            if v.get("kind") == "roles":
                fill_roles(v, ch["id"], people, notes)
            d = v.setdefault("data", {})
            if v.get("kind") == "screen":
                place_pins(root, ch["id"], d, notes)
            if v.get("kind") == "steps":
                place_step_pins(root, ch["id"], d, notes)
                for i, it in enumerate(d.get("items") or []):
                    if isinstance(it, dict):
                        embed_image(root, it, f"{ch['id']}-s{i}")
            embed_image(root, d, ch["id"])
            c["visual"] = v
        chapters.append(c)
    images = share_images(chapters)
    out = {"v": 1, "title": b["title"], "chapters": chapters, "audio": audio, "images": images,
           "customer": data.get("customer") or "", "app": data.get("appName") or "", "demoDate": data.get("demoDate") or "",
           "brand": {"icon": brand_icon()}, "people": people_map(people)}
    if b.get("rehearse"):
        out["rehearse"] = b["rehearse"]
    return out


def snapshot(root: Path, data: dict, proto: Path, original: bytes) -> Path | None:
    snaps = root / "03_Prototype" / "snapshots"
    snaps.mkdir(parents=True, exist_ok=True)
    ver = (data.get("prototype") or {}).get("version") or 0
    k = 1
    while True:
        p = snaps / (f"proto-{ver}-before-briefing.html" if k == 1 else f"proto-{ver}-before-briefing-{k}.html")
        if not p.exists():
            p.write_bytes(original)
            return p
        if p.read_bytes() == original:
            return None
        k += 1


def write_atomic(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(prefix=".embed-", suffix=".html", dir=path.parent)
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Embed the For PDX briefing in the prototype.")
    ap.add_argument("--project", help="project folder (default: found from the current folder)")
    ap.add_argument("--prototype", help="prototype file (default: the project's prototype deliverable)")
    ap.add_argument("--check", action="store_true", help="check only; write nothing")
    ap.add_argument("--capture", action="store_true", help="retake the screen pictures before embedding")
    ap.add_argument("--clear", action="store_true", help="remove the briefing from the prototype")
    ap.add_argument("--no-audio", action="store_true", help="embed captions only, even if voice clips exist")
    ap.add_argument("--allow-frozen", action="store_true", help="embed even though the prototype is frozen")
    args = ap.parse_args()

    root = Path(args.project).resolve() if args.project else dcstate.require_root()
    data = dcstate.normalise(dcstate.load(root))
    proto = find_prototype(root, data, args.prototype)
    if not proto.is_file():
        print(f"The prototype file was not found: {proto}")
        return 1
    raw = proto.read_bytes()
    html = raw.decode("utf-8")
    slot_problems = check_slots(html)
    if slot_problems:
        print("The prototype has no place for the briefing yet (the prototype stage adds these):")
        for p in slot_problems:
            print("  - " + p)
        return 1

    switched_off = not data["artefacts"].get("forPdxBriefing", True)
    if args.clear or switched_off:
        if switched_off and not args.clear:
            print("The For PDX briefing is switched off for this project, so it is being removed from the prototype.")
        new = fill(html, "", "null", "")
        what = "Removed the For PDX briefing"
        stats = None
    else:
        b = bl.load_briefing(root)
        errors, warnings = bl.validate(b, root)
        if errors:
            print("The briefing script needs fixing first:")
            for e in errors:
                print("  - " + e)
            return 1
        for w in warnings:
            print("Note: " + w)
        fails, ready_notes = bl.readiness(b, root)
        for n in ready_notes:
            print("Note: " + n)
        if fails:
            print("The briefing is not ready to run a demo from:")
            for f in fails:
                print("  - " + f)
            return 1
        audio, with_voice, stale = voice_clips(root, b, not args.no_audio)
        n_sent = len(bl.sentences(b))
        stats = (len(b["chapters"]), n_sent, with_voice, stale, bl.estimate_minutes(b, None if args.no_audio else root))
        if args.check:
            print(f"Briefing script is fine: {stats[0]} chapters, {n_sent} sentences, {bl.minutes_text(stats[4])}"
                  f" ({stats[4]:.1f}), every demo part has a chapter"
                  + (", the day chapter matches the brief" if bl.is_new_build(root) else "") + ". "
                  f"Voice clips ready for {with_voice} of {n_sent}" + (f", {stale} out of date" if stale else "") + ".")
            print("The prototype has all three briefing slots.")
            return 0
        if data["prototype"].get("frozenAt") and not args.allow_frozen:
            print("The prototype is frozen for the BRD screenshots. Embedding the briefing changes the file, "
                  "so the screenshots would need taking again. Ask first, then run with --allow-frozen.")
            return 1
        shots = capture(root, proto, b, args.capture)
        if shots:
            print("Captured screen pictures for: " + ", ".join(shots))
        css, js = assets()
        notes: list[str] = []
        body = json.dumps(payload(root, b, audio, data, html, notes), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        for n in notes:
            print("Note: " + n)
        new = fill(html, css, body, js)
        what = "Embedded the For PDX briefing"

    size = len(new.encode("utf-8"))
    if size > bl.MAX_BYTES:
        print(f"Not embedded: the prototype would be {size / 1e6:.1f} MB, over the 16 MB limit. "
              "Use fewer or smaller screen pictures, shorten the narration, or embed captions only (--no-audio).")
        return 1
    if args.check:
        print(f"{what} would leave the prototype at {size / 1e6:.2f} MB.")
        return 0
    if new == html:
        print(f"Already up to date. Prototype size {size / 1e6:.2f} MB (limit 16 MB).")
        return 0
    snap = snapshot(root, data, proto, raw)
    write_atomic(proto, new)
    detail = ""
    if stats:
        ch, n_sent, with_voice, stale, mins = stats
        detail = (f": {ch} chapters, {n_sent} sentences, {with_voice} with voice"
                  f"{', ' + str(stale) + ' voice clips out of date' if stale else ''}"
                  f"{', the rest captions only' if with_voice < n_sent else ''}")
    print(f"{what}{detail}. Prototype size {size / 1e6:.2f} MB (limit 16 MB).")
    if snap:
        print(f"Snapshot of the previous version: {snap.relative_to(root).as_posix()}")
    if size > 12_000_000:
        print("Note: the file is over 12 MB; it still opens, but leave room for later changes.")
    dcstate.log(root, f"embed_briefing: {what.lower()}{detail}; {size / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
