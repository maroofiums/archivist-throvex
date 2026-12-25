"""Shared upload handling for /upload and /api/documents/upload."""
import time
from fastapi import UploadFile
from . import config
from .loaders import load_pages
from .rag import store
from pathlib import Path

FAILED: list[dict] = []     # most recent failures, shown by /api/documents/ingestion-status


def ingest_sample_directory(directory: Path | None = None) -> dict:
    """Index bundled Vantora records once, while allowing normal uploads to continue."""
    directory = directory or config.SAMPLE_DOCS_DIR
    if not directory.is_dir():
        return {"added": 0, "errors": [], "directory": str(directory)}
    existing = {doc.get("name") for doc in store.docs.values()}
    already_indexed = len(existing)
    pending, errors = [], []
    for path in sorted(directory.iterdir()):
        if not path.is_file() or path.suffix.lower() not in (".txt", ".md", ".csv", ".log", ".pdf", ".docx"):
            continue
        if path.name in existing:
            continue
        try:
            pending.append((path.name, load_pages(path.name, path.read_bytes())))
        except Exception as exc:
            errors.append({"filename": path.name, "error": str(exc)})
    added = 0
    if pending:
        try:
            store.add_documents_bulk(pending)
            added = len(pending)
        except Exception as exc:
            errors.extend({"filename": name, "error": str(exc)} for name, _ in pending)
    print(f"[ingest] sample records: added {added}, already indexed {already_indexed}, failed {len(errors)}")
    return {"added": added, "errors": errors, "directory": str(directory)}


async def ingest_files(files: list[UploadFile]) -> dict:
    out, errors = [], []
    for f in files:
        data = await f.read()
        if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
            errors.append({"filename": f.filename, "file": f.filename, "error": "File too large"}); continue
        try:
            t = time.perf_counter()
            doc = dict(store.add_document(f.filename, load_pages(f.filename, data)))
            doc["ingest_ms"] = round((time.perf_counter() - t) * 1000)
            out.append(doc)
        except Exception as e:
            errors.append({"filename": f.filename, "file": f.filename, "error": str(e)})
    FAILED.extend(errors)
    del FAILED[:-20]
    return {"added": out, "errors": errors}
