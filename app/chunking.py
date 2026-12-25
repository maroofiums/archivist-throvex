"""Advanced chunking: structure-aware sections -> semantic splitting -> small child chunks with parent windows.

Child chunks are what we search (precise). Parent text is what the LLM reads (context).
"""
import re
import numpy as np
from . import config

H_MD = re.compile(r"^#{1,6}\s+\S")
H_NUM = re.compile(r"^\d+(\.\d+)*[.)]?\s+[A-Z][^.!?]{2,70}$")
H_CAPS = re.compile(r"^[A-Z][A-Z0-9 /&,'\-]{3,70}:?$")
H_COLON = re.compile(r"^[A-Za-z][A-Za-z0-9 /&'\-]{2,50}:$")
BULLET = re.compile(r"^([-*\u2022]|\d+[.)])\s+")
KEYVAL = re.compile(r"^[A-Z][A-Za-z ]{1,25}:\s+\S")


def _is_heading(line: str) -> bool:
    l = line.strip()
    if not l or len(l) > 80 or BULLET.match(l):
        return False
    return bool(H_MD.match(l) or H_NUM.match(l) or H_CAPS.match(l) or H_COLON.match(l))


def split_sections(text: str) -> list[tuple[str, str]]:
    sections, head, buf = [], "", []
    for line in text.splitlines():
        if _is_heading(line):
            if "".join(buf).strip():
                sections.append((head, "\n".join(buf).strip()))
            head, buf = line.strip().lstrip("#").strip().rstrip(":"), []
        else:
            buf.append(line)
    if "".join(buf).strip():
        sections.append((head, "\n".join(buf).strip()))
    return sections


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])", text.strip())
    return [p.strip() for p in parts if p.strip()]


def split_units(body: str) -> list[str]:
    units: list[str] = []
    for block in re.split(r"\n\s*\n", body):
        para: list[str] = []

        def flush():
            if para:
                units.extend(_sentences(" ".join(para)))
                para.clear()

        for l in (x.strip() for x in block.splitlines()):
            if not l:
                continue
            if BULLET.match(l):
                flush(); units.append(l)
            elif KEYVAL.match(l):
                flush(); units.extend(_sentences(l))
            else:
                para.append(l)
        flush()
    return units


def semantic_breaks(units: list[str], embedder) -> set[int]:
    """Indexes i where topic shifts between unit i-1 and i (embedding similarity drops)."""
    if not embedder.real or len(units) < 4:
        return set()
    v = embedder.encode(units)
    sims = np.sum(v[:-1] * v[1:], axis=1)
    if sims.std() < 1e-6:
        return set()
    thr = sims.mean() - 0.8 * sims.std()
    return {i + 1 for i, s in enumerate(sims) if s < thr}


def pack(units: list[str], size: int, breaks: set[int]) -> list[str]:
    out, cur, n = [], [], 0
    for i, u in enumerate(units):
        sem_break = i in breaks and n >= size // 3
        if cur and (n + len(u) + 1 > size or sem_break):
            out.append("\n".join(cur))
            keep = [cur[-1]] if (not sem_break and len(cur[-1]) < 120) else []   # 1-unit overlap
            cur, n = keep, sum(len(x) + 1 for x in keep)
        cur.append(u); n += len(u) + 1
    if cur:
        out.append("\n".join(cur))
    return out


def chunk_document(pages: list[tuple[int, str]], embedder) -> tuple[list[dict], list[str]]:
    """Returns (child chunks, section headings)."""
    chunks, headings = [], []
    for page, text in pages:
        for si, (head, body) in enumerate(split_sections(text)):
            units = split_units(body)
            if not units:
                continue
            if head:
                headings.append(head)
            sec_text = (f"{head}\n" if head else "") + body
            long_section = len(body) > config.CHILD_CHARS * 1.5
            breaks = semantic_breaks(units, embedder) if (config.SEMANTIC_CHUNKING and long_section) else set()
            pieces = pack(units, config.CHILD_CHARS, breaks) if long_section else ["\n".join(units)]
            whole = len(sec_text) <= config.PARENT_CHARS
            for j, piece in enumerate(pieces):
                if len(piece) < 25:
                    continue
                if whole:
                    parent, pid = sec_text, f"p{page}s{si}"
                else:
                    win = pieces[max(0, j - 1): j + 2]
                    parent, pid = ((f"{head}\n" if head else "") + "\n".join(win))[:config.PARENT_CHARS], f"p{page}s{si}c{j}"
                chunks.append({"text": piece, "parent_text": parent, "parent_id": pid,
                               "section": head, "page": page, "level": 0})
    return chunks, headings
