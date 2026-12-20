import httpx

from harness.gateway.base import Message
from harness.gateway.ollama import OllamaClient


def test_parses_tool_call():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "message": {"role": "assistant", "content": "", "tool_calls": [
                {"function": {"name": "add", "arguments": {"a": 1, "b": 2}}}]},
            "prompt_eval_count": 10,
            "eval_count": 5,
        })

    client = OllamaClient("m", http=httpx.Client(transport=httpx.MockTransport(handler)))
    resp = client.chat([Message(role="user", content="hi")])
    assert resp.message.tool_calls[0].name == "add"
    assert resp.message.tool_calls[0].arguments == {"a": 1, "b": 2}
    assert resp.usage.completion_tokens == 5