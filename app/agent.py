"""Answer pipeline. One event generator drives both /ask and /ask/stream.

fast  : soft filters -> hybrid retrieval -> (CRAG-style check, relax/rewrite/abstain) -> streamed answer
agent : LLM picks tools (filtered per question) in a short loop, then answers with citations
"""
import json, re, time
from datetime import date
from . import config, llm, meta as M, tools as T
from .rag import store

ID_RE = re.compile(r"\b[A-Za-z]{2,}-\d+\b")


def public_sources(hits: list[dict]) -> list[dict]:
    return [{"n": i + 1, "doc_id": h["doc_id"], "doc": h["doc_name"], "title": h["title"], "doc_type": h["doc_type"],
             "date": h["date"], "page": h["page"], "section": h["section"], "score": h["score"],
             "snippet": h["text"][:350]} for i, h in enumerate(hits)]


def rewrite_queries(question: str, history) -> list[str]:
    """Multi-query + decomposition: one LLM call turns the question into up to 3 standalone search queries."""
    ctx = "\n".join(f"{h['role']}: {h['content'][:300]}" for h in (history or [])[-4:] if h.get("content"))
    msg = [{"role": "system", "content": "Rewrite the user's question into at most 3 short, self-contained search queries for a "
            "document search engine. Split multi-part questions. Resolve pronouns using the conversation. "
            "Output ONLY a JSON array of strings."},
           {"role": "user", "content": (f"Conversation:\n{ctx}\n\n" if ctx else "") + f"Question: {question}"}]
    out = [question]
    try:
        m = re.search(r"\[.*\]", llm.complete(msg), re.S)
        for q in json.loads(m.group(0)) if m else []:
            if isinstance(q, str) and q.strip() and q.strip().lower() not in {x.lower() for x in out}:
                out.append(q.strip())
    except Exception:
        pass
    return out[:4]


def grade(question: str, res: dict) -> str:
    """CRAG-style retrieval check -> correct | ambiguous | incorrect."""
    hits = res["hits"]
    if not hits:
        return "incorrect"
    ids = ID_RE.findall(question)
    if ids and any(i.lower() in (h["text"] + h["context"]).lower() for h in hits for i in ids):
        return "correct"                                   # exact identifier match beats embeddings
    if not store.emb.real:
        return "correct"                                   # hashing fallback has no meaningful scores
    top = res["debug"]["dense_top"] or 0
    return "correct" if top >= config.CRAG_HIGH else ("ambiguous" if top >= config.CRAG_LOW else "incorrect")


def _tok(t0): return round((time.perf_counter() - t0) * 1000)


# --------------------------------------------------------------------------- fast mode
def fast_events(req, plan, t0):
    k = req.top_k
    hard, soft = plan["hard"], plan["soft"]
    queries = rewrite_queries(req.question, req.history) if req.multi_query else [req.question]
    if req.multi_query:
        yield {"type": "step", "step": "multi_query", "queries": queries}
    res = store.search(queries, k, {**soft, **hard}, rerank=req.rerank)
    verdict = grade(req.question, res)
    if soft and (len(res["hits"]) < 2 or verdict == "incorrect"):
        res = store.search(queries, k, hard, rerank=req.rerank)
        verdict = grade(req.question, res)
        yield {"type": "step", "step": "relaxed_soft_filters", "verdict": verdict}
    if verdict == "incorrect" and not req.multi_query and config.LLM_ENABLED:
        queries = rewrite_queries(req.question, req.history)
        if len(queries) > 1:
            res = store.search(queries, k, hard, rerank=req.rerank)
            verdict = grade(req.question, res)
            yield {"type": "step", "step": "rewrote_query", "queries": queries, "verdict": verdict}
    d = res["debug"]
    yield {"type": "step", "step": "retrieval", "verdict": verdict, "hits": len(res["hits"]), "ms": _tok(t0),
           "dense_top": d["dense_top"], "reranked": d["reranked"], "mmr": d["mmr"]}
    hits = res["hits"]
    if verdict == "incorrect":
        yield {"type": "sources", "sources": []}
        if config.ALLOW_GENERAL and config.LLM_ENABLED:        # not in the documents: answer generally, clearly labelled
            yield {"type": "notice"}
            yield {"type": "token", "text": "Not found in the company documents, so this is a general answer: "}
            try:
                for tok in llm.stream(general_messages(req.question, req.history)):
                    yield {"type": "token", "text": tok}
            except Exception as e:
                yield {"type": "step", "step": "llm_unavailable", "error": str(e)[:160]}
                yield {"type": "token", "text": "(the AI model is not reachable right now, please try again in a moment.)"}
            return
        yield {"type": "notice"}
        yield {"type": "token", "text": "I couldn't find this in the uploaded documents. Try rephrasing, or upload the relevant file."}
        return
    yield {"type": "sources", "sources": public_sources(hits)}
    emitted = False
    try:
        for tok in llm.stream(llm.build_messages(req.question, hits, req.history)):
            emitted = True
            yield {"type": "token", "text": tok}
    except Exception as e:                                  # AI model down / key missing: still reply with the passages
        yield {"type": "step", "step": "llm_unavailable", "error": str(e)[:160]}
        yield {"type": "token", "text": ("\n\n" if emitted else "") + extractive_answer(hits)}


def general_messages(question, history):
    msgs = [{"role": "system", "content": "You are a helpful assistant inside a company-records app. No company document matched "
             "this question. Answer helpfully and briefly from general knowledge. Never invent facts about the company, its people, "
             "vendors, policies or decisions; if the question is about the company's own facts, say the records do not contain it and "
             "suggest rephrasing or uploading the relevant document."}]
    for h in (history or [])[-6:]:
        if h.get("role") in ("user", "assistant") and h.get("content"):
            msgs.append({"role": h["role"], "content": h["content"]})
    msgs.append({"role": "user", "content": question})
    return msgs


def extractive_answer(hits) -> str:
    """No LLM available: show the most relevant passages themselves, with citation numbers."""
    parts = []
    for i, h in enumerate(hits[:3]):
        body = re.sub(r"\s+", " ", h["text"]).strip()
        parts.append(f"[{i + 1}] {h['title']}" + (f" ({h['date']})" if h["date"] else "") + f": {body[:350]}")
    return "The AI model is not reachable right now, so here are the most relevant passages from the documents:\n\n" + "\n\n".join(parts)


# --------------------------------------------------------------------------- agent mode
def agent_system(soft_why):
    return (f"You are The Archivist. Today is {date.today().isoformat()}. Answer ONLY using information obtained from the tools.\n"
            "Use search_documents (with metadata filters when the question names a type, year, date range, project or author). "
            "Use count_documents for 'how many', timeline for change over time, calculate for arithmetic on numbers you found. "
            "You may call several tools, but never repeat an identical call. Cite excerpts inline as [n] using the numbers the tools return. "
            "If nothing relevant is found, say so plainly. Never invent facts. Write for a non-technical reader.\n"
            f"Document types: {', '.join(M.DOC_TYPES)}. Facets in the library: {json.dumps(store.facets())}"
            + (f"\nFilter hints detected in the question: {', '.join(soft_why)}" if soft_why else ""))


def agent_events(req, plan, t0):
    book = T.SourceBook()
    ctx = T.Ctx(book=book, hard=plan["hard"])
    schemas = [t.schema() for t in plan["tools"]]
    msgs = [{"role": "system", "content": agent_system(plan["why"])}]
    for h in (req.history or [])[-6:]:
        if h.get("role") in ("user", "assistant") and h.get("content"):
            msgs.append({"role": h["role"], "content": h["content"]})
    msgs.append({"role": "user", "content": req.question})
    seen, final = set(), None
    for step in range(config.MAX_TOOL_STEPS + 1):
        last = step == config.MAX_TOOL_STEPS
        if last:
            msgs.append({"role": "user", "content": "Give your final answer now using what you have found."})
        m = llm.chat(msgs, None if last else schemas)
        calls = m.get("tool_calls")
        if not calls or last:
            final = (m.get("content") or "").strip()
            break
        msgs.append({"role": "assistant", "content": m.get("content") or "", "tool_calls": calls})
        for c in calls:
            fn = c["function"]
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = None
            key = (fn["name"], json.dumps(args, sort_keys=True))
            ts = time.perf_counter()
            if key in seen:
                out = "Duplicate call. Use the earlier result."
            else:
                seen.add(key)
                out = T.run_tool(fn["name"], args, ctx)
            yield {"type": "step", "step": "tool", "tool": fn["name"], "args": args,
                   "result_preview": out[:160].replace("\n", " "), "ms": _tok(ts)}
            msgs.append({"role": "tool", "tool_call_id": c["id"], "content": out})
    final = final or "I couldn't produce an answer from the documents."
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", final) if 0 < int(n) <= len(book.items)})
    used = [book.items[n - 1] for n in cited] if cited else book.items
    if cited:  # renumber is unnecessary: keep original numbers so the text and the source list stay aligned
        srcs = [{**public_sources([book.items[n - 1]])[0], "n": n} for n in cited]
    else:
        srcs = public_sources(book.items)
    yield {"type": "sources", "sources": srcs}
    yield {"type": "token", "text": final}


# --------------------------------------------------------------------------- entry point
def make_plan(req) -> dict:
    known = set(store.docs)
    hard = M.clean_filters({**(req.filters or {}), "doc_ids": req.doc_ids}, known)
    soft, why = M.extract_filters(req.question, store.facets())
    soft = {k: v for k, v in soft.items() if k not in hard}
    selected = T.select_tools(req.question)
    mode = req.mode
    if config.LLM_BACKEND == "throvex" and mode == "agent":
        mode = "fast"        # THROVEX V1 has no tool calling; the agent loop needs it (see README)
        why = [*why, "agent mode needs tool calling, which THROVEX V1 does not offer: answered in fast mode"]
    if mode == "auto":
        mode = "agent" if (config.LLM_ENABLED and config.LLM_BACKEND == "openai" and T.needs_agent(req.question)) else "fast"
    return {"mode": mode, "hard": hard, "soft": soft, "why": why, "tools": selected}


SMALLTALK = re.compile(r"^\s*(hi+|hello+|hey+|yo|salam|assalam\S*|good (morning|afternoon|evening)|thanks?( you)?|thank you|"
                       r"ok(ay)?|did you hear me|are you (there|alive)|who are you|what are you|what can you do|help( me)?)\W*$", re.I)


def smalltalk_reply(q: str) -> str:
    example = next(iter(store.docs.values()))["title"]
    if re.search(r"thank", q, re.I):
        return "You're welcome. Ask me anything else about the company records."
    if re.search(r"who|what|help", q, re.I):
        return ("I'm the Archivist. I answer questions only from your company documents and show the sources, "
                "for example why a decision was made or what a policy says. "
                f"Try: What does \"{example[:70]}\" say?")
    return f"Hi, I'm listening. Ask me about a decision, policy or document. For example: What does \"{example[:70]}\" say?"


def events(req):
    t0 = time.perf_counter()
    if not store.docs:
        yield {"type": "notice"}
        yield {"type": "token", "text": "There are no documents yet. Upload some on the Documents page first."}
        yield {"type": "done", "timing": {"total_ms": 0}}
        return
    if SMALLTALK.match(req.question):
        yield {"type": "notice"}
        yield {"type": "token", "text": smalltalk_reply(req.question)}
        yield {"type": "done", "timing": {"total_ms": 0}}
        return
    plan = make_plan(req)
    yield {"type": "plan", "mode": plan["mode"], "hard_filters": plan["hard"], "soft_filters": plan["soft"],
           "filter_reasons": plan["why"], "tools_offered": [t.name for t in plan["tools"]] if plan["mode"] == "agent" else []}
    first = None
    try:
        gen = agent_events(req, plan, t0) if plan["mode"] == "agent" else fast_events(req, plan, t0)
        for ev in gen:
            if ev["type"] == "token" and first is None:
                first = time.perf_counter()
            yield ev
    except Exception as e:
        if plan["mode"] == "agent":      # tool calling failed (model/provider hiccup): fall back to fast mode
            yield {"type": "step", "step": "agent_failed_fallback_to_fast", "error": str(e)[:200]}
            try:
                for ev in fast_events(req, {**plan, "mode": "fast"}, t0):
                    if ev["type"] == "token" and first is None:
                        first = time.perf_counter()
                    yield ev
            except Exception as e2:
                yield {"type": "error", "error": str(e2)}
        else:
            yield {"type": "error", "error": str(e)}
    yield {"type": "done", "timing": {"first_token_ms": round(((first or time.perf_counter()) - t0) * 1000),
                                      "total_ms": _tok(t0)}}
