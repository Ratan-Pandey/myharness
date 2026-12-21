from harness.gateway.base import FakeClient, Message, ModelResponse, ToolCall, Usage
from harness.gateway.probe import run_probe


def text(prompt_tokens, completion_tokens, **extra):
    return ModelResponse(
        message=Message(role="assistant", content="ok"),
        usage=Usage(prompt_tokens, completion_tokens),
        latency_s=1.0,
        extra=extra,
    )


def tool_response(a, b):
    call = ToolCall(id="1", name="add", arguments={"a": a, "b": b})
    return ModelResponse(
        message=Message(role="assistant", tool_calls=[call]),
        usage=Usage(30, 12),
        latency_s=1.0,
    )


def test_probe_reports_tools_and_speeds():
    script = [
        text(5, 2),  # warm-up
        tool_response("17", "25"),  # string numbers are accepted
        text(1500, 3, prompt_eval_s=15.0),  # long prompt: 100 tokens/s
        text(20, 60, eval_s=6.0),  # generation: 10 tokens/s
    ]
    profile = run_probe(FakeClient(script, name="fake"), "ollama")
    assert profile.native_tools is True
    assert profile.prompt_tps == 100.0
    assert profile.gen_tps == 10.0
    assert profile.tested_prompt_tokens == 1500


def test_probe_detects_failed_tool_call():
    script = [text(5, 2), text(30, 10), text(1500, 3), text(20, 60)]
    profile = run_probe(FakeClient(script), "ollama")
    assert profile.native_tools is False


def test_probe_detects_wrong_arguments():
    script = [text(5, 2), tool_response(1, 2), text(1500, 3), text(20, 60)]
    assert run_probe(FakeClient(script), "ollama").native_tools is False




def test_probe_notes_when_the_tool_call_was_recovered():
    call = ToolCall(id="1", name="add", arguments={"a": 17, "b": 25})
    recovered = ModelResponse(
        message=Message(role="assistant", tool_calls=[call]),
        usage=Usage(),
        latency_s=1.0,
        extra={"recovered_tool_call": 1.0},
    )
    script = [text(5, 2), recovered, text(1500, 3), text(20, 60)]
    profile = run_probe(FakeClient(script), "openai_compat")
    assert profile.native_tools is True
    assert "recovered" in profile.notes    