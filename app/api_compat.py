"""/api/* endpoints expected by the web UI (public/api.js): chat (SSE), documents, people, decisions, timeline, risk."""
import json, re, time, uuid
from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from . import agent, config, ingest, org
from .meta import TYPE_ALIASES
from .rag import store

router = APIRouter(prefix="/api")
CONV: dict[str, list] = {}       # conversation_id -> [{"role","content"}]
MSGS: dict[str, dict] = {}       # message_id -> record (for feedback)
INTERNAL = {**TYPE_ALIASES, "meeting note": "meeting", "weekly update": "weekly_update", "vendor memo": "vendor_memo",
            "customer feedback": "customer_feedback"}
STEP_LABELS = {"retrieval": "Checking retrieval quality ({verdict})", "relaxed_soft_filters": "Relaxing filters",
               "rewrote_query": "Rewriting the question", "multi_query": "Searching with several phrasings"}
CONF = {"correct": "high", "ambiguous": "medium", "incorrect": "low"}


class ChatBody(BaseModel):
    query: str
    conversation_id: str | None = None
    mode: str = "auto"


class FeedbackBody(BaseModel):
    message_id: str | None = None
    rating: str


def _dept(d):
    return d.get("dept") or (d["project"].title() if d.get("project") else "General")


def doc_view(d: dict, text: bool = False) -> dict:
    date = d.get("date") or ""
    out = {"id": d["id"], "doc_id": d["id"], "title": d["title"], "doc_type": d["doc_type"],
           "date": date, "author": (d.get("author") or "").title() or "Unknown",
           "department": _dept(d), "year": int(date[:4]) if date[:4].isdigit() else 0,
           "snippet": d.get("snippet", ""), "body": d.get("snippet", "")}
    if text:
        out["body"] = store.get_document_text(d["id"]) or d.get("snippet", "")
    return out


def _cites(held, cache):
    out = [_citation(s, cache) for s in held]
    for i, c in enumerate(out, 1):
        c["id"] = i
    return out


def _citation(src: dict, n_text_cache: dict) -> dict:
    d = store.docs.get(src["doc_id"], {})
    v = doc_view(d) if d else {"id": src["doc_id"], "doc_id": src["doc_id"], "title": src["title"], "doc_type": src["doc_type"],
                               "date": src["date"] or "", "author": "Unknown", "department": "General", "snippet": ""}
    full = n_text_cache.setdefault(src["doc_id"], store.get_document_text(src["doc_id"]) or "")
    passage = src["snippet"].strip()
    if src.get("section") != "Document overview" and passage and passage[:120] in full:
        v["snippet"] = passage[:300] if passage[:300] in full else passage[:120]
    v["score"] = max(0.0, min(1.0, float(src.get("score") or 0)))
    v["id"] = src.get("n", 0)
    v["doc_id"] = src["doc_id"]
    v.pop("body", None); v.pop("year", None)
    return v


def _follow_ups(citations: list[dict]) -> list[str]:
    seen, out = {citations[0]["id"]} if citations else set(), []
    for c in citations[1:]:
        if c["id"] not in seen and len(out) < 2:
            seen.add(c["id"]); out.append(f"What does \"{c['title'][:70]}\" say?")
    return out


def _renumber(text: str, sources: list[dict]):
    """Agent answers cite original excerpt numbers; the UI maps [n] to the n-th citation, so renumber to list order."""
    mp = {s["n"]: i + 1 for i, s in enumerate(sources)}
    return re.sub(r"\[(\d+)\]", lambda m: f"[{mp.get(int(m[1]), m[1])}]", text)


def _sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _run(body: ChatBody):
    """Generator of ('citations'|'token'|'done', payload). Raises on LLM failure so the UI can fall back."""
    from .main import AskRequest
    conv = body.conversation_id or uuid.uuid4().hex[:12]
    hist = CONV.setdefault(conv, [])
    req = AskRequest(question=body.query, mode=body.mode if body.mode in ("auto", "fast", "agent") else "auto",
                     history=hist[-6:])
    mode, verdict, held, answer, cache, notice = "fast", None, None, [], {}, False
    yield "step", "Searching the archive"
    for ev in agent.events(req):
        t = ev["type"]
        if t == "notice":
            notice = True
            yield "citations", []
        elif t == "plan":
            mode = ev["mode"]
        elif t == "step":
            if ev["step"] == "retrieval":
                verdict = ev["verdict"]
            if ev["step"] == "tool":
                yield "step", f"Using tool: {ev['tool']}"
            elif ev["step"] in STEP_LABELS:
                yield "step", STEP_LABELS[ev["step"]].format(verdict=ev.get("verdict", ""))
        elif t == "error":
            raise RuntimeError(ev["error"])
        elif t == "sources":
            held = ev["sources"]
            if mode != "agent":
                yield "citations", _cites(held, cache)
        elif t == "token":
            if mode == "agent" and held is not None:
                text = _renumber(ev["text"], held)
                yield "citations", _cites(held, cache)
                ev = {**ev, "text": text}
                held = None
            answer.append(ev["text"])
            yield "token", ev["text"]
    mid = uuid.uuid4().hex[:12]
    final = "".join(answer)
    hist += [{"role": "user", "content": body.query}, {"role": "assistant", "content": final}]
    del hist[:-12]
    MSGS[mid] = {"conversation_id": conv, "query": body.query, "answer": final}
    yield "done", {"conversation_id": conv, "message_id": mid,
                   "confidence": CONF.get(verdict, "medium"), "mode": mode, "notice": notice}


@router.post("/chat/stream")
def chat_stream(body: ChatBody):
    def gen():
        cites = []
        for kind, payload in _run(body):
            if kind == "citations":
                cites = payload
                yield _sse("citations", {"type": "citations", "citations": payload})
            elif kind == "token":
                yield _sse("token", {"type": "token", "token": payload})
            elif kind == "step":
                yield _sse("step", {"type": "step", "label": payload})
            else:
                yield _sse("done", {"type": "done", **payload, "follow_ups": _follow_ups(cites)})
    return StreamingResponse(gen(), media_type="text/event-stream")


@router.post("/chat")
def chat(body: ChatBody):
    cites, answer, done = [], [], {}
    try:
        for kind, payload in _run(body):
            if kind == "citations": cites = payload
            elif kind == "token": answer.append(payload)
            elif kind == "step": pass
            else: done = payload
    except Exception as e:
        raise HTTPException(502, f"LLM call failed: {e}")
    return {**done, "answer": "".join(answer), "citations": cites, "follow_ups": _follow_ups(cites)}


@router.post("/feedback")
def feedback(body: FeedbackBody):
    rec = {"ts": int(time.time()), "message_id": body.message_id, "rating": body.rating, **MSGS.get(body.message_id or "", {})}
    with open(config.DATA_DIR / "feedback.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return {"ok": True}


@router.get("/health")
def health():
    return {"status": "ok", "documents": len(store.docs), "chunks": len(store.corpus),
            "llm_key_set": config.LLM_ENABLED, "llm_backend": config.LLM_BACKEND, "dense_search": store.emb.real}


@router.post("/documents/upload")
async def upload(files: list[UploadFile] = File(...)):
    return await ingest.ingest_files(files)


@router.get("/documents/ingestion-status")
def ingestion_status():
    return {"indexed": len(store.docs), "total": len(store.docs) + len(ingest.FAILED), "failed": ingest.FAILED}


@router.get("/documents")
def documents(query: str = "", type: str = "", year: str = "", author: str = "", department: str = "",
              page: int = Query(1, ge=1), page_size: int = Query(60, ge=1, le=200)):
    type, year, author, department = [("" if v.lower() == "all" else v) for v in (type, year, author, department)]
    dtype = INTERNAL.get(type.lower(), type.lower()) if type else ""
    if query.strip():
        f = {k: v for k, v in {"doc_type": dtype or None, "year": int(year) if year.isdigit() else None}.items() if v}
        seen, rows = set(), []
        for h in store.search(query, k=40, filters=f, mmr=False)["hits"]:
            if h["doc_id"] not in seen:
                seen.add(h["doc_id"]); rows.append(store.docs[h["doc_id"]])
    else:
        rows = sorted(store.docs.values(), key=lambda d: d.get("date") or "", reverse=True)
    rows = [d for d in rows
            if (not dtype or d["doc_type"] == dtype) and (not year or str(d.get("year") or "").startswith(year))
            and (not author or author.lower() in (d.get("author") or ""))
            and (not department or department.lower() in _dept(d).lower())]
    start = (page - 1) * page_size
    return {"items": [doc_view(d) for d in rows[start:start + page_size]], "total": len(rows), "page": page}


@router.get("/documents/{doc_id}")
def document(doc_id: str):
    d = store.docs.get(doc_id)
    if not d:
        raise HTTPException(404, "Document not found")
    return doc_view(d, text=True)


@router.get("/stats")
def stats():
    return org.stats()


@router.get("/people")
def people():
    return org.people()


@router.get("/decisions")
def decisions():
    return org.decisions()


@router.get("/timeline")
def timeline():
    return org.timeline()


@router.get("/knowledge-risk")
def knowledge_risk():
    return org.knowledge_risk()
