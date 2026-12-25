# The Archivist v2 — "Employee leaves, knowledge stays"

FastAPI RAG backend: upload documents, ask questions, get cited answers. By default the language model is a **local GGUF model served through [THROVEX](https://github.com/maroofiums/throvex)** (the request-scheduling layer in front of llama.cpp). A hosted endpoint (Groq, OpenRouter, Ollama) still works through `LLM_BACKEND=openai`.

## Run it locally on THROVEX

```mermaid
flowchart LR
    UI[Web app] --> A[Archivist API :8000]
    A -- "retrieve + build prompt" --> A
    A -- "POST /v1/chat/completions\nclient_id, priority" --> T[THROVEX :8100]
    T -- "queue, admission,\nslot-gated dispatch" --> L[llama-server]
    L --> M[(model/*.gguf)]
```

```bash
pip install -r requirements.txt
pip install -e path/to/throvex-main        # provides the `throvex` command
python model/download_model.py             # about 1.1 GB, into model/
python run_stack.py --binary /path/to/llama-server
```

`run_stack.py` writes `config/throvex.archivist.toml`, starts `throvex serve` (which starts and supervises `llama-server`), waits for `/readyz`, then starts the Archivist. Open http://127.0.0.1:8000/. Ctrl+C stops all of it. Pass `--slots`, `--ctx-per-slot` and `--threads` to fit your machine.

What THROVEX adds here:

| Archivist call | THROVEX hint | Why |
|---|---|---|
| a person's question | `client_id=archivist-chat`, priority 0 | served first |
| query rewriting, LLM chunk context | `client_id=archivist-background`, priority 5 | never delays a live answer |
| a full queue (HTTP 429) | | the app shows the raw passages instead of failing |

Limits of this first version, stated plainly:

- **Fast mode only.** The agent loop needs tool calling; THROVEX V1 accepts plain chat messages, `max_tokens` and `stream` only. `mode: "agent"` is answered in fast mode and the plan says so. Using `LLM_BACKEND=openai` brings agent mode back.
- **No `temperature` per request.** It is set once in the THROVEX config (`request_overrides`).
- **Each slot gets `--ctx-per-slot` tokens** (default 4096). A prompt is capped at `LLM_CONTEXT_CHARS` (7000 characters, about 1.8k tokens) of excerpts, so question, excerpts and answer fit one slot. A request that still does not fit is rejected by THROVEX (`exceeds_slot_context`) and the app shows the passages.
- Answer quality depends on the model you download. Small models (0.5B to 1.5B) follow the citation rules loosely.
- THROVEX has no authentication in V1: keep it on `127.0.0.1`.

## Run with a hosted model instead (LLM_BACKEND=openai)
```bash
pip install -r requirements.txt
copy .env.example .env      # Windows (use cp on Mac/Linux); set LLM_BACKEND=openai and your free Groq key
uvicorn app.main:app --reload
```
Open http://localhost:8000/docs. In Swagger, delete the whole request body first, then paste only `{"question": "..."}`.

Open **http://localhost:8000/** for the web app (the UI in `web/` is served by the same server, no extra setup).
On startup the backend indexes the files in `sample_docs/vantora/` into persistent embedded Qdrant storage. Existing documents are left in place, and files already indexed by name are skipped. Set `SAMPLE_DOCS_DIR` to use a different directory. The bundled Vantora records are generated sample company records, not records from a real organization.
The web app always reads documents and answers through the FastAPI API. Vite proxies `/api` to `http://127.0.0.1:8000`; set `VITE_API_BASE_URL` to use another backend.
If you used v1 before, delete the old `data/` folder once (the storage format changed).
First run downloads the embedding model (~130 MB) and reranker (~80 MB): do it once on Wi-Fi, then it works offline.

## What is inside (and the paper behind each idea)
| Feature | Where | Idea |
|---|---|---|
| Qdrant embedded vector DB | rag.py | no server, persisted in data/qdrant, payload metadata filters |
| Hybrid search: BM25 + dense, fused with RRF | rag.py | exact terms (INC-101) + meaning |
| Contextual chunk headers | rag.py | Anthropic *Contextual Retrieval*: each chunk carries doc title/type/date/section (`LLM_CONTEXT=true` adds LLM-written context) |
| Structure + semantic chunking | chunking.py | sections, bullets, topic-shift splits |
| Parent-child chunks | chunking.py | search small chunks, give the LLM the larger parent |
| Document overview nodes | rag.py | RAPTOR-lite: a doc-level node next to the detail chunks |
| Cross-encoder rerank + MMR diversity | rag.py | precision, then less duplication |
| Auto metadata extraction | meta.py | type, date, project, author found at upload |
| Natural-language filters | meta.py | "incidents in Q3 2025", "last month", "by Hannah" become soft filters |
| Corrective retrieval (CRAG-style) | agent.py | judge retrieval; relax filters, rewrite query, or abstain instead of guessing |
| Multi-query / decomposition | agent.py | `multi_query: true` |
| Tools + tool filtering + arg validation | tools.py | search, list, count, timeline, get, related, calculate; only relevant tools are offered per question; model arguments are whitelisted and clamped |
| Agent loop | agent.py | up to 4 tool steps, falls back to fast mode if tool calling fails |

## Web app (web/) and its API
The UI calls `/api/*`: `chat/stream` (SSE: citations, token, done), `chat`, `documents` (+search, filters, upload, ingestion-status, detail), `people`, `decisions`, `timeline`, `knowledge-risk`, `feedback`, `health` (see `app/api_compat.py`).
People, decisions, timeline and risk are derived from the documents themselves (`app/org.py`): authors and roles from `From:` lines, leavers from handover/farewell notes, decisions from `Decision:` records (or "agreed/approved to..." sentences in meetings and contracts), timeline from `Milestone:` lines.
Optional header lines a company can adopt in its documents: `Type:`, `From: Name, Role`, `Department:`, `Decision:`, `Decision owner:`, `Reason:`, `Milestone:`.

## Endpoints
`POST /upload` · `GET /documents` · `GET /stats` (filter chips) · `DELETE /documents/{id}` · `POST /search` (no LLM, with diagnostics) ·
`POST /ask` · `POST /ask/stream` (SSE: plan, step, sources, token, done) · `GET /tools` · `POST /tools/select` · `POST /admin/reindex` · `GET /health`

`/ask` body: `question`, `mode` (`auto|fast|agent`), `top_k`, `filters` (`doc_type, year, project, author, date_from, date_to`), `multi_query`, `rerank`, `history`.
The response includes `plan` and `trace`: which filters and tools were used, ready to show on screen ("how it thought").

## Tuning
- Retrieval check thresholds `CRAG_HIGH=0.55`, `CRAG_LOW=0.40` are starting values. Run `/search` on a few good and bad questions and look at `debug.dense_top`; adjust so bad questions land below `CRAG_LOW`.
- Changed chunk sizes or the embedding model? Call `POST /admin/reindex`.
- Groq free-tier limits apply; for offline use switch to Ollama (see `.env.example`).

## Frontend (React + Vite + TypeScript)
Source is in `frontend/`; the built UI is already copied to `web/` and served by FastAPI at `http://localhost:8000/`.
Rebuild after editing: `cd frontend && npm install && npm run build && cd .. && rm -rf web && cp -r frontend/dist web`.
Dev mode (hot reload): start FastAPI, then run `cd frontend && npm run dev`.
Client routes (e.g. `/documents`, `/people`) fall back to `index.html`; `GET /api/stats` feeds the portal counters.
Regenerate demo data after updating (`python generate_fake_data.py --upload`) so people get explicit join dates.
