"""Tool registry, per-question tool filtering (routing), argument validation, and tool implementations."""
import ast, json, operator, re
from dataclasses import dataclass, field
from typing import Callable
from . import config, meta as M
from .rag import store

TYPES = M.DOC_TYPES
FILTER_PROPS = {
    "doc_type": {"type": "string", "enum": TYPES, "description": "Only this kind of document"},
    "year": {"type": "integer", "description": "Only documents from this year"},
    "date_from": {"type": "string", "description": "ISO date YYYY-MM-DD, inclusive lower bound"},
    "date_to": {"type": "string", "description": "ISO date YYYY-MM-DD, inclusive upper bound"},
    "project": {"type": "string", "description": "Project name, e.g. atlas"},
    "author": {"type": "string", "description": "Author / owner full name, lowercase"},
}


class SourceBook:
    """Numbers every excerpt shown to the model so the final answer can cite [n]."""
    def __init__(self):
        self.items: list[dict] = []
        self._idx: dict[str, int] = {}

    def add(self, hit: dict) -> int:
        key = hit["cid"]
        if key not in self._idx:
            self.items.append(hit)
            self._idx[key] = len(self.items)
        return self._idx[key]


@dataclass
class Ctx:
    book: SourceBook
    hard: dict = field(default_factory=dict)   # filters the caller forced; the model cannot override them


@dataclass
class Tool:
    name: str
    description: str
    properties: dict
    required: list
    fn: Callable
    triggers: str = ""          # regex: question words that make this tool relevant
    always: bool = False

    def schema(self):
        return {"type": "function", "function": {"name": self.name, "description": self.description,
                "parameters": {"type": "object", "properties": self.properties, "required": self.required}}}


def _fmt_hits(hits, ctx: Ctx, cap=900) -> str:
    if not hits:
        return "No matching excerpts."
    out = []
    for h in hits:
        n = ctx.book.add(h)
        out.append(f"[{n}] ({h['title']}, {h['date'] or 'no date'}, {h['doc_type']})\n{(h['context'] or h['text'])[:cap]}")
    return "\n\n".join(out)


# ---------------------------------------------------------------- tool implementations
def t_search(a, ctx: Ctx):
    f = {**{k: a[k] for k in FILTER_PROPS if k in a}, **ctx.hard}
    res = store.search(a["query"], k=min(int(a.get("limit", 4)), 8), filters=f)
    hits = res["hits"]
    if not hits and f != ctx.hard:      # filters hid everything: retry with only the forced ones
        hits = store.search(a["query"], k=4, filters=ctx.hard)["hits"]
        return "(no match with those filters, showing unfiltered results)\n" + _fmt_hits(hits, ctx)
    return _fmt_hits(hits, ctx)


def t_list(a, ctx: Ctx):
    rows = [d for d in store.docs.values()
            if all(d.get(k) == a[k] for k in ("doc_type", "year", "project") if k in a)]
    rows.sort(key=lambda d: d.get("date") or "")
    lim = min(int(a.get("limit", 15)), 40)
    lines = [f"{d['id']} | {d['title'][:70]} | {d['doc_type']} | {d.get('date') or '-'}" for d in rows[:lim]]
    return f"{len(rows)} matching documents (showing {len(lines)}):\n" + "\n".join(lines)


def t_count(a, ctx: Ctx):
    rows = [d for d in store.docs.values()
            if all(d.get(k) == a[k] for k in ("doc_type", "year", "project") if k in a)]
    g = a.get("group_by")
    if not g:
        return json.dumps({"total": len(rows)})
    counts: dict = {}
    for d in rows:
        counts[str(d.get(g))] = counts.get(str(d.get(g)), 0) + 1
    return json.dumps({"total": len(rows), "by_" + g: dict(sorted(counts.items(), key=lambda x: -x[1]))})


def t_get(a, ctx: Ctx):
    text = store.get_document_text(a["doc_id"])
    if text is None:
        return "Unknown doc_id. Use list_documents to find valid ids."
    d = store.docs[a["doc_id"]]
    hit = {"cid": f"doc:{a['doc_id']}", "doc_id": a["doc_id"], "doc_name": d["name"], "title": d["title"],
           "doc_type": d["doc_type"], "date": d.get("date"), "page": 1, "section": "", "text": text[:400],
           "context": text[:3000], "level": 1, "score": 1.0, "dense": None, "rerank": None}
    n = ctx.book.add(hit)
    return f"[{n}] ({d['title']})\n{text[:3000]}"


def t_timeline(a, ctx: Ctx):
    f = {**{k: a[k] for k in FILTER_PROPS if k in a}, **ctx.hard}
    hits = store.search(a["query"], k=8, filters=f, mmr=False)["hits"]
    hits.sort(key=lambda h: h["date"] or "")
    return "Chronological results:\n" + _fmt_hits(hits, ctx, cap=500)


def t_related(a, ctx: Ctx):
    if a["doc_id"] not in store.docs:
        return "Unknown doc_id."
    return json.dumps(store.similar(a["doc_id"], 5))


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg}


def _ev(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
        return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
        return _OPS[type(n.op)](_ev(n.left), _ev(n.right))
    if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
        return _OPS[type(n.op)](_ev(n.operand))
    raise ValueError("unsupported expression")


def t_calc(a, ctx: Ctx):
    expr = a["expression"].replace(",", "").replace("%", "/100")
    if len(expr) > 100:
        return "Expression too long."
    try:
        v = _ev(ast.parse(expr, mode="eval").body)
        if isinstance(v, (int, float)) and abs(v) > 1e15:
            return "Result too large."
        return str(round(v, 6))
    except Exception:
        return "Could not evaluate. Use only numbers and + - * / ** % ( )."


REGISTRY: dict[str, Tool] = {t.name: t for t in [
    Tool("search_documents", "Hybrid (keyword + semantic) search over the documents. Use metadata filters when the question "
         "names a document type, year, date range, project or author.",
         {"query": {"type": "string", "description": "What to look for"}, **FILTER_PROPS,
          "limit": {"type": "integer", "description": "1-8 excerpts"}}, ["query"], t_search, always=True),
    Tool("list_documents", "List documents (id, title, type, date), optionally filtered. Use for 'which documents...' questions.",
         {k: FILTER_PROPS[k] for k in ("doc_type", "year", "project")} | {"limit": {"type": "integer"}}, [], t_list,
         r"\b(list|which documents|what documents|show (me )?(all|the)|available|uploaded)\b"),
    Tool("count_documents", "Count documents, optionally grouped by doc_type, year, project or author. Use for 'how many' questions.",
         {k: FILTER_PROPS[k] for k in ("doc_type", "year", "project")} |
         {"group_by": {"type": "string", "enum": ["doc_type", "year", "project", "author"]}}, [], t_count,
         r"\b(how many|count|number of|total number|per year|per project|breakdown|distribution)\b"),
    Tool("get_document", "Read the full text of one document by its doc_id (from list_documents or earlier results).",
         {"doc_id": {"type": "string"}}, ["doc_id"], t_get,
         r"\b(full document|whole document|entire|read the document|complete text)\b|\b[0-9a-f]{8}\b"),
    Tool("timeline", "Find documents about a topic and return them in date order. Use for 'how did X change over time'.",
         {"query": {"type": "string"}, **FILTER_PROPS}, ["query"], t_timeline,
         r"\b(over time|timeline|history|evolv\w+|chronolog\w+|trend|since|progress(ion)?|changed? (from|between)|before and after)\b"),
    Tool("find_related", "Find documents similar to a given doc_id.",
         {"doc_id": {"type": "string"}}, ["doc_id"], t_related, r"\b(similar|related|like this|other documents about)\b"),
    Tool("calculate", "Evaluate arithmetic safely (sums, percentages, differences) after collecting numbers from the documents.",
         {"expression": {"type": "string"}}, ["expression"], t_calc,
         r"\b(sum|total (cost|budget|spend)|percent\w*|average|difference|increase|decrease|ratio|combined|how much more)\b|\d\s*[-+*/]\s*\d"),
]}


# ---------------------------------------------------------------- tool filtering
def select_tools(question: str, max_tools: int = 4) -> list[Tool]:
    """Expose only the tools that look relevant (fewer tools = fewer wrong calls, fewer tokens)."""
    q = question.lower()
    scored = []
    for t in REGISTRY.values():
        if t.always:
            continue
        n = len(re.findall(t.triggers, q)) if t.triggers else 0
        if n:
            scored.append((n, t))
    scored.sort(key=lambda x: -x[0])
    return [REGISTRY["search_documents"]] + [t for _, t in scored[: max_tools - 1]]


def needs_agent(question: str) -> bool:
    return len(select_tools(question)) > 1 or len(re.findall(r"\b(and|then|compare|versus|vs)\b", question.lower())) >= 2


def validate_args(tool: Tool, args) -> tuple[dict | None, str | None]:
    """Whitelist, type-check and clamp arguments produced by the model."""
    if not isinstance(args, dict):
        return None, "Arguments must be a JSON object."
    clean = {}
    for k, v in args.items():
        spec = tool.properties.get(k)
        if spec is None or v in (None, ""):
            continue
        t = spec.get("type")
        try:
            if t == "integer":
                v = int(v)
            elif t == "string":
                v = str(v).strip()
        except (TypeError, ValueError):
            return None, f"Argument '{k}' must be {t}."
        if "enum" in spec and v not in spec["enum"]:
            return None, f"Argument '{k}' must be one of {spec['enum']}."
        if k == "limit":
            v = max(1, min(v, 8 if tool.name != "list_documents" else 40))
        if k == "year" and not 1990 <= v <= 2100:
            return None, "Invalid year."
        if k in ("date_from", "date_to") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            return None, f"'{k}' must look like YYYY-MM-DD."
        if k in ("project", "author"):
            v = v.lower()
        clean[k] = v
    missing = [r for r in tool.required if r not in clean]
    if missing:
        return None, f"Missing required argument(s): {missing}."
    if "doc_id" in clean and not re.fullmatch(r"[0-9a-f]{8}", clean["doc_id"]):
        return None, "doc_id must be an 8-character id from list_documents."
    return clean, None


def run_tool(name: str, args, ctx: Ctx) -> str:
    tool = REGISTRY.get(name)
    if not tool:
        return f"Unknown tool '{name}'. Available: {list(REGISTRY)}"
    clean, err = validate_args(tool, args)
    if err:
        return f"Error: {err}"
    try:
        return tool.fn(clean, ctx)
    except Exception as e:
        return f"Tool failed: {e}"
