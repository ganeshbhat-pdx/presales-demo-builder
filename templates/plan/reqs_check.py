"""Validate 02_Requirements/reqs.json and write 02_Requirements/counts.json.

The register is the one source every count comes from: the prototype opening
page, the BRD and the sizing workbook read counts.json instead of typing
numbers by hand. See docs/DESIGN.md section 11.

Usage (from the project root):
    python _tools/plan/reqs_check.py
    python _tools/plan/reqs_check.py --project <root>
    python _tools/plan/reqs_check.py --reqs <path/to/reqs.json> --no-write

Exit 0 when the register is valid (warnings may still be printed),
exit 1 when there is any error. counts.json is written only when valid.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import OrderedDict
from datetime import date, datetime
from pathlib import Path
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

ID_RE = re.compile(r"^[A-Z][A-Z0-9]{1,5}-\d{2,3}$")
# Section 11 shows decisions as D-01. A one-letter prefix is accepted for decisions only.
DECISION_ID_RE = re.compile(r"^(?:[A-Z][A-Z0-9]{1,5}|D)-\d{2,3}$")
PREFIX_RE = re.compile(r"^[A-Z][A-Z0-9]{1,5}$")
# Role and screen ids go into hash deep links, so they must be URL safe.
SLUG_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,39}$")
SCENE_RE = re.compile(r"^#/([A-Za-z][A-Za-z0-9_-]*)(?:\?(.*))?$")
DASH_RE = re.compile(r"[\u2012-\u2015]")   # figure, en, em and horizontal-bar dashes
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LONG_DATE_RE = re.compile(r"^\d{1,2} [A-Z][a-z]+ \d{4}$")

CLASSES = ("kept", "fixed", "new")
MOSCOW = ("must", "should", "could", "wont")
SIZES = ("S", "M", "L")
DIRECTIONS = ("in", "out", "both")

LIST_KEYS = ("areas", "roles", "requirements", "rules", "integrations",
             "nonFunctional", "workPackages", "decisions")
KNOWN_TOP = {"schema", "screens", *LIST_KEYS}
SOURCE_DIRS = ("00_Inputs/", "01_Research/", "02_Requirements/")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def err(self, where: str, msg: str) -> None:
        self.errors.append(f"{where}: {msg}")

    def warn(self, where: str, msg: str) -> None:
        self.warnings.append(f"{where}: {msg}")


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _nonempty_str(v) -> bool:
    return isinstance(v, str) and v.strip() != ""


def _label(item, kind: str, i: int, key: str = "id") -> str:
    if isinstance(item, dict) and _nonempty_str(item.get(key)):
        return str(item[key])
    return f"{kind}[{i}]"


def _enum(rep: Report, where: str, field: str, value, allowed: tuple) -> None:
    if value in allowed:
        return
    hint = ""
    if isinstance(value, str):
        for a in allowed:
            if value.strip().lower() == a.lower():
                hint = f" (write it as '{a}')"
                break
    rep.err(where, f"{field} is {json.dumps(value)}; it must be one of {', '.join(allowed)}{hint}")


def _check_sources(rep: Report, where: str, src, root: Path | None, required: bool) -> None:
    if not isinstance(src, list):
        rep.err(where, "source must be a list of {\"doc\": ..., \"ref\": ...}")
        return
    if not src:
        if required:
            rep.err(where, "has no source; every requirement must trace to a document and a place in it")
        else:
            rep.warn(where, "has no source; add the document and place it came from")
        return
    for j, s in enumerate(src):
        if not isinstance(s, dict):
            rep.err(where, f"source[{j}] must be an object with doc and ref")
            continue
        doc, ref = s.get("doc"), s.get("ref")
        if not _nonempty_str(doc):
            rep.err(where, f"source[{j}] has no doc")
            continue
        if not isinstance(ref, str):
            rep.err(where, f"source[{j}] ref must be text (page, section or heading)")
        elif not ref.strip():
            rep.warn(where, f"source[{j}] ({doc}) has no ref; add a page, section or heading")
        _check_doc_exists(rep, where, doc, root)


_DOC_PART = re.compile(r"^(.*?\.[A-Za-z0-9]{1,5})(?=\s|$)")


def _check_doc_exists(rep: Report, where: str, doc: str, root: Path | None) -> None:
    """Warn when a 00_Inputs/... or 01_Research/... source is missing. A role source may
    carry a trailing ref ("00_Inputs/brief.pdf p3"), so the path part is tried too."""
    if root is None:
        return
    d = doc.replace("\\", "/").strip()
    if not d.startswith(SOURCE_DIRS) or (root / d).exists():
        return
    m = _DOC_PART.match(d)
    if m and (root / m.group(1)).exists():
        return
    rep.warn(where, f"source document '{doc}' is not in the project folder")


def _walk_strings(value, path: str):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from _walk_strings(v, f"{path}.{k}" if path else str(k))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from _walk_strings(v, f"{path}[{i}]")


def load_private_names(root: Path | None) -> list[str]:
    if root is None:
        return []
    p = root / dcstate.STATE_DIR / "private-names.txt"
    if not p.is_file():
        return []
    names = []
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if len(line) >= 3 and not line.startswith("#"):
            names.append(line)
    return names


def name_patterns(names: list[str]) -> list[re.Pattern]:
    return [re.compile(r"(?<![A-Za-z])" + re.escape(n) + r"(?![A-Za-z])", re.I) for n in names]


def validate(data, root: Path | None = None, project: dict | None = None) -> Report:
    rep = Report()
    if not isinstance(data, dict):
        rep.err("reqs.json", "the top level must be an object")
        return rep

    if data.get("schema") != 1:
        rep.err("reqs.json", f"schema is {json.dumps(data.get('schema'))}; it must be 1")
    for k in LIST_KEYS:
        if k not in data:
            rep.err("reqs.json", f"missing '{k}' (use [] when there are none)")
        elif not isinstance(data[k], list):
            rep.err("reqs.json", f"'{k}' must be a list")
    for k in data:
        if k not in KNOWN_TOP:
            rep.warn("reqs.json", f"unknown top-level key '{k}' is ignored (typo?)")
    if "screens" in data and not isinstance(data["screens"], list):
        rep.err("reqs.json", "'screens' must be a list")

    def items(key):
        v = data.get(key)
        return [x for x in v] if isinstance(v, list) else []

    all_ids: dict[str, str] = {}   # id -> kind, for uniqueness across every kind

    def claim_id(where: str, kind: str, value, pattern=ID_RE) -> bool:
        if not isinstance(value, str) or not value:
            rep.err(where, "has no id")
            return False
        if not pattern.match(value):
            rep.err(where, f"id '{value}' does not match the pattern "
                           "2 to 6 capitals or digits starting with a capital, a hyphen, then 2 or 3 digits (e.g. ORD-01, M36-01)")
            return False
        if value in all_ids:
            rep.err(value, f"id is used twice (already a {all_ids[value]})")
            return False
        all_ids[value] = kind
        return True

    # --- areas
    area_prefixes: list[str] = []
    for i, a in enumerate(items("areas")):
        where = _label(a, "areas", i, "prefix")
        if not isinstance(a, dict):
            rep.err(where, "must be an object with prefix and name")
            continue
        p = a.get("prefix")
        if not isinstance(p, str) or not PREFIX_RE.match(p):
            rep.err(where, f"area prefix {json.dumps(p)} must be 2 to 6 capitals or digits starting with a capital (e.g. ORD, M36)")
        elif p in area_prefixes:
            rep.err(p, "area prefix is listed twice")
        else:
            area_prefixes.append(p)
        if not _nonempty_str(a.get("name")):
            rep.err(where, "area has no name")

    # --- roles
    role_ids: list[str] = []
    for i, r in enumerate(items("roles")):
        where = _label(r, "roles", i)
        if not isinstance(r, dict):
            rep.err(where, "must be an object with id, name and source")
            continue
        rid = r.get("id")
        if not isinstance(rid, str) or not SLUG_RE.match(rid):
            rep.err(where, f"role id {json.dumps(rid)} must be one word of letters, digits, - or _ (it goes in deep links)")
        elif rid in role_ids:
            rep.err(rid, "role id is listed twice")
        else:
            role_ids.append(rid)
        if not _nonempty_str(r.get("name")):
            rep.err(where, "role has no name")
        src = r.get("source")
        if not _nonempty_str(src):
            rep.err(where, "role has no source; every role must trace to a customer document")
        else:
            _check_doc_exists(rep, where, src, root)

    # --- screens (optional extension; mirrors DEMO.screens)
    screen_ids: list[str] = []
    screen_roles: dict[str, list] = {}
    has_screens = isinstance(data.get("screens"), list)
    for i, s in enumerate(items("screens")):
        where = _label(s, "screens", i)
        if not isinstance(s, dict):
            rep.err(where, "must be an object with id, title and roles")
            continue
        sid = s.get("id")
        if not isinstance(sid, str) or not SLUG_RE.match(sid):
            rep.err(where, f"screen id {json.dumps(sid)} must be one word of letters, digits, - or _")
        elif sid in screen_ids:
            rep.err(sid, "screen id is listed twice")
        else:
            screen_ids.append(sid)
        if not _nonempty_str(s.get("title")):
            rep.err(where, "screen has no title")
        sr = s.get("roles")
        if not isinstance(sr, list) or not sr:
            rep.err(where, "screen roles must be a non-empty list of role ids")
        else:
            for x in sr:
                if x not in role_ids:
                    rep.err(where, f"screen role '{x}' is not in the roles list")
            if isinstance(sid, str):
                screen_roles.setdefault(sid, sr)

    # --- work packages
    wp_ids: list[str] = []
    for i, w in enumerate(items("workPackages")):
        where = _label(w, "workPackages", i)
        if not isinstance(w, dict):
            rep.err(where, "must be an object with id, name, size and notes")
            continue
        if claim_id(where, "work package", w.get("id")):
            wp_ids.append(w["id"])
        if not _nonempty_str(w.get("name")):
            rep.err(where, "work package has no name")
        _enum(rep, where, "size", w.get("size"), SIZES)
        if "notes" in w and not isinstance(w["notes"], str):
            rep.err(where, "notes must be text")

    # --- requirements
    project_type = (project or {}).get("projectType")
    reqs = items("requirements")
    titles: dict[str, str] = {}
    used_roles: set[str] = set()
    used_areas: set[str] = set()
    used_wps: set[str] = set()
    used_screens: set[str] = set()
    for i, q in enumerate(reqs):
        where = _label(q, "requirements", i)
        if not isinstance(q, dict):
            rep.err(where, "must be an object")
            continue
        rid = q.get("id")
        id_ok = claim_id(where, "requirement", rid)
        for f in ("title", "statement"):
            if not _nonempty_str(q.get(f)):
                rep.err(where, f"has no {f}")
        t = (q.get("title") or "").strip().lower() if isinstance(q.get("title"), str) else ""
        if t:
            if t in titles:
                rep.warn(where, f"has the same title as {titles[t]} (duplicate?)")
            else:
                titles[t] = where

        area = q.get("area")
        if area not in area_prefixes:
            rep.err(where, f"area {json.dumps(area)} is not in the areas list ({', '.join(area_prefixes) or 'none'})")
        else:
            used_areas.add(area)
        if id_ok and isinstance(area, str) and rid.split("-")[0] != area:
            rep.err(where, f"id prefix '{rid.split('-')[0]}' does not match its area '{area}'")

        _enum(rep, where, "class", q.get("class"), CLASSES)
        if project_type == "new-build" and q.get("class") in ("kept", "fixed"):
            # DESIGN.md 16.3: a new build has no current system to keep or fix. An existing product
            # it extends is an integration, not a source of kept requirements.
            rep.err(where, f"is classed '{q.get('class')}' but the project is a new build, so there is nothing to "
                           "keep or fix: class it 'new' (if they really are replacing a system, switch the project "
                           "with: dc.py set projectType modernisation)")
        ph = q.get("phase")
        if not _is_int(ph) or ph < 1:
            rep.err(where, f"phase is {json.dumps(ph)}; it must be a whole number 1 or more (no quotes)")
        _enum(rep, where, "moscow", q.get("moscow"), MOSCOW)
        if q.get("moscow") == "wont" and ph == 1:
            rep.warn(where, "is 'wont' but phase 1; move it to a later phase or change its priority")

        _check_sources(rep, where, q.get("source"), root, required=True)

        qr = q.get("roles")
        if not isinstance(qr, list):
            rep.err(where, "roles must be a list of role ids")
            qr = []
        for x in qr:
            if x not in role_ids:
                rep.err(where, f"role '{x}' is not in the roles list ({', '.join(role_ids) or 'none'})")
            else:
                used_roles.add(x)

        qs = q.get("screens")
        if not isinstance(qs, list):
            rep.err(where, "screens must be a list of screen ids")
            qs = []
        for x in qs:
            if isinstance(x, str):
                used_screens.add(x)
            if not isinstance(x, str) or not SLUG_RE.match(x):
                rep.err(where, f"screen {json.dumps(x)} must be one word of letters, digits, - or _")
            elif has_screens and x not in screen_ids:
                rep.err(where, f"screen '{x}' is not in the screens list ({', '.join(screen_ids) or 'none'})")
            elif x in screen_roles and qr and not set(qr) & set(screen_roles[x]):
                rep.warn(where, f"none of its roles can open screen '{x}' (screen roles: {', '.join(screen_roles[x])})")

        scene = q.get("scene")
        if scene is not None:
            _check_scene(rep, where, scene, qr, qs, role_ids, screen_roles)
            if q.get("moscow") == "wont":
                rep.warn(where, "is 'wont' but has a scene; a dropped requirement should not be demoed")

        wp = q.get("workPackage")
        if wp not in wp_ids:
            rep.err(where, f"work package {json.dumps(wp)} is not in the workPackages list ({', '.join(wp_ids) or 'none'})")
        else:
            used_wps.add(wp)
        _enum(rep, where, "size", q.get("size"), SIZES)

        acc = q.get("acceptance")
        if not isinstance(acc, list) or not all(_nonempty_str(a) for a in acc):
            rep.err(where, "acceptance must be a list of non-empty sentences ([] when none yet)")
        elif not acc and ph == 1 and q.get("moscow") == "must":
            rep.warn(where, "is a phase 1 must but has no acceptance criteria")

        oq = q.get("openQuestion", "MISSING")
        if oq == "MISSING":
            rep.err(where, "missing openQuestion (use null when there is none)")
        elif oq is not None and not _nonempty_str(oq):
            rep.err(where, "openQuestion must be null or a question")

    if not reqs:
        rep.err("reqs.json", "has no requirements")

    # --- rules
    for i, b in enumerate(items("rules")):
        where = _label(b, "rules", i)
        if not isinstance(b, dict):
            rep.err(where, "must be an object with id, statement and source")
            continue
        claim_id(where, "rule", b.get("id"))
        if not _nonempty_str(b.get("statement")):
            rep.err(where, "rule has no statement")
        _check_sources(rep, where, b.get("source", []), root, required=False)

    # --- integrations
    for i, n in enumerate(items("integrations")):
        where = _label(n, "integrations", i)
        if not isinstance(n, dict):
            rep.err(where, "must be an object with id, system, direction and purpose")
            continue
        claim_id(where, "integration", n.get("id"))
        for f in ("system", "purpose"):
            if not _nonempty_str(n.get(f)):
                rep.err(where, f"integration has no {f}")
        _enum(rep, where, "direction", n.get("direction"), DIRECTIONS)

    # --- non-functional
    for i, n in enumerate(items("nonFunctional")):
        where = _label(n, "nonFunctional", i)
        if not isinstance(n, dict):
            rep.err(where, "must be an object with id and statement")
            continue
        claim_id(where, "non-functional requirement", n.get("id"))
        if not _nonempty_str(n.get("statement")):
            rep.err(where, "has no statement")

    # --- decisions
    for i, d in enumerate(items("decisions")):
        where = _label(d, "decisions", i)
        if not isinstance(d, dict):
            rep.err(where, "must be an object")
            continue
        claim_id(where, "decision", d.get("id"), DECISION_ID_RE)
        for f in ("id", "question", "options", "recommendation", "answer", "owner", "date"):
            if f not in d:
                rep.err(where, f"decision is missing '{f}' (use null or [] or \"\" when empty)")
        if "question" in d and not _nonempty_str(d.get("question")):
            rep.err(where, "decision has no question")
        if "options" in d and (not isinstance(d["options"], list) or not all(_nonempty_str(o) for o in d["options"])):
            rep.err(where, "options must be a list of short answers")
        if "recommendation" in d and not isinstance(d["recommendation"], str):
            rep.err(where, "recommendation must be text (\"\" when none)")
        for f in ("answer", "owner"):
            if f in d and d[f] is not None and not _nonempty_str(d[f]):
                rep.err(where, f"{f} must be null or text")
        dt = d.get("date")
        if dt is not None and not _valid_date(dt):
            rep.err(where, f"date {json.dumps(dt)} must be null, YYYY-MM-DD or DD Month YYYY")
        if _nonempty_str(d.get("answer")) and not _nonempty_str(d.get("owner")):
            rep.warn(where, "is answered but has no owner (who answered, as a role)")

    # --- coverage warnings
    for r in role_ids:
        if r not in used_roles:
            rep.warn(r, "role is not on any requirement (a role with nothing to do?)")
    for a in area_prefixes:
        if a not in used_areas:
            rep.warn(a, "area has no requirements")
    for w in wp_ids:
        if w not in used_wps:
            rep.warn(w, "work package has no requirements")
    for s_id in screen_ids:
        if s_id not in used_screens:
            rep.warn(s_id, "screen has no requirements (is it needed?)")
    if not has_screens:
        rep.warn("reqs.json", "no 'screens' list, so screen ids were not checked against a list "
                              "(add screens: [{id, title, roles}] to check them)")
    open_q = sum(1 for q in reqs if isinstance(q, dict) and _nonempty_str(q.get("openQuestion")))
    if open_q > len(items("decisions")):
        rep.warn("reqs.json", f"{open_q} requirements carry an open question but there are only "
                              f"{len(items('decisions'))} decisions; each open question needs a decision")

    _check_text(rep, data, root)
    return rep


def _valid_date(v) -> bool:
    if not isinstance(v, str):
        return False
    try:
        if ISO_DATE_RE.match(v):
            date.fromisoformat(v)
            return True
        if LONG_DATE_RE.match(v):
            datetime.strptime(v, "%d %B %Y")
            return True
    except ValueError:
        return False
    return False


def _check_scene(rep: Report, where: str, scene, q_roles: list, q_screens: list, role_ids: list,
                 screen_roles: dict[str, list]) -> None:
    if not isinstance(scene, str):
        rep.err(where, "scene must be null or a deep link like #/orders?role=reception&scene=draft")
        return
    m = SCENE_RE.match(scene)
    if not m:
        rep.err(where, f"scene '{scene}' must look like #/<screen>?role=<roleId>&scene=<sceneId>")
        return
    screen, query = m.group(1), m.group(2) or ""
    params = parse_qs(query, keep_blank_values=True)
    if screen not in q_screens:
        rep.err(where, f"scene opens screen '{screen}' which is not in its screens ({', '.join(q_screens) or 'none'})")
    role = (params.get("role") or [""])[0]
    if not role:
        rep.err(where, "scene has no role=; a deep link must sign in as a persona")
    elif role not in role_ids:
        rep.err(where, f"scene role '{role}' is not in the roles list")
    elif screen in screen_roles and role not in screen_roles[screen]:
        rep.err(where, f"scene signs in as '{role}' but that role cannot open screen '{screen}' "
                       f"(screen roles: {', '.join(screen_roles[screen])})")
    elif role not in q_roles:
        rep.warn(where, f"scene signs in as '{role}' but that role is not in its roles")
    sc = (params.get("scene") or [None])[0]
    if sc is not None and not SLUG_RE.match(sc):
        rep.err(where, f"scene id '{sc}' must be one word of letters, digits, - or _")


def _check_text(rep: Report, data: dict, root: Path | None) -> None:
    pats = name_patterns(load_private_names(root))
    for key in ("areas", "roles", "screens", "requirements", "rules", "integrations",
                "nonFunctional", "workPackages", "decisions"):
        lst = data.get(key)
        if not isinstance(lst, list):
            continue
        for i, item in enumerate(lst):
            where = _label(item, key, i, "prefix" if key == "areas" else "id")
            for path, s in _walk_strings(item, ""):
                if DASH_RE.search(s):
                    rep.err(where, f"'{path}' contains an em or en dash; use a hyphen or rephrase")
                for n, p in enumerate(pats, 1):
                    if p.search(s):
                        rep.err(where, f"'{path}' contains a real person's name (private names list entry {n}); "
                                       "describe them by role")


def _bucket(keys) -> "OrderedDict[str, int]":
    return OrderedDict((str(k), 0) for k in keys)


def counts(data: dict, raw: bytes) -> dict:
    reqs = data["requirements"]
    areas = [a["prefix"] for a in data["areas"]]
    roles = [r["id"] for r in data["roles"]]
    wps = [w["id"] for w in data["workPackages"]]
    screens = [s["id"] for s in data.get("screens") or []]
    for q in reqs:   # screens named on requirements but absent from the optional list
        for s in q["screens"]:
            if s not in screens:
                screens.append(s)
    phases = sorted({q["phase"] for q in reqs})

    by_area, by_class, by_moscow = _bucket(areas), _bucket(CLASSES), _bucket(MOSCOW)
    by_role, by_wp, by_size, by_screen = _bucket(roles), _bucket(wps), _bucket(SIZES), _bucket(screens)
    by_phase = _bucket(phases)
    by_phase_class = OrderedDict((str(p), _bucket(CLASSES)) for p in phases)
    by_phase_moscow = OrderedDict((str(p), _bucket(MOSCOW)) for p in phases)
    open_ids = []
    for q in reqs:
        by_area[q["area"]] += 1
        by_class[q["class"]] += 1
        by_moscow[q["moscow"]] += 1
        by_phase[str(q["phase"])] += 1
        by_phase_class[str(q["phase"])][q["class"]] += 1
        by_phase_moscow[str(q["phase"])][q["moscow"]] += 1
        by_size[q["size"]] += 1
        by_wp[q["workPackage"]] += 1
        for r in q["roles"]:
            by_role[r] += 1
        for s in q["screens"]:
            by_screen[s] += 1
        if q.get("openQuestion"):
            open_ids.append(q["id"])
    wp_size = _bucket(SIZES)
    for w in data["workPackages"]:
        wp_size[w["size"]] += 1
    decs = data["decisions"]
    dec_open = [d["id"] for d in decs if not (d.get("answer") or "").strip()]

    return OrderedDict([
        ("schema", 1),
        ("generatedAt", dcstate.now_iso()),
        ("reqsSha256", hashlib.sha256(raw).hexdigest()),
        ("requirements", len(reqs)),
        ("areas", len(areas)),
        ("roles", len(roles)),
        ("screens", len(screens)),
        ("rules", len(data["rules"])),
        ("integrations", len(data["integrations"])),
        ("nonFunctional", len(data["nonFunctional"])),
        ("workPackages", len(wps)),
        ("demoed", sum(1 for q in reqs if q.get("scene"))),
        ("byArea", by_area),
        ("byClass", by_class),
        ("byPhase", by_phase),
        ("byMoscow", by_moscow),
        ("byRole", by_role),
        ("byWorkPackage", by_wp),
        ("bySize", by_size),
        ("byScreen", by_screen),
        ("byPhaseClass", by_phase_class),
        ("byPhaseMoscow", by_phase_moscow),
        ("workPackagesBySize", wp_size),
        ("openQuestions", OrderedDict([("count", len(open_ids)), ("ids", open_ids)])),
        ("decisions", OrderedDict([("total", len(decs)), ("open", len(dec_open)),
                                   ("answered", len(decs) - len(dec_open)), ("openIds", dec_open)])),
    ])


def _fmt(d: dict) -> str:
    return ", ".join(f"{k} {v}" for k, v in d.items())


def counts_are_fresh(root: Path | str) -> bool:
    """True when counts.json was written from the current reqs.json bytes."""
    root = Path(root)
    rp, cp = root / "02_Requirements" / "reqs.json", root / "02_Requirements" / "counts.json"
    if not (rp.is_file() and cp.is_file()):
        return False
    try:
        c = json.loads(cp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return c.get("reqsSha256") == hashlib.sha256(rp.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description="Validate reqs.json and write counts.json.")
    ap.add_argument("--project", help="project root (default: found from the current folder)")
    ap.add_argument("--reqs", help="reqs.json to check (default: <project>/02_Requirements/reqs.json)")
    ap.add_argument("--no-write", action="store_true", help="check only, do not write counts.json")
    ap.add_argument("--quiet", action="store_true", help="print only problems and the result line")
    a = ap.parse_args(argv)

    if a.project:
        root = Path(a.project).resolve()
    elif a.reqs:
        root = dcstate.find_root(Path(a.reqs).resolve().parent)
    else:
        root = dcstate.require_root()
    reqs_path = Path(a.reqs).resolve() if a.reqs else (root / "02_Requirements" / "reqs.json")
    project = None
    if root is not None and dcstate.state_path(root).is_file():
        try:
            project = dcstate.load(root)
        except (OSError, ValueError):
            project = None

    if not reqs_path.is_file():
        print(f"FAIL: there is no requirement register at {reqs_path}")
        return 1
    raw = reqs_path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        print(f"FAIL: {reqs_path.name} is not UTF-8 text")
        return 1
    except json.JSONDecodeError as e:
        print(f"FAIL: {reqs_path.name} is not valid JSON: {e.msg} at line {e.lineno}, column {e.colno}")
        return 1

    rep = validate(data, root, project)

    if rep.errors:
        print(f"FAIL: {reqs_path.name} has {len(rep.errors)} problem{'s' if len(rep.errors) != 1 else ''}:")
        for e in rep.errors:
            print(f"  {e}")
        print("counts.json was not updated. Fix these and run the check again.")
    else:
        c = counts(data, raw)
        print(f"OK: {c['requirements']} requirements in {c['areas']} areas, {c['roles']} roles, "
              f"{c['screens']} screens, {c['workPackages']} work packages.")
        if not a.quiet:
            print(f"  class: {_fmt(c['byClass'])}")
            print(f"  phase: {_fmt(c['byPhase'])}")
            print(f"  priority: {_fmt(c['byMoscow'])}")
            print(f"  size: {_fmt(c['bySize'])}")
            print(f"  by role: {_fmt(c['byRole'])}")
            print(f"  demoed (have a scene): {c['demoed']}")
            print(f"  open questions: {c['openQuestions']['count']}; decisions: {c['decisions']['total']} "
                  f"({c['decisions']['open']} open, {c['decisions']['answered']} answered)")
        if not a.no_write:
            out = reqs_path.parent / "counts.json"
            tmp = out.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(c, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
            tmp.replace(out)
            print(f"  wrote {out}")
    if rep.warnings:
        print(f"{len(rep.warnings)} warning{'s' if len(rep.warnings) != 1 else ''} (not blocking):")
        for w in rep.warnings:
            print(f"  {w}")

    if root is not None and dcstate.state_path(root).is_file():
        dcstate.log(root, f"reqs_check: errors {len(rep.errors)}, warnings {len(rep.warnings)}"
                          + ("" if rep.errors else f", requirements {len(data['requirements'])}"))
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main())
