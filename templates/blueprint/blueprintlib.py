"""blueprint.json: load, validate and cross-check (shared by build_blueprint.py and check_blueprint.py).

The shape is documented in skills/solution-design/references/blueprint-json.md. validate()
returns (errors, warnings) as plain sentences a person can act on; build refuses to write the
page while there is an error.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import gallery

PLATFORMS = {"odc": "OutSystems Developer Cloud (ODC)", "o11": "OutSystems 11",
             "agentic": "Agentic OutSystems (AI agents on ODC)", "ai-first": "AI-first agentic solution", "other": None}
# Targets whose blueprint must carry agentDesign (DESIGN.md section 18).
AGENT_TARGETS = {"agentic", "ai-first"}
# project.json engagement.type -> blueprint platform.target
ENGAGEMENT_TARGET = {"outsystems-odc": "odc", "outsystems-o11": "o11", "outsystems-agentic": "agentic",
                     "ai-first": "ai-first", "other": "other"}
ACCESS = {"read": "reads", "reads": "reads", "write": "changes", "writes": "changes", "change": "changes",
          "changes": "changes", "readwrite": "reads and changes", "read-write": "reads and changes",
          "read and write": "reads and changes", "both": "reads and changes"}
FIT_AREAS = ["identity", "hosting", "dataResidency", "integration", "mobile", "offline", "scale"]
FIT_LABEL = {"identity": "Identity and sign-in", "hosting": "Hosting", "dataResidency": "Data residency",
             "integration": "Integration", "mobile": "Mobile", "offline": "Offline", "scale": "Scale"}
VERDICTS = {"good": "Good fit", "workable": "Workable", "risk": "Risk", "open": "To confirm"}
DIRECTIONS = {"in", "out", "both"}
PATTERNS = {"rest": "REST", "event": "Event", "file": "File", "connector": "Connector"}
SIZES = {"S", "M", "L"}
LEVELS = {"low", "medium", "high"}
APP_KINDS = {"web", "mobile", "service", "agent", "portal", "pwa"}
ID_RE = re.compile(r"^[A-Z][A-Z0-9]{1,5}-\d{2,3}$")
COMP_ID_RE = re.compile(r"^[A-Za-z][\w-]{1,48}$")
SRC_ID_RE = re.compile(r"^S\d{1,3}$")
DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
DASH_RE = re.compile("[\u2012\u2013\u2014\u2015\u2212\u2E3A\u2E3B\uFE58\uFE63\uFF0D]")
MONEY_RE = re.compile(r"(\$\s?\d|\d\s?\$|\b(?:AUD|USD|NZD|EUR|GBP)\b|\bdollars?\b|\bk\$)", re.I)
EFFORT_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:(?:to|-)\s*\d+(?:\.\d+)?\s*)?"
    r"(?:person[\s-]?(?:hours?|days?|weeks?|months?)|man[\s-]?(?:hours?|days?)|FTEs?|story\s+points?|sprints?|"
    r"(?:working\s+)?days?|weeks?|months?|hrs?|hours?)\b", re.I)
PRICE_WORDS = re.compile(r"\b(cost|costs|costing|price|pricing|budget|licen[cs]e fees?)\b", re.I)
# Contact details, by the same rules as qa/sweep.py (which would fail the page at handover): Australian
# phone numbers outside the fictional ranges, and email addresses outside example or test domains.
PHONE_RES = [
    re.compile(r"(?<![\w+])(?:\+61[\s-]?|0)4\d{2}[\s-]?\d{3}[\s-]?\d{3}(?![\d])"),
    re.compile(r"(?<![\w+])(?:\+61[\s-]?\(?0?\)?|\(0|0)[2378]\)?[\s-]?\d{4}[\s-]?\d{4}(?![\d])"),
    re.compile(r"(?<![\w])1[38]00[\s-]\d{3}[\s-]\d{3}(?![\d])"),
    re.compile(r"(?<![\w])13[\s-]\d{2}[\s-]\d{2}(?![\d])"),
]
EMAIL_RE = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![\w-])")
FICTIONAL_DOMAIN = re.compile(r"(?:^|\.)(?:example(?:\.com|\.org|\.net)?|test|invalid|localhost|example\.com\.au)$", re.I)


def fictional_phone(s: str) -> bool:
    d = re.sub(r"\D", "", s)
    if d.startswith("61"):
        d = "0" + d[2:]
    return bool(re.fullmatch(r"049157[0-2]\d{3}", d) or re.fullmatch(r"0[2378](5550|7010)\d{4}", d))


LONG_PREFIX = "\\\\?\\"


def long_path(p) -> str:
    """Windows refuses paths over 260 characters without the long path prefix; deliverable names are long."""
    s = str(Path(p).resolve())
    if os.name == "nt" and len(s) >= 240 and not s.startswith(LONG_PREFIX):
        return LONG_PREFIX + s
    return s


def write_text(path: Path, text: str) -> None:
    """Atomic write that survives long Windows paths."""
    tmp = long_path(Path(path).with_name(Path(path).name + ".tmp"))
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, long_path(path))


def read_text(path: Path) -> str:
    with open(long_path(path), encoding="utf-8", errors="replace") as f:
        return f.read()


def is_file(path: Path) -> bool:
    return os.path.isfile(long_path(path))


def load_json(path: Path):
    try:
        return json.loads(read_text(path)), None
    except FileNotFoundError:
        return None, f"{path.name} is missing"
    except json.JSONDecodeError as e:
        return None, f"{path.name} is not valid JSON (line {e.lineno}, column {e.colno}: {e.msg})"


def private_names(root: Path) -> list[str]:
    p = root / ".demo-creator" / "private-names.txt"
    if not p.is_file():
        return []
    return [ln.strip() for ln in p.read_text(encoding="utf-8", errors="replace").splitlines()
            if ln.strip() and not ln.strip().startswith("#") and len(ln.strip()) >= 3]


def walk(obj, path="$"):
    """(json path, value) for every string, and dicts for flag checks."""
    if isinstance(obj, dict):
        yield path, obj
        for k, v in obj.items():
            yield from walk(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, f"{path}[{i}]")
    else:
        yield path, obj


def strings(obj):
    for p, v in walk(obj):
        if isinstance(v, str):
            yield p, v


def _ids(seq, key="id"):
    return [x.get(key) for x in seq if isinstance(x, dict)]


def source_ids_of(x) -> list:
    if not isinstance(x, dict):
        return []
    ids = list(x.get("sourceIds") or [])
    if isinstance(x.get("source"), str):
        ids.append(x["source"])
    return ids


def platform_name(bp: dict) -> str:
    pl = bp.get("platform") or {}
    t = str(pl.get("target") or "").lower()
    return pl.get("name") or PLATFORMS.get(t) or "the chosen platform"


def norm_wp(w) -> dict:
    return {"id": w} if isinstance(w, str) else (w if isinstance(w, dict) else {})


# ------------------------------------------------------------------ engagement and agent design
def target_for_engagement(data: dict | None) -> str | None:
    """The blueprint target that matches project.json engagement.type, or None when it is not set."""
    eng = (data or {}).get("engagement") or {}
    return ENGAGEMENT_TARGET.get(eng.get("type")) if isinstance(eng, dict) else None


def engagement_notes(bp: dict, data: dict | None) -> list[str]:
    """Warnings when the blueprint and project.json's engagement disagree (DESIGN.md section 18)."""
    eng = (data or {}).get("engagement") or {}
    if not isinstance(eng, dict) or not eng.get("type"):
        return ["the engagement type is not set in project.json yet; intake works it out and the plan confirms it"]
    want = ENGAGEMENT_TARGET.get(eng["type"])
    have = str(((bp or {}).get("platform") or {}).get("target") or "").lower()
    out = []
    if want and have and want != have:
        out.append(f"platform.target is '{have}' but the engagement is {eng.get('label') or eng['type']} "
                   f"(target '{want}'); change one so they agree")
    if not eng.get("confirmed"):
        out.append(f"the engagement ({eng.get('label') or eng['type']}) is not confirmed yet; the plan confirms it")
    return out


def norm_list(v) -> list:
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def norm_tool(t) -> dict:
    """A tool as {name, via, purpose}: from a string or an object."""
    if isinstance(t, str):
        return {"name": t.strip(), "via": "", "purpose": ""}
    if isinstance(t, dict):
        return {"name": str(t.get("name") or "").strip(), "via": str(t.get("via") or t.get("system") or "").strip(),
                "purpose": str(t.get("purpose") or "").strip()}
    return {"name": "", "via": "", "purpose": ""}


def norm_data(d) -> dict:
    """Data an agent can see as {what, access ('reads' | 'changes' | 'reads and changes')}.
    A string such as 'Waitlist (read)' or 'Appointment: write' carries its access in brackets or after a colon."""
    if isinstance(d, str):
        s = d.strip()
        m = re.match(r"^(.*?)\s*(?:\(([^)]*)\)|:\s*([A-Za-z -]+))\s*$", s)
        if m:
            acc = (m.group(2) or m.group(3) or "").strip().lower()
            if acc in ACCESS:
                return {"what": m.group(1).strip(), "access": ACCESS[acc], "raw": acc}
        return {"what": s, "access": "reads", "raw": ""}
    if isinstance(d, dict):
        acc = str(d.get("access") or "read").strip().lower()
        return {"what": str(d.get("what") or d.get("entity") or d.get("name") or "").strip(),
                "access": ACCESS.get(acc, ""), "raw": acc}
    return {"what": "", "access": "", "raw": ""}


def norm_check(c) -> dict:
    """A human checkpoint as {when, who}."""
    if isinstance(c, str):
        return {"when": c.strip(), "who": ""}
    if isinstance(c, dict):
        return {"when": str(c.get("when") or c.get("what") or "").strip(), "who": str(c.get("who") or c.get("role") or "").strip()}
    return {"when": "", "who": ""}


def eval_text(e) -> str:
    """How we will know the agent works, as one sentence (a string, or {method, measures[]})."""
    if isinstance(e, str):
        return e.strip()
    if isinstance(e, dict):
        method = str(e.get("method") or e.get("how") or "").strip()
        measures = [str(x).strip() for x in norm_list(e.get("measures")) if str(x).strip()]
        if measures:
            return (method.rstrip(".") + ". Measures: " if method else "Measures: ") + ", ".join(measures)
        return method
    return ""


def agents_of(bp: dict) -> list[dict]:
    ad = (bp or {}).get("agentDesign")
    return [a for a in (ad.get("agents") or [])] if isinstance(ad, dict) and isinstance(ad.get("agents"), list) else []


def validate_agents(bp: dict, sidset: set, E: list, W: list) -> None:
    """agentDesign (DESIGN.md section 18): required for the agentic and AI-first targets; checked whenever present."""
    tgt = str((bp.get("platform") or {}).get("target") or "").lower()
    ad = bp.get("agentDesign")
    if ad is None:
        if tgt in AGENT_TARGETS:
            E.append(f"agentDesign is missing: the target '{tgt}' ({PLATFORMS[tgt]}) needs the agent design (each "
                     "agent's job, tools, data access, human checkpoints, model and evaluation)")
        return
    if not isinstance(ad, dict):
        E.append("agentDesign must be an object with an agents list")
        return
    agents = ad.get("agents")
    if not isinstance(agents, list) or not agents:
        E.append("agentDesign.agents is empty: list each AI agent we would build")
        return
    if tgt not in AGENT_TARGETS:
        W.append(f"agentDesign is filled in but platform.target is '{tgt}'; agentic and ai-first are the agent targets")
    ids = [a.get("id") for a in agents if isinstance(a, dict) and a.get("id")]
    for i, a in enumerate(agents):
        where = f"agentDesign.agents[{i}]"
        if not isinstance(a, dict):
            E.append(f"{where}: each agent is an object")
            continue
        where += f" ({a.get('name') or a.get('id') or 'no name'})"
        if a.get("id") is not None and not COMP_ID_RE.match(str(a.get("id"))):
            E.append(f"{where}: id must be a short word such as 'offerDrafter'")
        if a.get("id") and ids.count(a.get("id")) > 1:
            E.append(f"{where}: id used twice")
        for k, what in (("name", "a name"), ("job", "its job in one or two plain sentences"),
                        ("model", "the model behind it (a named family or 'to confirm' with what decides it)")):
            if not (isinstance(a.get(k), str) and a[k].strip()):
                E.append(f"{where}: needs {k}: {what}")
        if not eval_text(a.get("evaluation")):
            E.append(f"{where}: needs evaluation: how we will know it works (a test set, measures, a review)")
        for k in ("tools", "dataAccess", "humanCheckpoints"):
            if a.get(k) is not None and not isinstance(a.get(k), (list, str, dict)):
                E.append(f"{where}: {k} must be a list")
        tools = [norm_tool(t) for t in norm_list(a.get("tools"))]
        for j, t in enumerate(tools):
            if not t["name"]:
                E.append(f"{where}: tools[{j}] needs a name")
        data_ = [norm_data(d) for d in norm_list(a.get("dataAccess"))]
        for j, d in enumerate(data_):
            if not d["what"]:
                E.append(f"{where}: dataAccess[{j}] needs what it reads or changes")
            elif not d["access"]:
                E.append(f"{where}: dataAccess[{j}] ({d['what']}): access must be read, write or readwrite")
        checks = [norm_check(c) for c in norm_list(a.get("humanCheckpoints"))]
        for j, c in enumerate(checks):
            if not c["when"]:
                E.append(f"{where}: humanCheckpoints[{j}] needs when a person checks the agent's work")
        changes = [d["what"] for d in data_ if "changes" in d["access"]]
        if not checks:
            if changes:
                E.append(f"{where}: it changes {', '.join(changes)} but has no human checkpoint: say where a person "
                         "approves before a change lands")
            else:
                W.append(f"{where}: no human checkpoint; say where a person checks its work, or why none is needed")
        if not tools:
            W.append(f"{where}: no tools; say what it can call, or that it only reads and answers")
        for h in norm_list(a.get("handsTo")):
            if h not in ids:
                E.append(f"{where}: handsTo '{h}' is not an agent id")
        bad = [x for x in source_ids_of(a) if x not in sidset]
        if bad:
            E.append(f"{where}: source {', '.join(map(str, bad))} is not in sources")
    for k in ("guardrails",):
        if ad.get(k) is not None and not isinstance(ad.get(k), list):
            E.append(f"agentDesign.{k} must be a list of plain sentences")


def text_checks(bp: dict, names: list[str]) -> tuple[list, list]:
    errors, warnings = [], []
    for p, s in strings(bp):
        if DASH_RE.search(s):
            errors.append(f"{p}: has an em or en dash; use a colon, a comma or 'to'")
        for n in names:
            if re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", s, re.I):
                errors.append(f"{p}: names a real person from private-names.txt; describe them by role")
        if MONEY_RE.search(s) and not p.endswith(".url"):
            errors.append(f"{p}: has a money figure ('{MONEY_RE.search(s).group(0)}'); the blueprint uses relative sizes only")
        if not p.endswith(".url"):
            for rx in PHONE_RES:
                for m in rx.finditer(s):
                    if not fictional_phone(m.group()):
                        errors.append(f"{p}: '{m.group()}' reads as a real phone number (a personal contact detail); use the "
                                      "fictional range 0491 570 156 to 0491 570 159, or 02 5550 xxxx")
            for m in EMAIL_RE.finditer(s):
                if not FICTIONAL_DOMAIN.search(m.group().rsplit("@", 1)[1]):
                    errors.append(f"{p}: '{m.group()}' reads as a real email address (a personal contact detail); "
                                  "use an example.com address")
    effort_scope = ["$.overview", "$.platform", "$.buildApproach", "$.screenMap"]
    for p, s in strings(bp):
        scoped = any(p.startswith(x) for x in effort_scope) or re.match(r"^\$\.components\[\d+\]\.(platformMapping|size|purpose)", p)
        if scoped and not p.endswith(".url") and EFFORT_RE.search(s):
            errors.append(f"{p}: '{EFFORT_RE.search(s).group(0)}' reads as an estimate; use S, M or L only, never days or hours")
        if scoped and PRICE_WORDS.search(s):
            warnings.append(f"{p}: '{PRICE_WORDS.search(s).group(0)}' is cost framing; say 'consideration' or describe the work")
    for p, v in walk(bp):
        if isinstance(v, dict) and v.get("unverified"):
            errors.append(f"{p}: still marked unverified; confirm it from a source, mark it illustrative, or drop it")
    return errors, warnings


def validate(bp: dict, reqs: dict | None, names: list[str] | None = None, ctx: gallery.Ctx | None = None) -> tuple[list, list]:
    E, W = [], []
    if not isinstance(bp, dict):
        return ["blueprint.json must be one JSON object"], []
    reqs = reqs or {}
    if bp.get("schema") != 1:
        E.append("schema must be 1")
    for key in ("overview", "designSystem", "components", "platform", "architecture", "screenMap", "buildApproach", "sources"):
        if key not in bp:
            E.append(f"missing top-level '{key}'")
    if E:
        return E, W
    r_screens = {s.get("id"): s for s in reqs.get("screens") or [] if isinstance(s, dict)}
    r_roles = {r.get("id") for r in reqs.get("roles") or [] if isinstance(r, dict)}
    r_ints = {i.get("id") for i in reqs.get("integrations") or [] if isinstance(i, dict)}
    r_wps = {w.get("id"): w for w in reqs.get("workPackages") or [] if isinstance(w, dict)}
    r_nfr = {n.get("id") for n in reqs.get("nonFunctional") or [] if isinstance(n, dict)}
    if not reqs:
        W.append("02_Requirements/reqs.json not found: ids could not be cross-checked")

    # sources first: everything else points at them
    srcs = bp.get("sources") or []
    sids = _ids(srcs)
    if not srcs:
        E.append("sources is empty: every platform claim needs a public source")
    for i, s in enumerate(srcs):
        sid = s.get("id") if isinstance(s, dict) else None
        if not sid or not SRC_ID_RE.match(str(sid)):
            E.append(f"sources[{i}]: id must look like S1, S2 ...")
        if sids.count(sid) > 1:
            E.append(f"sources: {sid} is used twice")
        if not (s.get("title") and (s.get("url") or s.get("doc"))):
            E.append(f"sources[{i}] ({sid}): needs a title and a url (or doc for a customer file)")
        if s.get("url"):
            if not str(s["url"]).startswith("https://"):
                E.append(f"sources[{i}] ({sid}): url must start with https://")
            if not DATE_RE.match(str(s.get("accessed") or "")):
                E.append(f"sources[{i}] ({sid}): give the date you opened it as accessed YYYY-MM-DD")
    sidset = set(sids)

    def need_src(path, x, allow_illustrative=True):
        ids = source_ids_of(x)
        bad = [i for i in ids if i not in sidset]
        if bad:
            E.append(f"{path}: source {', '.join(map(str, bad))} is not in sources")
        if not ids and not (allow_illustrative and x.get("illustrative")):
            E.append(f"{path}: needs sourceIds (or illustrative: true with a note)")

    # overview
    ov = bp.get("overview") or {}
    if not ov.get("summary"):
        E.append("overview.summary is empty: say what we will build, on what, and why, in two or three sentences")

    # design system
    ds = bp.get("designSystem") or {}
    tok = ds.get("tokens") or {}
    cols = tok.get("colour") or []
    if not cols:
        E.append("designSystem.tokens.colour is empty: copy them from 01_Research/palette.json (build_blueprint.py --seed does it)")
    for i, c in enumerate(cols):
        if not (isinstance(c, dict) and c.get("name") and re.match(r"^#[0-9A-Fa-f]{6}$", str(c.get("value") or ""))):
            E.append(f"designSystem.tokens.colour[{i}]: needs name and a #RRGGBB value")
    mot = tok.get("motion") or []
    for i, m in enumerate(mot):
        ms = m.get("ms") if isinstance(m, dict) else None
        if not isinstance(ms, (int, float)) or not (120 <= ms <= 900):
            E.append(f"designSystem.tokens.motion[{i}]: ms must be 120 to 900 (DESIGN 16.4)")
    if not mot:
        E.append("designSystem.tokens.motion is empty: the four motion tokens of DESIGN 16.4 belong here")
    for i, t in enumerate(ds.get("typeScale") or []):
        if not (isinstance(t, dict) and t.get("name") and isinstance(t.get("size"), (int, float))):
            E.append(f"designSystem.typeScale[{i}]: needs name and size (px)")
    for i, u in enumerate(ds.get("uxPatterns") or []):
        if not (isinstance(u, dict) and u.get("name") and u.get("why")):
            E.append(f"designSystem.uxPatterns[{i}]: needs name and why")
            continue
        need_src(f"designSystem.uxPatterns[{i}] ({u.get('name')})", u)
        for scr in u.get("where") or []:
            if r_screens and scr not in r_screens:
                E.append(f"designSystem.uxPatterns[{i}]: screen '{scr}' is not in reqs.json screens")
    if not ds.get("uxPatterns"):
        W.append("designSystem.uxPatterns is empty: list the UX patterns the research found work best")

    # components
    comps = bp.get("components") or []
    cids = _ids(comps)
    if not comps:
        E.append("components is empty")
    ctx = ctx or gallery.Ctx()
    for i, c in enumerate(comps):
        cid = c.get("id")
        where = f"components[{i}] ({cid})"
        if not cid or not COMP_ID_RE.match(str(cid)):
            E.append(f"components[{i}]: id must be a short word such as 'jobCard'")
        if cids.count(cid) > 1:
            E.append(f"{where}: id used twice")
        for k in ("name", "purpose"):
            if not c.get(k):
                E.append(f"{where}: needs {k}")
        if c.get("size") not in SIZES:
            E.append(f"{where}: size must be S, M or L")
        kind = c.get("kind") or "custom"
        if kind not in gallery.KINDS:
            E.append(f"{where}: kind '{kind}' is not one the gallery knows ({', '.join(sorted(gallery.KINDS))})")
            continue
        states = gallery.norm_states(c)
        if not states:
            E.append(f"{where}: list its states (at least one)")
        for st in states:
            mk, how = gallery.render_state(c, st, ctx)
            if how == "missing":
                ok = gallery.KINDS[kind][1]
                E.append(f"{where}: state '{st['id']}' has no picture: use one of {', '.join(ok) or 'preview markup'} or give preview.{st['id']}")
            elif how == "unsafe":
                E.append(f"{where}: preview.{st['id']} has script, a handler or a network reference ('{gallery.unsafe_markup(c['preview'][st['id']])}')")
            elif how.startswith("error"):
                E.append(f"{where}: state '{st['id']}' could not be drawn ({how[7:]}); check its sample")
        for scr in c.get("usedOn") or []:
            if r_screens and scr not in r_screens:
                E.append(f"{where}: usedOn '{scr}' is not a screen in reqs.json")
        pm = c.get("platformMapping") or {}
        if not pm.get("buildingBlock"):
            E.append(f"{where}: platformMapping.buildingBlock is empty")
        if c.get("category") and c["category"] not in gallery.CATEGORIES:
            W.append(f"{where}: category '{c['category']}' is not one of {', '.join(gallery.CATEGORIES)}")

    # platform
    pl = bp.get("platform") or {}
    tgt = str(pl.get("target") or "").lower()
    if tgt not in PLATFORMS:
        E.append("platform.target must be odc, o11, agentic, ai-first or other")
    if tgt == "other" and not pl.get("name"):
        E.append("platform.name is needed when the target is other")
    whys = pl.get("why") or []
    if not whys:
        E.append("platform.why is empty: say why this platform, with sources")
    for i, w in enumerate(whys):
        if isinstance(w, dict):
            need_src(f"platform.why[{i}]", w)
        elif not isinstance(w, str):
            E.append(f"platform.why[{i}]: text or {{text, sourceIds}}")
    areas = []
    for i, f in enumerate(pl.get("fit") or []):
        a = f.get("area") if isinstance(f, dict) else None
        if a not in FIT_AREAS:
            E.append(f"platform.fit[{i}]: area must be one of {', '.join(FIT_AREAS)}")
            continue
        areas.append(a)
        if f.get("verdict") not in VERDICTS:
            E.append(f"platform.fit[{i}] ({a}): verdict must be good, workable, risk or open")
        if not f.get("note"):
            E.append(f"platform.fit[{i}] ({a}): needs a note")
        if f.get("verdict") != "open":
            need_src(f"platform.fit[{i}] ({a})", f)
        else:
            bad = [x for x in source_ids_of(f) if x not in sidset]
            if bad:
                E.append(f"platform.fit[{i}] ({a}): source {', '.join(bad)} is not in sources")
    for a in FIT_AREAS:
        if a not in areas:
            E.append(f"platform.fit has no '{a}' row (use verdict open when it is still to confirm)")

    # architecture
    ar = bp.get("architecture") or {}
    apps = ar.get("apps") or []
    app_ids = _ids(apps)
    app_names = _ids(apps, "name")
    if not apps:
        E.append("architecture.apps is empty")
    covered = set()
    for i, a in enumerate(apps):
        if not (a.get("id") and a.get("name")):
            E.append(f"architecture.apps[{i}]: needs id and name")
        if str(a.get("kind") or "web").lower() not in APP_KINDS:
            E.append(f"architecture.apps[{i}]: kind must be one of {', '.join(sorted(APP_KINDS))}")
        for scr in a.get("screens") or []:
            covered.add(scr)
            if r_screens and scr not in r_screens:
                E.append(f"architecture.apps[{i}] ({a.get('id')}): screen '{scr}' is not in reqs.json")
    for scr in r_screens:
        if scr not in covered:
            W.append(f"screen '{scr}' is not in any app's screens")
    for i, l in enumerate(ar.get("libraries") or []):
        if not (l.get("id") and l.get("name")):
            E.append(f"architecture.libraries[{i}]: needs id and name")
        for u in l.get("usedBy") or []:
            if u not in app_ids:
                E.append(f"architecture.libraries[{i}] ({l.get('id')}): usedBy '{u}' is not an app id")
    ents = ar.get("entities") or []
    enames = _ids(ents, "name")
    if not ents:
        E.append("architecture.entities is empty")
    for i, e in enumerate(ents):
        if not e.get("name"):
            E.append(f"architecture.entities[{i}]: needs a name")
        if enames.count(e.get("name")) > 1:
            E.append(f"architecture.entities[{i}]: '{e.get('name')}' is listed twice")
        if not (isinstance(e.get("keyFields"), list) and e["keyFields"]):
            E.append(f"architecture.entities[{i}] ({e.get('name')}): list its keyFields")
        if e.get("owner") not in app_ids and e.get("owner") not in app_names:
            E.append(f"architecture.entities[{i}] ({e.get('name')}): owner '{e.get('owner')}' is not an app")
    roles = ar.get("roles") or []
    rids = _ids(roles)
    for i, r in enumerate(roles):
        if r_roles and r.get("id") not in r_roles:
            E.append(f"architecture.roles[{i}]: '{r.get('id')}' is not a role in reqs.json")
        if not r.get("can"):
            E.append(f"architecture.roles[{i}] ({r.get('id')}): list what it can do")
    for r in r_roles:
        if r not in rids:
            E.append(f"architecture.roles has no entry for the role '{r}' from reqs.json")
    ints = ar.get("integrations") or []
    iids = _ids(ints)
    for i, it in enumerate(ints):
        iid = it.get("id")
        if not iid or not ID_RE.match(str(iid)):
            E.append(f"architecture.integrations[{i}]: id must be the INT id from reqs.json")
        elif r_ints and iid not in r_ints:
            E.append(f"architecture.integrations[{i}]: {iid} is not in reqs.json integrations")
        if str(it.get("direction") or "").lower() not in DIRECTIONS:
            E.append(f"architecture.integrations[{i}] ({iid}): direction must be in, out or both")
        if str(it.get("pattern") or "").lower() not in PATTERNS:
            E.append(f"architecture.integrations[{i}] ({iid}): pattern must be REST, event, file or connector")
        if it.get("app") and it["app"] not in app_ids:
            E.append(f"architecture.integrations[{i}] ({iid}): app '{it['app']}' is not an app id")
        if not it.get("system"):
            E.append(f"architecture.integrations[{i}] ({iid}): needs the system it talks to")
        bad = [x for x in source_ids_of(it) if x not in sidset]
        if bad:
            E.append(f"architecture.integrations[{i}] ({iid}): source {', '.join(bad)} is not in sources")
    for x in r_ints:
        if x not in iids:
            E.append(f"architecture.integrations has no entry for {x} from reqs.json")
    for i, n in enumerate(ar.get("nonFunctional") or []):
        if not isinstance(n, dict) or not (n.get("need") and n.get("approach")):
            E.append(f"architecture.nonFunctional[{i}]: needs need and approach")
            continue
        if n.get("id") and r_nfr and n["id"] not in r_nfr:
            E.append(f"architecture.nonFunctional[{i}]: {n['id']} is not in reqs.json nonFunctional")
        bad = [x for x in source_ids_of(n) if x not in sidset]
        if bad:
            E.append(f"architecture.nonFunctional[{i}]: source {', '.join(bad)} is not in sources")

    # screen map
    sm = bp.get("screenMap") or []
    mapped = set()
    used_comps = set()
    for i, s in enumerate(sm):
        scr = s.get("screen")
        mapped.add(scr)
        if r_screens and scr not in r_screens:
            E.append(f"screenMap[{i}]: screen '{scr}' is not in reqs.json")
        if s.get("complexity") not in SIZES:
            E.append(f"screenMap[{i}] ({scr}): complexity must be S, M or L")
        for c in s.get("components") or []:
            used_comps.add(c)
            if c not in cids:
                E.append(f"screenMap[{i}] ({scr}): component '{c}' is not in components")
        for e in s.get("dataEntities") or []:
            if e not in enames:
                E.append(f"screenMap[{i}] ({scr}): entity '{e}' is not in architecture.entities")
        for x in s.get("integrations") or []:
            if x not in iids:
                E.append(f"screenMap[{i}] ({scr}): integration '{x}' is not in architecture.integrations")
        if not s.get("buildingBlocks"):
            E.append(f"screenMap[{i}] ({scr}): list the platform building blocks it uses")
    for scr in r_screens:
        if scr not in mapped:
            E.append(f"screenMap has no row for the screen '{scr}'")
    for c in cids:
        if c not in used_comps:
            W.append(f"component '{c}' is not on any screen in screenMap")

    # build approach
    ba = bp.get("buildApproach") or {}
    wps = [norm_wp(w) for w in ba.get("workPackages") or []]
    seen_wp = set()
    for i, w in enumerate(wps):
        wid = w.get("id")
        seen_wp.add(wid)
        if r_wps and wid not in r_wps:
            E.append(f"buildApproach.workPackages[{i}]: {wid} is not in reqs.json workPackages")
        if w.get("size") and w["size"] not in SIZES:
            E.append(f"buildApproach.workPackages[{i}] ({wid}): size must be S, M or L")
        if w.get("size") and wid in r_wps and r_wps[wid].get("size") and w["size"] != r_wps[wid]["size"]:
            W.append(f"buildApproach.workPackages[{i}] ({wid}): size {w['size']} differs from reqs.json ({r_wps[wid]['size']}); the page shows reqs.json")
        for c in w.get("components") or []:
            if c not in cids:
                E.append(f"buildApproach.workPackages[{i}] ({wid}): component '{c}' is not in components")
    for wid in r_wps:
        if wid not in seen_wp:
            W.append(f"work package {wid} from reqs.json is not in buildApproach.workPackages")
    for i, a in enumerate(ba.get("accelerators") or []):
        if not (isinstance(a, dict) and a.get("name")):
            E.append(f"buildApproach.accelerators[{i}]: needs a name")
            continue
        if "to evaluate" not in str(a.get("status") or "").lower():
            E.append(f"buildApproach.accelerators[{i}] ({a.get('name')}): status must say 'to evaluate'; nothing is promised")
        bad = [x for x in source_ids_of(a) if x not in sidset]
        if bad:
            E.append(f"buildApproach.accelerators[{i}]: source {', '.join(bad)} is not in sources")
    for i, r in enumerate(ba.get("risks") or []):
        if not (isinstance(r, dict) and r.get("risk") and r.get("mitigation")):
            E.append(f"buildApproach.risks[{i}]: needs risk and mitigation")
        elif str(r.get("level") or "").lower() not in LEVELS:
            E.append(f"buildApproach.risks[{i}]: level must be low, medium or high")
    if not ba.get("risks"):
        W.append("buildApproach.risks is empty")

    validate_agents(bp, sidset, E, W)

    te, tw_ = text_checks(bp, names or [])
    E.extend(te)
    W.extend(tw_)
    return E, W


def counts(bp: dict) -> dict:
    ar = bp.get("architecture") or {}
    states = sum(len(gallery.norm_states(c)) for c in bp.get("components") or [])
    return {"components": len(bp.get("components") or []), "states": states,
            "apps": len(ar.get("apps") or []), "libraries": len(ar.get("libraries") or []),
            "entities": len(ar.get("entities") or []), "integrations": len(ar.get("integrations") or []),
            "roles": len(ar.get("roles") or []), "screens": len(bp.get("screenMap") or []),
            "workPackages": len((bp.get("buildApproach") or {}).get("workPackages") or []),
            "risks": len((bp.get("buildApproach") or {}).get("risks") or []),
            "sources": len(bp.get("sources") or []),
            "uxPatterns": len((bp.get("designSystem") or {}).get("uxPatterns") or []),
            "agents": len(agents_of(bp))}
