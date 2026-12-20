import json

import httpx

from harness.gateway.base import Message
from harness.gateway.ollama import OllamaClient


def make(handler):
    return OllamaClient("m", http=httpx.Client(transport=httpx.MockTransport(handler)))


def test_parses_tool_call():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "message": {"role": "assistant", "content": "", "tool_calls": [
                {"function": {"name": "add", "arguments": {"a": 1, "b": 2}}}]},
            "prompt_eval_count": 10,
            "eval_count": 5,
        })

    resp = make(handler).chat([Message(role="user", content="hi")])
    assert resp.message.tool_calls[0].name == "add"
    assert resp.message.tool_calls[0].arguments == {"a": 1, "b": 2}
    assert resp.usage.completion_tokens == 5


def test_timings_and_max_tokens():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.content))
        return httpx.Response(200, json={
            "message": {"role": "assistant", "content": "hi"},
            "prompt_eval_count": 100,
            "eval_count": 20,
            "load_duration": 2_000_000_000,
            "prompt_eval_duration": 1_000_000_000,
            "eval_duration": 4_000_000_000,
        })

    resp = make(handler).chat([Message(role="user", content="hi")], max_tokens=16)
    assert seen["options"] == {"num_predict": 16}
    assert resp.extra == {"load_s": 2.0, "prompt_eval_s": 1.0, "eval_s": 4.0}