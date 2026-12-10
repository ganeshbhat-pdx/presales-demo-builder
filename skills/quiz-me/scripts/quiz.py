"""Quiz me: short chat quizzes from the Instant Expert pack, with a remembered score.

Usage (the quiz-me skill runs it with its own base directory):
  python <base>/scripts/quiz.py status [--project ROOT] [--json]
  python <base>/scripts/quiz.py round  [--project ROOT] [--n 5]
  python <base>/scripts/quiz.py record [--project ROOT] --round N --right ID ... --wrong ID ... [--skipped ID ...]

The question bank is built from 04_Demo/expert/expert.json: the pack's own quiz questions, then
"what does this word mean" questions from its jargon, "what goes wrong here" questions from its
processes and "which measure is this" questions from its measures. Wrong options always come
from the pack itself, so nothing is invented.

The core set is what a presenter must know: the pack's own quiz questions and the words on its
cheat sheet (or its first 10 words when the sheet names none). Everything else is practice.
Readiness is the share of the core set whose last answer was right, so five rounds of five can
reach 100 per cent.

`round` prints one round as JSON: core questions not yet asked or last answered wrong first,
then practice questions, then the longest since asked; option order is fixed per round, so
asking again before recording gives the same round. `record` keeps every answer in
04_Demo/expert/quiz-history.json and merges {readiness, quiz: {best, last, at, rounds, mastered,
core, bank}} into 04_Demo/expert/summary.json, keeping everything else there. `status` prints
the score and merges it again (the pack's rebuild rewrites summary.json).
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import random  # noqa: E402
import re  # noqa: E402
import time  # noqa: E402
from datetime import datetime  # noqa: E402
from pathlib import Path  # noqa: E402

LABEL_MAX = 48
DASHES = re.compile("[\u2012\u2013\u2014\u2015\u2212]")


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def find_root(start: str | None) -> Path:
    here = Path(start or os.getcwd()).resolve()
    for p in [here, *here.parents]:
        if (p / ".demo-builder" / "project.json").is_file():
            return p
    raise SystemExit("Not a Demo Builder project: no .demo-builder/project.json here or above.")


def plain(s) -> str:
    s = DASHES.sub("-", str(s or ""))
    return re.sub(r"\s+", " ", s).strip()


def qid(prefix: str, text: str) -> str:
    return f"{prefix}-{hashlib.sha1(text.lower().encode('utf-8')).hexdigest()[:8]}"


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def atomic_write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    for i in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.05 * (i + 1))
    os.replace(tmp, path)


def expert_dir(root: Path) -> Path:
    return root / "04_Demo" / "expert"


# --------------------------------------------------------------------------- the bank

def bank(ex: dict) -> list[dict]:
    """Every question the pack can ask, each with 4 options (3 to 5 for the pack's own)."""
    out: list[dict] = []
    for q in ex.get("quiz") or []:
        if not isinstance(q, dict) or not plain(q.get("q")):
            continue
        opts = [plain(o) for o in q.get("options") or [] if plain(o)]
        ans = q.get("answer")
        if isinstance(ans, int) and not isinstance(ans, bool) and 0 <= ans < len(opts):
            ans = opts[ans]
        ans = plain(ans)
        if ans not in opts or len(set(opts)) < 3:
            continue
        out.append({"id": qid("q", q["q"]), "kind": "pack", "question": plain(q["q"]), "options": opts,
                    "answer": ans, "why": plain(q.get("why"))})
    terms = [t for t in ex.get("jargon") or [] if isinstance(t, dict) and plain(t.get("term")) and plain(t.get("plain"))]
    for t in terms:
        others = [o for o in terms if o is not t and plain(o["plain"]) != plain(t["plain"])]
        same = [o for o in others if o.get("category") and o.get("category") == t.get("category")]
        pool = same + [o for o in others if o not in same]
        if len(pool) < 3:
            continue
        wrong = [plain(o["plain"]) for o in pool[:6]]
        why = plain(t.get("sentence"))
        if plain(t.get("notToConfuse")):
            why = (why + " " if why else "") + "Not to be confused with: " + plain(t["notToConfuse"])
        out.append({"id": qid("j", t["term"]), "kind": "word", "question": f"What does \"{plain(t['term'])}\" mean?",
                    "options": [plain(t["plain"])], "pool": wrong, "answer": plain(t["plain"]), "why": why})
    steps = []
    for p in ex.get("processes") or []:
        if not isinstance(p, dict):
            continue
        for s in p.get("steps") or []:
            if isinstance(s, dict) and plain(s.get("whatGoesWrong")) and plain(s.get("name")):
                steps.append((plain(p.get("name")), s))
    for pname, s in steps:
        wrong = [plain(o.get("whatGoesWrong")) for _, o in steps
                 if o is not s and plain(o.get("whatGoesWrong")) != plain(s["whatGoesWrong"])]
        if len(wrong) < 3:
            continue
        who = plain(s.get("whoFeelsIt"))
        out.append({"id": qid("p", f"{pname}|{s['name']}"), "kind": "process",
                    "question": f"In \"{pname}\", what usually goes wrong at \"{plain(s['name'])}\"?",
                    "options": [plain(s["whatGoesWrong"])], "pool": wrong[:6], "answer": plain(s["whatGoesWrong"]),
                    "why": f"Who feels it: {who.rstrip('.')}." if who else ""})
    kpis = [k for k in ex.get("kpis") or [] if isinstance(k, dict) and plain(k.get("name")) and plain(k.get("definition"))]
    for k in kpis:
        wrong = [plain(o["name"]) for o in kpis if o is not k]
        if len(wrong) < 3:
            continue
        rng = plain(k.get("typicalRange"))
        out.append({"id": qid("k", k["name"]), "kind": "measure",
                    "question": f"Which measure is this: \"{plain(k['definition']).rstrip('.')}\"?",
                    "options": [plain(k["name"])], "pool": wrong[:6], "answer": plain(k["name"]),
                    "why": f"A typical range: {rng.rstrip('.')}." if rng else ""})
    sheet = (ex.get("cheatSheet") or {}).get("words") if isinstance(ex.get("cheatSheet"), dict) else None
    core_words = {plain(w).lower() for w in sheet or [] if plain(w)} or \
        {plain(t["term"]).lower() for t in terms[:10]}
    seen, uniq = set(), []
    for q in out:
        if q["id"] not in seen:
            seen.add(q["id"])
            word = q["question"][len('What does "'):-len('" mean?')].lower() if q["kind"] == "word" else ""
            q["core"] = q["kind"] == "pack" or (q["kind"] == "word" and word in core_words)
            uniq.append(q)
    return uniq


def dress(q: dict, rng: random.Random, number: int, total: int) -> dict:
    """Four options in a fixed random order, as AskUserQuestion labels and descriptions."""
    opts = list(q["options"])
    if q.get("pool"):
        pool = list(dict.fromkeys(x for x in q["pool"] if x != q["answer"]))
        rng.shuffle(pool)
        opts = [q["answer"]] + pool[:3]
    elif len(opts) > 4:                                 # AskUserQuestion shows at most four options
        wrong = [o for o in opts if o != q["answer"]]
        rng.shuffle(wrong)
        opts = [q["answer"]] + wrong[:3]
    rng.shuffle(opts)
    letters = any(len(o) > LABEL_MAX for o in opts)
    shown = []
    for i, o in enumerate(opts):
        label = "ABCDE"[i] if letters else o
        shown.append({"label": label, "description": o if letters else ""})
    answer_label = next(s["label"] for s, o in zip(shown, opts) if o == q["answer"])
    return {"id": q["id"], "kind": q["kind"], "header": f"Q{number} of {total}", "question": q["question"],
            "options": shown, "answerLabel": answer_label, "answer": q["answer"], "why": q["why"]}


# --------------------------------------------------------------------------- history and summary

def load_history(root: Path) -> dict:
    h = read_json(expert_dir(root) / "quiz-history.json")
    if not isinstance(h, dict):
        h = {}
    h.setdefault("v", 1)
    h.setdefault("rounds", [])
    h.setdefault("questions", {})
    return h


def score(h: dict, questions: list[dict]) -> dict:
    qs = h["questions"]
    core = [q["id"] for q in questions if q["core"]] or [q["id"] for q in questions]
    known = sum(1 for q in questions if (qs.get(q["id"]) or {}).get("last") == "right")
    mastered = sum(1 for i in core if (qs.get(i) or {}).get("last") == "right")
    pcts = [r["percent"] for r in h["rounds"] if isinstance(r.get("percent"), (int, float))]
    last = h["rounds"][-1] if h["rounds"] else None
    return {"readiness": round(100 * mastered / len(core)) if core else 0, "mastered": mastered,
            "core": len(core), "known": known, "bank": len(questions),
            "best": max(pcts) if pcts else None, "last": pcts[-1] if pcts else None,
            "at": last.get("at") if last else None, "rounds": len(h["rounds"])}


def merge_summary(root: Path, s: dict) -> None:
    """Add readiness and quiz to summary.json, keeping everything already there. With no rounds
    (a fresh start), take off a score this tool wrote earlier."""
    path = expert_dir(root) / "summary.json"
    cur = read_json(path)
    cur = cur if isinstance(cur, dict) else {}
    if not s["rounds"]:
        if isinstance(cur.get("quiz"), dict) and cur["quiz"].get("source") == "chat quiz (quiz-me)":
            cur.pop("quiz", None)
            cur.pop("readiness", None)
            atomic_write(path, cur)
        return
    cur["readiness"] = s["readiness"]
    cur["quiz"] = {"best": s["best"], "last": s["last"], "at": s["at"], "rounds": s["rounds"],
                   "mastered": s["mastered"], "core": s["core"], "bank": s["bank"],
                   "source": "chat quiz (quiz-me)"}
    atomic_write(path, cur)


def bar(pct: int) -> str:
    """Ten cells, filled to the nearest tenth: a picture of readiness for the chat."""
    n = max(0, min(10, round(pct / 10)))
    return "\u2588" * n + "\u2591" * (10 - n)


def plain_score(s: dict) -> str:
    if not s["rounds"]:
        return (f"No quiz taken yet: {s['core']} core questions to master, "
                f"{s['bank'] - s['core']} more for practice.")
    return (f"Readiness {bar(s['readiness'])} {s['readiness']}%: you know {s['mastered']} of the "
            f"{s['core']} core questions. Best round {s['best']}%, last round {s['last']}%.")


# --------------------------------------------------------------------------- commands

def pick(questions: list[dict], h: dict, n: int, rng: random.Random) -> list[dict]:
    qs = h["questions"]

    def key(q):            # core not yet known, then practice not yet known, then the longest since asked
        st = qs.get(q["id"]) or {}
        state = 0 if not st else (1 if st.get("last") == "wrong" else 2)
        tier = 2 if state == 2 else (0 if q["core"] else 1)
        return (tier, state, st.get("at") or "", 0 if q["kind"] == "pack" else 1, rng.random())

    ordered = sorted(questions, key=key)
    chosen, kinds = [], {}
    for q in ordered:                                  # no more than two of a kind in one round
        if len(chosen) >= n:
            break
        if kinds.get(q["kind"], 0) >= 2 and any(x["kind"] != q["kind"] for x in ordered if x not in chosen):
            continue
        chosen.append(q)
        kinds[q["kind"]] = kinds.get(q["kind"], 0) + 1
    for q in ordered:
        if len(chosen) >= n:
            break
        if q not in chosen:
            chosen.append(q)
    rng.shuffle(chosen)
    return chosen


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description="Chat quiz from the Instant Expert pack.")
    ap.add_argument("command", choices=("status", "round", "record"))
    ap.add_argument("--project")
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--round", type=int)
    ap.add_argument("--right", nargs="*", default=[])
    ap.add_argument("--wrong", nargs="*", default=[])
    ap.add_argument("--skipped", nargs="*", default=[])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = find_root(a.project)
    ex = read_json(expert_dir(root) / "expert.json")
    if not isinstance(ex, dict):
        print("No Instant Expert pack yet (04_Demo/expert/expert.json is missing or damaged). "
              "Make it first with the instant-expert skill.")
        return 2
    questions = bank(ex)
    ids = [q["id"] for q in questions]
    h = load_history(root)

    if a.command == "status":
        s = score(h, questions)
        merge_summary(root, s)
        print(json.dumps({**s, "bar": bar(s["readiness"]), "line": plain_score(s)}, indent=1, ensure_ascii=False) if a.json else plain_score(s))
        return 0

    if a.command == "round":
        if len(questions) < 3:
            print(f"The pack has only {len(questions)} questions; rebuild it with more quiz questions and words.")
            return 2
        number = len(h["rounds"]) + 1
        rng = random.Random(f"{number}:{len(ids)}:{ex.get('customer', '')}")
        n = max(1, min(a.n, len(questions)))
        chosen = pick(questions, h, n, rng)
        out = {"round": number, "bank": len(ids), "customer": plain(ex.get("customer")),
               "questions": [dress(q, rng, i, n) for i, q in enumerate(chosen, 1)]}
        print(json.dumps(out, indent=1, ensure_ascii=False))
        return 0

    # record
    if a.round is None:
        print("record needs --round N (the round number that `round` printed).")
        return 2
    known = set(ids)
    asked = [(i, "right") for i in a.right] + [(i, "wrong") for i in a.wrong] + [(i, "skipped") for i in a.skipped]
    unknown = [i for i, _ in asked if i not in known]
    if unknown:
        print(f"Unknown question id(s): {', '.join(unknown)}. Use the ids that `round` printed.")
        return 2
    if not asked:
        print("Nothing to record: give --right, --wrong or --skipped question ids.")
        return 2
    if any(r.get("round") == a.round for r in h["rounds"]):
        print(f"Round {a.round} is already recorded. {plain_score(score(h, questions))}")
        return 0
    at = now_iso()
    answered = [x for x in asked if x[1] != "skipped"]
    right = sum(1 for _, r in answered if r == "right")
    pct = round(100 * right / len(answered)) if answered else 0
    for i, r in asked:
        st = h["questions"].setdefault(i, {"right": 0, "wrong": 0})
        if r != "skipped":
            st[r] = st.get(r, 0) + 1
            st["last"] = r
        st["at"] = at
    h["rounds"].append({"round": a.round, "at": at, "right": right, "of": len(answered), "percent": pct,
                        "skipped": len(asked) - len(answered)})
    atomic_write(expert_dir(root) / "quiz-history.json", h)
    s = score(h, questions)
    merge_summary(root, s)
    if a.json:
        print(json.dumps({"round": a.round, "right": right, "of": len(answered), "percent": pct, **s,
                          "bar": bar(s["readiness"]), "line": plain_score(s)}, indent=1, ensure_ascii=False))
    else:
        print(f"Round {a.round}: {right} of {len(answered)} ({pct}%). {plain_score(s)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
