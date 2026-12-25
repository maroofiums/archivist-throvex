import json, time
from threading import Thread
from typing import Literal
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from . import agent, config, ingest, tools as T, meta as M
from .rag import store

app = FastAPI(title="The Archivist", version="2.0",
              description="Hybrid RAG with Qdrant, parent-child chunking, metadata filters, reranking, "
                          "corrective retrieval and an optional tool-using agent. Free-tier friendly.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
def load_bundled_documents():
    # Let the API come up while a first run builds the bundled index.
    Thread(target=ingest.ingest_sample_directory, name="sample-document-ingest", daemon=True).start()


class AskRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"question": "Why did we change hosting vendor in Q3?"}})
    question: str = Field(min_length=2)
    mode: Literal["auto", "fast", "agent"] = "auto"       # auto = agent only when the question needs tools
    top_k: int = Field(default=config.TOP_K, ge=1, le=12)
    filters: dict | None = None        # hard filters: doc_type, year, project, author, date_from, date_to
    doc_ids: list[str] | None = None
    history: list[dict] | None = None
    multi_query: bool = False          # LLM rewrites the question into several searches (slower, better recall)
    rerank: bool | None = None         # None = use default (on when the reranker model is available)


def _collect(req: AskRequest):
    answer, sources, trace, plan, timing, err = [], [], [], None, {}, None
    for ev in agent.events(req):
        t = ev["type"]
        if t == "token": answer.append(ev["text"])
        elif t == "sources": sources = ev["sources"]
        elif t == "step": trace.append(ev)
        elif t == "plan": plan = ev
        elif t == "done": timing = ev["timing"]
        elif t == "error": err = ev["error"]
    return "".join(answer), sources, trace, plan, timing, err


@app.get("/health")
def health():
    return {"status": "ok", "documents": len(store.docs), "chunks": len(store.corpus), "model": config.LLM_MODEL,
            "llm_key_set": config.LLM_ENABLED, "llm_backend": config.LLM_BACKEND, "dense_search": store.emb.real, "embedder": store.emb.tag,
            "reranker": store.rerank.available, "vector_db": f"qdrant-embedded:{store.col}"}


@app.post("/upload")
async def upload(files: list[UploadFile] = File(...)):
    return await ingest.ingest_files(files)


@app.get("/documents")
def documents(request: Request, doc_type: str | None = None, year: int | None = None, project: str | None = None):
    idx = Path(__file__).resolve().parent.parent / "web" / "index.html"
    if "text/html" in request.headers.get("accept", "") and idx.exists():   # browser reload on the UI's /documents page
        return FileResponse(idx)
    rows = [d for d in store.docs.values()
            if (not doc_type or d.get("doc_type") == doc_type) and (not year or d.get("year") == year)
            and (not project or d.get("project") == project.lower())]
    return sorted(rows, key=lambda d: d.get("added", 0), reverse=True)


@app.get("/stats")
def stats():
    """Counts per type/year/project/author: use these as filter chips in the UI."""
    return {"documents": len(store.docs), "chunks": len(store.corpus), "facets": store.facets()}


@app.delete("/documents/{doc_id}")
def delete(doc_id: str):
    if not store.delete_document(doc_id):
        raise HTTPException(404, "Document not found")
    return {"deleted": doc_id}


@app.post("/admin/reindex")
def reindex():
    """Rebuild the vector index from stored raw text (after changing chunking or embedding settings)."""
    return store.reindex()


@app.get("/tools")
def list_tools():
    return [t.schema()["function"] for t in T.REGISTRY.values()]


@app.post("/tools/select")
def select(req: AskRequest):
    """Shows which tools would be offered to the model for this question, and which filters were detected."""
    soft, why = M.extract_filters(req.question, store.facets())
    return {"tools": [t.name for t in T.select_tools(req.question)], "needs_agent": T.needs_agent(req.question),
            "detected_filters": soft, "reasons": why}


@app.post("/search")
def search(req: AskRequest):
    """Retrieval only (no LLM). Returns hits plus retrieval diagnostics."""
    t = time.perf_counter()
    hard = M.clean_filters({**(req.filters or {}), "doc_ids": req.doc_ids}, set(store.docs))
    soft, why = M.extract_filters(req.question, store.facets())
    soft = {k: v for k, v in soft.items() if k not in hard}
    res = store.search(req.question, req.top_k, {**soft, **hard}, rerank=req.rerank)
    if soft and len(res["hits"]) < 2:
        res, why = store.search(req.question, req.top_k, hard, rerank=req.rerank), why + ["relaxed soft filters"]
    return {"sources": agent.public_sources(res["hits"]), "applied_filters": {**soft, **hard}, "filter_reasons": why,
            "debug": res["debug"], "verdict": agent.grade(req.question, res),
            "retrieval_ms": round((time.perf_counter() - t) * 1000)}


@app.post("/ask")
def ask(req: AskRequest):
    answer, sources, trace, plan, timing, err = _collect(req)
    if err and not answer:
        raise HTTPException(502, f"LLM call failed: {err}")
    return {"answer": answer, "sources": sources, "mode": plan["mode"] if plan else None,
            "plan": plan, "trace": trace, "timing": timing}


@app.post("/ask/stream")
def ask_stream(req: AskRequest):
    """SSE events: plan, step (tool calls / retrieval checks), sources, token..., done."""
    def gen():
        for ev in agent.events(req):
            yield f"event: {ev['type']}\ndata: {json.dumps({k: v for k, v in ev.items() if k != 'type'})}\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


# ---- web UI + /api/* endpoints used by it (registered last so they never shadow the routes above)
from .api_compat import router as _api_router   # noqa: E402
app.include_router(_api_router)
_WEB = Path(__file__).resolve().parent.parent / "web"
if _WEB.exists():
    from starlette.exceptions import HTTPException as _HTTPEx

    class SPAFiles(StaticFiles):
        """Serve index.html for client-side routes (BrowserRouter) while keeping /api 404s intact."""
        async def get_response(self, path, scope):
            try:
                return await super().get_response(path, scope)
            except _HTTPEx as e:
                if e.status_code == 404 and not path.startswith("api") and "." not in path.rsplit("/", 1)[-1]:
                    return await super().get_response("index.html", scope)
                raise

    app.mount("/", SPAFiles(directory=_WEB, html=True), name="web")
