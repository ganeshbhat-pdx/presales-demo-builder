"""Language, privacy and audience sweep over everything that leaves the machine.

  python _tools/qa/sweep.py              plain report, exit 1 when anything fails
  python _tools/qa/sweep.py --json       the same as JSON
  python _tools/qa/sweep.py --artifact   readiness for a private Artifact of the prototype, and a
                                         shareable copy without the internal For PDX briefing at
                                         03_Prototype/artifact/<prototype name>

What it reads: the deliverables at the project root (the Solution Blueprint and the Instant
Expert among them), 03_Prototype (not snapshots/, qa/, artifact/ or review/), 04_Demo (not its
review/ folders) and 05_BRD/build. HTML, Markdown, text, JSON, JS, CSS, PDF (PyMuPDF), xlsx
(openpyxl) and docx (python-docx). File names are checked across the whole project except
00_Inputs, _superseded and _tools. Review copies (any review/ folder, made by the refine loop's
make_review.py) are working copies that are never handed over, so they are not read.

Checks
  dash      em or en dash: the characters, \\u2014 / \\u2013 escapes, &mdash; &ndash;
            &#8212; &#8211; and CSS \\2014, in content and in file and folder names
  phrase    AI speak, contract speak, price framing ("cost drivers"; prices, day rates and
            effort only in documents, not inside the app's own data)
  personal  email addresses and Australian phone numbers (reserved fictional ranges and
            example/test domains are allowed)
  name      any name listed in .demo-builder/private-names.txt
  leak      presenter, internal or scope wording in customer-visible prototype text (the For
            PDX briefing slots are internal and skipped), plus .demo-builder/codenames.txt
  external  http(s) addresses in the prototype (it must run offline)
  counts    "<n> requirements / roles / work packages / decisions ..." where n is not a
            count from 02_Requirements/reqs.json
  vendor    a named platform, product or vendor (sign-in, ERP, CRM, records, BI and so on) that the
            customer's own files never name and .demo-builder/confirmed-systems.txt does not list
            with a source. Allowed where the same passage marks it "to confirm" or an open question
  madeup    a prototype persona with a made-up personal name: people are labels by role, such as
            "Admin 1" or "Consultant A"
  masks     a customer screenshot flagged as showing real names with no masked copy, or a BRD
            source still pointing at the unmasked original (python _tools/qa/mask_names.py check)
  overlay   a deliverable at the root, in _superseded or the Demo Studio page that carries the
            refine loop's review overlay (the Feedback button): the same test as
            python _tools/refine/make_review.py --check
"""
from __future__ import annotations

import argparse
import bisect
import html as htmlmod
import json
import os
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate  # noqa: E402

TEXT_EXT = {".html", ".htm", ".md", ".txt", ".csv", ".json", ".js", ".css", ".svg", ".xml", ".tsv"}
BINARY_DOC_EXT = {".pdf", ".xlsx", ".docx"}
SKIP_NAME_DIRS = {"00_Inputs", "_superseded", "_tools", ".git", "node_modules", ".claude", "__pycache__"}
SKIP_PROTO_SUB = {"snapshots", "qa", "artifact", "review"}
REVIEW_DIR = "review"   # refine loop review copies (03_Prototype/review, 04_Demo/review, ...): never shipped
LOCAL_ONLY = {"claude.md", "agents.md", "readme.md"}
BRIEFING_IDS = ("dc-briefing-css", "dc-briefing-data", "dc-briefing-js")

DASH_RE = re.compile(
    r"[\u2012\u2013\u2014\u2015]"
    r"|\\u201[2345]|\\u\{201[2345]\}"
    r"|&(?:mdash|ndash|horbar);|&#821[0-3];|&#x201[2-5];"
    r"|\\201[2345](?![0-9a-fA-F])", re.I)
DASH_CHARS = re.compile(r"[\u2012\u2013\u2014\u2015]")
B64_RUN = re.compile(r"data:[\w/+.-]+(?:;[\w=.-]+)*,[A-Za-z0-9+/=%_-]{40,}|[A-Za-z0-9+/]{200,}={0,2}")

AI_SPEAK = [
    r"delv(?:e|es|ed|ing)", r"seamless(?:ly)?", r"leverag(?:e|es|ed|ing)", r"cutting[- ]edge",
    r"robust(?:ly|ness)?", r"game[- ]chang(?:er|ers|ing)", r"elevat(?:e|es|ing)",
    r"unlock(?:s|ed|ing)?\s+(?:the\s+|new\s+|your\s+|real\s+|hidden\s+|more\s+|its\s+)?(?:full\s+)?"
    r"(?:value|potential|insights?|growth|efficienc(?:y|ies)|opportunit(?:y|ies)|benefits?|power)",
    r"empower(?:s|ed|ing|ment)?", r"unleash(?:es|ed|ing)?", r"supercharg(?:e|es|ed|ing)",
    r"revolutioni[sz](?:e|es|ed|ing)", r"tapestry", r"synerg(?:y|ies|istic)", r"world[- ]class",
    r"best[- ]in[- ]class", r"state[- ]of[- ]the[- ]art", r"harness(?:es|ed|ing)?\s+the\s+power",
    r"in\s+today['\u2019]s\s+(?:fast[- ]paced|digital|ever)", r"ever[- ]evolving", r"paradigm\s+shift",
    r"testament\s+to", r"plethora", r"embark(?:s|ed|ing)?\s+on",
]
CONTRACT_SPEAK = [
    r"hereinafter", r"herein", r"hereby", r"hereto", r"thereof", r"whereas", r"notwithstanding",
    r"pursuant\s+to", r"indemnif(?:y|ies|ied|ication)", r"liquidated\s+damages", r"force\s+majeure",
    r"in\s+witness\s+whereof", r"time\s+is\s+of\s+the\s+essence", r"shall\s+not\s+be\s+liable",
    r"warrant(?:s|y|ies)\s+that", r"binding\s+(?:commitment|agreement|obligation)",
]
COST_DRIVERS = [r"cost[- ]drivers?"]
PRICE_FRAMING = [
    r"price[- ]points?", r"pricing", r"priced\s+(?:at|from)", r"total\s+cost\s+of\s+ownership", r"TCO",
    r"(?:A\$|AU\$|AUD\s?|\$)\s?\d[\d,]*(?:\.\d+)?\s?(?:k|m|million|thousand)?", r"\d[\d,.]*\s?(?:dollars|AUD)",
    r"day[- ]rates?", r"rate\s+card", r"(?:person|man)[- ](?:days?|weeks?|months?)", r"days\s+of\s+effort",
    r"FTEs?", r"head\s?counts?",
]
LEAK_TERMS = [
    r"presenter(?:\s+(?:notes?|mode|view|only))?", r"speaker\s+notes", r"talk(?:ing)?\s+track", r"talking\s+points",
    r"demo\s+tips?", r"say\s+this", r"for\s+pdx", r"pdx\s+internal", r"phoenixdx\s+internal",
    r"internal(?:\s+(?:only|use|draft|document|briefing))?", r"do\s+not\s+share", r"not\s+for\s+the\s+(?:customer|client)",
    r"close\s+this\s+before\s+you\s+share", r"build\s+plan", r"success\s+agreement", r"BRD",
    r"business\s+requirements\s+document", r"sizing\s+workbook", r"pre-?sales", r"work\s+packages?", r"WP-\d{2,3}",
    r"cost\s+drivers?", r"codenames?",
]
EMAIL_RE = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![\w-])")
FICTIONAL_DOMAIN = re.compile(r"(?:^|\.)(?:example(?:\.com|\.org|\.net)?|test|invalid|localhost|example\.com\.au)$", re.I)
PHONE_RES = [
    re.compile(r"(?<![\w+])(?:\+61[\s-]?|0)4\d{2}[\s-]?\d{3}[\s-]?\d{3}(?![\d])"),
    re.compile(r"(?<![\w+])(?:\+61[\s-]?\(?0?\)?|\(0|0)[2378]\)?[\s-]?\d{4}[\s-]?\d{4}(?![\d])"),
    re.compile(r"(?<![\w])1[38]00[\s-]\d{3}[\s-]\d{3}(?![\d])"),
    re.compile(r"(?<![\w])13[\s-]\d{2}[\s-]\d{2}(?![\d])"),
]
# Platforms and vendors that must never be named unless the customer's files (or a sourced line in
# .demo-builder/confirmed-systems.txt) say this customer uses them. Case-sensitive proper nouns.
# PhoenixDX's own platforms (OutSystems, ODC) are never on this list.
VENDORS = [
    "Okta", "Auth0", "Ping Identity", "PingFederate", "OneLogin", "Entra ID", "Microsoft Entra", "Azure AD",
    "Azure Active Directory", "Active Directory", "ADFS", "Duo Security", "Google Workspace", "Microsoft 365", "Office 365",
    "SAP", "S/4HANA", "SuccessFactors", "Oracle E-Business Suite", "Oracle Fusion", "JD Edwards", "NetSuite", "PeopleSoft",
    "Dynamics 365", "Microsoft Dynamics", "Salesforce", "Workday", "ServiceNow", "HubSpot", "Zendesk", "Freshdesk",
    "Xero", "MYOB", "Infor", "Epicor", "TechnologyOne", "Pronto Xi", "Yardi", "MRI Software", "Coupa", "Ariba",
    "SharePoint", "OneDrive", "Dropbox", "Google Drive", "DocuSign", "Adobe Sign", "Iron Mountain", "M-Files", "OpenText",
    "Snowflake", "Databricks", "Power BI", "Tableau", "Qlik", "Looker", "MuleSoft", "Boomi", "Informatica",
    "Microsoft Teams", "Slack", "Twilio", "Stripe", "Adyen", "Jira", "Confluence", "Zoho", "Pega", "Appian", "Mendix",
]
VENDOR_RE = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(sorted((re.escape(v) for v in VENDORS), key=len, reverse=True))
                       + r")(?![A-Za-z0-9])")
HEDGE_RE = re.compile(r"to\s+confirm|to\s+be\s+confirmed|open\s+question|unconfirmed|not\s+yet\s+confirmed|"
                      r"if\s+you\s+use|whichever|your\s+sign-?in\s+provider|TBC", re.I)
PERSONA_RE = re.compile(r"(?<![.\w$])persona\s*:\s*([\"'`])([^\"'`\n]{1,60})\1")
LABEL_RE = re.compile(r"(?:[A-Z][A-Za-z/&]*(?:\s|-)){0,4}(?:[A-Z]|\d{1,3})")
URL_RE = re.compile(r"https?://[^\s\"'<>)\]\\`]+", re.I)
URL_OK = re.compile(r"^https?://(?:www\.)?w3\.org/", re.I)
COUNT_RE = re.compile(
    r"(?<![\w.,-])(\d{1,4})\s+(?:[A-Za-z][\w-]*\s+){0,2}?"
    r"(requirements?|roles?|work\s+packages?|decisions?|open\s+questions?|business\s+rules?|rules?|"
    r"integrations?|screens?|areas?)\b", re.I)
COUNT_PREFIX = re.compile(r"(?:phase|release|wave|stage|version|step|part|section|figure|fig\.?|table|appendix|"
                          r"page|chapter|level|no\.?|number|#|wp|sprint|week|day|v)\s*$", re.I)


def xp(p) -> Path:
    """Windows refuses paths over 260 characters unless they carry the extended prefix."""
    s = str(Path(p).absolute())
    pre = chr(92) * 2 + "?" + chr(92)
    if os.name == "nt" and len(s) > 240 and not s.startswith(pre):
        return Path(pre + s)
    return Path(p)


def words(patterns: list[str]) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(patterns) + r")(?![A-Za-z0-9])", re.I)


AI_RE, CONTRACT_RE, COST_RE, PRICE_RE = words(AI_SPEAK), words(CONTRACT_SPEAK), words(COST_DRIVERS), words(PRICE_FRAMING)
LEAK_RE = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(LEAK_TERMS) + r")(?![A-Za-z0-9])", re.I)
LEAK_CASED = {"BRD"}   # matched case-sensitively so "brd" in a file name or id does not count


# ------------------------------------------------------------------ text extraction

class Seg:
    """A piece of human-readable text and where it came from."""
    __slots__ = ("text", "where", "briefing")

    def __init__(self, text: str, where: str, briefing: bool = False):
        self.text, self.where, self.briefing = text, where, briefing


def strip_blobs(s: str) -> str:
    return B64_RUN.sub("[data]", s)


def line_of(starts: list[int], offset: int) -> int:
    return bisect.bisect_right(starts, offset)


def line_starts(s: str) -> list[int]:
    out = [0]
    for m in re.finditer(r"\n", s):
        out.append(m.end())
    return out


_JS_TOKEN = re.compile(r"//|/\*|[\"'`/{}]")
_KEYWORDS = {"return", "typeof", "case", "do", "else", "in", "of", "new", "delete", "void", "throw",
             "instanceof", "yield", "await"}


def _regex_allowed(src: str, i: int) -> bool:
    k = i - 1
    while k >= 0 and src[k] in " \t\r\n":
        k -= 1
    if k < 0:
        return True
    c = src[k]
    if c in "(,=:[!&|?{};+-*%<>~^":
        return True
    if c.isalnum() or c in "_$":
        j = k
        while j >= 0 and (src[j].isalnum() or src[j] in "_$"):
            j -= 1
        return src[j + 1:k + 1] in _KEYWORDS
    return False


def _skip_regex(src: str, i: int) -> int:
    j, n, in_class = i + 1, len(src), False
    while j < n:
        c = src[j]
        if c == "\\":
            j += 2
            continue
        if c == "\n":
            return j
        if in_class:
            if c == "]":
                in_class = False
        elif c == "[":
            in_class = True
        elif c == "/":
            j += 1
            while j < n and src[j].isalpha():
                j += 1
            return j
        j += 1
    return n


def _unescape_js(s: str) -> str:
    s = re.sub(r"\\u\{([0-9a-fA-F]+)\}", lambda m: chr(int(m.group(1), 16)), s)
    s = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), s)
    s = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), s)
    return re.sub(r"\\(.)", lambda m: {"n": " ", "t": " ", "r": " "}.get(m.group(1), m.group(1)), s)


def _scan_quoted(src: str, i: int, out: list) -> int:
    q, j, n = src[i], i + 1, len(src)
    while j < n and src[j] != q:
        if src[j] == "\\":
            j += 2
            continue
        if src[j] == "\n":
            break
        j += 1
    out.append((_unescape_js(src[i + 1:j]), i))
    return j + 1


def _scan_template(src: str, i: int, out: list) -> int:
    j, n, parts, start = i + 1, len(src), [], i + 1
    while j < n:
        c = src[j]
        if c == "\\":
            j += 2
            continue
        if c == "`":
            parts.append(src[start:j])
            out.append((_unescape_js("{x}".join(parts)), i))
            return j + 1
        if src.startswith("${", j):
            parts.append(src[start:j])
            j = _scan_js(src, j + 2, out, stop_at_brace=True)
            start = j
            continue
        j += 1
    out.append((_unescape_js("{x}".join(parts + [src[start:n]])), i))
    return n


def _scan_js(src: str, i: int, out: list, stop_at_brace: bool = False) -> int:
    depth, n = 0, len(src)
    while i < n:
        m = _JS_TOKEN.search(src, i)
        if not m:
            return n
        i, t = m.start(), m.group()
        if t == "//":
            j = src.find("\n", i)
            i = n if j < 0 else j
        elif t == "/*":
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif t == "{":
            depth += 1
            i += 1
        elif t == "}":
            if stop_at_brace and depth == 0:
                return i + 1
            depth -= 1
            i += 1
        elif t in "\"'":
            i = _scan_quoted(src, i, out)
        elif t == "`":
            i = _scan_template(src, i, out)
        else:  # "/"
            i = _skip_regex(src, i) if _regex_allowed(src, i) else i + 1
    return n


TAG_RE = re.compile(r"<[^>]*>")


def prose(s: str) -> str | None:
    """Human-readable text from a JS string literal, or None for identifiers, class lists and code."""
    if "<" in s and ">" in s:
        s = htmlmod.unescape(TAG_RE.sub(" ", s))
    s = re.sub(r"\s+", " ", s).strip()
    if not s or not re.search(r"[A-Za-z]{2}", s):
        return None
    if " " not in s and not s[:1].isupper():
        return None
    toks = s.split(" ")
    if all(re.fullmatch(r"[a-z0-9_.#:\[\]=-]+", t) for t in toks) and any(re.search(r"[-_.#:]", t) for t in toks):
        return None   # a CSS class list or selector
    if re.fullmatch(r"[\w$.]+\([^)]*\)", s):
        return None
    return s


def js_segments(src: str, base_line: int, label: str, briefing: bool = False) -> list[Seg]:
    out: list = []
    _scan_js(src, 0, out)
    starts = line_starts(src)
    segs = []
    for text, off in out:
        p = prose(text)
        if p:
            segs.append(Seg(p, f"{label}{base_line + line_of(starts, off) - 1}", briefing))
    return segs


def json_strings(obj, path: str = "") -> list[tuple[str, str]]:
    out = []
    if isinstance(obj, str):
        out.append((obj, path))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += json_strings(v, f"{path}[{i}]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            out += json_strings(v, f"{path}.{k}" if path else str(k))
    return out


class _HTMLText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.segs: list[Seg] = []
        self.raw_tag = None        # (tag, id, type, line)
        self.raw_buf: list[str] = []
        self.skip_text = 0

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        line = self.getpos()[0]
        briefing = a.get("id", "") in BRIEFING_IDS
        for k in ("title", "alt", "aria-label", "placeholder"):
            if a.get(k):
                self.segs.append(Seg(a[k], f"line {line}", briefing))
        if tag == "input" and a.get("type", "").lower() in ("button", "submit", "reset") and a.get("value"):
            self.segs.append(Seg(a["value"], f"line {line}"))
        if tag == "meta" and a.get("name", "").lower() == "description" and a.get("content"):
            self.segs.append(Seg(a["content"], f"line {line}"))
        if tag in ("script", "style", "template"):
            self.raw_tag = (tag, a.get("id", ""), a.get("type", "").lower(), line)
            self.raw_buf = []

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in ("script", "style", "template"):
            self.raw_tag = None

    def handle_endtag(self, tag):
        if self.raw_tag and tag == self.raw_tag[0]:
            kind, ident, typ, line = self.raw_tag
            body = "".join(self.raw_buf)
            briefing = ident in BRIEFING_IDS
            if kind == "script" and "json" in typ:
                try:
                    for s, p in json_strings(json.loads(body)):
                        if prose(s) or " " in s:
                            self.segs.append(Seg(s, f"line {line} {p}", briefing))
                except (ValueError, RecursionError):
                    pass
            elif kind == "script":
                self.segs += js_segments(body, line, "line ", briefing)
            elif kind == "template":
                self.segs += [Seg(t, f"line {line}") for t in [prose(body)] if t]
            self.raw_tag, self.raw_buf = None, []

    def handle_data(self, data):
        if self.raw_tag:
            self.raw_buf.append(data)
            return
        if data.strip():
            self.segs.append(Seg(data.strip(), f"line {self.getpos()[0]}"))


def html_segments(raw: str) -> list[Seg]:
    p = _HTMLText()
    try:
        p.feed(raw)
        p.close()
    except Exception as e:  # malformed HTML: report what was read so far
        p.segs.append(Seg("", f"parse stopped: {e}"))
    return p.segs


class Doc:
    """One file: raw text (if text-based) for raw checks, segments for prose checks."""

    def __init__(self, path: Path, rel: str):
        self.path, self.rel = path, rel
        self.ext = path.suffix.lower()
        self.raw: str | None = None
        self.segs: list[Seg] = []
        self.error: str | None = None
        try:
            self._read()
        except Exception as e:  # unreadable file is itself a finding
            self.error = f"{type(e).__name__}: {e}"

    def _read(self):
        if self.ext in TEXT_EXT:
            self.raw = strip_blobs(xp(self.path).read_text(encoding="utf-8", errors="replace"))
            if self.ext in (".html", ".htm", ".svg", ".xml"):
                self.segs = html_segments(self.raw)
            elif self.ext == ".js":
                self.segs = js_segments(self.raw, 1, "line ")
            elif self.ext == ".json":
                try:
                    self.segs = [Seg(s, p) for s, p in json_strings(json.loads(self.raw))]
                except ValueError:
                    self.segs = [Seg(self.raw, "file")]
            elif self.ext == ".css":
                self.segs = []
            else:
                starts = line_starts(self.raw)
                self.segs = [Seg(m.group(), f"line {line_of(starts, m.start())}") for m in re.finditer(r"[^\n]+", self.raw)]
        elif self.ext == ".pdf":
            import fitz
            with fitz.open(stream=xp(self.path).read_bytes(), filetype="pdf") as pdf:
                for i, page in enumerate(pdf, 1):
                    t = page.get_text()
                    if t.strip():
                        self.segs.append(Seg(t, f"page {i}"))
        elif self.ext == ".xlsx":
            from openpyxl import load_workbook
            from openpyxl.utils import get_column_letter
            wb = load_workbook(str(xp(self.path)), read_only=True, data_only=False)
            try:
                for ws in wb.worksheets:
                    self.segs.append(Seg(ws.title, f"sheet name {ws.title}"))
                    for r, row in enumerate(ws.iter_rows(values_only=True), 1):
                        for c, v in enumerate(row, 1):
                            if isinstance(v, str) and v.strip():
                                self.segs.append(Seg(v, f"{ws.title}!{get_column_letter(c)}{r}"))
            finally:
                wb.close()
        elif self.ext == ".docx":
            import docx
            d = docx.Document(str(xp(self.path)))
            for i, p in enumerate(d.paragraphs, 1):
                if p.text.strip():
                    self.segs.append(Seg(p.text, f"paragraph {i}"))
            for ti, t in enumerate(d.tables, 1):
                for ri, row in enumerate(t.rows, 1):
                    for ci, cell in enumerate(row.cells, 1):
                        if cell.text.strip():
                            self.segs.append(Seg(cell.text, f"table {ti} r{ri}c{ci}"))
            for si, s in enumerate(d.sections, 1):
                for part, name in ((s.header, "header"), (s.footer, "footer")):
                    for p in part.paragraphs:
                        if p.text.strip():
                            self.segs.append(Seg(p.text, f"{name} {si}"))


# ------------------------------------------------------------------ the sweep

class Sweep:
    def __init__(self, root: Path, data: dict):
        self.root, self.data = root, data
        self.findings: list[dict] = []
        self.notes: list[str] = []
        self.files_read = 0
        self.names = self._list(root / ".demo-builder" / "private-names.txt")
        self.codenames = self._list(root / ".demo-builder" / "codenames.txt")
        self.name_re = self._alt(self.names)
        self.code_re = self._alt(self.codenames)
        proto = (data.get("prototype") or {}).get("file")
        self.proto_name = proto if proto and xp(root / proto).is_file() else dcstate.deliverable_name(data, "prototype")
        self.totals: dict = {}
        self.counts = self._register_counts()
        self.vendor_ok = self._vendor_corpus()
        # Internal pieces (Instant Expert, Solution Blueprint, For PDX) may discuss the industry's
        # vendors; everything the client sees, and the script that is said out loud, may not.
        self.internal = set()
        for kind in ("instantExpert", "solutionBlueprint"):
            try:
                self.internal.add(dcstate.deliverable_name(data, kind))
            except Exception:
                pass

    def _vendor_corpus(self) -> str:
        """What the customer's own files say (the intake digests) plus the sourced confirmations."""
        parts = []
        r = self.root / "01_Research"
        for p in [r / "input-digests.md", *sorted((r / "digests").glob("*.md"))] if r.is_dir() else []:
            try:
                parts.append(p.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                pass
        conf = self.root / ".demo-builder" / "confirmed-systems.txt"
        for line in self._list(conf):
            bits = [b.strip() for b in line.split("|")]
            if len(bits) >= 2 and bits[1]:      # a name with a source (file reference or url)
                parts.append(bits[0])
        return "\n".join(parts)

    @staticmethod
    def _list(p: Path) -> list[str]:
        if not p.is_file():
            return []
        out = []
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and len(line) >= 2:
                out.append(line)
        return out

    @staticmethod
    def _alt(items: list[str]) -> re.Pattern | None:
        if not items:
            return None
        pats = sorted({re.escape(x).replace(r"\ ", r"\s+") for x in items}, key=len, reverse=True)
        return re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(pats) + r")(?![A-Za-z0-9])", re.I)

    def add(self, check: str, rel: str, where: str, match: str, context: str, detail: str):
        self.findings.append({"check": check, "file": rel, "where": where, "match": match,
                              "context": re.sub(r"\s+", " ", context).strip()[:110], "detail": detail})

    # -------------------------------------------------------------- file selection
    def files(self) -> list[tuple[Path, str]]:
        root, out = self.root, []
        for p in sorted(root.iterdir()):
            if xp(p).is_file() and not p.name.startswith(".") and p.name.lower() not in LOCAL_ONLY \
                    and p.suffix.lower() in TEXT_EXT | BINARY_DOC_EXT:
                out.append(p)
        for sub in ("03_Prototype", "04_Demo", "05_BRD/build"):
            base = root / sub
            if not base.is_dir():
                continue
            for p in sorted(base.rglob("*")):
                if not xp(p).is_file() or p.suffix.lower() not in TEXT_EXT | BINARY_DOC_EXT:
                    continue
                rel_parts = p.relative_to(root).parts
                if sub == "03_Prototype" and len(rel_parts) > 2 and rel_parts[1] in SKIP_PROTO_SUB:
                    continue
                if REVIEW_DIR in rel_parts[1:-1]:
                    continue
                out.append(p)
        return [(p, p.relative_to(root).as_posix()) for p in out]

    def role(self, rel: str) -> str:
        if rel == self.proto_name or rel.startswith("03_Prototype/src/"):
            return "prototype"
        if rel.endswith(".xlsx"):
            return "workbook"
        return "document"

    # -------------------------------------------------------------- checks
    def check_names(self):
        """Dashes and private names in every file and folder name in the project."""
        for p in self.root.rglob("*"):
            rel = p.relative_to(self.root)
            if rel.parts and rel.parts[0] in SKIP_NAME_DIRS:
                continue
            if any(part in SKIP_NAME_DIRS for part in rel.parts[:-1]):
                continue
            m = DASH_CHARS.search(p.name)
            if m:
                self.add("dash", rel.as_posix(), "file name", m.group(), p.name,
                         f"{'folder' if xp(p).is_dir() else 'file'} name contains an {'em' if m.group() == chr(0x2014) else 'en'} dash")
            if self.name_re:
                m = self.name_re.search(p.stem)
                if m:
                    self.add("name", rel.as_posix(), "file name", m.group(), p.name, "a private name in a file name")

    def check_raw(self, doc: Doc, role: str):
        """Dashes, personal data, private names, external URLs over the raw content."""
        if doc.raw is not None:
            text, starts = doc.raw, line_starts(doc.raw)

            def where(off):
                return f"line {line_of(starts, off)}"
            units = [(text, where)]
        else:
            units = [(s.text, (lambda off, w=s.where: w)) for s in doc.segs]
        for text, where in units:
            for m in DASH_RE.finditer(text):
                g = m.group()
                kind = "en" if any(x in g.lower() for x in ("2013", "ndash", "8211", "\u2013")) else "em"
                form = "character" if len(g) == 1 else "escape" if g.startswith("\\") else "HTML entity"
                self.add("dash", doc.rel, where(m.start()), g, text[max(0, m.start() - 40):m.end() + 40],
                         f"{kind} dash ({form})")
            for m in EMAIL_RE.finditer(text):
                domain = m.group().rsplit("@", 1)[1]
                if FICTIONAL_DOMAIN.search(domain):
                    continue
                self.add("personal", doc.rel, where(m.start()), m.group(), text[max(0, m.start() - 40):m.end() + 30],
                         "email address")
            for rx in PHONE_RES:
                for m in rx.finditer(text):
                    if fictional_phone(m.group()):
                        continue
                    self.add("personal", doc.rel, where(m.start()), m.group(), text[max(0, m.start() - 40):m.end() + 30],
                             "Australian phone number")
            if self.name_re:
                for m in self.name_re.finditer(text):
                    self.add("name", doc.rel, where(m.start()), m.group(), text[max(0, m.start() - 40):m.end() + 40],
                             "a real person's name from private-names.txt")
            if role == "prototype":
                for m in PERSONA_RE.finditer(text):
                    if not LABEL_RE.fullmatch(m.group(2).strip()):
                        self.add("madeup", doc.rel, where(m.start()), m.group(2), text[max(0, m.start() - 30):m.end() + 30],
                                 "a made-up personal name: use a role label such as \"Admin 1\" or \"Consultant A\"")
                for m in URL_RE.finditer(text):
                    if URL_OK.match(m.group()):
                        continue
                    self.add("external", doc.rel, where(m.start()), m.group()[:90], text[max(0, m.start() - 50):m.end() + 10],
                             "outside address in the prototype (it must work offline)")

    def check_segments(self, doc: Doc, role: str):
        for s in doc.segs:
            t = s.text
            checks = [("AI speak", AI_RE), ("contract speak", CONTRACT_RE), ("price framing", COST_RE)]
            if role == "document":
                checks.append(("price framing", PRICE_RE))
            for label, rx in checks:
                for m in rx.finditer(t):
                    self.add("phrase", doc.rel, s.where, m.group(), t[max(0, m.start() - 50):m.end() + 50], label)
            if role == "prototype" and not s.briefing:
                for m in LEAK_RE.finditer(t):
                    g = m.group()
                    if g.upper() in LEAK_CASED and g != g.upper():
                        continue
                    self.add("leak", doc.rel, s.where, g, t[max(0, m.start() - 50):m.end() + 50],
                             "internal, presenter or scope wording on a customer-visible screen")
                if self.code_re:
                    for m in self.code_re.finditer(t):
                        self.add("leak", doc.rel, s.where, m.group(), t[max(0, m.start() - 50):m.end() + 50],
                                 "a codename from codenames.txt on a customer-visible screen")
            for m in (VENDOR_RE.finditer(t) if doc.rel not in self.internal and not s.briefing
                      and not doc.rel.startswith("04_Demo/expert/") else ()):
                g = m.group()
                if re.search(r"(?<![A-Za-z0-9])" + re.escape(g) + r"(?![A-Za-z0-9])", self.vendor_ok):
                    continue
                if HEDGE_RE.search(t):
                    continue
                self.add("vendor", doc.rel, s.where, g, t[max(0, m.start() - 50):m.end() + 50],
                         "a platform or vendor the customer never named: say it generically and add it as an "
                         "open question, or record its source in confirmed-systems.txt")
            if self.counts and role != "workbook":
                self.check_counts(doc, s)

    def _register_counts(self) -> dict | None:
        p = self.root / "02_Requirements" / "reqs.json"
        if not p.is_file():
            return None
        try:
            reg = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            return None
        reqs = reg.get("requirements") or []
        rc = {len(reqs)}
        for key in ("area", "class", "phase", "moscow", "workPackage", "size"):
            rc |= set(Counter(str(r.get(key)) for r in reqs).values())
        for key in ("roles", "screens"):
            rc |= set(Counter(x for r in reqs for x in (r.get(key) or [])).values())
        for a, b in (("phase", "class"), ("phase", "moscow"), ("area", "class"), ("area", "phase"),
                     ("class", "moscow"), ("area", "moscow")):
            rc |= set(Counter((str(r.get(a)), str(r.get(b))) for r in reqs).values())
        wps = reg.get("workPackages") or []
        decs = reg.get("decisions") or []
        open_dec = sum(1 for d in decs if not d.get("answer"))
        open_q = sum(1 for r in reqs if r.get("openQuestion"))
        ints = reg.get("integrations") or []
        screens = {s for r in reqs for s in (r.get("screens") or [])}
        screen_counts = {len(screens)}
        hp = self.root / "03_Prototype" / "qa" / "hashes.json"
        if hp.is_file():   # the prototype's own screen list (shots.py --hashes)
            try:
                screen_counts.add(len({t.get("screen") for t in json.loads(hp.read_text(encoding="utf-8"))
                                       if t.get("kind") == "screen"}))
            except (ValueError, AttributeError):
                pass
        cp = self.root / "02_Requirements" / "counts.json"
        if cp.is_file():   # written by reqs_check.py
            try:
                cj = json.loads(cp.read_text(encoding="utf-8"))
                for k in ("requirements", "demoed"):
                    if isinstance(cj.get(k), int):
                        rc.add(cj[k])
                for k, v in cj.items():
                    if k.startswith("by") and isinstance(v, dict):
                        rc |= {x for x in v.values() if isinstance(x, int)}
            except ValueError:
                pass
        rules = len(reg.get("rules") or [])
        totals = {"requirement": len(reqs), "role": len(reg.get("roles") or []), "work package": len(wps),
                  "decision": len(decs), "open question": open_q + open_dec, "business rule": rules,
                  "rule": rules, "integration": len(ints), "screen": len(screens),
                  "area": len(reg.get("areas") or [])}
        self.totals = totals
        return {
            "requirement": rc,
            "role": {totals["role"]},
            "work package": {len(wps)} | set(Counter(w.get("size") for w in wps).values()),
            "decision": {len(decs), open_dec, len(decs) - open_dec},
            "open question": {open_q, open_dec, open_q + open_dec},
            "business rule": {rules}, "rule": {rules},
            "integration": {len(ints)} | set(Counter(i.get("direction") for i in ints).values()),
            "screen": screen_counts,
            "area": {totals["area"]},
        }

    def check_counts(self, doc: Doc, s: Seg):
        for m in COUNT_RE.finditer(s.text):
            n = int(m.group(1))
            if n <= 1:
                continue
            before = s.text[max(0, m.start() - 12):m.start()]
            if COUNT_PREFIX.search(before):
                continue
            noun = re.sub(r"\s+", " ", m.group(2).lower())
            noun = noun[:-1] if noun.endswith("s") else noun
            allowed = self.counts.get(noun)
            if allowed is None or n in allowed:
                continue
            self.add("counts", doc.rel, s.where, m.group(0), s.text[max(0, m.start() - 40):m.end() + 40],
                     f"the register has {self.totals.get(noun)} {noun}s in total, and no group of {n} either")

    def check_overlay(self):
        """No deliverable may carry the refine loop's review overlay (make_review.py --check)."""
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "refine"))
            import make_review  # noqa: E402
        except Exception as e:  # an older _tools without the refine loop: nothing to check
            self.notes.append(f"review overlay not checked ({type(e).__name__}: the refine tools are missing; "
                              "run scaffold.py --force-tools)")
            return
        for rel in make_review.check(self.root):
            self.add("overlay", rel, "", "Feedback button", rel,
                     "carries the review overlay (made for the refine loop); rebuild it from its source")

    # -------------------------------------------------------------- run
    def check_masks(self):
        """Customer screenshots that show real names must be masked before use (qa/mask_names.py)."""
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import mask_names  # noqa: E402
        except Exception as e:  # an older _tools: nothing to check
            self.notes.append(f"screenshot masks not checked ({type(e).__name__})")
            return
        st = mask_names.status(self.root)
        for r in st["files"]:
            if r["state"] in ("needs boxes", "needs apply"):
                self.add("masks", r["file"], "", r["state"], r.get("where", ""),
                         "a screenshot with real names that has no masked copy yet")
        originals = {r["file"] for r in st["files"] if r["state"] != "clear"}
        for hit in mask_names.sources_pointing_at(self.root, originals):
            self.add("masks", hit.split(" uses ")[0], "", hit.split(" uses ")[-1], hit,
                     "uses the unmasked original: use the masked copy")

    def run(self, only: list[tuple[Path, str]] | None = None) -> list[dict]:
        if only is None:
            self.check_names()
            self.check_overlay()
            self.check_masks()
        for path, rel in (only if only is not None else self.files()):
            doc = Doc(path, rel)
            self.files_read += 1
            if doc.error:
                self.add("unreadable", rel, "", "", "", f"could not be read: {doc.error}")
                continue
            role = self.role(rel)
            self.check_raw(doc, role)
            self.check_segments(doc, role)
        return self.findings


def fictional_phone(s: str) -> bool:
    d = re.sub(r"\D", "", s)
    if d.startswith("61"):
        d = "0" + d[2:]
    if re.fullmatch(r"049157[0-2]\d{3}", d):            # ACMA fictional mobile range
        return True
    if re.fullmatch(r"0[2378](5550|7010)\d{4}", d):      # ACMA fictional landline ranges
        return True
    return False


# ------------------------------------------------------------------ Artifact readiness

def strip_briefing(page: str) -> str:
    for ident, empty in (("dc-briefing-css", ""), ("dc-briefing-js", ""), ("dc-briefing-data", "null")):
        rx = re.compile(r"(<(style|script)\b[^>]*\bid=[\"']" + ident + r"[\"'][^>]*>)(.*?)(</\2>)", re.S | re.I)
        page = rx.sub(lambda m: m.group(1) + empty + m.group(4), page)
    return page


def artifact_check(root: Path, data: dict, sweep: Sweep) -> tuple[list[str], list[str], Path | None]:
    """Returns (problems, notes, copy_path)."""
    problems, notes = [], []
    proto = root / sweep.proto_name
    if not xp(proto).is_file():
        return [f"no prototype at {proto.name}"], notes, None
    page = xp(proto).read_text(encoding="utf-8", errors="replace")
    clean = strip_briefing(page)
    visible = " ".join(s.text for s in html_segments(strip_blobs(clean)) if not s.briefing)
    raw_vis = strip_blobs(clean)
    chip = re.search(r"(?<![A-Za-z])PROTOTYPE(?![A-Za-z])", visible + raw_vis) or re.search(
        r"(?:class|id)=[\"'][^\"']*(?:chip|badge|pill|tag|stamp)[^\"']*[\"'][^>]*>\s*prototype\s*<", raw_vis, re.I)
    if not chip:
        problems.append("no PROTOTYPE chip found")
    if not re.search(r"Prepared\s+by\s+PhoenixDX\s+for", visible, re.I):
        problems.append('no "Prepared by PhoenixDX for <customer>" credit line found')
    if not re.search(r"All\s+data\s+is\s+fictional", visible, re.I):
        problems.append('no "All data is fictional" line found')
    cust = (data.get("customer") or "").strip()
    logo_hits = re.findall(r"<(?:img|svg|image)\b[^>]*\blogo\b[^>]*>", raw_vis, re.I)
    logo_hits += re.findall(r"(?:alt|aria-label|title|class|id|src)\s*=\s*[\"'][^\"']*\blogo\b[^\"']*[\"']", raw_vis, re.I)
    if cust:
        logo_hits += re.findall(r"(?:alt|aria-label|title)\s*=\s*[\"'][^\"']*" + re.escape(cust) + r"[^\"']*[\"']", raw_vis, re.I)
    # v1: the customer's own logo is allowed when embedded the agreed way (embed_logo.py, data-customer-logo).
    logo_hits = [h for h in logo_hits if "customer-logo" not in h and "CUSTOMER_LOGO" not in h]
    if logo_hits:
        problems.append(f"possible logo or brand mark ({len(logo_hits)}): {logo_hits[0][:80]} (check by eye; "
                        "only the customer's own logo, embedded with embed_logo.py, may appear)")
    proto_findings = [f for f in sweep.findings if f["file"] == sweep.proto_name or f["file"].startswith("03_Prototype/src/")]
    for f in proto_findings:
        if f["check"] in ("name", "personal", "leak", "dash", "external", "vendor", "madeup"):
            problems.append(f"{f['check']}: {f['match']} ({f['where']})")
    out = root / "03_Prototype" / "artifact" / proto.name
    size = len(clean.encode("utf-8"))
    if size > 16 * 1024 * 1024:
        problems.append(f"the shareable copy is {size / 1048576:.1f} MB; the limit is 16 MB")
    if problems:
        return problems, notes, None
    out.parent.mkdir(parents=True, exist_ok=True)
    xp(out).write_text(clean, encoding="utf-8", newline="\n")
    notes.append(f"shareable copy without the For PDX briefing: {out} ({size / 1048576:.2f} MB)")
    return problems, notes, out


# ------------------------------------------------------------------ main

def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Language, privacy and audience sweep.")
    ap.add_argument("--project", help="project root (default: found from the current folder)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--artifact", action="store_true", help="check the prototype is fit for a private Artifact")
    ap.add_argument("--max", type=int, default=12, help="lines shown per check and file in the plain report")
    args = ap.parse_args(argv)
    root = Path(args.project).resolve() if args.project else dcstate.require_root()
    data = dcstate.normalise(dcstate.load(root))
    sw = Sweep(root, data)
    if args.artifact:
        proto = root / sw.proto_name
        sw.run([(proto, sw.proto_name)] if xp(proto).is_file() else [])
        problems, notes, out = artifact_check(root, data, sw)
        if args.json:
            print(json.dumps({"ok": not problems, "problems": problems, "copy": str(out) if out else None}, indent=1))
        else:
            print("Artifact check: " + ("ready" if not problems else f"NOT ready, {len(problems)} problem(s)"))
            for p in problems:
                print(f"  - {p}")
            for n in notes:
                print(f"  {n}")
        return 0 if not problems else 1
    findings = sw.run()
    by = Counter(f["check"] for f in findings)
    if args.json:
        print(json.dumps({"ok": not findings, "filesRead": sw.files_read, "counts": dict(by),
                          "privateNames": len(sw.names), "notes": sw.notes, "findings": findings[:1000]},
                         indent=1, ensure_ascii=False))
        return 1 if findings else 0
    print(f"Sweep: {sw.files_read} file(s) read, {len(sw.names)} private name(s) checked, "
          f"{len(findings)} problem(s)" + (f" ({', '.join(f'{k} {v}' for k, v in by.most_common())})" if findings else "."))
    for n in sw.notes:
        print(f"Note: {n}")
    groups: dict[tuple, list] = {}
    for f in findings:
        groups.setdefault((f["check"], f["file"]), []).append(f)
    for (check, file), items in sorted(groups.items()):
        print(f"\n{check} | {file} | {len(items)}")
        for f in items[:args.max]:
            where = f" [{f['where']}]" if f["where"] else ""
            print(f"  {f['detail']}{where}: \"{f['match']}\"  ...{f['context']}...")
        if len(items) > args.max:
            print(f"  ... and {len(items) - args.max} more")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
