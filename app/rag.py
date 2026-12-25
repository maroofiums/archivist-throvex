"""Store: Qdrant (embedded vector DB) + BM25 hybrid retrieval, metadata filters, rerank, MMR, parent expansion."""
import json, re, threading, time, uuid
from collections import Counter
import numpy as np
from rank_bm25 import BM25Okapi
from qdrant_client import QdrantClient, models as qm
from . import config, meta as M
from .chunking import chunk_document
from .embed import DenseEmbedder, Reranker

_tok = lambda s: re.findall(r"\w+", s.lower())
NS = uuid.UUID("6f1c1d0e-0000-4000-8000-00000000a001")


def _offsets(lengths):
    offset = 0
    for length in lengths:
        yield offset
        offset += length


# ------------------------------------------------------------------ filters
def build_qfilter(f: dict, exclude_doc: str | None = None):
    must = []
    for k in ("doc_type", "year", "project", "author", "doc_name"):
        if f.get(k) is not None:
            must.append(qm.FieldCondition(key=k, match=qm.MatchValue(value=f[k])))
    if f.get("doc_ids"):
        must.append(qm.FieldCondition(key="doc_id", match=qm.MatchAny(any=f["doc_ids"])))
    if f.get("date_from") or f.get("date_to"):
        lo = _ord(f.get("date_from")); hi = _ord(f.get("date_to"))
        must.append(qm.FieldCondition(key="date_ord", range=qm.Range(gte=lo, lte=hi)))
    must_not = [qm.FieldCondition(key="doc_id", match=qm.MatchValue(value=exclude_doc))] if exclude_doc else None
    return qm.Filter(must=must or None, must_not=must_not) if (must or must_not) else None


def _ord(iso):
    if not iso:
        return None
    y, m, d = map(int, iso.split("-"))
    from datetime import date
    return date(y, m, d).toordinal()


def passes(p: dict, f: dict) -> bool:
    """Same semantics as build_qfilter, evaluated in Python (used for the BM25 side)."""
    for k in ("doc_type", "year", "project", "author", "doc_name"):
        if f.get(k) is not None and p.get(k) != f[k]:
            return False
    if f.get("doc_ids") and p.get("doc_id") not in f["doc_ids"]:
        return False
    lo, hi = _ord(f.get("date_from")), _ord(f.get("date_to"))
    if lo is not None or hi is not None:
        o = p.get("date_ord")
        if o is None or (lo is not None and o < lo) or (hi is not None and o > hi):
            return False
    return True


def _snippet(full: str, n: int = 240) -> str:
    """First real sentence(s) of a document, skipping header lines such as From:/Date:/Department:."""
    lines = [l.strip() for l in full.splitlines() if l.strip()][1:]
    while lines and len(lines[0]) < 70 and re.match(r"^[A-Za-z ]{2,28}:", lines[0]):
        lines.pop(0)
    return re.sub(r"\s+", " ", " ".join(lines))[:n]


# ------------------------------------------------------------------ store
class Store:
    def __init__(self):
        self.lock = threading.RLock()
        self.emb = DenseEmbedder()
        self.rerank = Reranker()
        config.QDRANT_PATH.mkdir(parents=True, exist_ok=True)
        self.client = QdrantClient(path=str(config.QDRANT_PATH))
        self.col = f"chunks_{self.emb.tag}"
        self.raw_dir = config.DATA_DIR / "raw"
        self.raw_dir.mkdir(exist_ok=True)
        self._docs_file = config.DATA_DIR / "docs.json"
        self.docs: dict[str, dict] = json.loads(self._docs_file.read_text()) if self._docs_file.exists() else {}
        self.corpus: list[dict] = []
        self.by_id: dict[str, dict] = {}
        self._bm25 = None
        self._ensure_collection()

    # ---------- setup ----------
    def _create(self):
        self.client.create_collection(self.col, vectors_config=qm.VectorParams(size=self.emb.dim, distance=qm.Distance.COSINE))

    def _ensure_collection(self):
        if not self.client.collection_exists(self.col):
            self._create()
            if self.docs:
                print(f"[store] rebuilding index for {len(self.docs)} documents ({self.col})")
                self._rebuild_from_raw()
        self._load_corpus()

    def _load_corpus(self):
        self.corpus, self.by_id, off = [], {}, None
        while True:
            pts, off = self.client.scroll(self.col, limit=512, offset=off, with_payload=True)
            for p in pts:
                d = {**p.payload, "pid": str(p.id)}
                self.corpus.append(d); self.by_id[d["pid"]] = d
            if off is None:
                break
        self._bm25 = None

    def _rebuild_from_raw(self):
        for doc_id in list(self.docs):
            f = self.raw_dir / f"{doc_id}.json"
            if not f.exists():
                self.docs.pop(doc_id); continue
            raw = json.loads(f.read_text())
            self._index(doc_id, raw["name"], [tuple(p) for p in raw["pages"]], raw["meta"])
        self._save_docs()

    def reindex(self) -> dict:
        with self.lock:
            if self.client.collection_exists(self.col):
                self.client.delete_collection(self.col)
            self._create(); self.corpus, self.by_id, self._bm25 = [], {}, None
            self._rebuild_from_raw()
            return {"documents": len(self.docs), "chunks": len(self.corpus)}

    def _save_docs(self):
        self._docs_file.write_text(json.dumps(self.docs))

    # ---------- ingest ----------
    def _index(self, doc_id, name, pages, meta):
        children, headings = chunk_document(pages, self.emb)
        full = "\n\n".join(t for _, t in pages)
        if not children:
            raise ValueError("No readable text found (scanned PDFs need OCR).")
        # document-level node (RAPTOR-lite): lets "which document is about X" questions match the whole doc
        summary = f"{meta['title']}. " + re.sub(r"\s+", " ", full)[:350] + (f" Sections: {', '.join(headings[:8])}" if headings else "")
        children.append({"text": summary, "parent_text": full[:config.PARENT_CHARS * 2], "parent_id": "doc",
                         "section": "Document overview", "page": 1, "level": 1})
        for c in children:
            hdr = f"[{meta['doc_type']}] {meta['title']}" + (f" ({meta['date']})" if meta["date"] else "") + \
                  (f" > {c['section']}" if c["section"] else "")
            c["ctx_text"] = f"{hdr}\n{c['text']}" if config.CONTEXT_HEADERS else c["text"]
        if config.LLM_CONTEXT:
            self._llm_context(full, children)
        vecs = self.emb.encode([c["ctx_text"] for c in children])
        points = []
        for n, (c, v) in enumerate(zip(children, vecs)):
            payload = {**c, "doc_id": doc_id, "doc_name": name, "n": n,
                       **{k: meta[k] for k in ("title", "doc_type", "date", "date_ord", "year", "project", "author", "dept")}}
            points.append(qm.PointStruct(id=str(uuid.uuid5(NS, f"{doc_id}:{n}")), vector=v.tolist(), payload=payload))
        self.client.upsert(self.col, points=points)
        for p in points:
            d = {**p.payload, "pid": p.id}
            self.corpus.append(d); self.by_id[p.id] = d
        self._bm25 = None
        meta_pub = {k: meta.get(k) for k in ("title", "doc_type", "date", "year", "project", "author", "author_role",
                                             "dept", "decision", "milestone", "departure", "joined")}
        self.docs[doc_id] = {**self.docs.get(doc_id, {}), "id": doc_id, "name": name, "chunks": len(children),
                             "pages": len(pages), "snippet": _snippet(full), **meta_pub}

    def _llm_context(self, full: str, children: list[dict]):
        """Anthropic 'Contextual Retrieval': an LLM writes 1 sentence situating each chunk in its document."""
        from concurrent.futures import ThreadPoolExecutor
        from . import llm

        def one(c):
            try:
                msg = [{"role": "user", "content": f"<document>\n{full[:3000]}\n</document>\n<chunk>\n{c['text']}\n</chunk>\n"
                        "Write ONE short sentence situating this chunk within the document to help search retrieval. Output only the sentence."}]
                c["ctx_text"] = llm.complete(msg, background=True).strip() + "\n" + c["ctx_text"]
            except Exception:
                pass
        with ThreadPoolExecutor(4) as ex:
            list(ex.map(one, children))

    def add_document(self, name: str, pages: list[tuple[int, str]]) -> dict:
        with self.lock:
            doc_id = uuid.uuid4().hex[:8]
            meta = M.extract_meta(name, pages)
            self._index(doc_id, name, pages, meta)
            self.docs[doc_id]["added"] = int(time.time())
            (self.raw_dir / f"{doc_id}.json").write_text(json.dumps({"name": name, "pages": pages, "meta": meta}))
            self._save_docs()
            return self.docs[doc_id]

    def add_documents_bulk(self, documents: list[tuple[str, list[tuple[int, str]]]]) -> list[dict]:
        """Index a directory in a few embedding and Qdrant batches instead of one call per file."""
        with self.lock:
            prepared = []
            semantic = config.SEMANTIC_CHUNKING
            try:
                # Semantic boundary detection makes a separate model call for each document.
                # The shared batched embedding below still creates real vectors for every chunk.
                config.SEMANTIC_CHUNKING = False
                for name, pages in documents:
                    doc_id = uuid.uuid4().hex[:8]
                    meta = M.extract_meta(name, pages)
                    children, headings = chunk_document(pages, self.emb)
                    full = "\n\n".join(t for _, t in pages)
                    if not children:
                        raise ValueError(f"No readable text found in {name}")
                    summary = f"{meta['title']}. " + re.sub(r"\s+", " ", full)[:350]
                    if headings:
                        summary += f" Sections: {', '.join(headings[:8])}"
                    children.append({"text": summary, "parent_text": full[:config.PARENT_CHARS * 2],
                                     "parent_id": "doc", "section": "Document overview", "page": 1, "level": 1})
                    for child in children:
                        hdr = f"[{meta['doc_type']}] {meta['title']}"
                        if meta["date"]:
                            hdr += f" ({meta['date']})"
                        if child["section"]:
                            hdr += f" > {child['section']}"
                        child["ctx_text"] = f"{hdr}\n{child['text']}" if config.CONTEXT_HEADERS else child["text"]
                    prepared.append((doc_id, name, pages, meta, full, children))
            finally:
                config.SEMANTIC_CHUNKING = semantic

            flat = [(doc, n, child) for doc in prepared for n, child in enumerate(doc[5])]
            vectors = self.emb.encode([child["ctx_text"] for _, _, child in flat])
            points = []
            for (doc_id, name, pages, meta, full, children), start in zip(
                prepared, _offsets([len(doc[5]) for doc in prepared])
            ):
                for n, child in enumerate(children):
                    payload = {**child, "doc_id": doc_id, "doc_name": name, "n": n,
                               **{k: meta[k] for k in ("title", "doc_type", "date", "date_ord", "year", "project", "author", "dept")}}
                    pid = str(uuid.uuid5(NS, f"{doc_id}:{n}"))
                    points.append(qm.PointStruct(id=pid, vector=vectors[start + n].tolist(), payload=payload))
                    self.corpus.append({**payload, "pid": pid})
                self.docs[doc_id] = {"id": doc_id, "name": name, "chunks": len(children), "pages": len(pages),
                                     "snippet": _snippet(full),
                                     **{k: meta.get(k) for k in ("title", "doc_type", "date", "year", "project", "author", "author_role", "dept", "decision", "milestone", "departure", "joined")},
                                     "added": int(time.time())}
                (self.raw_dir / f"{doc_id}.json").write_text(json.dumps({"name": name, "pages": pages, "meta": meta}))
            for offset in range(0, len(points), 256):
                self.client.upsert(self.col, points=points[offset:offset + 256])
            self.by_id.update({d["pid"]: d for d in self.corpus if d["pid"] in {str(p.id) for p in points}})
            self._bm25 = None
            self._save_docs()
            return [self.docs[doc[0]] for doc in prepared]

    def delete_document(self, doc_id: str) -> bool:
        with self.lock:
            if doc_id not in self.docs:
                return False
            self.client.delete(self.col, points_selector=qm.FilterSelector(filter=build_qfilter({"doc_ids": [doc_id]})))
            self.corpus = [c for c in self.corpus if c["doc_id"] != doc_id]
            self.by_id = {c["pid"]: c for c in self.corpus}
            self._bm25 = None
            self.docs.pop(doc_id)
            (self.raw_dir / f"{doc_id}.json").unlink(missing_ok=True)
            self._save_docs()
            return True

    # ---------- info ----------
    def facets(self) -> dict:
        out = {}
        for k in ("doc_type", "year", "project", "author"):
            out[k] = dict(Counter(d[k] for d in self.docs.values() if d.get(k) is not None))
        return out

    def get_document_text(self, doc_id: str) -> str | None:
        f = self.raw_dir / f"{doc_id}.json"
        if not f.exists():
            return None
        return "\n\n".join(t for _, t in json.loads(f.read_text())["pages"])

    # ---------- retrieval ----------
    def _ensure_bm25(self):
        if self._bm25 is None and self.corpus:
            self._bm25 = BM25Okapi([_tok(c["ctx_text"]) for c in self.corpus])

    def search(self, queries, k: int = config.TOP_K, filters: dict | None = None,
               rerank: bool | None = None, mmr: bool = True, mode: str = "hybrid") -> dict:
        queries = [queries] if isinstance(queries, str) else list(queries)
        f = filters or {}
        dbg = {"dense_top": None, "rerank_top": None, "candidates": 0, "reranked": False, "mmr": False}
        with self.lock:
            if not self.corpus:
                return {"hits": [], "debug": dbg}
            self._ensure_bm25()
            qf = build_qfilter(f)
            lists, dense_cos = [], {}
            for qi, q in enumerate(queries):
                if mode in ("hybrid", "dense"):
                    qv = self.emb.encode([q])[0]
                    res = self.client.query_points(self.col, query=qv.tolist(), query_filter=qf,
                                                   limit=config.POOL, with_payload=False).points
                    lists.append([str(p.id) for p in res])
                    for p in res:
                        dense_cos[str(p.id)] = max(dense_cos.get(str(p.id), -1), p.score)
                    if qi == 0 and res:
                        dbg["dense_top"] = round(float(res[0].score), 4)
                if mode in ("hybrid", "bm25"):
                    sc = self._bm25.get_scores(_tok(q))
                    ids = []
                    for i in np.argsort(-sc):
                        if sc[i] <= 0 or len(ids) >= config.POOL:
                            break
                        if passes(self.corpus[i], f):
                            ids.append(self.corpus[i]["pid"])
                    lists.append(ids)
            fused: dict[str, float] = {}
            for L in lists:                                    # Reciprocal Rank Fusion
                for r, pid in enumerate(L):
                    fused[pid] = fused.get(pid, 0) + 1 / (60 + r)
            cand = sorted(fused, key=fused.get, reverse=True)[:20]
            dbg["candidates"] = len(cand)
            if not cand:
                return {"hits": [], "debug": dbg}
            rel = {p: fused[p] / fused[cand[0]] for p in cand}
            rr = {}
            use_rr = self.rerank.available if rerank is None else (rerank and self.rerank.available)
            if use_rr and len(cand) > 1:
                s = self.rerank.score(queries[0], [self.by_id[p]["ctx_text"] for p in cand])
                if s:
                    rr = dict(zip(cand, s))
                    lo, hi = min(s), max(s)
                    rel = {p: (rr[p] - lo) / (hi - lo + 1e-9) for p in cand}
                    cand = sorted(cand, key=lambda p: rr[p], reverse=True)
                    dbg["reranked"], dbg["rerank_top"] = True, round(max(s), 3)
            order = cand
            if mmr and len(cand) > k:
                try:
                    vecs = {str(p.id): np.array(p.vector) for p in
                            self.client.retrieve(self.col, ids=cand, with_vectors=True)}
                    sel = [cand[0]]
                    rest = cand[1:]
                    while rest and len(sel) < min(len(cand), k * 3):
                        best = max(rest, key=lambda p: config.MMR_LAMBDA * rel[p] -
                                   (1 - config.MMR_LAMBDA) * max(float(vecs[p] @ vecs[s_]) for s_ in sel))
                        sel.append(best); rest.remove(best)
                    order, dbg["mmr"] = sel, True
                except Exception:
                    pass
            hits, seen = [], set()
            for pid in order:                                  # parent expansion + dedupe
                c = self.by_id[pid]
                key = (c["doc_id"], c["parent_id"])
                if key in seen:
                    continue
                seen.add(key)
                hits.append({"cid": pid, "doc_id": c["doc_id"], "doc_name": c["doc_name"], "title": c["title"],
                             "doc_type": c["doc_type"], "date": c["date"], "page": c["page"], "section": c["section"],
                             "text": c["text"], "context": c["parent_text"], "level": c["level"],
                             "score": round(rel[pid], 4), "dense": dense_cos.get(pid), "rerank": rr.get(pid)})
                if len(hits) >= k * 2:
                    break
            detail_docs = {h["doc_id"] for h in hits if h["level"] == 0}   # drop overview node if a detail chunk of the same doc matched
            hits = [h for h in hits if h["level"] == 0 or h["doc_id"] not in detail_docs][:k]
            return {"hits": hits, "debug": dbg}

    def similar(self, doc_id: str, k: int = 5) -> list[dict]:
        with self.lock:
            sid = str(uuid.uuid5(NS, f"{doc_id}:{self.docs.get(doc_id, {}).get('chunks', 1) - 1}"))
            pts = self.client.retrieve(self.col, ids=[sid], with_vectors=True)
            if not pts:
                return []
            res = self.client.query_points(self.col, query=pts[0].vector, query_filter=build_qfilter({}, exclude_doc=doc_id),
                                           limit=k * 4, with_payload=True).points
            out, seen = [], set()
            for p in res:
                if p.payload["doc_id"] in seen:
                    continue
                seen.add(p.payload["doc_id"])
                out.append({"doc_id": p.payload["doc_id"], "title": p.payload["title"], "doc_type": p.payload["doc_type"],
                            "date": p.payload["date"], "similarity": round(float(p.score), 3)})
                if len(out) >= k:
                    break
            return out


store = Store()
