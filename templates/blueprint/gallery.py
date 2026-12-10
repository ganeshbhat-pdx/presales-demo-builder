"""The live component gallery: every component in every state, drawn with the prototype's own classes.

A component in blueprint.json names a `kind` (below). Each kind draws its states with the class
names of the prototype starter (_tools/prototype/starter.html), so the gallery, styled by the
prototype's own CSS, looks exactly like the screens the customer sees. A component may instead
carry `preview` markup per state (kind "custom", or to override any state); it uses the
prototype's classes too. Classes starting "bpx-" are gallery supplements drawn only from the
prototype's tokens (a pattern the prototype has no style for yet, such as form fields); the
drift check lists them separately. Every other class must exist in the prototype's CSS.

Wording comes from the component's `sample` (one shape for every kind, see
skills/solution-design/references/blueprint-json.md) and each state's optional `text`;
the defaults are neutral placeholders.
"""
from __future__ import annotations

import html as _h
import re

_CLASS_ATTR = re.compile(r"""\bclass\s*=\s*(["'])(.*?)\1""", re.I | re.S)

FALLBACK_ICONS = {
    "ok": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "no": '<path d="M7 7l10 10M17 7L7 17"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "warn": '<path d="M12 3l9.5 16.5h-19z"/><path d="M12 10v4M12 17.5v.01"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.5v.01"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    "chev": '<path d="M6 9l6 6 6-6"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/>',
    "board": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M9 9v11"/>',
    "check": '<path d="M9 11l3 3 8-8"/><path d="M20 12v6a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h9"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "doc": '<path d="M14 3H6v18h12V7z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',
    "bell": '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z"/><path d="M10 20a2 2 0 0 0 4 0"/>',
    "undo": '<path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
    "spark": '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M6 18l2.5-2.5M15.5 8.5L18 6"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    "pin": '<path d="M12 21s-6.5-6.2-6.5-11a6.5 6.5 0 0 1 13 0c0 4.8-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/>',
    "box": '<path d="M3 7l9-4 9 4v10l-9 4-9-4z"/><path d="M3 7l9 4 9-4M12 11v10"/>',
    "camera": '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
}


def esc(s) -> str:
    return _h.escape("" if s is None else str(s), quote=True)


class Ctx:
    def __init__(self, icons: dict | None = None, app: str = "App", customer: str = "Customer",
                 css_classes: set | None = None):
        self.icons = {**FALLBACK_ICONS, **(icons or {})}
        self.app, self.customer = app, customer
        self.css_classes = css_classes or set()

    def ic(self, name: str, size: int = 18) -> str:
        p = self.icons.get(name) or self.icons.get("info", "")
        return (f'<svg class="ic" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
                f'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
                f'aria-hidden="true">{p}</svg>')


# ------------------------------------------------------------------------------------ sample helpers
def S(c) -> dict:
    s = c.get("sample")
    return s if isinstance(s, dict) else {}


def txt(c, st, key, default):
    """The state's own text wins for the main text, then the sample, then the neutral default."""
    if key == "main" and st.get("text"):
        return st["text"]
    v = S(c).get(key if key != "main" else "text")
    return v if v not in (None, "") else default


def sv(c, st, key, default=""):
    """A state may override any sample field (title, action, meta ...); then the sample; then the default."""
    v = st.get(key)
    if v not in (None, ""):
        return v
    v = S(c).get(key)
    return v if v not in (None, "") else default


def items(c, default: list, n: int | None = None) -> list:
    it = S(c).get("items")
    rows = [x for x in it if isinstance(x, dict)] if isinstance(it, list) and it else default
    return rows[:n] if n else rows


TONES = {"good": "good", "warn": "warn", "bad": "bad", "info": "info", "accent": "acc", "acc": "acc",
         "ai": "ai", "phase": "phase", "neutral": "", "": ""}


def tone_cls(t) -> str:
    t = (t or "").strip()
    return TONES.get(t, t)


def chip(label, tone="", ctx=None, icon=None) -> str:
    if not label:
        return ""
    ic = ctx.ic(icon, 12) if (ctx and icon) else ""
    return f'<span class="chip {esc(tone_cls(tone))}">{ic}{esc(label)}</span>'


def initials(name: str) -> str:
    parts = [p for p in re.split(r"\s+", str(name or "").strip()) if p]
    return ("".join(p[0] for p in parts[:2]) or "?").upper()


# ------------------------------------------------------------------------------------ the kinds
DEF_ROWS = [
    {"id": "R-1042", "title": "First record", "meta": "Raised 09:10, needs a decision", "chip": "Waiting", "tone": "warn", "icon": "clock"},
    {"id": "R-1043", "title": "Second record", "meta": "Raised 09:25", "chip": "Approved", "tone": "good", "icon": "ok"},
    {"id": "R-1044", "title": "Third record", "meta": "Raised 10:02", "chip": "Declined", "tone": "bad", "icon": "no"},
]


def k_app_shell(c, st, x: Ctx):
    s = S(c)
    nav = items(c, [{"title": "Home", "icon": "board"}, {"title": "Requests", "icon": "check", "value": "3"},
                    {"title": "Reports", "icon": "chart"}], 6)
    sid = st["id"]
    active = 0
    cnt_on = True
    links = []
    for i, it in enumerate(nav):
        cnt = f'<span class="cnt">{esc(it.get("value"))}</span>' if (cnt_on or sid == "phone") and it.get("value") else ""
        on = " on" if i == active else ""
        cur = ' aria-current="page"' if on else ""
        links.append(f'<a class="nav{on}" href="#"{cur} onclick="return false">{x.ic(it.get("icon") or "doc", 20)}<span>{esc(it.get("title"))}</span>{cnt}</a>')
    group = esc(s.get("group") or "Work")
    who = s.get("persona") or "A. Person"
    role = s.get("role") or "Role"
    title = txt(c, st, "title", "Screen title")
    sub = s.get("subtitle") or "What this person does here, in their words."
    mark = ('<svg class="mark" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="var(--accent)"/>'
            '<path d="M9 22c4-9 10-3 14-12" stroke="var(--accent-text)" stroke-width="3" fill="none" stroke-linecap="round"/></svg>')
    body = (f'<div class="page-h"><div><h1>{esc(title)}</h1><p>{esc(sub)}</p></div></div>'
            f'<section class="card"><div class="card-h"><h2>{esc(s.get("panel") or "Main content")}</h2></div>'
            f'<div class="card-b"><p class="muted">{esc(s.get("text") or "The screen content sits here, inside the shell.")}</p></div></section>')
    return (f'<div class="app" style="--app-vh:{"31rem" if sid == "phone" else "27rem"}">'
            f'<header class="topbar"><div class="brand">{mark}<span><b>{esc(s.get("app") or x.app)}</b><small>{esc(x.customer)}</small></span></div>'
            f'<button type="button" class="findbtn">{x.ic("search", 16)}<span>Find anything</span><span class="kbd">Ctrl K</span></button>'
            f'<div class="top-right"><span class="chip proto">PROTOTYPE</span><div class="who"><button type="button">'
            f'<span class="av">{esc(initials(who))}</span><span class="who-t"><b>{esc(who)}</b><small>{esc(role)}</small></span>{x.ic("chev", 16)}</button></div></div></header>'
            f'<div class="body"><nav class="rail" aria-label="Main" data-n="{len(nav)}"><div class="rail-g">{group}</div>{"".join(links)}'
            f'<div class="rail-foot">Signed in with single sign-on.</div></nav>'
            f'<main class="content"><div class="screen">{body}</div>'
            f'<footer class="credit"><span>Prepared by <b>PhoenixDX</b> for {esc(x.customer)}</span><span>All data is fictional</span></footer></main></div></div>')


def k_role_switcher(c, st, x: Ctx):
    s = S(c)
    roles = s.get("roles") if isinstance(s.get("roles"), list) and s.get("roles") else [
        {"name": "First role"}, {"name": "Second role"}, {"name": "Third role"}]
    sid = st["id"]
    if sid == "switched":
        r = roles[1] if len(roles) > 1 else roles[0]
        gained = s.get("can") or ["Approve requests"]
        lost = s.get("cannot") or ["Create records"]
        same = s.get("same") or ["Same records, same day"]
        g = "".join(f'<span>{x.ic("ok", 14)}{esc(t)}</span>' for t in gained[:3])
        l = "".join(f'<span>{x.ic("no", 14)}{esc(t)}</span>' for t in lost[:3])
        m = "".join(f'<span>{x.ic("info", 14)}{esc(t)}</span>' for t in same[:2])
        nm = r.get("name") if isinstance(r, dict) else str(r)
        return (f'<div class="wc wc-flow" role="status"><div class="wc-h"><span class="av">{esc(initials(nm))}</span>'
                f'<span><b>{esc(st.get("text") or ("You are now the " + nm))}</b><small>The world stays, the authority changes</small></span></div>'
                f'<div class="wc-g"><div class="y"><i>Gained</i>{g}</div><div class="n"><i>Lost</i>{l}</div><div class="s"><i>Still here</i>{m}</div></div></div>')
    if sid == "menu":
        r0 = roles[0].get("name") if isinstance(roles[0], dict) else str(roles[0])
        others = "".join(
            f'<button type="button" class="mi"><span class="av" style="width:1.7rem;height:1.7rem;font-size:.66rem">'
            f'{esc(initials(r.get("name") if isinstance(r, dict) else r))}</span><span>Switch to {esc(r.get("name") if isinstance(r, dict) else r)}'
            f'<small>{esc((r.get("persona") if isinstance(r, dict) else "") or "Simulated sign-in")}</small></span></button>' for r in roles[1:4])
        return (f'<div class="menu" role="menu" style="position:static;min-width:0;width:100%">'
                f'<div class="mh">Signed in as <b>{esc(r0)}</b>. Simulated sign-in.</div><div class="sep"></div>{others}'
                f'<div class="sep"></div><button type="button" class="mi">{x.ic("undo")}<span>Reset demo data<small>Back to the start of the day</small></span></button></div>')
    btns = "".join(
        f'<button type="button" aria-pressed="{"true" if i == 0 else "false"}" title="{esc(r.get("name") if isinstance(r, dict) else r)}">'
        f'{esc(initials(r.get("name") if isinstance(r, dict) else r))}</button>' for i, r in enumerate(roles[:5]))
    return (f'<div class="topbar" style="position:relative;height:3.5rem;border-radius:var(--radius)">'
            f'<div class="rq" role="group" aria-label="Switch person"><span class="rq-l">View as</span>{btns}</div></div>')


def k_role_lens(c, st, x: Ctx):
    s = S(c)
    who = s.get("role") or "Role"
    can = s.get("can") or ["Create", "Edit"]
    cannot = s.get("cannot") or ["Approve"]
    if st["id"] == "limited":
        can, cannot = can[:1], (cannot + can[1:])[:3]
    y = "".join(f'<span class="y">{x.ic("ok", 13)}{esc(t)}</span>' for t in can[:3])
    n = "".join(f'<span class="n">{x.ic("no", 13)}{esc(t)}</span>' for t in cannot[:3])
    return (f'<div class="lens"><span class="lens-who">{x.ic("user", 14)}{esc(who)} view</span>'
            f'<span class="lens-t"><b>{esc(txt(c, st, "title", "What this view is for."))}</b> {esc(s.get("text") or "Only what this role can do.")}</span>'
            f'<span class="lens-can">{y}{n}</span></div>')


def k_button(c, st, x: Ctx):
    s = S(c)
    label = st.get("text") or s.get("label") or "Save"
    icon = s.get("icon")
    ic = x.ic(icon) if icon else ""
    cls = {"primary": "btn primary", "secondary": "btn", "ghost": "btn ghost", "danger": "btn danger",
           "small": "btn sm primary", "large": "btn lg primary", "disabled": "btn primary", "loading": "btn primary"}.get(st["id"], "btn")
    if st["id"] == "disabled":
        return f'<button type="button" class="{cls}" disabled>{ic}{esc(label)}</button>'
    if st["id"] == "loading":
        return (f'<button type="button" class="{cls}" aria-busy="true" disabled>'
                f'<span class="spin" style="width:1rem;height:1rem;margin:0;border-width:2px"></span>{esc(st.get("text") or "Saving")}</button>')
    return f'<button type="button" class="{cls}">{ic}{esc(label)}</button>'


CHIP_STATE = {"good": "good", "warn": "warn", "bad": "bad", "info": "info", "accent": "acc", "neutral": "",
              "phase": "phase", "ai": "ai"}
CHIP_TEXT = {"good": "Done", "warn": "Waiting", "bad": "Refused", "info": "In progress", "accent": "Assigned",
             "neutral": "Not yet", "phase": "Phase 2 option", "ai": "AI, phase 2 option"}


def k_status_chip(c, st, x: Ctx):
    sid = st["id"]
    cls = CHIP_STATE.get(sid, sid)
    ic = x.ic("spark", 12) if sid == "ai" else (x.ic("calendar", 12) if sid == "phase" else "")
    label = st.get("text") or CHIP_TEXT.get(sid) or st.get("label") or sid
    return f'<span class="chip {esc(cls)}">{ic}{esc(label)}</span>'


def k_card(c, st, x: Ctx):
    s = S(c)
    title = sv(c, st, "title", "Card title")
    head_chip = chip(sv(c, st, "chip"), sv(c, st, "tone"), x)
    sid = st["id"]
    if sid == "actions":
        act = f'<button type="button" class="btn sm" style="margin-left:auto">{esc(s.get("label") or "Open")}</button>'
        head = f'<div class="card-h"><h3>{esc(title)}</h3>{head_chip}{act}</div>'
    else:
        head = f'<div class="card-h"><h3>{esc(title)}</h3>{head_chip}</div>'
    if sid == "empty":
        b = f'<div class="empty"><b>{esc(st.get("text") or "Nothing here yet")}</b>{esc(s.get("empty") or "Items appear here as they arrive.")}</div>'
    elif sid == "loading":
        b = '<div class="empty"><div class="spin" aria-hidden="true"></div><span class="vh">Loading</span></div>'
    else:
        b = f'<p>{esc(txt(c, st, "main", "A short summary of the record, in the customer words."))}</p>'
    return f'<section class="card">{head}<div class="card-b">{b}</div></section>'


def k_list(c, st, x: Ctx):
    s = S(c)
    rows = items(c, DEF_ROWS, 4)
    sid = st["id"]
    title = sv(c, st, "title", "Requests")
    waiting = 0 if sid in ("empty", "loading") else sum(1 for r in rows if (r.get("tone") or "") == "warn")
    head = f'<div class="card-h"><h3>{esc(title)}</h3>{chip(f"{waiting} waiting" if waiting else "None waiting", "warn" if waiting else "good")}</div>'
    if sid == "empty":
        return f'<section class="card">{head}<div class="req-list"><div class="empty"><b>{esc(st.get("text") or "None today")}</b>{esc(s.get("empty") or "Items appear here as they are raised.")}</div></div></section>'
    if sid == "loading":
        return f'<section class="card">{head}<div class="req-list"><div class="empty"><div class="spin" aria-hidden="true"></div><span class="vh">Loading</span></div></div></section>'
    out = []
    for i, r in enumerate(rows):
        on = " on" if sid == "selected" and i == 0 else ""
        t = r.get("title") or ""
        lab = f'{r["id"]}: {t}' if r.get("id") else t
        out.append(f'<button type="button" class="req{on}">{x.ic(r.get("icon") or "doc")}<b>{esc(lab)}</b>'
                   f'{chip(r.get("chip"), r.get("tone"))}<small>{esc(r.get("meta"))}</small></button>')
    return f'<section class="card">{head}<div class="req-list">{"".join(out)}</div></section>'


def k_table(c, st, x: Ctx):
    s = S(c)
    rows = items(c, DEF_ROWS, 4)
    if st["id"] == "empty":
        return f'<div class="drl"><div class="empty"><b>{esc(st.get("text") or "No rows match")}</b>{esc(s.get("empty") or "Change the filters to see more.")}</div></div>'
    out = []
    for i, r in enumerate(rows):
        flag = r.get("chip") if (st["id"] == "flagged" and i < 2) or (st["id"] == "default" and r.get("tone") == "warn") else ""
        em = f'<em>{esc(flag)}</em>' if flag else ""
        out.append(f'<a class="drl-r" href="#" onclick="return false"><b>{esc(r.get("id") or f"#{i + 1}")}</b>'
                   f'<span><strong>{esc(r.get("title"))}</strong><small>{esc(r.get("meta"))}</small></span>{em}{x.ic("arrow", 16)}</a>')
    return f'<div class="drl">{"".join(out)}</div>'


def k_record_card(c, st, x: Ctx):
    s = S(c)
    sid = st["id"]
    rid = s.get("id") or "R-2081"
    flag = ""
    if sid == "flagged" or s.get("chip"):
        flag = f'<span class="chip {esc(tone_cls(s.get("tone") or "warn"))}">{esc(s.get("chip") or "Check")}</span>' if sid == "flagged" else ""
    cls = {"selected": "job sel", "dragging": "job dragging"}.get(sid, "job")
    pressed = "true" if sid == "selected" else "false"
    btn = "btn sm primary" if sid == "selected" else "btn sm"
    return (f'<article class="{cls}"><div class="job-top"><span class="job-id">{esc(rid)}</span>{flag}'
            f'<span class="job-win">{esc(s.get("time") or "09:00 to 11:30")}</span></div>'
            f'<b class="job-who">{esc(txt(c, st, "title", "Record title"))}</b>'
            f'<div class="job-foot"><span class="job-route">{esc(s.get("meta") or "From here")} {x.ic("arrow", 12)} {esc(s.get("to") or "to there")}</span>'
            f'<button type="button" class="{btn}" aria-pressed="{pressed}">{esc(s.get("label") or "Assign")}</button></div></article>')


def _hm(h: float) -> str:
    hh = int(h)
    mm = int(round((h - hh) * 60))
    return f"{hh:02d}:{mm:02d}"


def k_schedule(c, st, x: Ctx):
    s = S(c)
    start = float(s.get("start", 6))
    end = float(s.get("end", 18))
    now = float(s.get("now", 10.5))
    limit = float(s.get("limit", 10))
    span = max(1.0, end - start)
    pos = lambda t: max(0.0, min(1.0, (float(t) - start) / span)) * 100  # noqa: E731
    res = items(c, [
        {"title": "First person", "meta": "Vehicle 12, near the depot", "value": 6.5,
         "blocks": [{"id": "J-01", "title": "First job", "start": 7, "end": 9.5, "status": "done"},
                    {"id": "J-02", "title": "Second job", "start": 10, "end": 13, "status": "picked"}]},
        {"title": "Second person", "meta": "Vehicle 7, on the road", "value": 9.5,
         "blocks": [{"id": "J-03", "title": "Third job", "start": 8, "end": 12.5, "status": "assigned"},
                    {"id": "J-04", "title": "Fourth job", "start": 13, "end": 17, "status": "pending"}]},
    ], 3)
    sid = st["id"]
    if sid != "default":
        res = res[:1]
    ticks = "".join(f'<span style="left:{pos(h):.3f}%">{_hm(h)}</span>' for h in range(int(start), int(end) + 1, 2) if abs(pos(h) - pos(now)) > 5.5)
    ruler = (f'<div class="ruler"><div class="ruler-t">{esc(s.get("resource") or "Person and vehicle")}</div><div class="ruler-h">{ticks}'
             f'<span class="now-pill" style="left:{pos(now):.3f}%">{_hm(now)}</span></div></div>')
    lanes = []
    for i, r in enumerate(res):
        hours = float(r.get("value") or sum(float(b.get("end", 0)) - float(b.get("start", 0)) for b in r.get("blocks", [])))
        mx = limit + 2.5
        hb = "over" if hours > limit else ("warn" if hours > limit - 1.5 else "")
        state = ""
        why = ""
        if i == 0 and sid in ("canTake", "overLimit", "cannotTake"):
            state = {"canTake": "ok", "overLimit": "hours", "cannotTake": "no"}[sid]
            msg = st.get("text") or {"ok": "Free, fits the day", "hours": "Over the daily limit, needs approval",
                                     "no": "Not qualified for this job"}[state]
            icn = {"ok": "ok", "hours": "warn", "no": "no"}[state]
            btn = {"ok": '<button type="button" class="btn sm primary">Assign</button>',
                   "hours": '<button type="button" class="btn sm">Ask</button>', "no": ""}[state]
            why = f'<div class="lane-why {state}">{x.ic(icn, 13)}<span>{esc(msg)}</span>{btn}</div>'
        if i == 0 and sid == "refused":
            state = "refused"
        blocks = []
        for j, b in enumerate(r.get("blocks") or []):
            stt = b.get("status") or "assigned"
            cls = {"done": "done", "delivered": "done", "picked": "picked", "inProgress": "picked",
                   "pending": "pending"}.get(stt, "")
            if sid == "refused" and i == 0 and j == len(r.get("blocks") or []) - 1:
                cls += " clash"
            icn = {"done": "ok", "picked": "truck", "pending": "hourglass"}.get(cls.split()[0] if cls else "", "clock")
            if b.get("flag"):
                cls += " dg"
            w = pos(b.get("end", start)) - pos(b.get("start", start))
            name = "Awaiting approval" if cls.startswith("pending") else (b.get("title") or "")
            blocks.append(f'<a class="blk {cls}" href="#" onclick="return false" style="left:{pos(b.get("start", start)):.3f}%;width:{w:.3f}%">'
                          f'<b>{x.ic(icn, 12)}<span class="tx">{esc(b.get("id") or "")}</span></b><span>{esc(name)}</span></a>')
        flagchip = f' <span class="chip dg">{esc(r.get("chip"))}</span>' if r.get("chip") else ""
        meta = why or f'<small>{esc(r.get("meta") or "")}</small>'
        lanes.append(
            f'<div class="lane {state}"><div class="lane-who"><span class="av">{esc(r.get("initials") or initials(r.get("title")))}</span>'
            f'<b>{esc(r.get("title"))}{flagchip}</b>{meta}'
            f'<div class="hrs"><div class="hbar {hb}" role="img" aria-label="{hours:g} of {limit:g} hours"><i style="width:{min(100, hours / mx * 100):.1f}%"></i>'
            f'<u style="left:{limit / mx * 100:.1f}%"></u></div><span class="hrs-t">{hours:g} of {limit:g} h</span></div></div>'
            f'<div class="track" style="--hours:{span:g}">{"".join(blocks)}<span class="now" style="left:{pos(now):.3f}%"></span></div></div>')
    return f'<div class="lanes">{ruler}{"".join(lanes)}</div>'


def k_schedule_block(c, st, x: Ctx):
    s = S(c)
    sid = st["id"]
    cls = {"assigned": "", "inProgress": "picked", "done": "done", "pending": "pending", "flagged": "dg",
           "clash": "clash", "risk": "risk"}.get(sid, "")
    icn = {"inProgress": "truck", "done": "ok", "pending": "hourglass"}.get(sid, "clock")
    name = st.get("text") or ("Awaiting approval" if sid == "pending" else (s.get("title") or "Record title"))
    extra = '<i class="rk" aria-hidden="true"></i>' if sid == "risk" else ""
    style = "left:4%;width:88%" + (";--done:55%" if sid == "inProgress" else "")
    return (f'<div class="track" style="--hours:4;height:3.6rem;margin:0">'
            f'<a class="blk {cls}" href="#" onclick="return false" style="{style}"><b>{x.ic(icn, 12)}<span class="tx">{esc(s.get("id") or "R-2081")}</span></b>'
            f'<span>{esc(name)}</span>{extra}</a></div>')


def k_notice(c, st, x: Ctx):
    s = S(c)
    sid = st["id"]
    if sid == "error":
        return (f'<div class="notice" role="alert">{x.ic("warn")}<div><b>{esc(sv(c, st, "title", "That change was refused"))}</b>'
                f'<p>{esc(txt(c, st, "main", "The reason, in plain words, and what to do instead."))}</p></div>'
                f'<button type="button" class="btn sm ghost">Dismiss</button></div>')
    picks = ""
    if sid == "choices":
        opts = items(c, [{"title": "First option", "meta": "Fits the day"}, {"title": "Second option", "meta": "Needs approval"}], 3)
        picks = '<div class="picks">' + "".join(
            f'<button type="button" class="btn sm {"primary" if i == 0 else ""}">{esc(o.get("title"))}<small>{esc(o.get("meta"))}</small></button>'
            for i, o in enumerate(opts)) + "</div>"
    return (f'<div class="notice info">{x.ic("info")}<div><b>{esc(sv(c, st, "label", "Choose where it goes"))}</b>'
            f'<p>{esc(st.get("text") or s.get("info") or "A hint that explains the next step.")}</p>{picks}</div>'
            f'<button type="button" class="btn sm ghost">Cancel</button></div>')


def k_toast(c, st, x: Ctx):
    s = S(c)
    sid = st["id"]
    msg = st.get("text") or {"success": s.get("text") or "Saved", "undo": s.get("text") or "Assigned",
                             "error": s.get("error") or "Not allowed for this role"}.get(sid, "Saved")
    if sid == "error":
        return f'<div class="toast bad" role="status">{x.ic("no")}<span><b>{esc(msg)}</b></span></div>'
    act = '<button type="button" class="t-act">Undo</button>' if sid == "undo" else ""
    return f'<div class="toast" role="status">{x.ic("ok")}<span><b>{esc(msg)}</b> {esc(sv(c, st, "meta"))}</span>{act}</div>'


def k_dialog(c, st, x: Ctx):
    s = S(c)
    danger = st["id"] == "danger"
    title = sv(c, st, "title", "Remove this record?" if danger else "Confirm the change")
    body = st.get("text") or s.get("text") or "What will happen, in one or two plain sentences."
    ok = st.get("action") or s.get("label") or ("Remove" if danger else "Confirm")
    okc = "btn danger" if danger else "btn primary"
    return (f'<div class="overlay" style="position:relative;inset:auto;z-index:0;min-height:15rem;border-radius:var(--radius)">'
            f'<div class="dlg" role="dialog" aria-modal="false" aria-label="{esc(title)}"><div class="dlg-h"><h2>{esc(title)}</h2>'
            f'<button type="button" class="x" aria-label="Close">{x.ic("x")}</button></div><div class="dlg-b"><p>{esc(body)}</p></div>'
            f'<div class="dlg-f"><button type="button" class="btn">Cancel</button><button type="button" class="{okc}">{esc(ok)}</button></div></div></div>')


def k_empty(c, st, x: Ctx):
    s = S(c)
    sid = st["id"]
    if sid == "noResults":
        inner = (f'<div class="empty">{x.ic("search", 28)}<b>{esc(st.get("text") or "Nothing matches")}</b>'
                 f'Try another word or clear the filters.<div style="margin-top:.8rem"><button type="button" class="btn sm">Clear filters</button></div></div>')
    elif sid == "firstUse":
        inner = (f'<div class="empty"><b>{esc(st.get("text") or s.get("title") or "Nothing here yet")}</b>{esc(s.get("text") or "Start by adding the first one.")}'
                 f'<div style="margin-top:.8rem"><button type="button" class="btn primary">{esc(s.get("label") or "Add the first one")}</button></div></div>')
    else:
        inner = f'<div class="empty"><b>{esc(st.get("text") or sv(c, st, "title", "All clear"))}</b>{esc(sv(c, st, "empty", "Nothing is waiting."))}</div>'
    return f'<section class="card">{inner}</section>'


def k_kpi(c, st, x: Ctx):
    s = S(c)
    sid = st["id"]
    cls = {"good": "card kpi good", "warn": "card kpi warn"}.get(sid, "card kpi")
    val = st.get("text") or s.get("value") or "94%"
    return (f'<div class="{cls}"><small>{esc(sv(c, st, "title", "Measure"))}</small><span class="big">{esc(val)}</span>'
            f'<span class="sub">{esc(sv(c, st, "meta", "Computed from the records"))}</span></div>')


def k_bar_list(c, st, x: Ctx):
    s = S(c)
    if st["id"] == "empty":
        return f'<section class="card chart"><div class="card-h"><h3>{esc(s.get("title") or "By person")}</h3></div><div class="card-b"><div class="empty"><b>No data yet</b>Bars appear once records exist.</div></div></section>'
    rows = items(c, [{"title": "First", "value": 12}, {"title": "Second", "value": 9}, {"title": "Third", "value": 5}], 6)
    mx = max([float(r.get("value") or 0) for r in rows] + [1])
    bars = "".join(f'<div class="bh"><span>{esc(r.get("title"))}</span><span class="track2"><i style="width:{float(r.get("value") or 0) / mx * 100:.1f}%"></i></span>'
                   f'<b>{esc(r.get("value"))}</b></div>' for r in rows)
    return (f'<section class="card chart"><div class="card-h"><h3>{esc(s.get("title") or "By person")}</h3></div>'
            f'<div class="card-b"><div class="bars-h">{bars}</div><p class="foot-src">{esc(s.get("meta") or "Counted from the records. Fictional.")}</p></div></section>')


def k_meter(c, st, x: Ctx):
    s = S(c)
    limit = float(s.get("limit", 10))
    val = {"ok": float(s.get("value", 6.5)), "warn": limit - 0.5, "over": limit + 1.5}.get(st["id"], 6.5)
    mx = limit + 2.5
    cls = {"warn": "warn", "over": "over"}.get(st["id"], "")
    unit = s.get("unit") or "h"
    return (f'<div class="hrs" style="display:flex;align-items:center;gap:.5rem"><div class="hbar {cls}" role="img" aria-label="{val:g} of {limit:g}">'
            f'<i style="width:{min(100, val / mx * 100):.1f}%"></i><u style="left:{limit / mx * 100:.1f}%"></u></div>'
            f'<span class="hrs-t">{val:g} of {limit:g} {esc(unit)}</span></div>')


def k_ring(c, st, x: Ctx):
    s = S(c)
    total = int(s.get("max", 7) or 7)
    done = {"start": 0, "partial": max(1, total // 2 - 1), "complete": total}.get(st["id"], 2)
    road = 1 if st["id"] == "partial" and done < total else 0
    a, b = done / total * 100, road / total * 100
    return (f'<div class="card mj-sum"><span class="ring" role="img" aria-label="{done} of {total} done"><svg viewBox="0 0 42 42" aria-hidden="true">'
            f'<circle class="trk" cx="21" cy="21" r="15.915"/><circle class="dn" cx="21" cy="21" r="15.915" stroke-dasharray="{a:.2f} {100 - a:.2f}"/>'
            f'<circle class="pk" cx="21" cy="21" r="15.915" stroke-dasharray="{b:.2f} {100 - b:.2f}" stroke-dashoffset="{-a:.2f}"/></svg>'
            f'<b>{done}/{total}</b></span><div><div><span class="big num">{done}</span> <span class="muted">{esc(s.get("meta") or "done today")}</span></div>'
            f'<div class="mj-kv"><span><i style="background:var(--good)"></i>{done} done</span><span><i style="background:var(--info)"></i>{road} under way</span>'
            f'<span><i style="background:var(--line-2)"></i>{total - done - road} to go</span></div></div></div>')


def k_timeline(c, st, x: Ctx):
    s = S(c)
    ev = items(c, [{"title": "Created", "meta": "By the requester", "time": "08:10", "icon": "doc", "tone": ""},
                   {"title": "Assigned", "meta": "To a person with room", "time": "08:42", "icon": "user", "tone": "acc"},
                   {"title": "Started", "meta": "On the way", "time": "09:30", "icon": "box", "tone": "acc"},
                   {"title": "Completed", "meta": "Proof captured", "time": "11:05", "icon": "ok", "tone": "good"}], 6)
    sid = st["id"]
    if sid == "inProgress":
        ev = ev[:max(1, len(ev) - 1)]
    if sid == "exception":
        ev = ev[:2] + [{"title": st.get("text") or "Refused", "meta": "The rule that stopped it", "time": "09:02", "icon": "no", "tone": "bad"}]
    lis = "".join(f'<li><span class="tli {esc(tone_cls(e.get("tone")))}">{x.ic(e.get("icon") or "info", 15)}</span>'
                  f'<span><b>{esc(e.get("title"))}</b><small>{esc(e.get("meta"))}</small></span><time>{esc(e.get("time"))}</time></li>' for e in ev)
    return (f'<section class="card"><div class="card-h"><h3>{esc(s.get("title") or "What happened")}</h3>'
            f'<span class="muted" style="font-size:.85rem">{len(ev)} events</span></div><ol class="tl">{lis}</ol></section>')


def k_step_list(c, st, x: Ctx):
    s = S(c)
    steps = items(c, [{"title": "First stop", "meta": "Done", "time": "07:00"}, {"title": "Second stop", "meta": "Under way", "time": "09:30"},
                      {"title": "Third stop", "meta": "Next", "time": "11:00"}, {"title": "Fourth stop", "meta": "Later", "time": "13:30"}], 6)
    lis = []
    for i, p in enumerate(steps):
        if st["id"] == "complete":
            cls = "done"
            p = {**p, "meta": st.get("text") or "Done"}
        else:
            cls = "done" if i == 0 else "picked" if i == 1 else "next" if i == 2 else ""
        lis.append(f'<li class="{cls}"><span class="t">{esc(p.get("time"))}</span><span class="pt"></span>'
                   f'<span><b>{esc(p.get("title"))}</b><small>{esc(p.get("meta"))}</small></span></li>')
    return (f'<section class="card"><div class="card-h"><h3>{esc(s.get("title") or "The run")}</h3></div>'
            f'<ol class="run-list">{"".join(lis)}</ol></section>')


def _photo_uri() -> str:
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 160 120'><rect width='160' height='120' fill='%23C9D3DE'/>"
           "<rect y='78' width='160' height='42' fill='%238C97A6'/><rect x='52' y='40' width='56' height='44' rx='3' fill='%23B48A5A'/>"
           "<path d='M52 54h56M80 40v44' stroke='%237A5A33' stroke-width='3'/><rect x='118' y='18' width='30' height='60' fill='%23E1E7EE'/></svg>")
    return "data:image/svg+xml," + svg.replace("<", "%3C").replace(">", "%3E").replace("#", "%23")


def k_mobile_task(c, st, x: Ctx):
    s = S(c)
    sid = st["id"]
    cls = "stop next" if sid == "next" else "stop"
    tone = {"next": ("acc", "Next"), "done": ("good", "Done"), "default": ("", "Later")}.get(sid, ("", "Later"))
    acts = ""
    if sid == "next":
        acts = (f'<div class="stop-a"><button type="button" class="btn">{x.ic("pin")}Directions</button>'
                f'<button type="button" class="btn primary">{x.ic(s.get("icon") or "camera")}{esc(s.get("label") or "Complete with photo")}</button></div>')
    pod = ""
    if sid == "done":
        pod = (f'<div class="pod"><img src="{_photo_uri()}" alt="Proof photo"><div><b>{x.ic("ok", 16)}{esc(st.get("text") or "Done at 11:05")}</b>'
               f'<small>Photo taken on site.</small></div></div>')
    return (f'<article class="{cls}" style="max-width:26rem"><div class="stop-h"><span class="job-id">{esc(s.get("id") or "R-2081")}</span>'
            f'<span class="chip {tone[0]}">{tone[1]}</span></div><div class="stop-b"><b>{esc(s.get("title") or "Record title")}</b>'
            f'<span class="addr">{x.ic("pin", 14)}{esc(s.get("meta") or "Where it happens")}</span>'
            f'<span class="when"><span>{x.ic("clock", 14)} {esc(s.get("time") or "10:00 to 11:30")}</span></span></div>{acts}{pod}</article>')


def k_segmented(c, st, x: Ctx):
    s = S(c)
    opts = s.get("options") or ["All", "Flagged"]
    on = 1 if st["id"] == "second" and len(opts) > 1 else 0
    b = "".join(f'<button type="button" aria-pressed="{"true" if i == on else "false"}">{esc(o)}</button>' for i, o in enumerate(opts[:4]))
    return f'<div class="seg" role="group" aria-label="Show">{b}</div>'


def k_palette(c, st, x: Ctx):
    s = S(c)
    q = s.get("query") or "R-20"
    if st["id"] == "empty":
        body = f'<div class="empty"><b>Nothing found for "{esc(q)}x"</b>Try a name, a number or an action.</div>'
        q = q + "x"
    else:
        rows = items(c, DEF_ROWS, 4)
        body = f'<div class="pal-g">{esc(s.get("title") or "Records")}</div>' + "".join(
            f'<button type="button" class="pal-i{" sel" if i == 0 else ""}">{x.ic(r.get("icon") or "doc")}<span><b>{esc(r.get("id") or "")} {esc(r.get("title"))}</b>'
            f'<span>{esc(r.get("meta"))}</span></span></button>' for i, r in enumerate(rows[:3]))
        body += f'<div class="pal-g">Actions</div><button type="button" class="pal-i">{x.ic("arrow")}<span><b>{esc(s.get("label") or "Open the list")}</b><span>Go there now</span></span></button>'
    return (f'<div class="pal" style="margin:0;width:100%" role="dialog" aria-label="Find anything"><div class="pal-h">{x.ic("search")}'
            f'<input value="{esc(q)}" aria-label="Find anything" readonly><span class="kbd">Esc</span></div>'
            f'<div class="pal-r" style="max-height:none">{body}</div>'
            f'<div class="pal-f"><span><span class="kbd">Enter</span> open</span><span><span class="kbd">Up</span> <span class="kbd">Down</span> move</span></div></div>')


def k_ai(c, st, x: Ctx):
    s = S(c)
    sid = st["id"]
    if sid == "chip":
        return f'<button type="button" class="chip ai">{x.ic("spark", 12)}{esc(st.get("text") or s.get("label") or "Preview, AI, phase 2 option")}</button>'
    if sid == "phase":
        return f'<button type="button" class="chip phase">{x.ic("calendar", 12)}{esc(st.get("text") or s.get("phase") or "Phase 2 option")}</button>'
    rows = items(c, [{"id": "R-2081", "title": "Likely late", "value": "72"}, {"id": "R-2090", "title": "Watch", "value": "48"}], 3)
    li = "".join(f'<div class="ai-item"><div class="ai-top"><b>{esc(r.get("id"))}</b><span>{esc(r.get("title"))}</span><em>{esc(r.get("value"))}</em></div></div>' for r in rows)
    return (f'<div class="ai-panel"><div class="ai-h"><span class="chip ai">{x.ic("spark", 12)}AI preview, phase 2 option</span>'
            f'<b>{esc(s.get("title") or "What the model would flag")}</b></div>'
            f'<p class="ai-p">{esc(st.get("text") or s.get("text") or "Shown honestly as a later option: off by default, marked, and explained.")}</p>'
            f'<div class="ai-list">{li}</div></div>')


def k_form(c, st, x: Ctx):
    s = S(c)
    sid = st["id"]
    lab = s.get("title") or "Reason"
    val = {"default": "", "focus": s.get("value") or "Driver is off sick", "error": "", "disabled": s.get("value") or "Set by the system",
           "success": s.get("value") or "Driver is off sick"}.get(sid, "")
    help_ = {"error": st.get("text") or "Give a reason so the team can see why.", "success": "Saved"}.get(sid, s.get("meta") or "Shown to the team with the change.")
    cls = {"focus": " bpx-focus", "error": " bpx-err", "disabled": " bpx-off", "success": " bpx-ok"}.get(sid, "")
    dis = " disabled" if sid == "disabled" else ""
    ph = s.get("placeholder") or "Type a short reason"
    icon = x.ic("warn", 14) if sid == "error" else (x.ic("ok", 14) if sid == "success" else "")
    return (f'<div class="bpx-form"><label class="bpx-field{cls}"><span class="bpx-lbl">{esc(lab)}</span>'
            f'<input class="bpx-input" value="{esc(val)}" placeholder="{esc(ph)}"{dis}>'
            f'<span class="bpx-help">{icon}{esc(help_)}</span></label></div>')


def k_menu(c, st, x: Ctx):
    s = S(c)
    rows = items(c, [{"title": "Open", "meta": "See the full record", "icon": "doc"}, {"title": "Reassign", "meta": "Give it to someone else", "icon": "user"},
                     {"title": "Undo", "meta": "Take the last change back", "icon": "undo"}], 5)
    b = "".join(f'<button type="button" class="mi">{x.ic(r.get("icon") or "doc")}<span>{esc(r.get("title"))}<small>{esc(r.get("meta"))}</small></span></button>' for r in rows)
    return f'<div class="menu" role="menu" style="position:static;min-width:0;width:100%"><div class="mh">{esc(s.get("title") or "Actions")}</div><div class="sep"></div>{b}</div>'


def k_integration(c, st, x: Ctx):
    s = S(c)
    sid = st["id"]
    ch = {"ok": ("good", "Sent"), "waiting": ("acc", "Queued"), "failed": ("bad", "Failed, retrying")}.get(sid, ("", "Not yet"))
    meta = st.get("text") or {"ok": s.get("meta") or "Sent in last night's batch", "waiting": "Queued for tonight's batch",
                              "failed": "The other system did not answer; retried automatically"}.get(sid, "")
    return (f'<section class="card int"><div class="int-row">{x.ic(s.get("icon") or "link")}<div><b>{esc(s.get("title") or "Other system")}</b>'
            f'<small>{esc(meta)}</small></div><span class="chip {ch[0]}">{esc(ch[1])}</span></div></section>')


def k_photo(c, st, x: Ctx):
    s = S(c)
    if st["id"] == "capture":
        return (f'<div class="cam" style="max-width:22rem"><img src="{_photo_uri()}" alt="Camera view"><span class="vf"></span>'
                f'<span class="stamp">{esc(s.get("time") or "11:05")}, on site</span></div>')
    return (f'<div class="pod" style="max-width:26rem"><img src="{_photo_uri()}" alt="Proof photo"><div><b>{x.ic("ok", 16)}{esc(st.get("text") or "Captured at 11:05")}</b>'
            f'<small>{esc(s.get("meta") or "Stored with the record")}</small></div></div>')


def k_chart(c, st, x: Ctx):
    """Bars (each item's "bar", for example jobs) under a line (each item's "value", for example a rate)."""
    s = S(c)
    rows = items(c, [{"title": "Mon", "value": 92, "bar": 38}, {"title": "Tue", "value": 88, "bar": 41}, {"title": "Wed", "value": 95, "bar": 36},
                     {"title": "Thu", "value": 90, "bar": 44}, {"title": "Fri", "value": 97, "bar": 40}], 7)
    vals = [float(r.get("value") or 0) for r in rows]
    bars = [float(r.get("bar") or 0) for r in rows]
    W, H, top, base = 340, 170, 26, 138
    lo, hi = min(vals), max(vals)
    lo, hi = lo - max(2.0, (hi - lo) * 0.6), hi + max(1.0, (hi - lo) * 0.25)
    bmax = max(bars + [1])
    bw = (W - 20) / max(1, len(rows))
    sel = len(rows) - 1 if st["id"] == "selected" else -1
    g, pts, labels = [], [], []
    for i, r in enumerate(rows):
        cx = 10 + bw * i + bw / 2
        bh = (base - top - 30) * bars[i] / bmax if bars[i] else 0
        ly = base - (base - top) * (vals[i] - lo) / max(0.001, hi - lo)
        on = " on" if i == sel else ""
        bar = (f'<rect x="{cx - bw * .22:.1f}" y="{base - bh:.1f}" width="{bw * .44:.1f}" height="{bh:.1f}" rx="3" '
               f'fill="var(--accent-soft)" stroke="var(--accent-line)"/>') if bh else ""
        g.append(f'<g class="day{on}"><rect class="hit" x="{cx - bw / 2 + 3:.1f}" y="6" width="{bw - 6:.1f}" height="{H - 12}" rx="6"/>{bar}</g>')
        pts.append((cx, ly))
        strong = ' class="lbl-strong"' if i == sel else ""
        labels.append(f'<text x="{cx:.1f}" y="{H - 10}" text-anchor="middle"{strong}>{esc(r.get("title"))}</text>')
    line = '<polyline class="rate-line" points="' + " ".join(f"{a:.1f},{b:.1f}" for a, b in pts) + '"/>'
    dots = "".join(f'<circle class="rate-dot" cx="{a:.1f}" cy="{b:.1f}" r="3.5"/>' for a, b in pts)
    unit = s.get("unit") or ""
    lab = "".join(f'<text class="rate-lbl" x="{a:.1f}" y="{b - 9:.1f}" text-anchor="middle">{vals[i]:g}{esc(unit)}</text>'
                  for i, (a, b) in enumerate(pts))
    read = ""
    if sel >= 0:
        r = rows[sel]
        extra = f'<span>{bars[sel]:g} {esc(s.get("barLabel") or "items")}</span>' if bars[sel] else ""
        read = (f'<div class="readout"><b>{esc(r.get("title"))}</b><span>{vals[sel]:g}{esc(unit)} {esc(s.get("valueLabel") or "")}</span>'
                f'{extra}</div>')
    title = sv(c, st, "title", "This week")
    return (f'<section class="card chart"><div class="card-h"><h3>{esc(title)}</h3></div><div class="card-b">'
            f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(title)}">{"".join(g)}{line}{dots}{lab}{"".join(labels)}</svg>{read}</div></section>')


def k_custom(c, st, x: Ctx):
    return ""


KINDS = {
    "appShell": (k_app_shell, ["desktop", "compact", "phone"], "stage"),
    "roleSwitcher": (k_role_switcher, ["default", "switched", "menu"], "md"),
    "roleLens": (k_role_lens, ["default", "limited"], "lg"),
    "button": (k_button, ["primary", "secondary", "ghost", "danger", "small", "large", "disabled", "loading"], "xs"),
    "statusChip": (k_status_chip, ["good", "warn", "bad", "info", "accent", "neutral", "phase", "ai"], "xs"),
    "card": (k_card, ["default", "actions", "empty", "loading"], "md"),
    "list": (k_list, ["default", "selected", "empty", "loading"], "md"),
    "table": (k_table, ["default", "flagged", "empty"], "md"),
    "recordCard": (k_record_card, ["default", "selected", "dragging", "flagged"], "sm"),
    "schedule": (k_schedule, ["default", "canTake", "overLimit", "cannotTake", "refused"], "stage"),
    "scheduleBlock": (k_schedule_block, ["assigned", "inProgress", "done", "pending", "flagged", "clash", "risk"], "sm"),
    "notice": (k_notice, ["error", "info", "choices"], "lg"),
    "toast": (k_toast, ["success", "undo", "error"], "sm"),
    "dialog": (k_dialog, ["confirm", "danger"], "lg"),
    "emptyState": (k_empty, ["empty", "noResults", "firstUse"], "md"),
    "kpiTile": (k_kpi, ["default", "good", "warn"], "sm"),
    "barList": (k_bar_list, ["default", "empty"], "md"),
    "meter": (k_meter, ["ok", "warn", "over"], "sm"),
    "progressRing": (k_ring, ["start", "partial", "complete"], "md"),
    "timeline": (k_timeline, ["inProgress", "complete", "exception"], "md"),
    "stepList": (k_step_list, ["default", "complete"], "md"),
    "mobileTaskCard": (k_mobile_task, ["next", "default", "done"], "md"),
    "segmented": (k_segmented, ["first", "second"], "sm"),
    "commandPalette": (k_palette, ["results", "empty"], "lg"),
    "aiPreview": (k_ai, ["chip", "phase", "panel"], "md"),
    "form": (k_form, ["default", "focus", "error", "disabled", "success"], "sm"),
    "menu": (k_menu, ["default"], "sm"),
    "integrationStatus": (k_integration, ["ok", "waiting", "failed"], "md"),
    "photoCapture": (k_photo, ["capture", "captured"], "md"),
    "chart": (k_chart, ["default", "selected"], "md"),
    "custom": (k_custom, [], "md"),
}
# a stage is a fixed design width (rem) scaled to fit its tile, so container queries see that width
STAGE_REM = {"appShell": {"desktop": 90, "compact": 76, "phone": 25}, "schedule": {"default": 62}}
CATEGORIES = ["navigation", "data", "status", "input", "feedback", "overlay", "chart", "ai", "layout"]
KIND_CATEGORY = {
    "appShell": "navigation", "roleSwitcher": "navigation", "roleLens": "navigation", "segmented": "navigation",
    "commandPalette": "navigation", "menu": "navigation", "button": "input", "form": "input", "photoCapture": "input",
    "statusChip": "status", "meter": "status", "progressRing": "status", "scheduleBlock": "status", "integrationStatus": "status",
    "card": "data", "list": "data", "table": "data", "recordCard": "data", "schedule": "data", "timeline": "data",
    "stepList": "data", "mobileTaskCard": "data", "notice": "feedback", "toast": "feedback", "emptyState": "feedback",
    "dialog": "overlay", "kpiTile": "chart", "barList": "chart", "chart": "chart", "aiPreview": "ai", "custom": "layout",
}

_UNSAFE = re.compile(r"<\s*(script|iframe|object|embed|link|meta|style|base|form)\b|\son\w+\s*=|javascript:|"
                     r"""(?:src|href|action|poster)\s*=\s*["']?\s*(?:https?:)?//""", re.I)


def unsafe_markup(markup: str) -> str | None:
    """Preview markup is data, not code: no scripts, handlers, frames or network references."""
    m = _UNSAFE.search(markup or "")
    return m.group(0) if m else None


def humanise(sid: str) -> str:
    """canTake -> Can take; a state with no label still reads as words."""
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(sid or "")).replace("_", " ").replace("-", " ").strip().lower()
    return words[:1].upper() + words[1:]


def norm_states(comp: dict) -> list[dict]:
    out = []
    for s in comp.get("states") or []:
        if isinstance(s, str):
            out.append({"id": s, "label": humanise(s)})
        elif isinstance(s, dict) and s.get("id"):
            out.append({**s, "label": s.get("label") or humanise(s["id"])})
    return out


def render_state(comp: dict, st: dict, ctx: Ctx) -> tuple[str, str]:
    """(markup, how) where how is 'preview' | 'kind' | 'missing'."""
    prev = comp.get("preview") if isinstance(comp.get("preview"), dict) else {}
    if st["id"] in prev and isinstance(prev[st["id"]], str) and prev[st["id"]].strip():
        if unsafe_markup(prev[st["id"]]):
            return "", "unsafe"
        return prev[st["id"]], "preview"
    kind = comp.get("kind") or "custom"
    k = KINDS.get(kind)
    if not k or kind == "custom":
        return "", "missing"
    if st["id"] not in k[1] and not (kind == "statusChip"):
        return "", "missing"
    try:
        return k[0](comp, st, ctx), "kind"
    except Exception as e:  # a bad sample never breaks the page; the check reports it
        return "", f"error: {e}"


def classes_in(markup: str) -> set[str]:
    out: set[str] = set()
    for m in _CLASS_ATTR.finditer(markup or ""):
        out |= {c for c in m.group(2).split() if c}
    return out


def tile_size(comp: dict) -> str:
    return (KINDS.get(comp.get("kind") or "custom") or (None, None, "md"))[2]


def stage_rem(comp: dict, sid: str) -> float | None:
    v = STAGE_REM.get(comp.get("kind") or "")
    if isinstance(v, dict):
        return v.get(sid)
    if isinstance(v, (int, float)):
        return v
    st = comp.get("stage")
    return float(st) if isinstance(st, (int, float)) else None


def drift(components: list, ctx: Ctx, css_classes: set) -> dict:
    """Every class the gallery uses against the prototype's CSS."""
    used, per, supplements, problems = set(), {}, set(), []
    for comp in components:
        for st in norm_states(comp):
            mk, how = render_state(comp, st, ctx)
            if how in ("missing",) or how.startswith("error") or how == "unsafe":
                problems.append((comp.get("id"), st["id"], how))
                continue
            cl = classes_in(mk)
            used |= cl
            sup = {c for c in cl if c.startswith("bpx-")}
            supplements |= sup
            miss = sorted(c for c in cl - sup if c not in css_classes)
            if miss:
                per.setdefault(comp.get("id"), set()).update(miss)
    return {"used": used, "missing": {k: sorted(v) for k, v in per.items()}, "supplements": sorted(supplements),
            "problems": problems}
