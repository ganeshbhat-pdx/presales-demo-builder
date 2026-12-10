"""SVG diagrams for the Solution Blueprint: the architecture picture and the data model.

Each comes in two shapes: wide (desktop and large tablets) and tall (phones), so text stays
readable at every width; the page shows one or the other with a media query. Pure functions of
blueprint.json (plus reqs.json screens), no browser needed. Colours are PhoenixDX internal.
"""
from __future__ import annotations

import html as _h
import math
import re

NAVY, NAVY2, NAVY3, SLATE = "#051327", "#0B2142", "#14305A", "#3F4F67"
SKY, SKY2, LINE, MUTED, RED = "#EAF0F8", "#D3DEEE", "#CBD4E1", "#55647B", "#D81F26"
APP_COLOURS = ["#0B2142", "#1F4E79", "#3F4F67", "#24566B", "#4A3F6B", "#5A4A2F"]
FONT = "Arial,Helvetica,sans-serif"


def esc(s) -> str:
    return _h.escape("" if s is None else str(s), quote=True)


def tw(text: str, size: float, bold: bool = False) -> float:
    """Approximate text width in Arial."""
    w = 0.0
    for ch in str(text):
        if ch in "il.,:;'|!":
            w += 0.28
        elif ch in "fjrt() ":
            w += 0.36
        elif ch.isupper() or ch in "mwMW@%":
            w += 0.72 if ch in "mwMW@%" else 0.66
        else:
            w += 0.54
    return w * size * (1.06 if bold else 1.0)


def fit(text: str, size: float, width: float, bold: bool = False) -> str:
    t = str(text or "")
    if tw(t, size, bold) <= width:
        return t
    while t and tw(t + "...", size, bold) > width:
        t = t[:-1]
    return t.rstrip() + "..."


def wrap(text: str, size: float, width: float, bold: bool = False, max_lines: int = 3) -> list[str]:
    words, lines, cur = str(text or "").split(), [], ""
    for w in words:
        nxt = (cur + " " + w).strip()
        if tw(nxt, size, bold) <= width or not cur:
            cur = nxt
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = fit(lines[-1] + " ...", size, width, bold)
    return lines


def initials(name: str) -> str:
    parts = [p for p in re.split(r"\s+", str(name or "").strip()) if p]
    return ("".join(p[0] for p in parts[:2]) or "?").upper()


def _defs(uid: str) -> str:
    return (f'<defs><marker id="{uid}-a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M0 0L10 5L0 10z" fill="{SLATE}"/></marker>'
            f'<marker id="{uid}-d" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6"><circle cx="5" cy="5" r="4" fill="{SLATE}"/></marker>'
            f'<filter id="{uid}-s" x="-10%" y="-10%" width="120%" height="140%"><feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#051327" flood-opacity=".10"/></filter></defs>')


def _pills(items: list[str], x0: float, y0: float, width: float, size: float, fill: str, ink: str, stroke: str = "none",
           dash: str = "") -> tuple[str, float]:
    """Pills that wrap inside width; returns (svg, height used)."""
    out, x, y, h, gap = [], x0, y0, size + 12, 6
    for t in items:
        label = fit(t, size, width - 18)
        w = tw(label, size) + 18
        if x + w > x0 + width and x > x0:
            x = x0
            y += h + gap
        da = f' stroke-dasharray="{dash}"' if dash else ""
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="{h / 2}" fill="{fill}" stroke="{stroke}"{da}/>'
                   f'<text x="{x + w / 2:.1f}" y="{y + h / 2 + size * .36:.1f}" font-size="{size}" fill="{ink}" text-anchor="middle">{esc(label)}</text>')
        x += w + gap
    return "".join(out), (y - y0 + h) if items else 0


def _app_kind(a: dict) -> str:
    return {"web": "Web app", "mobile": "Mobile app", "service": "Service app", "agent": "AI agent app",
            "portal": "Web portal", "pwa": "Progressive web app"}.get(str(a.get("kind") or "web").lower(), str(a.get("kind") or "App"))


def _role_apps(bp: dict, reqs: dict) -> dict:
    """role id -> app ids it uses (from the screens each role sees and the screens each app holds)."""
    screen_roles = {s.get("id"): set(s.get("roles") or []) for s in (reqs.get("screens") or [])}
    out: dict = {}
    for a in bp.get("architecture", {}).get("apps", []):
        for scr in a.get("screens") or []:
            for r in screen_roles.get(scr, set()):
                out.setdefault(r, [])
                if a.get("id") not in out[r]:
                    out[r].append(a.get("id"))
    return out


def _arrow_attrs(direction: str, uid: str, app_left: bool) -> str:
    """Line from app (start) to system (end)."""
    d = (direction or "").lower()
    if d == "both":
        return f'marker-start="url(#{uid}-a)" marker-end="url(#{uid}-a)"'
    if d == "in":
        return f'marker-start="url(#{uid}-a)"'
    return f'marker-end="url(#{uid}-a)"'


def architecture_svg(bp: dict, reqs: dict, tall: bool = False, uid: str = "ar") -> str:
    arch = bp.get("architecture") or {}
    apps = arch.get("apps") or []
    libs = arch.get("libraries") or []
    ents = arch.get("entities") or []
    ints = arch.get("integrations") or []
    roles_req = {r.get("id"): r for r in (reqs.get("roles") or [])}
    roles = [r for r in (arch.get("roles") or [])]
    titles = {s.get("id"): s.get("title") or s.get("id") for s in (reqs.get("screens") or [])}
    colour = {a.get("id"): APP_COLOURS[i % len(APP_COLOURS)] for i, a in enumerate(apps)}
    owned = {a.get("id"): [e.get("name") for e in ents if e.get("owner") in (a.get("id"), a.get("name"))] for a in apps}
    role_apps = _role_apps(bp, reqs)
    if tall:
        return _arch_tall(apps, libs, ints, roles, roles_req, titles, colour, owned, uid)

    W = 1200
    RX, RW = 16, 196
    AX, AW = 312, 520
    SX, SW = 948, 236
    parts = []
    # apps
    y = 64
    boxes = {}
    for a in apps:
        inner = AW - 40
        scr_svg, sh = _pills([titles.get(s, s) for s in (a.get("screens") or [])], AX + 20, 0, inner, 12.5, SKY, NAVY)
        ent_svg, eh = _pills(owned.get(a.get("id")) or [], AX + 20, 0, inner, 12.5, "#FFFFFF", NAVY3, SKY2)
        purpose = wrap(a.get("purpose") or "", 13, inner, max_lines=2)
        h = 58 + 18 * len(purpose) + (26 + sh if sh else 0) + (26 + eh if eh else 0) + 14
        boxes[a.get("id")] = (AX, y, AW, h)
        col = colour[a.get("id")]
        parts.append(f'<g filter="url(#{uid}-s)"><rect x="{AX}" y="{y}" width="{AW}" height="{h}" rx="14" fill="#FFFFFF" stroke="{LINE}"/></g>'
                     f'<path d="M{AX} {y + 14}a14 14 0 0 1 14-14h{AW - 28}a14 14 0 0 1 14 14v30h-{AW}z" fill="{col}"/>'
                     f'<text x="{AX + 20}" y="{y + 29}" font-size="17" font-weight="700" fill="#FFFFFF">{esc(fit(a.get("name"), 17, AW - 170, True))}</text>'
                     f'<rect x="{AX + AW - 132}" y="{y + 12}" width="116" height="22" rx="11" fill="rgba(255,255,255,.16)"/>'
                     f'<text x="{AX + AW - 74}" y="{y + 27}" font-size="11.5" font-weight="700" fill="#FFFFFF" text-anchor="middle" letter-spacing=".4">{esc(_app_kind(a).upper())}</text>')
        ty = y + 64
        for ln in purpose:
            parts.append(f'<text x="{AX + 20}" y="{ty}" font-size="13" fill="{SLATE}">{esc(ln)}</text>')
            ty += 18
        if sh:
            parts.append(f'<text x="{AX + 20}" y="{ty + 8}" font-size="10.5" font-weight="700" fill="{MUTED}" letter-spacing="1">SCREENS</text>')
            parts.append(f'<g transform="translate(0 {ty + 16})">{scr_svg}</g>')
            ty += 26 + sh
        if eh:
            parts.append(f'<text x="{AX + 20}" y="{ty + 8}" font-size="10.5" font-weight="700" fill="{MUTED}" letter-spacing="1">DATA IT OWNS</text>')
            parts.append(f'<g transform="translate(0 {ty + 16})">{ent_svg}</g>')
        y += h + 26
    apps_bottom = y - 26 if apps else 64
    # libraries under the apps
    ly = apps_bottom + 54
    if libs:
        n = len(libs)
        per = max(1, min(n, 2))
        lw = (AW - (per - 1) * 16) / per
        names = {a.get("id"): a.get("name") for a in apps}
        boxes_l = []
        for l in libs:
            lines = wrap(l.get("purpose") or "", 12, lw - 28, max_lines=3)
            used = ", ".join(names.get(u, u) for u in l.get("usedBy") or [])
            ul = wrap(("Used by " + used) if used else "", 11, lw - 44, True, max_lines=2) if used else []
            boxes_l.append((l, lines, ul, 40 + 16 * len(lines) + (6 + 14 * len(ul) if ul else 0) + 10))
        rows = [boxes_l[i:i + per] for i in range(0, n, per)]
        cy = ly
        for row in rows:
            rh_ = max(x[3] for x in row)
            for k, (l, lines, ul, _h) in enumerate(row):
                cx = AX + k * (lw + 16)
                parts.append(f'<rect x="{cx}" y="{cy}" width="{lw}" height="{rh_}" rx="12" fill="{SKY}" stroke="{SLATE}" stroke-dasharray="5 4"/>'
                             f'<text x="{cx + 14}" y="{cy + 24}" font-size="14" font-weight="700" fill="{NAVY}">{esc(fit(l.get("name"), 14, lw - 100, True))}</text>'
                             f'<text x="{cx + lw - 14}" y="{cy + 23}" font-size="10.5" font-weight="700" fill="{SLATE}" text-anchor="end" letter-spacing=".8">LIBRARY</text>'
                             + "".join(f'<text x="{cx + 14}" y="{cy + 44 + i * 16}" font-size="12" fill="{SLATE}">{esc(t_)}</text>' for i, t_ in enumerate(lines))
                             + "".join(f'<text x="{cx + 14}" y="{cy + 50 + len(lines) * 16 + i * 14}" font-size="11" font-weight="700" fill="{MUTED}">{esc(t_)}</text>' for i, t_ in enumerate(ul)))
                x1 = cx + lw - 44
                parts.append(f'<path d="M{x1:.1f} {cy}L{x1:.1f} {apps_bottom + 6}" stroke="{SLATE}" stroke-width="1.4" stroke-dasharray="4 4" fill="none" opacity=".6"/>')
            cy += rh_ + 12
        bottom = cy
        parts.insert(0, f'<text x="{AX}" y="{ly - 14}" font-size="11" font-weight="700" fill="{MUTED}" letter-spacing="1.2">SHARED LIBRARIES</text>')
    else:
        bottom = apps_bottom + 20
    # roles on the left, centred on the apps
    rh, rg = 58, 14
    total = len(roles) * rh + max(0, len(roles) - 1) * rg
    ry = max(64, 64 + (apps_bottom - 64 - total) / 2)
    for r in roles:
        rid = r.get("id")
        name = (roles_req.get(rid) or {}).get("name") or r.get("name") or rid
        can = r.get("can") or []
        parts.append(f'<g filter="url(#{uid}-s)"><rect x="{RX}" y="{ry}" width="{RW}" height="{rh}" rx="29" fill="#FFFFFF" stroke="{LINE}"/></g>'
                     f'<circle cx="{RX + 29}" cy="{ry + 29}" r="19" fill="{NAVY}"/>'
                     f'<text x="{RX + 29}" y="{ry + 33.5}" font-size="12.5" font-weight="700" fill="#FFFFFF" text-anchor="middle">{esc(initials(name))}</text>'
                     f'<text x="{RX + 56}" y="{ry + 26}" font-size="14" font-weight="700" fill="{NAVY}">{esc(fit(name, 14, RW - 66, True))}</text>'
                     f'<text x="{RX + 56}" y="{ry + 43}" font-size="11.5" fill="{MUTED}">{len(can)} permission{"s" if len(can) != 1 else ""}</text>')
        for k, app_id in enumerate(role_apps.get(rid, [])):
            if app_id in boxes:
                bx, by, bw, bh = boxes[app_id]
                y1 = ry + rh / 2
                y2 = by + min(bh - 20, 30 + 12 * (roles.index(r) % 4))
                parts.append(f'<path d="M{RX + RW} {y1:.1f}C{RX + RW + 60} {y1:.1f} {AX - 60} {y2:.1f} {AX - 2} {y2:.1f}" fill="none" stroke="{SLATE}" '
                             f'stroke-width="1.6" opacity=".55" marker-end="url(#{uid}-a)"/>')
        ry += rh + rg
    # their systems on the right, each level with the app it talks to
    sh_, sg = 76, 18
    sys_y = 64
    by_app = sorted(ints, key=lambda i: list(boxes).index(i.get("app")) if i.get("app") in boxes else 0)
    for it in by_app:
        app_id = it.get("app") if it.get("app") in boxes else (apps[0].get("id") if apps else None)
        name = it.get("system") or it.get("id")
        sub = " | ".join(x for x in [it.get("pattern"), it.get("frequency")] if x)
        if app_id in boxes:
            sys_y = max(sys_y, boxes[app_id][1] + 8)
        parts.append(f'<g filter="url(#{uid}-s)"><rect x="{SX}" y="{sys_y}" width="{SW}" height="{sh_}" rx="12" fill="{NAVY}"/></g>'
                     f'<text x="{SX + 16}" y="{sys_y + 26}" font-size="11" font-weight="700" fill="#9FB0C8" letter-spacing="1">{esc(it.get("id"))}</text>'
                     f'<text x="{SX + 16}" y="{sys_y + 46}" font-size="15" font-weight="700" fill="#FFFFFF">{esc(fit(name, 15, SW - 32, True))}</text>'
                     f'<text x="{SX + 16}" y="{sys_y + 64}" font-size="11.5" fill="#C7D2E3">{esc(fit(sub, 11.5, SW - 32))}</text>')
        if app_id in boxes:
            bx, by, bw, bh = boxes[app_id]
            y2 = sys_y + sh_ / 2
            y1 = min(max(y2, by + 22), by + bh - 22)
            parts.append(f'<path d="M{AX + AW + 2} {y1:.1f}C{AX + AW + 52} {y1:.1f} {SX - 52} {y2:.1f} {SX - 4} {y2:.1f}" fill="none" stroke="{SLATE}" '
                         f'stroke-width="1.8" {_arrow_attrs(it.get("direction"), uid, True)}/>')
            lbl = {"in": "into the app", "out": "out to them", "both": "both ways"}.get(str(it.get("direction")).lower(), "")
            if lbl:
                w = tw(lbl, 11) + 16
                mx, my = (AX + AW + SX) / 2, (y1 + y2) / 2 - 15
                parts.append(f'<rect x="{mx - w / 2:.1f}" y="{my - 11:.1f}" width="{w:.1f}" height="21" rx="10.5" fill="#FFFFFF" stroke="{LINE}"/>'
                             f'<text x="{mx:.1f}" y="{my + 3.5:.1f}" font-size="11" fill="{SLATE}" text-anchor="middle">{esc(lbl)}</text>')
        sys_y += sh_ + sg
    H = max(bottom, sys_y, ry) + 16
    heads = (f'<text x="{RX}" y="34" font-size="12" font-weight="700" fill="{MUTED}" letter-spacing="1.4">PEOPLE</text>'
             f'<text x="{AX}" y="34" font-size="12" font-weight="700" fill="{MUTED}" letter-spacing="1.4">WHAT WE BUILD</text>'
             f'<text x="{SX}" y="34" font-size="12" font-weight="700" fill="{MUTED}" letter-spacing="1.4">THEIR SYSTEMS</text>')
    return (f'<svg class="bp-svg" viewBox="0 0 {W} {H:.0f}" xmlns="http://www.w3.org/2000/svg" role="img" font-family="{FONT}" '
            f'aria-label="Architecture: {len(roles)} roles use {len(apps)} apps with {len(libs)} libraries and {len(ints)} integrations">'
            f'{_defs(uid)}{heads}{"".join(parts)}</svg>')


def _arch_tall(apps, libs, ints, roles, roles_req, titles, colour, owned, uid) -> str:
    W, X, IW = 380, 8, 364
    parts = [f'<text x="{X}" y="26" font-size="13" font-weight="700" fill="{MUTED}" letter-spacing="1.4">PEOPLE</text>']
    y = 40
    col_w = (IW - 10) / 2
    for i, r in enumerate(roles):
        name = (roles_req.get(r.get("id")) or {}).get("name") or r.get("id")
        cx = X + (i % 2) * (col_w + 10)
        cy = y + (i // 2) * 54
        parts.append(f'<rect x="{cx}" y="{cy}" width="{col_w}" height="44" rx="22" fill="#FFFFFF" stroke="{LINE}"/>'
                     f'<circle cx="{cx + 22}" cy="{cy + 22}" r="15" fill="{NAVY}"/>'
                     f'<text x="{cx + 22}" y="{cy + 27}" font-size="12" font-weight="700" fill="#FFFFFF" text-anchor="middle">{esc(initials(name))}</text>'
                     f'<text x="{cx + 44}" y="{cy + 27}" font-size="14.5" font-weight="700" fill="{NAVY}">{esc(fit(name, 14.5, col_w - 52, True))}</text>')
    y += math.ceil(len(roles) / 2) * 54 + 6
    parts.append(f'<path d="M{W / 2} {y}v26" stroke="{SLATE}" stroke-width="2" marker-end="url(#{uid}-a)"/>')
    y += 40
    parts.append(f'<text x="{X}" y="{y}" font-size="13" font-weight="700" fill="{MUTED}" letter-spacing="1.4">WHAT WE BUILD</text>')
    y += 12
    for a in apps:
        scr_svg, sh = _pills([titles.get(s, s) for s in (a.get("screens") or [])], X + 16, 0, IW - 32, 13.5, SKY, NAVY)
        ent_svg, eh = _pills(owned.get(a.get("id")) or [], X + 16, 0, IW - 32, 13.5, "#FFFFFF", NAVY3, SKY2)
        purpose = wrap(a.get("purpose") or "", 14, IW - 32, max_lines=3)
        h = 56 + 20 * len(purpose) + (26 + sh if sh else 0) + (26 + eh if eh else 0) + 12
        col = colour[a.get("id")]
        parts.append(f'<rect x="{X}" y="{y}" width="{IW}" height="{h}" rx="14" fill="#FFFFFF" stroke="{LINE}"/>'
                     f'<path d="M{X} {y + 14}a14 14 0 0 1 14-14h{IW - 28}a14 14 0 0 1 14 14v30h-{IW}z" fill="{col}"/>'
                     f'<text x="{X + 16}" y="{y + 29}" font-size="17" font-weight="700" fill="#FFFFFF">{esc(fit(a.get("name"), 17, IW - 140, True))}</text>'
                     f'<text x="{X + IW - 16}" y="{y + 28}" font-size="11.5" font-weight="700" fill="#FFFFFF" text-anchor="end">{esc(_app_kind(a).upper())}</text>')
        ty = y + 64
        for ln in purpose:
            parts.append(f'<text x="{X + 16}" y="{ty}" font-size="14" fill="{SLATE}">{esc(ln)}</text>')
            ty += 20
        if sh:
            parts.append(f'<text x="{X + 16}" y="{ty + 8}" font-size="11" font-weight="700" fill="{MUTED}" letter-spacing="1">SCREENS</text><g transform="translate(0 {ty + 16})">{scr_svg}</g>')
            ty += 26 + sh
        if eh:
            parts.append(f'<text x="{X + 16}" y="{ty + 8}" font-size="11" font-weight="700" fill="{MUTED}" letter-spacing="1">DATA IT OWNS</text><g transform="translate(0 {ty + 16})">{ent_svg}</g>')
        y += h + 14
    for l in libs:
        lines = wrap(l.get("purpose") or "", 13, IW - 32, max_lines=2)
        h = 40 + 18 * len(lines)
        parts.append(f'<rect x="{X}" y="{y}" width="{IW}" height="{h}" rx="12" fill="{SKY}" stroke="{SLATE}" stroke-dasharray="5 4"/>'
                     f'<text x="{X + 16}" y="{y + 24}" font-size="15" font-weight="700" fill="{NAVY}">{esc(fit(l.get("name"), 15, IW - 120, True))}</text>'
                     f'<text x="{X + IW - 16}" y="{y + 23}" font-size="11" font-weight="700" fill="{SLATE}" text-anchor="end">LIBRARY</text>'
                     + "".join(f'<text x="{X + 16}" y="{y + 44 + k * 18}" font-size="13" fill="{SLATE}">{esc(t)}</text>' for k, t in enumerate(lines)))
        y += h + 12
    if ints:
        parts.append(f'<path d="M{W / 2} {y}v26" stroke="{SLATE}" stroke-width="2" marker-start="url(#{uid}-a)" marker-end="url(#{uid}-a)"/>')
        y += 42
        parts.append(f'<text x="{X}" y="{y}" font-size="13" font-weight="700" fill="{MUTED}" letter-spacing="1.4">THEIR SYSTEMS</text>')
        y += 12
        app_names = {a.get("id"): a.get("name") for a in apps}
        for it in ints:
            arrow = {"in": "into", "out": "from", "both": "both ways with"}.get(str(it.get("direction")).lower(), "with")
            line2 = f'{it.get("pattern") or ""}{", " if it.get("pattern") and it.get("frequency") else ""}{it.get("frequency") or ""}'
            who = app_names.get(it.get("app")) or (apps[0].get("name") if apps else "")
            line3 = f'Data {arrow} {who}' if arrow != "both ways with" else f'Both ways with {who}'
            parts.append(f'<rect x="{X}" y="{y}" width="{IW}" height="84" rx="12" fill="{NAVY}"/>'
                         f'<text x="{X + 16}" y="{y + 24}" font-size="11.5" font-weight="700" fill="#9FB0C8" letter-spacing="1">{esc(it.get("id"))}</text>'
                         f'<text x="{X + 16}" y="{y + 45}" font-size="16" font-weight="700" fill="#FFFFFF">{esc(fit(it.get("system"), 16, IW - 32, True))}</text>'
                         f'<text x="{X + 16}" y="{y + 66}" font-size="13" fill="#C7D2E3">{esc(fit(line3 + ". " + line2, 13, IW - 32))}</text>')
            y += 96
    H = y + 6
    return (f'<svg class="bp-svg" viewBox="0 0 {W} {H:.0f}" xmlns="http://www.w3.org/2000/svg" role="img" font-family="{FONT}" '
            f'aria-label="Architecture, stacked for a narrow screen">{_defs(uid)}{"".join(parts)}</svg>')


# ------------------------------------------------------------------------------------------- data model
def _refs(ents: list) -> dict:
    """entity name -> [(field index, target name)] from key fields such as DriverId or Driver."""
    names = {e.get("name"): e for e in ents}
    low = {re.sub(r"\W", "", str(n)).lower(): n for n in names}
    out = {}
    for e in ents:
        rs = []
        for i, f in enumerate(e.get("keyFields") or []):
            fname = re.split(r"[\s(:]", str(f).strip())[0]
            base = re.sub(r"(_?id|Id|ID)$", "", fname)
            key = re.sub(r"\W", "", base).lower()
            if fname.lower() == "id" or not key:
                continue
            tgt = low.get(key)
            if tgt and tgt != e.get("name") and re.search(r"(id|Id|ID)$", fname):
                rs.append((i, tgt))
        for t in e.get("links") or []:
            if t in names and t not in [r[1] for r in rs]:
                rs.append((-1, t))
        out[e.get("name")] = rs
    return out


def _levels(ents: list, refs: dict) -> dict:
    lvl = {}

    def depth(n, seen=()):
        if n in lvl:
            return lvl[n]
        if n in seen:
            return 0
        rs = [t for _, t in refs.get(n, [])]
        d = 0 if not rs else 1 + max(depth(t, seen + (n,)) for t in rs)
        lvl[n] = d
        return d
    for e in ents:
        depth(e.get("name"))
    return lvl


def entity_svg(bp: dict, tall: bool = False, uid: str = "er") -> str:
    arch = bp.get("architecture") or {}
    ents = arch.get("entities") or []
    apps = arch.get("apps") or []
    colour = {}
    for i, a in enumerate(apps):
        colour[a.get("id")] = APP_COLOURS[i % len(APP_COLOURS)]
        colour[a.get("name")] = APP_COLOURS[i % len(APP_COLOURS)]
    app_name = {a.get("id"): a.get("name") for a in apps}
    refs = _refs(ents)
    if not ents:
        return ""
    rowh, headh = 24, 42
    if tall:
        W, X, BW = 360, 8, 262
        y, pos = 12, {}
        parts = []
        for e in ents:
            h = headh + rowh * max(1, len(e.get("keyFields") or [])) + 30
            pos[e.get("name")] = (X, y, BW, h)
            y += h + 22
        H = y
        lane = 0
        for e in ents:
            for fi, t in refs.get(e.get("name"), []):
                sx, sy, sw, sh = pos[e.get("name")]
                tx, ty, tw_, th = pos[t]
                y1 = sy + headh + rowh * (fi if fi >= 0 else 0) + rowh / 2
                y2 = ty + headh / 2
                off = X + BW + 14 + (lane % 5) * 15
                lane += 1
                parts.append(f'<path d="M{sx + sw} {y1:.1f}H{off}V{y2:.1f}H{tx + tw_ + 2}" fill="none" stroke="{SLATE}" stroke-width="1.6" '
                             f'stroke-linejoin="round" opacity=".7" marker-start="url(#{uid}-d)" marker-end="url(#{uid}-a)"/>')
        for e in ents:
            parts.append(_ent_box(e, pos[e.get("name")], colour, app_name, rowh, headh, 16, 14.5, uid))
        return (f'<svg class="bp-svg" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" font-family="{FONT}" '
                f'aria-label="Data model: {len(ents)} entities">{_defs(uid)}{"".join(parts)}</svg>')
    lvl = _levels(ents, refs)
    ncol = min(4, max(lvl.values()) + 1) if lvl else 1
    if ncol == 1 and len(ents) > 3:
        ncol = min(3, math.ceil(len(ents) / 3))
        order = sorted(ents, key=lambda e: (str(e.get("owner")), str(e.get("name"))))
        cols = [order[i::ncol] for i in range(ncol)]
    else:
        cols = [[] for _ in range(ncol)]
        for e in ents:
            cols[min(ncol - 1, lvl.get(e.get("name"), 0))].append(e)
        # keep columns balanced: move the extras of a tall column to the next one
        for i in range(ncol - 1):
            while len(cols[i]) > max(3, math.ceil(len(ents) / ncol) + 1):
                cols[i + 1].insert(0, cols[i].pop())
    BW, GAP, X0, Y0 = 250, 96, 16, 16
    W = X0 * 2 + ncol * BW + (ncol - 1) * GAP
    pos = {}
    heights = []
    for ci, col in enumerate(cols):
        y = Y0
        for e in col:
            h = headh + rowh * max(1, len(e.get("keyFields") or [])) + 30
            pos[e.get("name")] = (X0 + ci * (BW + GAP), y, BW, h)
            y += h + 28
        heights.append(y)
    H = max(heights + [80])
    parts = []
    k = 0
    for e in ents:
        for fi, t in refs.get(e.get("name"), []):
            sx, sy, sw, sh = pos[e.get("name")]
            tx, ty, tw_, th = pos[t]
            y1 = sy + headh + rowh * (fi if fi >= 0 else 0) + rowh / 2
            y2 = ty + headh / 2 + (k % 3) * 4
            k += 1
            if tx + tw_ < sx:          # target to the left
                x1, x2 = sx, tx + tw_ + 2
                d = f"M{x1} {y1:.1f}C{x1 - 46} {y1:.1f} {x2 + 46} {y2:.1f} {x2} {y2:.1f}"
            elif tx > sx + sw:         # target to the right
                x1, x2 = sx + sw, tx - 2
                d = f"M{x1} {y1:.1f}C{x1 + 46} {y1:.1f} {x2 - 46} {y2:.1f} {x2} {y2:.1f}"
            else:                      # same column: loop on the right
                x1 = sx + sw
                bulge = x1 + 30 + (k % 3) * 10
                d = f"M{x1} {y1:.1f}C{bulge} {y1:.1f} {bulge} {y2:.1f} {tx + tw_ + 2} {y2:.1f}"
            parts.append(f'<path d="{d}" fill="none" stroke="{SLATE}" stroke-width="1.6" opacity=".7" marker-start="url(#{uid}-d)" marker-end="url(#{uid}-a)"/>')
    for e in ents:
        parts.append(_ent_box(e, pos[e.get("name")], colour, app_name, rowh, headh, 15, 12.5, uid))
    return (f'<svg class="bp-svg" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" font-family="{FONT}" '
            f'aria-label="Data model: {len(ents)} entities">{_defs(uid)}{"".join(parts)}</svg>')


def _ent_box(e, box, colour, app_name, rowh, headh, fs_head, fs_row, uid="er") -> str:
    x, y, w, h = box
    col = colour.get(e.get("owner"), SLATE)
    owner = app_name.get(e.get("owner"), e.get("owner") or "")
    rows = []
    for i, f in enumerate(e.get("keyFields") or ["Id"]):
        ry = y + headh + i * rowh
        key = i == 0
        rows.append(f'<rect x="{x + 1}" y="{ry}" width="{w - 2}" height="{rowh}" fill="{SKY if i % 2 else "#FFFFFF"}"/>'
                    + f'<text x="{x + 14}" y="{ry + rowh / 2 + 4.5}" font-size="{fs_row}" fill="{NAVY}" font-weight="{700 if key else 400}">{esc(fit(f, fs_row, w - 28))}</text>')
    return (f'<g filter="url(#{uid}-s)"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#FFFFFF" stroke="{LINE}"/></g>'
            f'<path d="M{x} {y + 10}a10 10 0 0 1 10-10h{w - 20}a10 10 0 0 1 10 10v{headh - 10}h-{w}z" fill="{col}"/>'
            f'<text x="{x + 14}" y="{y + 27}" font-size="{fs_head}" font-weight="700" fill="#FFFFFF">{esc(fit(e.get("name"), fs_head, w - 28, True))}</text>'
            + "".join(rows)
            + f'<text x="{x + 14}" y="{y + h - 10}" font-size="11" fill="{MUTED}">Owned by {esc(fit(owner, 11, w - 90))}</text>')


# ------------------------------------------------------------------------------------------- agent design
AMBER, AMBER_T, AMBER_L = "#7A4A00", "#FFF2D4", "#D9A441"


def _agent_parts(a: dict) -> dict:
    """One agent from blueprint.json agentDesign, normalised for drawing (the shapes blueprintlib accepts)."""
    import blueprintlib as bl   # local import: blueprintlib loads gallery, which the other diagrams never need
    tools = [t for t in (bl.norm_tool(x) for x in bl.norm_list(a.get("tools"))) if t["name"]]
    data = [d for d in (bl.norm_data(x) for x in bl.norm_list(a.get("dataAccess"))) if d["what"]]
    checks = [c for c in (bl.norm_check(x) for x in bl.norm_list(a.get("humanCheckpoints"))) if c["when"]]
    return {"id": a.get("id"), "name": a.get("name") or a.get("id") or "Agent", "job": a.get("job") or "",
            "model": a.get("model") or "", "eval": bl.eval_text(a.get("evaluation")), "tools": tools, "data": data,
            "checks": checks, "handsTo": [h for h in bl.norm_list(a.get("handsTo")) if h]}


def _check_text(c: dict) -> str:
    return f"{c['who']}: {c['when']}" if c["who"] else c["when"]


def _data_pills(data: list, x0: float, width: float, size: float) -> tuple[str, float]:
    """Data an agent reads (sky) or changes (amber), wrapped inside width; returns (svg, height used)."""
    out, x, y, h, gap = [], x0, 0.0, size + 12, 6
    for d in data:
        change = "changes" in d["access"]
        label = fit(f"{'changes' if change else 'reads'} {d['what']}", size, width - 18)
        w = tw(label, size) + 18
        if x + w > x0 + width and x > x0:
            x, y = x0, y + h + gap
        fill, ink, stroke = (AMBER_T, AMBER, AMBER_L) if change else (SKY, NAVY, SKY2)
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="{h / 2}" fill="{fill}" stroke="{stroke}"/>'
                   f'<text x="{x + w / 2:.1f}" y="{y + h / 2 + size * .36:.1f}" font-size="{size}" fill="{ink}" '
                   f'text-anchor="middle">{esc(label)}</text>')
        x += w + gap
    return "".join(out), (y + h) if data else 0


def _person(cx: float, cy: float, r: float, colour: str) -> str:
    return (f'<circle cx="{cx:.1f}" cy="{cy - r * .38:.1f}" r="{r * .36:.1f}" fill="{colour}"/>'
            f'<path d="M{cx - r * .62:.1f} {cy + r * .62:.1f}a{r * .62:.1f} {r * .55:.1f} 0 0 1 {r * 1.24:.1f} 0z" fill="{colour}"/>')


def agent_svg(bp: dict, tall: bool = False, uid: str = "ag") -> str:
    """The agent design (DESIGN.md section 18): for each agent, where a person checks its work (left),
    what it does, its model and how we know it works (middle), and the tools it calls and the data it
    reads or changes (right). Hand-overs between agents are arrows. Empty string with no agents."""
    ad = bp.get("agentDesign") if isinstance(bp.get("agentDesign"), dict) else {}
    agents = [_agent_parts(a) for a in ad.get("agents") or [] if isinstance(a, dict)]
    if not agents:
        return ""
    if tall:
        return _agents_tall(agents, uid)
    W = 1200
    CX, CW = 16, 236
    AX, AW = 296, 560
    TX, TW = 904, 280
    parts, rows = [], {}
    y = 58
    for i, a in enumerate(agents):
        job = wrap(a["job"], 13.5, AW - 40, max_lines=3)
        model = wrap(a["model"], 12.5, AW - 40, max_lines=2)
        ev = wrap(a["eval"], 12.5, AW - 40, max_lines=2)
        h = 62 + 19 * len(job) + (24 + 17 * len(model) if model else 0) + (24 + 17 * len(ev) if ev else 0) + 10
        tool_svg, th = _pills([t["name"] for t in a["tools"]], TX + 14, 0, TW - 28, 12, NAVY3, "#FFFFFF")
        data_svg, dh = _data_pills(a["data"], TX + 14, TW - 28, 12)
        rh = 16 + 22 + (th or 16) + 16 + 22 + (dh or 16) + 14
        boxes = []
        for c in a["checks"]:
            lines = wrap(_check_text(c), 12, CW - 48, max_lines=3)
            boxes.append((lines, 20 + 16 * len(lines)))
        lh = (sum(b[1] for b in boxes) + 8 * (len(boxes) - 1)) if boxes else 40
        row_h = max(h, rh, lh)
        rows[a["id"] or f"#{i}"] = (y, h)
        # the agent card
        parts.append(f'<g filter="url(#{uid}-s)"><rect x="{AX}" y="{y}" width="{AW}" height="{h}" rx="14" fill="#FFFFFF" stroke="{LINE}"/></g>'
                     f'<path d="M{AX} {y + 14}a14 14 0 0 1 14-14h{AW - 28}a14 14 0 0 1 14 14v30h-{AW}z" fill="{NAVY2}"/>'
                     f'<text x="{AX + 20}" y="{y + 29}" font-size="17" font-weight="700" fill="#FFFFFF">{esc(fit(a["name"], 17, AW - 160, True))}</text>'
                     f'<rect x="{AX + AW - 118}" y="{y + 12}" width="102" height="22" rx="11" fill="rgba(255,255,255,.16)"/>'
                     f'<text x="{AX + AW - 67}" y="{y + 27}" font-size="11.5" font-weight="700" fill="#FFFFFF" text-anchor="middle" '
                     f'letter-spacing=".4">AI AGENT</text>')
        ty = y + 66
        for ln in job:
            parts.append(f'<text x="{AX + 20}" y="{ty}" font-size="13.5" fill="{SLATE}">{esc(ln)}</text>')
            ty += 19
        for label, lines in (("MODEL", model), ("HOW WE KNOW IT WORKS", ev)):
            if not lines:
                continue
            parts.append(f'<text x="{AX + 20}" y="{ty + 8}" font-size="10.5" font-weight="700" fill="{MUTED}" letter-spacing="1">{label}</text>')
            ty += 24
            for ln in lines:
                parts.append(f'<text x="{AX + 20}" y="{ty}" font-size="12.5" fill="{NAVY}">{esc(ln)}</text>')
                ty += 17
        # tools and data
        parts.append(f'<rect x="{TX}" y="{y}" width="{TW}" height="{rh}" rx="12" fill="#FFFFFF" stroke="{LINE}"/>'
                     f'<text x="{TX + 14}" y="{y + 24}" font-size="10.5" font-weight="700" fill="{MUTED}" letter-spacing="1">TOOLS IT CALLS</text>')
        ry = y + 32
        if th:
            parts.append(f'<g transform="translate(0 {ry})">{tool_svg}</g>')
        else:
            parts.append(f'<text x="{TX + 14}" y="{ry + 12}" font-size="12" fill="{MUTED}">None: it reads and answers</text>')
        ry += (th or 16) + 16
        parts.append(f'<text x="{TX + 14}" y="{ry + 8}" font-size="10.5" font-weight="700" fill="{MUTED}" letter-spacing="1">DATA IT SEES</text>')
        ry += 16
        if dh:
            parts.append(f'<g transform="translate(0 {ry})">{data_svg}</g>')
        else:
            parts.append(f'<text x="{TX + 14}" y="{ry + 12}" font-size="12" fill="{MUTED}">No business data</text>')
        parts.append(f'<path d="M{AX + AW + 2} {y + 22}H{TX - 4}" stroke="{SLATE}" stroke-width="1.8" fill="none" marker-end="url(#{uid}-a)"/>')
        # where a person checks
        by = y
        if boxes:
            for lines, bh in boxes:
                parts.append(f'<rect x="{CX}" y="{by}" width="{CW}" height="{bh}" rx="12" fill="{AMBER_T}" stroke="{AMBER_L}"/>'
                             + _person(CX + 20, by + bh / 2, 15, AMBER)
                             + "".join(f'<text x="{CX + 40}" y="{by + 22 + k * 16}" font-size="12" fill="{AMBER}">{esc(t_)}</text>'
                                       for k, t_ in enumerate(lines)))
                y1 = by + bh / 2
                y2 = min(max(y1, y + 22), y + h - 18)
                parts.append(f'<path d="M{CX + CW + 2} {y1:.1f}C{CX + CW + 26} {y1:.1f} {AX - 26} {y2:.1f} {AX - 2} {y2:.1f}" fill="none" '
                             f'stroke="{AMBER_L}" stroke-width="1.8" stroke-dasharray="5 4" marker-start="url(#{uid}-d)"/>')
                by += bh + 8
        else:
            parts.append(f'<rect x="{CX}" y="{by}" width="{CW}" height="40" rx="12" fill="#FFFFFF" stroke="{SKY2}" stroke-dasharray="5 4"/>'
                         f'<text x="{CX + 16}" y="{by + 25}" font-size="12" fill="{MUTED}">No person check</text>')
        y += row_h + 34
    # hand-overs between agents
    lane = 0
    order = list(rows)
    for i, a in enumerate(agents):
        src = rows.get(a["id"] or f"#{i}")
        for h_ in a["handsTo"]:
            tgt = rows.get(h_)
            if not src or not tgt or h_ == a["id"]:
                continue
            sy, sh = src
            ty_ = tgt[0]
            if order.index(h_) == i + 1:
                x = AX + AW / 2
                parts.append(f'<path d="M{x} {sy + sh + 2}V{ty_ - 4}" stroke="{SLATE}" stroke-width="1.8" fill="none" marker-end="url(#{uid}-a)"/>'
                             f'<text x="{x + 10}" y="{(sy + sh + ty_) / 2 + 4:.1f}" font-size="11" fill="{SLATE}">hands over</text>')
            else:
                off = AX - 22 - (lane % 4) * 8
                lane += 1
                y1, y2 = sy + sh / 2, ty_ + 22
                parts.append(f'<path d="M{AX + 2} {y1:.1f}C{off} {y1:.1f} {off} {y2:.1f} {AX + 2} {y2:.1f}" stroke="{SLATE}" '
                             f'stroke-width="1.6" fill="none" opacity=".75" marker-end="url(#{uid}-a)"/>')
    H = y - 34 + 16
    heads = (f'<text x="{CX}" y="34" font-size="12" font-weight="700" fill="{MUTED}" letter-spacing="1.4">WHERE A PERSON CHECKS</text>'
             f'<text x="{AX}" y="34" font-size="12" font-weight="700" fill="{MUTED}" letter-spacing="1.4">THE AGENTS</text>'
             f'<text x="{TX}" y="34" font-size="12" font-weight="700" fill="{MUTED}" letter-spacing="1.4">TOOLS AND DATA</text>')
    nchk = sum(len(a["checks"]) for a in agents)
    label = (f'Agent design: {len(agents)} agent{"s" if len(agents) != 1 else ""}, {nchk} '
             f'place{"s" if nchk != 1 else ""} where a person checks the work')
    return (f'<svg class="bp-svg" viewBox="0 0 {W} {H:.0f}" xmlns="http://www.w3.org/2000/svg" role="img" font-family="{FONT}" '
            f'aria-label="{esc(label)}">{_defs(uid)}{heads}{"".join(parts)}</svg>')


def _agents_tall(agents: list, uid: str) -> str:
    W, X, IW = 380, 8, 364
    parts = []
    y = 8
    for i, a in enumerate(agents):
        top = y
        body = []
        ty = top + 66
        for ln in wrap(a["job"], 14, IW - 32, max_lines=4):
            body.append(f'<text x="{X + 16}" y="{ty}" font-size="14" fill="{SLATE}">{esc(ln)}</text>')
            ty += 20
        body.append(f'<text x="{X + 16}" y="{ty + 10}" font-size="11" font-weight="700" fill="{MUTED}" letter-spacing="1">WHERE A PERSON CHECKS</text>')
        ty += 20
        if a["checks"]:
            for c in a["checks"]:
                lines = wrap(_check_text(c), 13, IW - 76, max_lines=3)
                bh = 20 + 17 * len(lines)
                body.append(f'<rect x="{X + 16}" y="{ty}" width="{IW - 32}" height="{bh}" rx="11" fill="{AMBER_T}" stroke="{AMBER_L}"/>'
                            + _person(X + 36, ty + bh / 2, 15, AMBER)
                            + "".join(f'<text x="{X + 56}" y="{ty + 23 + k * 17}" font-size="13" fill="{AMBER}">{esc(t_)}</text>'
                                      for k, t_ in enumerate(lines)))
                ty += bh + 8
        else:
            body.append(f'<text x="{X + 16}" y="{ty + 14}" font-size="13" fill="{MUTED}">No person check</text>')
            ty += 24
        body.append(f'<text x="{X + 16}" y="{ty + 12}" font-size="11" font-weight="700" fill="{MUTED}" letter-spacing="1">TOOLS IT CALLS</text>')
        ty += 20
        tool_svg, th = _pills([t["name"] for t in a["tools"]], X + 16, 0, IW - 32, 13, NAVY3, "#FFFFFF")
        if th:
            body.append(f'<g transform="translate(0 {ty})">{tool_svg}</g>')
            ty += th + 10
        else:
            body.append(f'<text x="{X + 16}" y="{ty + 14}" font-size="13" fill="{MUTED}">None: it reads and answers</text>')
            ty += 24
        body.append(f'<text x="{X + 16}" y="{ty + 12}" font-size="11" font-weight="700" fill="{MUTED}" letter-spacing="1">DATA IT SEES</text>')
        ty += 20
        data_svg, dh = _data_pills(a["data"], X + 16, IW - 32, 13)
        if dh:
            body.append(f'<g transform="translate(0 {ty})">{data_svg}</g>')
            ty += dh + 10
        else:
            body.append(f'<text x="{X + 16}" y="{ty + 14}" font-size="13" fill="{MUTED}">No business data</text>')
            ty += 24
        for label, text in (("MODEL", a["model"]), ("HOW WE KNOW IT WORKS", a["eval"])):
            lines = wrap(text, 13.5, IW - 32, max_lines=3)
            if not lines:
                continue
            body.append(f'<text x="{X + 16}" y="{ty + 12}" font-size="11" font-weight="700" fill="{MUTED}" letter-spacing="1">{label}</text>')
            ty += 30
            for ln in lines:
                body.append(f'<text x="{X + 16}" y="{ty}" font-size="13.5" fill="{NAVY}">{esc(ln)}</text>')
                ty += 19
        h = ty - top + 8
        parts.append(f'<rect x="{X}" y="{top}" width="{IW}" height="{h}" rx="14" fill="#FFFFFF" stroke="{LINE}"/>'
                     f'<path d="M{X} {top + 14}a14 14 0 0 1 14-14h{IW - 28}a14 14 0 0 1 14 14v30h-{IW}z" fill="{NAVY2}"/>'
                     f'<text x="{X + 16}" y="{top + 29}" font-size="17" font-weight="700" fill="#FFFFFF">{esc(fit(a["name"], 17, IW - 120, True))}</text>'
                     f'<text x="{X + IW - 16}" y="{top + 28}" font-size="11.5" font-weight="700" fill="#FFFFFF" text-anchor="end">AI AGENT</text>'
                     + "".join(body))
        y = top + h
        nxt = agents[i + 1]["id"] if i + 1 < len(agents) else None
        if nxt and nxt in a["handsTo"]:
            parts.append(f'<path d="M{W / 2} {y + 4}v22" stroke="{SLATE}" stroke-width="2" marker-end="url(#{uid}-a)"/>'
                         f'<text x="{W / 2 + 10}" y="{y + 20}" font-size="12" fill="{SLATE}">hands over</text>')
            y += 34
        else:
            y += 16
    return (f'<svg class="bp-svg" viewBox="0 0 {W} {y:.0f}" xmlns="http://www.w3.org/2000/svg" role="img" font-family="{FONT}" '
            f'aria-label="Agent design, stacked for a narrow screen">{_defs(uid)}{"".join(parts)}</svg>')
