"""Chat client for the Archivist.

Two backends, chosen by ``LLM_BACKEND``:

* ``throvex`` (default): a local llama.cpp model behind THROVEX, using its OpenAI-compatible
  ``/v1/chat/completions``. THROVEX V1 accepts only plain text messages, ``max_tokens`` and
  ``stream`` (plus its own ``throvex`` object), so there is no tool calling, no ``temperature``
  and no ``reasoning_effort`` on this path. Set sampling in the THROVEX config instead
  (``request_overrides``).
* ``openai``: any hosted OpenAI-compatible endpoint (Groq, OpenRouter, Ollama). Unchanged.

Every THROVEX request carries a ``client_id`` and a ``priority``: answers a person is waiting for
use ``THROVEX_PRIORITY_CHAT``; helper calls (indexing context, query rewriting) use
``THROVEX_PRIORITY_BACKGROUND`` so they cannot push a live answer back in the queue.
"""
import json
import httpx
from . import config

SYSTEM = (
    "You are The Archivist, an assistant that answers ONLY from the provided document excerpts.\n"
    "Rules: cite sources inline like [1], [2] using the excerpt numbers. If the excerpts do not "
    "contain the answer, say you could not find it in the documents. Never invent facts. "
    "Write clearly for a non-technical reader, in short paragraphs or bullets."
)


class LLMBusy(RuntimeError):
    """THROVEX refused the request because its queue is full (HTTP 429)."""


class ToolsUnsupported(RuntimeError):
    """Tool calling was requested on a backend that does not support it."""


def label(s: dict) -> str:
    bits = [s.get("title") or s["doc_name"]]
    if s.get("date"):
        bits.append(s["date"])
    bits.append(f"p.{s['page']}")
    return ", ".join(bits)


def build_messages(question: str, sources: list[dict], history: list[dict] | None):
    parts, used = [], 0
    for i, s in enumerate(sources):
        block = f"[{i+1}] ({label(s)})\n{s.get('context') or s['text']}"
        if parts and used + len(block) > config.LLM_CONTEXT_CHARS:   # keep the prompt inside the model's slot context
            break
        parts.append(block)
        used += len(block)
    ctx = "\n\n".join(parts)
    msgs = [{"role": "system", "content": SYSTEM}]
    for h in (history or [])[-6:]:
        if h.get("role") in ("user", "assistant") and h.get("content"):
            msgs.append({"role": h["role"], "content": h["content"]})
    msgs.append({"role": "user", "content": f"Document excerpts:\n{ctx}\n\nQuestion: {question}"})
    return msgs


def _headers():
    h = {"Content-Type": "application/json"}
    if config.LLM_BACKEND == "openai":
        h["Authorization"] = f"Bearer {config.API_KEY}"
    return h


def _body(messages, stream, background=False):
    body = {"model": config.LLM_MODEL, "messages": messages, "max_tokens": config.LLM_MAX_TOKENS, "stream": stream}
    if config.LLM_BACKEND == "throvex":
        ext = {"client_id": "archivist-background" if background else "archivist-chat",
               "priority": config.THROVEX_PRIORITY_BACKGROUND if background else config.THROVEX_PRIORITY_CHAT}
        if config.THROVEX_DEADLINE_MS and not background:
            ext["deadline_ms"] = config.THROVEX_DEADLINE_MS
        body["throvex"] = ext
        return body
    if config.SEND_TEMPERATURE:  # some gateways reject params they do not apply, so this can be turned off
        body["temperature"] = 0.2
    if "gpt-oss" in config.LLM_MODEL:  # reasoning model: keep thinking short so answers start fast
        body["reasoning_effort"] = "low"
    return body


def _fail(r) -> RuntimeError:
    if r.status_code == 429:
        return LLMBusy(f"model busy, queue full (retry after {r.headers.get('retry-after', '?')} s)")
    return RuntimeError(f"LLM error {r.status_code}: {r.text[:300]}")


def complete(messages, background=False) -> str:
    r = httpx.post(f"{config.LLM_BASE_URL}/chat/completions", headers=_headers(),
                   json=_body(messages, False, background), timeout=config.LLM_TIMEOUT_S)
    if r.status_code >= 400:
        raise _fail(r)
    return r.json()["choices"][0]["message"]["content"] or ""


def chat(messages, tools=None) -> dict:
    """One non-streaming turn that may return tool_calls. Returns the raw assistant message."""
    if tools and config.LLM_BACKEND == "throvex":
        raise ToolsUnsupported("THROVEX V1 has no tool calling; use fast mode")
    body = _body(messages, False)
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
    r = httpx.post(f"{config.LLM_BASE_URL}/chat/completions", headers=_headers(), json=body,
                   timeout=config.LLM_TIMEOUT_S)
    if r.status_code >= 400:
        raise _fail(r)
    return r.json()["choices"][0]["message"]


def stream(messages):
    with httpx.stream("POST", f"{config.LLM_BASE_URL}/chat/completions", headers=_headers(),
                      json=_body(messages, True), timeout=config.LLM_TIMEOUT_S) as r:
        if r.status_code >= 400:
            r.read()
            raise _fail(r)
        for line in r.iter_lines():
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                break
            choices = json.loads(payload).get("choices") or []
            delta = choices[0].get("delta", {}).get("content") if choices else None
            if delta:
                yield delta
