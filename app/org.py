"""People, decisions, timeline and knowledge-risk views, derived from document metadata (no extra database)."""
import re
from collections import Counter
from datetime import date
from .rag import store

TIMELINE_FALLBACK_TYPES = ("contract", "policy", "report", "incident")


def _name(a):
    return a.title() if a else None


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")


def _docs_sorted(reverse=False):
    return sorted(store.docs.values(), key=lambda d: d.get("date") or "", reverse=reverse)


def _dept(d):
    return d.get("dept") or (d["project"].title() if d.get("project") else "General")


def _status(s):
    s = (s or "active").lower().replace(" ", "_")
    return {"completed": "closed", "complete": "closed", "done": "closed", "closed": "closed", "superseded": "superseded",
            "under_review": "under_review", "review": "under_review"}.get(s, "active")


def decisions() -> list[dict]:
    merged: dict[str, dict] = {}
    for d in _docs_sorted(reverse=True):
        dec = d.get("decision")
        if not dec:
            continue
        key = dec["decision"].lower().strip(" .")
        reason = dec.get("reason") or ""
        item = merged.setdefault(key, {
            "id": f"dec-{_slug(dec['decision'])[:40]}", "title": dec["decision"].rstrip("."), "date": d.get("date") or "",
            "owner": _name(dec.get("owner") or d.get("author")) or "Unknown", "status": _status(dec.get("status")),
            "summary": reason or d.get("snippet", "")[:180], "reasoning": reason or d.get("snippet", ""),
            "department": _dept(d), "source_doc_ids": [], "featured": False})
        item["source_doc_ids"].append(d["id"])
    out = list(merged.values())
    alumni = {p["name"] for p in people() if p["status"] == "alumni"}
    with_ms = {i for d in store.docs.values() if d.get("decision") and d.get("milestone") for i in [d["id"]]}
    cand = [x for x in out if x["owner"] in alumni]
    pick = next((x for x in cand if set(x["source_doc_ids"]) & with_ms), cand[0] if cand else (out[0] if out else None))
    if pick:
        pick["featured"] = True
    return out


def _category(title: str, doc: dict) -> str:
    t = title.lower()
    if re.search(r"\b(leaves|left|departs|retires)\b", t):
        return "departure"
    if re.search(r"\b(hired|joins|joined|starts)\b", t):
        return "hire"
    if doc.get("decision"):
        return "decision"
    if re.search(r"\b(grows|expands|opens|launch)", t):
        return "growth"
    return "milestone"


def timeline() -> list[dict]:
    ms = [d for d in _docs_sorted() if d.get("milestone")]
    rows = [(d["milestone"], d) for d in ms] or [(d["title"], d) for d in _docs_sorted()
                                                 if d.get("doc_type") in TIMELINE_FALLBACK_TYPES and d.get("date")][-40:]
    return [{"id": f"tl-{d['id']}", "year": int((d.get("date") or "0000")[:4]) or 0, "date": d.get("date") or "",
             "title": t, "description": d.get("snippet", "")[:200], "category": _category(t, d),
             "document_ids": [d["id"]]} for t, d in rows]


def people() -> list[dict]:
    docs = _docs_sorted()
    authored, dept_of, first_date, role, left = Counter(), {}, {}, {}, {}
    explicit_join, orphans = {}, Counter()
    for d in docs:
        a = d.get("author")
        if not a:
            continue
        authored[a] += 1
        dept_of.setdefault(a, Counter())[_dept(d)] += 1
        if d.get("date"):
            first_date.setdefault(a, d["date"])
        if d.get("author_role"):
            role[a] = d["author_role"]
        if d.get("departure"):
            left[a] = d.get("date") or ""
        if d.get("joined"):
            explicit_join[a] = d["joined"]
        if d.get("decision") or d.get("milestone"):
            orphans[a] += 1
    owned = Counter(dd["owner"].lower() for dd in decisions_raw())
    names = set(authored) | set(owned)
    total_dec = max(1, sum(owned.values()))
    total_doc = max(1, sum(authored.values()))
    out = []
    for n in names:
        joined = min([x for x in (explicit_join.get(n), first_date.get(n)) if x] or [""])
        alum = n in left
        end = date.fromisoformat(left[n]) if alum and left[n] else date.today()
        tenure = round((end - date.fromisoformat(joined)).days / 365.25, 1) if joined else 0.0
        base = 0.6 * owned.get(n, 0) / total_dec + 0.4 * authored.get(n, 0) / total_doc
        out.append({"id": _slug(n), "name": _name(n), "role": role.get(n, ""),
                    "department": dept_of[n].most_common(1)[0][0] if n in dept_of else "General",
                    "status": "alumni" if alum else "current", "joined": joined, "left": left.get(n) or None, "email": "",
                    "documents_authored": authored.get(n, 0), "decisions_owned": owned.get(n, 0),
                    "knowledge_risk": min(100, round(base * 100 * (3 if alum else 1.5))), "tenure_years": tenure,
                    "location": "", "successor": None, "orphans": orphans.get(n, 0)})
    for p in out:                                       # successor: first current colleague in the same department who started after
        if p["status"] == "alumni":
            nxt = sorted((q for q in out if q["status"] == "current" and q["department"] == p["department"]
                          and q["joined"] and q["joined"] >= (p["left"] or "")), key=lambda q: q["joined"])
            p["successor"] = nxt[0]["name"] if nxt else None
    return sorted(out, key=lambda p: (-p["documents_authored"], p["name"]))


def decisions_raw() -> list[dict]:
    """Distinct decisions with their raw owner, used for counting (avoids recursion with people())."""
    seen, out = set(), []
    for d in store.docs.values():
        dec = d.get("decision")
        if dec:
            k = dec["decision"].lower().strip(" .")
            if k not in seen:
                seen.add(k)
                out.append({"owner": (dec.get("owner") or d.get("author") or "unknown")})
    return out


def knowledge_risk() -> list[dict]:
    out = []
    for p in people():
        if p["knowledge_risk"] > 0:
            out.append({"id": p["id"], "name": p["name"], "department": p["department"], "role": p["role"],
                        "risk_score": p["knowledge_risk"], "documents_authored": p["documents_authored"],
                        "decisions_owned": p["decisions_owned"], "orphans_on_departure": p["orphans"],
                        "last_departure": p["left"]})
    return sorted(out, key=lambda x: -x["risk_score"])[:12]


def stats() -> dict:
    pp = people()
    return {"documents": len(store.docs), "people": len(pp), "alumni": sum(p["status"] == "alumni" for p in pp),
            "decisions": len(decisions_raw())}