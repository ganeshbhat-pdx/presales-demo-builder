"""The New demo panel's section checks: what Claude found, and approvals made in the chat.

The panel shows one section at a time. Its Check button saves every answer to
.demo-builder/onboarding/answers.json and asks Claude to check that section. Claude
records the result here; the panel reads review.json, shows the verdict under the
section, fills the blank fields with what research found, and waits for Approve.

Run it from the plugin (the project has no _tools yet while the panel is open):

    python "PLUGIN/templates/scaffold/onboard.py" show
    python "PLUGIN/templates/scaffold/onboard.py" check about --status ok \\
        --say "Northwind Logistics is the Melbourne freight firm at northwind.com.au." \\
        --found "companySize=1001-5000|about 1,800 staff on their careers page"
    python "PLUGIN/templates/scaffold/onboard.py" approve about

`check` refuses a found value for a field the person filled in (say it with --say
instead) and any value the panel cannot hold. Writes are atomic.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

SECTIONS = {
    "about": ("About them", ["customer", "website", "companySize"]),
    "need": ("The need", ["need", "driver", "engagement", "projectType", "existingSystem", "users"]),
    "room": ("The room", ["personName", "personRole", "audience", "demoDate"]),
    "files": ("Files and notes", ["inputsFrom", "notes"]),
}

# Fields research may fill when left blank, with the values each can hold (None: any short text).
PICKS = {
    "companySize": ["1-50", "51-250", "251-1000", "1001-5000", "5000+"],
    "driver": ["cost", "legacy", "growth", "experience", "efficiency", "ai", "compliance"],
    "users": ["staff", "customers", "both", "partners"],
    "engagement": ["outsystems-odc", "outsystems-o11", "outsystems-agentic", "ai-first", "other"],
    "projectType": ["new-build", "modernisation", "extension"],
}
FOUNDABLE = {"customer", "website", "need", "existingSystem", "personRole", "audience", *PICKS}
BLANK_PICKS = {"projectType": "unsure", "engagement": "unsure"}

DASHES = re.compile("[\u2012\u2013\u2014\u2015\u2212]")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def clean(text: str, limit: int = 200) -> str:
    return re.sub(r"\s+", " ", CONTROL.sub(" ", DASHES.sub("-", text or ""))).strip()[:limit]


def paths(project: str) -> tuple[Path, Path]:
    base = Path(project).resolve() / ".demo-builder" / "onboarding"
    return base / "answers.json", base / "review.json"


def load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".review-", suffix=".json", dir=str(path.parent))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def is_blank(answers: dict, field: str) -> bool:
    value = answers.get(field, "")
    return clean(str(value)) in ("", BLANK_PICKS.get(field, ""))


def parse_found(raw: str, answers: dict) -> dict:
    if "=" not in raw:
        raise SystemExit(f'--found needs field=value|where it came from, got "{raw}"')
    field, rest = raw.split("=", 1)
    field = field.strip()
    value, _, why = rest.partition("|")
    value, why = clean(value, 300), clean(why, 160)
    if field not in FOUNDABLE:
        raise SystemExit(f"{field} cannot be filled by research. Fields that can: {', '.join(sorted(FOUNDABLE))}")
    if field in PICKS and value not in PICKS[field]:
        raise SystemExit(f"{field} must be one of {', '.join(PICKS[field])}, got {value}")
    if field == "website":
        value = re.sub(r"^https?://", "", value).rstrip("/")
        if not re.match(r"^[\w.-]+\.[a-z]{2,}(/\S*)?$", value, re.I):
            raise SystemExit(f"{value} does not look like a website")
    if not value:
        raise SystemExit(f"{field} needs a value")
    if answers and not is_blank(answers, field):
        raise SystemExit(f"The person filled {field} in themselves. Say what you found about it with --say instead.")
    return {"field": field, "value": value, "why": why or "found by research"}


def cmd_show(a) -> int:
    answers_path, review_path = paths(a.project)
    answers = load(answers_path)
    if not answers:
        print("No answers saved yet: the panel saves them when Check this section is pressed.")
        return 1
    asked = answers.get("asked")
    print(f"Section asked: {asked or 'none'}  (request {answers.get('request') or '-'})")
    print(f"Approved so far: {', '.join(answers.get('approved') or []) or 'none'}")
    print(f"Web research allowed: {'yes' if answers.get('webResearch', True) else 'no'}")
    values = answers.get("answers") or {}
    for sid, (title, fields) in SECTIONS.items():
        print(f"\n{title} ({sid})")
        for f in fields:
            v = values.get(f, "")
            shown = "(blank: work it out)" if is_blank(values, f) else v
            print(f"  {f}: {shown}")
    review = load(review_path).get("sections", {})
    if review:
        print("\nChecks recorded: " + ", ".join(f"{k} ({'approved' if v.get('approved') else v.get('status')})" for k, v in review.items()))
    return 0


def cmd_check(a) -> int:
    answers_path, review_path = paths(a.project)
    answers_file = load(answers_path)
    answers = answers_file.get("answers") or {}
    request = answers_file.get("request") if answers_file.get("asked") == a.section else None
    if not request:
        prior = load(review_path).get("sections", {}).get(a.section, {})
        request = prior.get("request") or ""
    say = [clean(s) for s in a.say if clean(s)][:4]
    found, seen = [], set()
    for raw in a.found:
        item = parse_found(raw, answers)
        if item["field"] in seen:
            continue
        if item["field"] not in SECTIONS[a.section][1]:
            print(f"Note: {item['field']} belongs to another section; the panel fills it in now, before that section is checked.")
        seen.add(item["field"])
        found.append(item)
    review = load(review_path)
    review.setdefault("schema", 1)
    sections = review.setdefault("sections", {})
    sections[a.section] = {
        "request": request,
        "status": a.status,
        "say": say,
        "found": found,
        "approved": False,
        "checkedAt": now(),
        "approvedAt": None,
    }
    save(review_path, review)
    title = SECTIONS[a.section][0]
    print(f"Recorded the check of {title}: {a.status}, {len(say)} line(s), {len(found)} answer(s) found.")
    print("The panel shows it under the section and waits for Approve.")
    return 0


def cmd_approve(a) -> int:
    _, review_path = paths(a.project)
    review = load(review_path)
    sections = review.setdefault("sections", {})
    entry = sections.get(a.section)
    if not entry:
        print(f"{SECTIONS[a.section][0]} has not been checked yet. Check it first, then approve.")
        return 1
    entry["approved"] = True
    entry["approvedAt"] = now()
    save(review_path, review)
    print(f"Approved {SECTIONS[a.section][0]}. The panel moves on to the next section.")
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Record the New demo panel's section checks.")
    ap.add_argument("--project", default=".", help="the project folder (default: here)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show", help="print the saved answers and which section is asked")
    c = sub.add_parser("check", help="record the check of one section")
    c.add_argument("section", choices=list(SECTIONS))
    c.add_argument("--status", choices=["ok", "attention"], required=True)
    c.add_argument("--say", action="append", default=[], help="one plain line (up to four)")
    c.add_argument("--found", action="append", default=[], help="field=value|where it came from")
    p = sub.add_parser("approve", help="record an approval the person gave in the chat")
    p.add_argument("section", choices=list(SECTIONS))
    a = ap.parse_args()
    return {"show": cmd_show, "check": cmd_check, "approve": cmd_approve}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
