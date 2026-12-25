"""Metadata extraction at ingest time + natural-language filter extraction at query time."""
import re
from datetime import date, timedelta

MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"])}
_MON = "|".join(MONTHS)

DOC_TYPES = ["incident", "meeting", "weekly_update", "vendor_memo", "policy", "handover",
             "customer_feedback", "email", "contract", "report", "document"]

# classification of an uploaded document (title first, then the head of the text)
TYPE_PATTERNS = [
    ("incident", r"incident report|post-?mortem|\binc-\d+"),
    ("meeting", r"meeting notes|minutes of|meeting minutes|meeting note"),
    ("weekly_update", r"weekly update|status update"),
    ("handover", r"handover|hand-over"),
    ("customer_feedback", r"customer feedback|feedback summary"),
    ("email", r"email thread|^from:"),
    ("policy", r"\bpolic(?:y|ies)\b|handbook"),
    ("vendor_memo", r"vendor|decision memo|^memo|migration report|proposal"),
    ("contract", r"\bcontract\b|\blease\b|agreement"),
    ("report", r"\breport\b"),
]
TYPE_ALIASES = {"meeting note": "meeting", "meeting notes": "meeting", "weekly update": "weekly_update",
                "vendor memo": "vendor_memo", "customer feedback": "customer_feedback"}

# words in a *question* that hint at a document type (used as SOFT filters)
NL_TYPE = {
    "incident": r"\b(incidents?|outages?|post-?mortems?)\b",
    "meeting": r"\bmeetings?\b|\bminutes\b",
    "weekly_update": r"weekly updates?|status updates?",
    "policy": r"\bpolic(?:y|ies)\b|handbook",
    "handover": r"\bhand-?over\b",
    "customer_feedback": r"customer feedback|feedback summar|customers? (?:said|complain\w*|asked)",
    "email": r"\be-?mails?\b",
    "contract": r"\bcontracts?\b|\bleases?\b|\bagreements?\b",
    "report": r"\breports?\b",
    "vendor_memo": r"vendor (?:memo|decision|review|change)|changed? (?:our )?[\w ]{0,20}vendor",
}


def _parse_date(text: str):
    m = re.search(rf"\b(\d{{1,2}})\s+({_MON})\s+(\d{{4}})\b", text, re.I)
    if m:
        return date(int(m[3]), MONTHS[m[2].lower()], int(m[1]))
    m = re.search(rf"\b({_MON})\s+(\d{{1,2}}),?\s+(\d{{4}})\b", text, re.I)
    if m:
        return date(int(m[3]), MONTHS[m[1].lower()], int(m[2]))
    m = re.search(r"\b(20\d\d)-(\d\d)-(\d\d)\b", text)
    if m:
        try:
            return date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            return None
    return None


def _field(text: str, key: str):
    m = re.search(rf"^{key}\s*:\s*(.+?)\s*$", text, re.I | re.M)
    return m.group(1).strip() if m else None


def extract_decision(text: str, doc_type: str, author: str | None):
    """Explicit 'Decision:' record if present, otherwise a light heuristic on meetings/contracts."""
    dec = _field(text, "decision")
    if dec:
        return {"decision": dec, "owner": (_field(text, r"decision owner") or author or "").lower() or None,
                "reason": _field(text, "reason") or "", "status": _field(text, "decision status") or "Active"}
    if doc_type in ("meeting", "contract", "vendor_memo"):
        m = re.search(r"([^.\n]*\b(?:agreed|decided|voted|approved)\b[^.\n]*\.)(?:\s+([^\n]*?\.))?", text)
        if m:
            return {"decision": m.group(1).strip(), "owner": author, "reason": (m.group(2) or "").strip(), "status": "Active"}
    return None


def extract_meta(filename: str, pages: list[tuple[int, str]]) -> dict:
    text = pages[0][1] if pages else ""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    title = (lines[0] if lines else filename)[:140]
    head = text[:800]
    tl = title.lower()
    doc_type = "document"
    declared = (_field(head, "type") or "").lower().replace("_", " ")
    declared = TYPE_ALIASES.get(declared, declared.replace(" ", "_"))
    if declared in DOC_TYPES:
        doc_type = declared
    else:
        for t, pat in TYPE_PATTERNS:
            if re.search(pat, tl, re.I | re.M):
                doc_type = t
                break
        else:
            for t, pat in TYPE_PATTERNS:
                if re.search(pat, head[:300].lower(), re.I | re.M):
                    doc_type = t
                    break
    d = _parse_date(head) or _parse_date(filename)
    year = d.year if d else None
    if year is None:
        y = re.search(r"\b(20[12]\d)\b", head)
        year = int(y[1]) if y else None
    am = re.search(r"^(?:from|owner|prepared by|incident lead|author)\s*:\s*([A-Z][\w'.\- ]+?)(?:,|$)",
                   head, re.I | re.M)
    pm = re.search(r"\bProject\s+([A-Z][a-z]+)\b", title + "\n" + head)
    rm = re.search(r"^(?:from|owner|prepared by|author)\s*:\s*[^,\n]+,\s*([^\n]+)$", head, re.I | re.M)
    author = am[1].strip().lower() if am else None
    return {"title": title, "doc_type": doc_type,
            "date": d.isoformat() if d else None, "date_ord": d.toordinal() if d else None,
            "year": year, "project": pm[1].lower() if pm else None, "author": author,
            "author_role": rm[1].strip() if rm else None, "dept": _field(head, "department"),
            "joined": (lambda j: j.isoformat() if j else None)(_parse_date(_field(text, "joined") or "")),
            "decision": extract_decision(text, doc_type, author), "milestone": _field(text, "milestone"),
            "departure": bool(re.search(r"\b(handover notes|farewell)\b", title, re.I)
                              or re.search(r"\bmy last (working )?day\b|^last working day\s*:", head[:600], re.I | re.M))}


# ---------------------------------------------------------------- query-time filters
def _qrange(year: int, q: int):
    start = date(year, 3 * q - 2, 1)
    end = (date(year + 1, 1, 1) if q == 4 else date(year, 3 * q + 1, 1)) - timedelta(days=1)
    return start, end


def extract_filters(question: str, facets: dict, today: date | None = None):
    """Turn words in the question into metadata filters. Returns (filters, reasons).
    These are SOFT filters: the pipeline retries without them if they hide the answer."""
    today = today or date.today()
    q = question.lower()
    f, why = {}, []

    hits = [t for t, pat in NL_TYPE.items() if re.search(pat, q)]
    if len(hits) == 1:
        f["doc_type"] = hits[0]; why.append(f"type={hits[0]}")

    years = sorted({int(y) for y in re.findall(r"\b(20[2-3]\d)\b", question)})
    qm = re.search(r"\bq([1-4])\b", q)
    if qm and len(years) == 1:
        s, e = _qrange(years[0], int(qm[1]))
        f["date_from"], f["date_to"] = s.isoformat(), e.isoformat(); why.append(f"Q{qm[1]} {years[0]}")
    elif len(years) == 1:
        f["year"] = years[0]; why.append(f"year={years[0]}")
    elif len(years) > 1:
        f["date_from"], f["date_to"] = date(years[0], 1, 1).isoformat(), date(years[-1], 12, 31).isoformat()
        why.append(f"{years[0]}-{years[-1]}")
    else:
        if "last year" in q:
            f["year"] = today.year - 1; why.append("last year")
        elif "this year" in q:
            f["year"] = today.year; why.append("this year")
        elif "last month" in q:
            first = today.replace(day=1); end = first - timedelta(days=1)
            f["date_from"], f["date_to"] = end.replace(day=1).isoformat(), end.isoformat(); why.append("last month")
        elif "this month" in q:
            f["date_from"], f["date_to"] = today.replace(day=1).isoformat(), today.isoformat(); why.append("this month")
        else:
            m = re.search(r"(?:last|past)\s+(\d+)\s+(day|week|month)s?", q)
            if m:
                days = int(m[1]) * {"day": 1, "week": 7, "month": 30}[m[2]]
                f["date_from"], f["date_to"] = (today - timedelta(days=days)).isoformat(), today.isoformat()
                why.append(f"last {m[1]} {m[2]}s")

    projs = [p for p in facets.get("project", {}) if re.search(rf"\b{re.escape(p)}\b", q)]
    if len(projs) == 1:
        f["project"] = projs[0]; why.append(f"project={projs[0]}")

    auth = []
    for a in facets.get("author", {}):
        toks = [t for t in a.split() if len(t) >= 4]
        if a in q or any(re.search(rf"\b{re.escape(t)}\b", q) for t in toks):
            auth.append(a)
    if len(auth) == 1:
        f["author"] = auth[0]; why.append(f"author={auth[0]}")
    return f, why


FILTER_KEYS = {"doc_type", "year", "project", "author", "date_from", "date_to", "doc_ids", "doc_name"}


def clean_filters(f: dict | None, known_doc_ids=None) -> dict:
    """Whitelist and validate filters coming from users or from the LLM."""
    out = {}
    for k, v in (f or {}).items():
        if k not in FILTER_KEYS or v in (None, "", [], "string"):
            continue
        if k == "doc_type" and v in DOC_TYPES:
            out[k] = v
        elif k == "year":
            try:
                y = int(v)
                if 1990 <= y <= 2100:
                    out[k] = y
            except (TypeError, ValueError):
                pass
        elif k in ("project", "author", "doc_name"):
            out[k] = str(v).strip().lower() if k != "doc_name" else str(v).strip()
        elif k in ("date_from", "date_to"):
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v)):
                out[k] = str(v)
        elif k == "doc_ids" and isinstance(v, list):
            ids = [str(x) for x in v if known_doc_ids is None or str(x) in known_doc_ids]
            if ids:
                out[k] = ids
    return out
