"""The THROVEX request body and error mapping. No server needed."""
import httpx
import pytest

from app import config, llm


def test_body_is_within_what_throvex_accepts():
    body = llm._body([{"role": "user", "content": "hi"}], stream=True)
    assert set(body) == {"model", "messages", "max_tokens", "stream", "throvex"}
    assert body["throvex"] == {"client_id": "archivist-chat", "priority": config.THROVEX_PRIORITY_CHAT}


def test_background_calls_get_lower_priority():
    body = llm._body([{"role": "user", "content": "hi"}], stream=False, background=True)
    assert body["throvex"]["client_id"] == "archivist-background"
    assert body["throvex"]["priority"] > config.THROVEX_PRIORITY_CHAT


def test_tools_are_refused_without_a_request():
    with pytest.raises(llm.ToolsUnsupported):
        llm.chat([{"role": "user", "content": "hi"}], tools=[{"type": "function"}])


def test_queue_full_becomes_llm_busy(monkeypatch):
    def fake_post(*a, **k):
        return httpx.Response(429, headers={"retry-after": "1"}, json={"error": "queue_full"})
    monkeypatch.setattr(httpx, "post", fake_post)
    with pytest.raises(llm.LLMBusy):
        llm.complete([{"role": "user", "content": "hi"}])


def test_prompt_is_capped_to_the_context_budget():
    src = [{"title": f"t{i}", "doc_name": "d", "page": 1, "date": "", "text": "x" * 3000, "context": None} for i in range(8)]
    msgs = llm.build_messages("q?", src, None)
    assert len(msgs[-1]["content"]) < config.LLM_CONTEXT_CHARS + 3500
