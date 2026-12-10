"""Draft 05_BRD/figures.json from the prototype's scenes (DESIGN.md section 8).

Every requirement with a scene gets a figure. Scenes come from window.DEMO.scenes
in the frozen prototype (read with headless Chrome); a requirement whose scene the
prototype does not list still gets a figure from its own hash. A requirement with no
scene (a later-phase option shown as a marked chip) is added to the reqs of any scene
whose title or notes name it ("Late delivery prediction, previewed as an AI option"
shows RPT-02 "Late delivery prediction").

Existing entries in figures.json are kept (matched by hash) with their ids and
captions, so re-running never throws away edits. New entries are appended.

Role truth: on a screen that more than one role may open, every permitted role
that no figure shows yet gets one figure of its own, taken at the screen's base
scene (the first figure of the screen's first role that shows no later-phase
option, so a phase 2 preview never stands for another role's everyday screen) and
marked {"pairWith": <that figure>, "variant": "role"}. The BRD prints it below its
partner and captions it with the difference, read from the prototype's per-screen,
per-role lens. An older role figure taken at a later-phase scene is moved to the base
scene and said so.

Devices: each role is signed in on its home screen; a role the prototype draws inside a
phone frame (or one DEMO.roles marks "device": "phone", "tablet" or {kind, w, h}) works on
that device. A screen only phone (or only tablet) roles may open is captured at the
device's own size (the starter's PHONE, 390 x 844), never as a phone drawn on a 1440 x
900 page; an existing entry is resized and said so. When the register names the phone
width a requirement or non-functional need is accepted at ("Works at 375 px wide"),
phone screens are captured at that width (375 x 812), so the proof matches the claim.

Overlays: every scene is replayed and checked for an open dialog ([role=dialog],
[role=alertdialog], dialog[open], [aria-modal=true], or a dialog the scene's `look`
selector points into); what it is called goes into demo-model.json, and the BRD build
fails when no overlay in brd.json is opened from that screen.

Also writes 05_BRD/build/demo-model.json (roles, screens, scenes with their `look`
selector, `lookText` and any open `dialog`, the lens: {screen: {role: {t, scope, can,
cant}}}, the devices: {role: {kind: "phone"|"tablet"|"desktop", w, h}}, the prototype's
pinned sample day `today` (DATA.today), the opening page's beats `opening` (DATA.opening counted: gave, told,
kept, fixed, new, flow, before, after; null without one), and the fictional seed people [{name, kind}] so
captions can name a role, not a person) to read when writing brd.json.

Usage:
  python _tools/brd/figures_from_scenes.py [--project ROOT] [--from-reqs] [--fresh] [--no-role-figures]
    --from-reqs        do not open the prototype; use the register's scene hashes only
    --fresh            ignore the existing figures.json
    --no-role-figures  do not add a figure for each extra role on a multi-role screen
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qsl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import dcstate, browser  # noqa: E402

SKIP_ROUTES = {"", "welcome"}   # the opening page is scaffolding, not a product screen
# a phone width written in the register ("Works at 375 px wide", "375 pixels"): phone screens are captured at it
PX_WIDTH = re.compile(r"\b(\d{3})\s*(?:px|pixels?)\b", re.I)
PHONE_WIDTHS = range(320, 481)
DUMP = r"""
<script>
(function () {
  var tries = 0;
  function dump() {
    var d = window.DEMO || {}, out = { ready: !!d.ready, version: d.version || null,
      roles: d.roles || [], screens: d.screens || [], scenes: d.scenes || [] };
    /* the per-screen, per-role lens: DEMO.lens when the prototype exports it, else the starter's LENS */
    try { out.lens = d.lens || (typeof LENS !== "undefined" ? LENS : null); } catch (e) { out.lens = null; }
    /* the pinned sample day every screen is drawn on (DESIGN.md section 8: DATA.today) */
    try { out.today = d.today || (typeof DATA !== "undefined" && DATA.today) || null; } catch (e) { out.today = null; }
    /* the opening page as it really is (DATA.opening): how many of each beat it holds, so the BRD's scaffolding
       list names only what is there; null when the prototype has no opening story */
    try {
      var O = d.opening || (typeof DATA !== "undefined" && DATA.opening) || null;
      var n = function (x) { return Array.isArray(x) ? x.length : 0; };
      var J = O && O.journey ? O.journey : null;
      out.opening = O && typeof O === "object" ? { gave: n(O.gave), told: n(O.told), kept: n(O.kept), fixed: n(O.fixed),
        "new": n(O["new"]), flow: O.flow ? n(O.flow.stages) : 0, before: J && J.before ? n(J.before.steps) : 0,
        after: J && J.after ? n(J.after.steps) : 0, legacy: !!(O.legacy && O.legacy.shot) } : null;
    } catch (e) { out.opening = null; }
    /* where each scene asks the eye to look (a CSS selector) and what it says about it: DEMO.scenes[].look and
       lookText, else the starter's SCENES */
    try {
      if (typeof SCENES !== "undefined") {
        out.scenes = out.scenes.map(function (s) {
          var m = SCENES.filter(function (x) { return (x.screen + "." + x.id) === s.id; })[0];
          if (!m) { return s; }
          var o = Object.assign({}, s);
          if (!o.look && m.look) { o.look = m.look; }
          if (!o.lookText && m.lookText) { o.lookText = m.lookText; }
          return o;
        });
      }
    } catch (e) {}
    /* seed people (fictional), so captions can say "a driver" instead of a name: DEMO.people, else any
       DATA list of named people under a key such as drivers, staff, clients or users */
    try {
      var people = d.people || [];
      if (!people.length && typeof DATA !== "undefined") {
        Object.keys(DATA).forEach(function (k) {
          var v = DATA[k];
          if (!Array.isArray(v) || !/driver|staff|people|person|user|member|employee|crew|agent|worker|nurse|clerk|officer|rep|team|courier|technician|operator|client|patient|customer|clinician|resident|student|volunteer|carer|tenant|applicant/i.test(k)) { return; }
          v.forEach(function (x) {
            if (x && typeof x.name === "string" && /^[A-Z][a-z'\-]+( [A-Z][A-Za-z'\-]+)+$/.test(x.name)) {
              people.push({ name: x.name, kind: k.replace(/ies$/, "y").replace(/s$/, "").replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase() });
            }
          });
        });
      }
      out.people = people;
    } catch (e) { out.people = []; }
    var SEL = "[role=dialog],[role=alertdialog],dialog[open],[aria-modal=true]";
    function shown(el) {
      var r = el.getBoundingClientRect(), cs = getComputedStyle(el);
      return r.width > 40 && r.height > 30 && cs.visibility !== "hidden" && cs.display !== "none" && parseFloat(cs.opacity || "1") > 0.05;
    }
    function label(el) {
      var l = el.getAttribute("aria-label") || "";
      var by = el.getAttribute("aria-labelledby");
      if (!l && by) { var t = document.getElementById(by.split(" ")[0]); l = t ? t.textContent : ""; }
      if (!l) { var h = el.querySelector("h1,h2,h3,h4,[class*=title]"); l = h ? h.textContent : ""; }
      if (!l) { l = (el.innerText || "").trim().split("\n")[0]; }
      return String(l || "").replace(/\s+/g, " ").trim().slice(0, 90);
    }
    /* the dialogs open in the current state: the modal ones by their role, and any dialog-like element the
       scene's look selector points into */
    function dialogs(look) {
      var found = [];
      Array.prototype.forEach.call(document.querySelectorAll(SEL), function (el) {
        if (!shown(el) || !(el.innerText || "").trim()) { return; }
        if (el.parentElement && el.parentElement.closest(SEL)) { return; }
        found.push({ label: label(el), how: "role" });
      });
      if (!found.length && look) {
        try {
          var le = document.querySelector(look);
          var dl = le && le.closest(SEL + ",.modal,.dlg,.dialog,.sheet,.drawer");
          if (dl && shown(dl)) { found.push({ label: label(dl), how: "look" }); }
        } catch (e) {}
      }
      return found;
    }
    /* the device each role works on: DEMO.roles[].device when the prototype says so ("phone", "tablet",
       "desktop" or {kind, w, h}); otherwise each role is signed in on its home screen and a phone frame (the
       starter's .device-screen, or any [data-device=phone]) means a phone, sized by the starter's PHONE */
    var res = {}, todo = (d.roles || []).slice(), phone = null;
    try { phone = typeof PHONE !== "undefined" ? PHONE : null; } catch (e) {}
    (d.roles || []).forEach(function (r) {
      if (r && r.device) {
        res[r.id] = typeof r.device === "string" ? { kind: r.device, source: "DEMO.roles" } : Object.assign({ source: "DEMO.roles" }, r.device);
        if (res[r.id].kind === "phone" && !res[r.id].w) { res[r.id].w = (phone && phone.w) || 390; res[r.id].h = (phone && phone.h) || 844; }
      }
    });
    function probe() {
      var r = todo.shift();
      if (!r) { out.devices = res; scenes(); return; }
      if (res[r.id] || !r.home || typeof d.go !== "function") { probe(); return; }
      var p = null;
      try { p = d.go("#/" + r.home + "?role=" + encodeURIComponent(r.id)); } catch (e) { probe(); return; }
      Promise.resolve(p).then(function () {
        setTimeout(function () {
          var el = document.querySelector(".device-screen, [data-device='phone']");
          res[r.id] = el ? { kind: "phone", w: (phone && phone.w) || el.offsetWidth, h: (phone && phone.h) || el.offsetHeight,
                             source: "phone frame" } : { kind: "desktop", source: "no phone frame" };
          probe();
        }, 80);
      }, function () { probe(); });
    }
    /* replay every scene and note any dialog open in it */
    var queue = (out.scenes || []).slice();
    function scenes() {
      var s = queue.shift();
      if (!s) { finish(); return; }
      var h = String(s.hash || ""), route = h.replace(/^#\/?/, "").split("?")[0];
      if (!h || route === "" || route === "welcome" || typeof d.go !== "function") { scenes(); return; }
      var p = null;
      try { p = d.go(h + (h.indexOf("?") >= 0 ? "&" : "?") + "shot=1"); } catch (e) { scenes(); return; }
      Promise.resolve(p).then(function () {
        setTimeout(function () {
          var dl = dialogs(s.look);
          if (dl.length) { s.dialog = dl; }
          scenes();
        }, 160);
      }, function () { scenes(); });
    }
    function finish() {
      var pre = document.createElement('pre');
      pre.id = 'dc-scenes-dump';
      pre.textContent = JSON.stringify(out);
      document.body.appendChild(pre);
    }
    probe();
  }
  (function wait() {
    if ((window.DEMO && window.DEMO.ready) || tries++ > 150) { dump(); } else { setTimeout(wait, 40); }
  })();
})();
</script>
"""


def norm(hash_: str):
    """'#/board?role=x&scene=y&shot=1' -> ('board', (('role','x'),('scene','y')))."""
    h = (hash_ or "").strip().lstrip("#").lstrip("/")
    route, _, q = h.partition("?")
    params = tuple(sorted((k, v) for k, v in parse_qsl(q) if k != "shot"))
    return route.strip("/"), params


def read_demo(proto: Path) -> dict | None:
    """window.DEMO from the prototype, via a temporary copy with a dump script appended."""
    src = proto.read_text(encoding="utf-8", errors="replace")
    i = src.lower().rfind("</body>")
    patched = (src[:i] + DUMP + src[i:]) if i >= 0 else src + DUMP
    with tempfile.TemporaryDirectory(prefix="dc-scenes-") as tmp:
        tp = Path(tmp) / "proto.html"
        tp.write_text(patched, encoding="utf-8")
        dom = browser.dump_dom(browser.file_url(tp, "#/"), budget_ms=30000)
    m = re.search(r'<pre id="dc-scenes-dump">(.*?)</pre>', dom, re.S)
    if not m:
        return None
    return json.loads(html.unescape(m.group(1)))


def named_phone_width(reqs: dict) -> tuple[int | None, list[str]]:
    """The phone width the register holds the build to: the smallest width between 320 and 480 px named in a
    requirement's statement or acceptance, or a non-functional need ("Works at 375 px wide"), and where."""
    hits = []
    for r in reqs.get("requirements") or []:
        blob = " ".join([str(r.get("statement") or "")] + [str(x) for x in r.get("acceptance") or []])
        for m in PX_WIDTH.finditer(blob):
            if int(m.group(1)) in PHONE_WIDTHS:
                hits.append((int(m.group(1)), r.get("id")))
    for n in reqs.get("nonFunctional") or []:
        for m in PX_WIDTH.finditer(str(n.get("statement") or "")):
            if int(m.group(1)) in PHONE_WIDTHS:
                hits.append((int(m.group(1)), n.get("id")))
    if not hits:
        return None, []
    w = min(x for x, _ in hits)
    return w, list(dict.fromkeys(i for x, i in hits if x == w and i))


def device_screens(demo: dict, phone_w: int | None = None) -> dict:
    """{screen id: (width, height)} for every screen that only phone roles (or only tablet roles) may open, from
    the devices the prototype renders each role on (demo-model.json "devices"). Phone screens take the width
    the register names, at the phone's own proportions (375 x 812 for a 390 x 844 phone)."""
    dev = demo.get("devices") or {}
    out = {}
    for sc in demo.get("screens") or []:
        roles = [r for r in sc.get("roles") or []]
        if sc.get("id") in SKIP_ROUTES or not roles:
            continue
        kinds = {(dev.get(r) or {}).get("kind") for r in roles}
        if len(kinds) != 1 or not kinds & {"phone", "tablet"}:
            continue
        kind = kinds.pop()
        d0 = dev.get(roles[0]) or {}
        w, h = (int(d0.get("w") or 390), int(d0.get("h") or 844)) if kind == "phone" else \
            (int(d0.get("w") or 1024), int(d0.get("h") or 768))
        if kind == "phone" and phone_w and phone_w != w:
            w, h = phone_w, int(round(h * phone_w / w))
        out[sc["id"]] = (w, h)
    return out


def with_role(hash_: str, role: str) -> str:
    """'#/board?role=x&scene=y' -> '#/board?role=<role>&scene=y' (the link's role wins over the scene's)."""
    route, params = norm(hash_)
    q = [("role", role)] + [(k, v) for k, v in params if k != "role"]
    return f"#/{route}?" + "&".join(f"{k}={v}" for k, v in q)


def preview(f: dict, later: set) -> bool:
    """A figure that exists to preview a later-phase option: everything it proves is later (the AI panel open)."""
    r = set(f.get("reqs") or [])
    return bool(r) and r <= later


def base_figure(on: list, primary: str, later: set, dialogs: set = frozenset()):
    """The figure that stands for a screen's everyday state: the first figure of the screen's first role that
    is not itself a role figure, is not a later-phase preview (a phase 2 preview is never the base; a base state
    that merely carries a marked option chip still is) and has no dialog open (a dialog is a moment, not the
    screen). Returns (figure, plain): plain is False when every candidate has a dialog open, and another role is
    then shown on the screen as it opens, without the scene."""
    role_of = lambda f: dict(norm(f.get("hash"))[1]).get("role")  # noqa: E731
    own = [f for f in on if role_of(f) == primary and not f.get("pairWith")]
    plain = [f for f in own if not preview(f, later)] or own or on
    calm = [f for f in plain if norm(f.get("hash")) not in dialogs]
    return (calm or plain)[0], bool(calm)


def screen_link(hash_: str, role: str) -> str:
    """'#/waitlist?role=x&scene=y' -> '#/waitlist?role=<role>': the screen as it opens, without the scene."""
    return f"#/{norm(hash_)[0]}?role={role}"


def add_role_figures(demo: dict, figs: list, by_hash: dict, R: list, new_id) -> int:
    """One figure for each extra role a multi-role screen permits, at the screen's base scene, paired with it.
    A role figure an earlier run took at a later-phase scene moves to the base scene."""
    names = {r.get("id"): r.get("name") or r.get("id") for r in demo.get("roles") or []}
    first = min((int(r.get("phase") or 1) for r in R), default=1)
    later = {r["id"] for r in R if int(r.get("phase") or 1) != first}
    dialogs = {norm(s.get("hash")) for s in demo.get("scenes") or [] if s.get("dialog")}
    added = 0
    for sc in demo.get("screens") or []:
        sid, allowed = sc.get("id"), [r for r in sc.get("roles") or [] if r in names]
        if sid in SKIP_ROUTES or len(allowed) < 2:
            continue
        on = [f for f in figs if norm(f.get("hash"))[0] == sid]
        if not on:
            continue
        role_of = lambda f: dict(norm(f.get("hash"))[1]).get("role")  # noqa: E731
        primary = role_of(on[0])
        partner, calm = base_figure(on, primary, later, dialogs)
        at = (lambda role: with_role(partner.get("hash"), role)) if calm else             (lambda role: screen_link(partner.get("hash"), role))  # noqa: E731
        need_for = lambda role: {r["id"] for r in R if role in (r.get("roles") or [])}  # noqa: E731
        # an existing role figure paired with a later-phase preview moves to the base scene
        for f in on:
            if f.get("variant") != "role" or not f.get("pairWith") or f["pairWith"] == partner["id"]:
                continue
            p = next((g for g in figs if g.get("id") == f["pairWith"]), None)
            if p is None or not preview(p, later):
                continue
            role = role_of(f)
            h = at(role)
            if norm(h) in by_hash and by_hash[norm(h)] is not f:
                continue
            by_hash.pop(norm(f.get("hash")), None)
            print(f"role figure {f['id']}: was taken at {p['id']}'s later-phase scene; now at {partner['id']}'s base "
                  f"scene ({dict(norm(partner.get('hash'))[1]).get('scene')}). Capture it again.")
            f["hash"], f["pairWith"] = h, partner["id"]
            f["reqs"] = [x for x in partner.get("reqs") or [] if x in need_for(role) and x not in later]
            f["width"], f["height"] = int(partner.get("width") or 1440), int(partner.get("height") or 900)
            by_hash[norm(h)] = f
        shown = {role_of(f) for f in on}
        for role in allowed:
            if role in shown:
                continue
            h = at(role)
            if norm(h) in by_hash:
                continue
            f = {"id": new_id(), "hash": h, "caption": f"{sc.get('title') or sid}, as the {names[role]}",
                 "reqs": [x for x in partner.get("reqs") or [] if x in need_for(role) and x not in later],
                 "width": int(partner.get("width") or 1440), "height": int(partner.get("height") or 900),
                 "pairWith": partner["id"], "variant": "role"}
            figs.append(f)
            by_hash[norm(h)] = f
            shown.add(role)
            added += 1
            print(f"role figure {f['id']}: {sid} as {names[role]}, "
                  + ("at the base scene" if calm else "as the screen opens (its scenes all show a dialog)")
                  + f", paired with {partner['id']}")
    return added


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--project")
    ap.add_argument("--from-reqs", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--no-role-figures", action="store_true")
    a = ap.parse_args()
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    proj = dcstate.normalise(dcstate.load(root))
    reqs = json.loads((root / "02_Requirements" / "reqs.json").read_text(encoding="utf-8"))
    R = reqs.get("requirements") or []
    out_p = root / "05_BRD" / "figures.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)

    demo = None
    model_p = root / "05_BRD" / "build" / "demo-model.json"
    if not a.from_reqs:
        name = (proj.get("prototype") or {}).get("file") or dcstate.deliverable_name(proj, "prototype")
        proto = root / name
        if not proto.is_file():
            raise SystemExit(f"The prototype file was not found ({name}). Use --from-reqs to work from the register only.")
        demo = read_demo(proto)
        if not demo or not demo.get("scenes"):
            raise SystemExit("Could not read window.DEMO.scenes from the prototype. Check that DEMO.ready becomes "
                             "true, or use --from-reqs.")
        (root / "05_BRD" / "build").mkdir(parents=True, exist_ok=True)
        model_p.write_text(json.dumps(demo, indent=2), encoding="utf-8")
        devs = demo.get("devices") or {}
        if devs:
            print("devices: " + ", ".join(f"{k} {v.get('kind')}" + (f" {v.get('w')} x {v.get('h')}" if v.get("kind") in ("phone", "tablet") else "")
                                          for k, v in devs.items()))
        dl = [f"{s.get('id')} ({', '.join(x.get('label') or '?' for x in s['dialog'])})"
              for s in demo.get("scenes") or [] if s.get("dialog")]
        print(f"dialogs open in {len(dl)} scene(s)" + (": " + "; ".join(dl) if dl else ""))
        if demo.get("today"):
            print(f"sample day: {demo['today']}")
        op = demo.get("opening") or {}
        print("opening page: " + (", ".join(f"{k} {v}" for k, v in op.items() if v and k != "legacy") or "no opening story")
              if isinstance(op, dict) else "opening page: no opening story")
    # phone-only and tablet-only screens are captured at the device's own size, never as a phone drawn on a page
    model = demo
    if model is None and model_p.is_file():
        try:
            model = json.loads(model_p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            model = None
    phone_w, named_by = named_phone_width(reqs)
    devices = device_screens(model or {}, phone_w)
    if phone_w and any(w == phone_w for w, _ in devices.values()):
        print(f"phone screens at {phone_w} px wide, the width {', '.join(named_by)} name"
              + ("s" if len(named_by) == 1 else ""))

    existing = []
    if out_p.is_file() and not a.fresh:
        existing = json.loads(out_p.read_text(encoding="utf-8"))
    for f in existing:
        size = devices.get(norm(f.get("hash"))[0])
        if size and (int(f.get("width") or 0), int(f.get("height") or 0)) != size:
            print(f"{f.get('id')}: {norm(f.get('hash'))[0]} is a device screen in the prototype; size set to "
                  f"{size[0]} x {size[1]} (was {f.get('width')} x {f.get('height')}). Capture it again.")
            f["width"], f["height"] = size
    by_hash = {norm(f.get("hash")): f for f in existing}
    used_ids = {f.get("id") for f in existing}
    figs = list(existing)

    def new_id():
        k = 1
        while f"fig-{k:02d}" in used_ids:
            k += 1
        used_ids.add(f"fig-{k:02d}")
        return f"fig-{k:02d}"

    def reqs_for(h, sc=None):
        """The requirements a scene shows: those whose scene is this link, plus any requirement without a
        scene whose title the scene's title or notes name (a later-phase option shown as a marked chip)."""
        n = norm(h)
        ids = [r["id"] for r in R if r.get("scene") and norm(r["scene"]) == n]
        if sc:
            words = " ".join(str(sc.get(k) or "") for k in ("title", "notes")).lower()
            for r in R:
                t = str(r.get("title") or "").strip().lower()
                if not r.get("scene") and len(t) >= 6 and re.search(r"(?<![a-z])" + re.escape(t) + r"(?![a-z])", words) \
                        and r["id"] not in ids and route_ok(r, n[0]):
                    ids.append(r["id"])
        return ids

    def route_ok(r, route):
        scr = r.get("screens") or []
        return not scr or route in scr

    added = 0
    scenes = (demo or {}).get("scenes") or []
    for sc in scenes:
        h = sc.get("hash") or ""
        if norm(h)[0] in SKIP_ROUTES:
            continue
        key = norm(h)
        ids = reqs_for(h, sc)
        if key in by_hash:
            f = by_hash[key]
            f["reqs"] = sorted(set(f.get("reqs") or []) | set(ids))
            continue
        w, hh = devices.get(key[0]) or (int(sc.get("width") or 1440), int(sc.get("height") or 900))
        f = {"id": new_id(), "hash": h, "caption": sc.get("title") or sc.get("id") or key[0], "reqs": ids,
             "width": w, "height": hh}
        figs.append(f)
        by_hash[key] = f
        added += 1
    for r in R:
        if not r.get("scene"):
            continue
        key = norm(r["scene"])
        if key in by_hash:
            f = by_hash[key]
            if r["id"] not in (f.get("reqs") or []):
                f["reqs"] = sorted(set(f.get("reqs") or []) | {r["id"]})
            continue
        if demo is not None:
            print(f"note: {r['id']} scene {r['scene']} is not in DEMO.scenes; added from the register.")
        w, hh = devices.get(key[0]) or (1440, 900)
        f = {"id": new_id(), "hash": r["scene"], "caption": r.get("title") or r["id"], "reqs": [r["id"]],
             "width": w, "height": hh}
        figs.append(f)
        by_hash[key] = f
        added += 1
    if demo is not None and not a.no_role_figures:
        added += add_role_figures(demo, figs, by_hash, R, new_id)
    out_p.write_text(json.dumps(figs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shown = {x for f in figs for x in f.get("reqs") or []}
    need = [r["id"] for r in R if r.get("scene")]
    missing = [x for x in need if x not in shown]
    print(f"figures.json: {len(figs)} figures ({added} new), {len(need) - len(missing)} of {len(need)} "
          f"requirements with a scene shown" + (f"; MISSING {missing}" if missing else ""))
    bare = [f["id"] for f in figs if not f.get("reqs") and not f.get("pairWith")]
    if bare:
        print(f"note: {', '.join(bare)} show no requirement yet. Add the requirement each one shows to its reqs "
              "(the BRD build warns about every figure that proves nothing).")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
