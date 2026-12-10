"""Check the plan documents: 02_Requirements/brief.md, gap-analysis.md and plan.md.

Catches what a reader would not: leftover template markers, em or en dashes,
real people's names, requirement ids that are not in reqs.json, totals larger
than the register, stale counts.json, missing brief sections, and (with
--final) a plan.md without the agreed direction.

It also checks that the documents use the version of the templates that fits
the project type (project.json projectType). A new build has no kept or fixed;
its brief tells how the work is done today and the day with the app as two
tables whose step, hand-off and wait counts match the "Before and after" line;
every step today gives its basis (a customer file, the research, or
illustrative); the opening is told in three beats; and its gap analysis has a
Coverage table. A new build that extends an existing product (project.json
existingSystem) names it in the brief. A modernisation keeps its kept, fixed
and new showcase.

Usage (from the project root):
    python _tools/plan/docs_check.py            # after writing brief.md and gap-analysis.md
    python _tools/plan/docs_check.py --final    # after the direction rounds, before stage done

Exit 0 when there are no errors (warnings may be printed), exit 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402
from plan.reqs_check import DASH_RE, counts_are_fresh, load_private_names, name_patterns  # noqa: E402

DOCS = ("brief.md", "gap-analysis.md", "plan.md")
BRIEF_SECTIONS = {
    1: "the pitch", 2: "what WOW means here", 3: "form factor", 4: "domain model and seed counts",
    5: "roles and personas", 6: "core rules", 7: "make-it-better showcase", 8: "screens",
    9: "acceptance criteria", 10: "out of scope", 11: "open questions",
}
CITED_ID = re.compile(r"(?<![A-Za-z0-9-])((?:[A-Z][A-Z0-9]{1,5}|D)-\d{2,3})(?![0-9A-Za-z])")
COUNT_PHRASE = re.compile(r"(?<![\d.,])(\d{1,4})\s+(requirements|roles|screens|work packages|rules|integrations"
                          r"|decisions|open questions)\b", re.I)
ISO_DATE = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")
PLATFORM = re.compile(r"\b(OutSystems|ODC|Mendix|Power ?Apps|Appian)\b")
COST_FRAMING = re.compile(r"\bcost drivers?\b", re.I)
US_SPELLING = re.compile(r"\b(organiz\w*|prioritiz\w*|optimiz\w*|analyz\w*|behavior\w*|"
                         r"moderniz\w*|customiz\w*|recogniz\w*|utiliz\w*|favorite\w*|color|colors|center|centers|"
                         r"catalog|catalogs)\b", re.I)
MARKERS = re.compile(r"\{\{|\}\}|<!--\s*guide|<!--\s*(?:end\s+)?variant\b")
FENCE = re.compile(r"```.*?```", re.S)
# A new build has no kept or fixed: the showcase lines, class counts and headings that only the
# modernisation version of the templates has.
KEPT_FIXED = re.compile(r"\*\*(?:Kept|Fixed)\*\*|\b\d+\s+(?:kept|fixed)\b|^#{2,4}\s.*\bkept\b.*\bfixed\b.*$",
                        re.I | re.M)
LEGACY = re.compile(r"\blegacy\b", re.I)
BEATS = (("what you told us", "What you told us"),
         ("day in the life today", "The day in the life today"),
         ("day in the life with", "The day in the life with <App>"))
BASIS_OK = re.compile(r"\billustrative\b|(?:00_Inputs|01_Research)/", re.I)
NO_WAIT = {"", "none", "no", "no wait", "-", "0", "n/a", "nil"}
BEFORE_AFTER = re.compile(
    r"\*\*Before and after:\*\*\s*today\s+(\d+)\s+steps?,\s*(\d+)\s+hand-offs?\s*,?\s*and\s+(\d+)\s+waits?\s*;"
    r"\s*with\b.*?(\d+)\s+steps?,\s*(\d+)\s+hand-offs?\s*,?\s*and\s+(\d+)\s+waits?", re.I)
INLINE_CODE = re.compile(r"`[^`\n]*`")


def prose(text: str) -> str:
    """Text with code fences and inline code blanked out (line numbers kept)."""
    text = FENCE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    return INLINE_CODE.sub("", text)


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def section_body(text: str, heading_re: str) -> str | None:
    m = re.search(r"^##\s+" + heading_re + r".*$", text, re.M | re.I)
    if not m:
        return None
    nxt = re.search(r"^##\s+", text[m.end():], re.M)
    return text[m.end(): m.end() + nxt.start()] if nxt else text[m.end():]


def table_rows(body: str) -> list[str]:
    rows = [ln for ln in body.splitlines() if ln.strip().startswith("|")]
    return [r for r in rows[2:] if r.strip("|- \t:")]   # skip the header and the --- line


def sub_body(text: str, heading_re: str) -> str | None:
    """The body under a ##, ### or #### heading, up to the next heading of the same or a higher level."""
    m = re.search(r"^(#{2,4})\s+" + heading_re + r".*$", text, re.M | re.I)
    if not m:
        return None
    level = len(m.group(1))
    nxt = re.search(r"^#{2," + str(level) + r"}\s", text[m.end():], re.M)
    return text[m.end(): m.end() + nxt.start()] if nxt else text[m.end():]


def table_dicts(body: str) -> list[dict]:
    """The first markdown table in `body`, as one {lower-case header: cell} per row."""
    lines = [ln.strip() for ln in body.splitlines()]
    for i, ln in enumerate(lines):
        if ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|?$", lines[i + 1]):
            header = [c.strip().lower() for c in ln.strip("|").split("|")]
            out = []
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    break
                out.append(dict(zip(header, [c.strip() for c in row.strip("|").split("|")])))
            return out
    return []


def col(row: dict, *names: str) -> str:
    for h, v in row.items():
        if any(h.startswith(n) for n in names):
            return v
    return ""


def process_counts(rows: list[dict]) -> tuple[int, int, int]:
    """Steps, hand-offs and waits in a day table."""
    hand = sum(1 for r in rows if col(r, "hand-off", "handoff", "hand off").strip("` ").lower().startswith("yes"))
    wait = sum(1 for r in rows if col(r, "wait").strip("` ").lower().rstrip(".") not in NO_WAIT)
    return len(rows), hand, wait


def check_new_build(present: dict, reqs: dict, existing, errors: list, warnings: list) -> None:
    """The new-build version of the templates (DESIGN.md section 16.3)."""
    for name, text in present.items():
        ptext = prose(text)
        for m in KEPT_FIXED.finditer(ptext):
            errors.append(f"{name} line {line_of(ptext, m.start())}: '{m.group(0).strip()}', but this is a new build: "
                          "there is no kept or fixed; use the new-build version of the template")
        for m in LEGACY.finditer(ptext):
            warnings.append(f"{name} line {line_of(ptext, m.start())}: says 'legacy' but this is a new build; "
                            "describe how the work is done today instead (a quote of their words is fine)")
    brief = present.get("brief.md")
    if brief is not None:
        today = sub_body(brief, r"how the work is done today")
        withapp = sub_body(brief, r"the day with\b")
        if today is None:
            errors.append("brief.md: no 'How the work is done today' section; a new build tells the day today from "
                          "the Instant Expert processes (section 2, new-build version of the template)")
        if withapp is None:
            errors.append("brief.md: no 'The day with <App>' section after 'How the work is done today'")
        t_rows = table_dicts(today) if today is not None else []
        w_rows = table_dicts(withapp) if withapp is not None else []
        if today is not None:
            if not t_rows:
                errors.append("brief.md: 'How the work is done today' has no table of steps")
            elif not 3 <= len(t_rows) <= 8:
                warnings.append(f"brief.md: 'How the work is done today' has {len(t_rows)} steps; three to eight reads best")
            for i, r in enumerate(t_rows, 1):
                basis = col(r, "basis", "source")
                if not BASIS_OK.search(basis):
                    errors.append(f"brief.md: 'How the work is done today' step {i} has basis '{basis}'; give the "
                                  "customer's file (00_Inputs/...), a research heading (01_Research/...) or 'illustrative'")
                elif re.search(r"\bexpert\b", basis, re.I):
                    errors.append(f"brief.md: 'How the work is done today' step {i} cites the Instant Expert pack; "
                                  "cite what the fact rests on (a customer file, the research) or 'illustrative'")
        if withapp is not None and not w_rows:
            errors.append("brief.md: 'The day with <App>' has no table of steps")
        scenes = {q.get("scene") for q in reqs.get("requirements", []) if isinstance(q, dict)}
        for i, r in enumerate(w_rows, 1):
            for link in re.findall(r"#/[^\s`|]+", col(r, "scene")):
                if link not in scenes:
                    errors.append(f"brief.md: 'The day with <App>' step {i} opens {link}, which is no requirement's "
                                  "scene in reqs.json; copy the scene link exactly")
        if t_rows and w_rows:
            m = BEFORE_AFTER.search(brief)
            if not m:
                errors.append("brief.md: no 'Before and after:' line (today n steps, n hand-offs and n waits; "
                              "with the app n steps, n hand-offs and n waits)")
            else:
                said = [int(x) for x in m.groups()]
                real = list(process_counts(t_rows)) + list(process_counts(w_rows))
                labels = ("steps today", "hand-offs today", "waits today",
                          "steps with the app", "hand-offs with the app", "waits with the app")
                for lab, a, b in zip(labels, said, real):
                    if a != b:
                        errors.append(f"brief.md: 'Before and after' says {a} {lab} but the table has {b}; "
                                      "count the rows instead of typing the number")
        low = brief.lower()
        for key, label in BEATS:
            if key not in low:
                errors.append(f"brief.md: the opening (section 3) is told in three beats; '{label}' is missing")
        has_note = re.search(r"\*\*The existing product:\*\*", brief)
        if existing and not has_note:
            errors.append("brief.md: the project extends an existing product (project.json existingSystem) but the "
                          "brief has no '**The existing product:**' line in 'How the work is done today'")
        elif has_note and not existing:
            warnings.append("brief.md: names an existing product but project.json has no existingSystem; record it "
                            "with dc.py set existingSystem \"<what it is>\", or delete the line")
    gap = present.get("gap-analysis.md")
    if gap is not None:
        body = section_body(gap, r"coverage")
        if body is None:
            errors.append("gap-analysis.md: no '## Coverage' section; a new build checks every want, pain, rule, role "
                          "and success measure against the plan (new-build version of the template)")
        else:
            rows = table_rows(body)
            if not rows:
                errors.append("gap-analysis.md: the Coverage table has no rows")
            for i, r in enumerate(rows, 1):
                if not CITED_ID.search(r):
                    warnings.append(f"gap-analysis.md: Coverage row {i} names no requirement id (a gap to close in the register?)")
        m = re.search(r"\*\*What was assessed:\*\*(.*)$", gap, re.M)
        if m and LEGACY.search(m.group(1)):
            errors.append("gap-analysis.md: 'What was assessed' names a legacy app, but this is a new build; assess the "
                          "plan itself (or an existing prototype or reference app, if one was supplied)")


def check_modernisation(present: dict, errors: list) -> None:
    """A modernisation keeps today's documents: the kept, fixed and new showcase in the brief."""
    brief = present.get("brief.md")
    if brief is not None and not re.search(r"\*\*Kept\*\*", brief):
        errors.append("brief.md: section 7 has no Kept, Fixed and New examples; this is a modernisation, so use the "
                      "modernisation version of the template")


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description="Check brief.md, gap-analysis.md and plan.md.")
    ap.add_argument("--project", help="project root (default: found from the current folder)")
    ap.add_argument("--final", action="store_true", help="also require plan.md with the agreed direction")
    a = ap.parse_args(argv)
    root = Path(a.project).resolve() if a.project else dcstate.require_root()
    req_dir = root / "02_Requirements"
    errors: list[str] = []
    warnings: list[str] = []

    rp = req_dir / "reqs.json"
    if not rp.is_file():
        print("FAIL: there is no 02_Requirements/reqs.json yet; write it and run reqs_check.py first")
        return 1
    try:
        reqs = json.loads(rp.read_text(encoding="utf-8-sig"))
        counts = json.loads((req_dir / "counts.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"FAIL: could not read reqs.json or counts.json ({e}); run reqs_check.py first")
        return 1
    try:
        project = dcstate.load(root)
    except (OSError, ValueError):
        project = {}
    ptype = project.get("projectType")
    existing = project.get("existingSystem") or None
    if not counts_are_fresh(root):
        errors.append("counts.json: older than reqs.json; run python _tools/plan/reqs_check.py again")

    ids: set[str] = set()
    prefixes: set[str] = {a.get("prefix") for a in reqs.get("areas", []) if isinstance(a, dict)}
    for key in ("requirements", "rules", "integrations", "nonFunctional", "workPackages", "decisions"):
        for it in reqs.get(key, []):
            if isinstance(it, dict) and isinstance(it.get("id"), str):
                ids.add(it["id"])
                prefixes.add(it["id"].split("-")[0])
    totals = {
        "requirements": counts.get("requirements"), "roles": counts.get("roles"),
        "screens": counts.get("screens"), "work packages": counts.get("workPackages"),
        "rules": counts.get("rules"), "integrations": counts.get("integrations"),
        "decisions": (counts.get("decisions") or {}).get("total"),
        "open questions": max((counts.get("openQuestions") or {}).get("count", 0),
                              (counts.get("decisions") or {}).get("total", 0)),
    }
    pats = name_patterns(load_private_names(root))

    present = {}
    for name in DOCS:
        p = req_dir / name
        if p.is_file():
            present[name] = p.read_text(encoding="utf-8-sig")
        elif name == "brief.md" or (a.final and name != "brief.md"):
            errors.append(f"{name}: not written yet")

    for name, text in present.items():
        for m in MARKERS.finditer(text):
            errors.append(f"{name} line {line_of(text, m.start())}: template marker left in ('{m.group(0)}')")
        for m in DASH_RE.finditer(text):
            errors.append(f"{name} line {line_of(text, m.start())}: em or en dash; use a hyphen or rephrase")
        for n, pat in enumerate(pats, 1):
            for m in pat.finditer(text):
                errors.append(f"{name} line {line_of(text, m.start())}: a real person's name "
                              f"(private names list entry {n}); describe them by role")
        seen_bad = set()
        for m in CITED_ID.finditer(text):
            cid = m.group(1)
            if cid.split("-")[0] in prefixes and cid not in ids and cid not in seen_bad:
                seen_bad.add(cid)
                errors.append(f"{name} line {line_of(text, m.start())}: cites {cid}, which is not in reqs.json")
        ptext = prose(text)
        for m in COUNT_PHRASE.finditer(ptext):
            n, what = int(m.group(1)), m.group(2).lower()
            total = totals.get(what)
            if isinstance(total, int) and n > total:
                errors.append(f"{name} line {line_of(ptext, m.start())}: says '{m.group(0)}' but the register "
                              f"has {total} {what} in total; take numbers from counts.json")
        for m in ISO_DATE.finditer(ptext):
            warnings.append(f"{name} line {line_of(ptext, m.start())}: date '{m.group(0)}' in prose; "
                            "write dates as DD Month YYYY (code and deep links are fine)")
        for m in PLATFORM.finditer(ptext):
            warnings.append(f"{name} line {line_of(ptext, m.start())}: mentions '{m.group(0)}'; the prototype must "
                            "never claim to be built on a platform, so keep this out of on-screen copy")
        for m in COST_FRAMING.finditer(ptext):
            warnings.append(f"{name} line {line_of(ptext, m.start())}: '{m.group(0)}'; say 'considerations'")
        for m in US_SPELLING.finditer(ptext):
            warnings.append(f"{name} line {line_of(ptext, m.start())}: '{m.group(0)}' looks like US spelling; "
                            "use Australian English")

    brief = present.get("brief.md")
    if brief is not None:
        found = {int(m.group(1)) for m in re.finditer(r"^##\s+(\d{1,2})\.\s", brief, re.M)}
        for n, title in BRIEF_SECTIONS.items():
            if n not in found:
                errors.append(f"brief.md: missing section {n} ({title}); headings look like '## {n}. ...'")
        missing_must = [q["id"] for q in reqs.get("requirements", [])
                        if isinstance(q, dict) and q.get("phase") == 1 and q.get("moscow") == "must"
                        and q.get("id") not in brief]
        if missing_must:
            warnings.append("brief.md: does not mention these phase 1 must requirements: " + ", ".join(missing_must))
        missing_roles = [r["id"] for r in reqs.get("roles", []) if isinstance(r, dict)
                         and isinstance(r.get("id"), str)
                         and not re.search(r"(?<![\w-])" + re.escape(r["id"]) + r"(?![\w-])", brief)]
        if missing_roles:
            warnings.append("brief.md: section 5 should list every role id; missing: " + ", ".join(missing_roles))
        scenes = sorted({q["scene"] for q in reqs.get("requirements", [])
                         if isinstance(q, dict) and isinstance(q.get("scene"), str)})
        missing_scenes = [s for s in scenes if s not in brief]
        if missing_scenes:
            warnings.append("brief.md: section 8 should list every scene link; missing: " + ", ".join(missing_scenes))

    if ptype == "new-build":
        check_new_build(present, reqs, existing, errors, warnings)
    elif ptype == "modernisation":
        check_modernisation(present, errors)

    gap = present.get("gap-analysis.md")
    if gap is not None:
        if not re.search(r"^##\s+.*\bverdict\b", gap, re.M | re.I):
            errors.append("gap-analysis.md: no '## Verdict' section")
        body = section_body(gap, r".*\bgaps?\b")
        if body is None or not any(CITED_ID.search(r) for r in table_rows(body)):
            warnings.append("gap-analysis.md: the gap table should trace each gap to requirement ids")

    plan = present.get("plan.md")
    if plan is not None and a.final:
        body = section_body(plan, r"direction agreed")
        if body is None:
            errors.append("plan.md: no '## Direction agreed' section")
        elif not table_rows(body):
            errors.append("plan.md: 'Direction agreed' has no answers recorded")
        if section_body(plan, r"contradictions") is None:
            errors.append("plan.md: no '## Contradictions found' section (write 'None found' if there were none)")
        if not re.search(r"\*\*Status:\*\*\s*Approved", plan):
            errors.append("plan.md: status is not 'Approved'; record the go-ahead before finishing the stage")

    checked = ", ".join(present) or "nothing"
    kind = {"new-build": "a new build" + (" that extends an existing product" if existing else ""),
            "modernisation": "a modernisation"}.get(ptype, "project type not set")
    if errors:
        print(f"FAIL: {len(errors)} problem{'s' if len(errors) != 1 else ''} in the plan documents ({checked}; {kind}):")
        for e in errors:
            print(f"  {e}")
    else:
        print(f"OK: checked {checked} ({kind}).")
    if warnings:
        print(f"{len(warnings)} warning{'s' if len(warnings) != 1 else ''} (not blocking):")
        for w in warnings:
            print(f"  {w}")
    dcstate.log(root, f"docs_check{' --final' if a.final else ''}: errors {len(errors)}, warnings {len(warnings)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
