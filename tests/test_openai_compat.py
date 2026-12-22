import httpx
import pytest

from harness.gateway.base import Message
from harness.gateway.openai_compat import OpenAICompatClient

OK_BODY = {
    "choices": [
        {
            "message": {
                "content": None,
                "tool_calls": [
                    {
                        "id": "abc",
                        "type": "function",
                        "function": {"name": "add", "arguments": '{"a": 1, "b": 2}'},
                    }
                ],
            }
        }
    ],
    "usage": {"prompt_tokens": 11, "completion_tokens": 7},
}


def make_client(handler, **kwargs):
    http = httpx.Client(transport=httpx.MockTransport(handler))
    return OpenAICompatClient(
        "m", "https://example.test/v1", "TEST_KEY", http=http, sleep=lambda s: None, **kwargs
    )


def test_parses_string_arguments(monkeypatch):
    monkeypatch.setenv("TEST_KEY", "secret")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer secret"
        return httpx.Response(200, json=OK_BODY)

    resp = make_client(handler).chat([Message(role="user", content="hi")])
    call = resp.message.tool_calls[0]
    assert (call.id, call.name, call.arguments) == ("abc", "add", {"a": 1, "b": 2})
    assert resp.usage.prompt_tokens == 11
    assert resp.usage.completion_tokens == 7


def test_retries_on_rate_limit(monkeypatch):
    monkeypatch.setenv("TEST_KEY", "secret")
    statuses = [429, 429, 200]

    def handler(request: httpx.Request) -> httpx.Response:
        status = statuses.pop(0)
        return httpx.Response(status, json=OK_BODY if status == 200 else {})

    resp = make_client(handler).chat([Message(role="user", content="hi")])
    assert resp.message.tool_calls[0].name == "add"
    assert statuses == []


def test_missing_key_raises(monkeypatch):
    monkeypatch.delenv("TEST_KEY", raising=False)
    client = make_client(lambda request: httpx.Response(200, json=OK_BODY))
    with pytest.raises(RuntimeError, match="TEST_KEY"):
        client.chat([Message(role="user", content="hi")])


def test_invalid_json_arguments_are_flagged(monkeypatch):
    monkeypatch.setenv("TEST_KEY", "secret")
    body = {
        "choices": [
            {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {"id": "x", "function": {"name": "add", "arguments": "{not json"}}
                    ],
                }
            }
        ]
    }
    resp = make_client(lambda request: httpx.Response(200, json=body)).chat(
        [Message(role="user", content="hi")]
    )
    assert "__invalid_json__" in resp.message.tool_calls[0].arguments




def test_error_message_includes_the_server_explanation(monkeypatch):
    from harness.gateway.base import ModelAPIError

    monkeypatch.setenv("TEST_KEY", "secret")
    body = {"error": {"message": "tool_use_failed", "failed_generation": "<oops>"}}
    client = make_client(lambda request: httpx.Response(400, json=body))
    with pytest.raises(ModelAPIError, match="tool_use_failed"):
        client.chat([Message(role="user", content="hi")])   




ADD_TOOL = {
    "type": "function",
    "function": {
        "name": "add",
        "description": "Add two integers.",
        "parameters": {"type": "object", "properties": {}},
    },
}

GROQ_REJECTION = {
    "error": {
        "message": "Tool choice is none, but model called a tool",
        "type": "invalid_request_error",
        "code": "tool_use_failed",
        "failed_generation": '{"name": "add", "arguments": {"a":17,"b":25}}',
    }
}


def test_sends_tool_choice_auto_only_when_tools_are_given(monkeypatch):
    import json

    monkeypatch.setenv("TEST_KEY", "secret")
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=OK_BODY)

    client = make_client(handler)
    client.chat([Message(role="user", content="hi")], tools=[ADD_TOOL])
    client.chat([Message(role="user", content="hi")])
    assert seen[0]["tool_choice"] == "auto"
    assert "tool_choice" not in seen[1]


def test_recovers_a_tool_call_from_a_tool_use_failed_error(monkeypatch):
    monkeypatch.setenv("TEST_KEY", "secret")
    client = make_client(lambda request: httpx.Response(400, json=GROQ_REJECTION))
    resp = client.chat([Message(role="user", content="add")], tools=[ADD_TOOL])
    call = resp.message.tool_calls[0]
    assert call.name == "add" and call.arguments == {"a": 17, "b": 25}
    assert resp.extra["recovered_tool_call"] == 1.0


def test_unrecoverable_tool_use_failed_still_raises(monkeypatch):
    from harness.gateway.base import ModelAPIError

    monkeypatch.setenv("TEST_KEY", "secret")
    body = {"error": {"code": "tool_use_failed", "message": "bad", "failed_generation": "nonsense"}}
    client = make_client(lambda request: httpx.Response(400, json=body))
    with pytest.raises(ModelAPIError):
        client.chat([Message(role="user", content="add")], tools=[ADD_TOOL])




def test_waits_as_long_as_the_server_asks(monkeypatch):
    monkeypatch.setenv("TEST_KEY", "secret")
    waits = []
    replies = [
        httpx.Response(429, json={"error": {"message": "Please try again in 4.5s."}}),
        httpx.Response(429, headers={"retry-after": "7"}, json={}),
        httpx.Response(200, json=OK_BODY),
    ]
    http = httpx.Client(transport=httpx.MockTransport(lambda request: replies.pop(0)))
    client = OpenAICompatClient("m", "https://example.test/v1", "TEST_KEY", http=http, sleep=waits.append)
    client.chat([Message(role="user", content="hi")])
    assert waits == [5.5, 8.0]


def test_does_not_wait_for_a_very_long_limit(monkeypatch):
    from harness.gateway.base import ModelAPIError

    monkeypatch.setenv("TEST_KEY", "secret")
    body = {"error": {"message": "Please try again in 30m0s."}}
    client = make_client(lambda request: httpx.Response(429, json=body))
    with pytest.raises(ModelAPIError, match="429"):
        client.chat([Message(role="user", content="hi")])


def test_asks_again_after_a_malformed_tool_call(monkeypatch):
    monkeypatch.setenv("TEST_KEY", "secret")
    bad = {"error": {"code": "tool_use_failed", "failed_generation": '{"name": "add", "arguments": {"a":""}'}}
    replies = [httpx.Response(400, json=bad), httpx.Response(200, json=OK_BODY)]
    client = make_client(lambda request: replies.pop(0))
    resp = client.chat([Message(role="user", content="add")], tools=[ADD_TOOL])
    assert resp.message.tool_calls[0].name == "add"
    assert replies == []