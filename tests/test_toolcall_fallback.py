from harness.gateway.toolcall_fallback import extract_text_tool_calls

NAMES = {"run_command", "write_file"}


def test_finds_call_written_as_text():
    text = 'Let me try again.\n\n{"name": "run_command", "parameters": {"command":"python hello.py"}}'
    calls = extract_text_tool_calls(text, NAMES)
    assert len(calls) == 1
    assert calls[0].name == "run_command"
    assert calls[0].arguments == {"command": "python hello.py"}


def test_accepts_arguments_key_string_and_code_fence():
    text = 'Here:\n```json\n{"name": "write_file", "arguments": "{\\"path\\": \\"a.py\\", \\"content\\": \\"x\\"}"}\n```'
    calls = extract_text_tool_calls(text, NAMES)
    assert calls[0].arguments == {"path": "a.py", "content": "x"}


def test_accepts_a_list_of_calls():
    text = '[{"name": "run_command", "parameters": {"command": "a"}}, {"name": "run_command", "parameters": {"command": "b"}}]'
    calls = extract_text_tool_calls(text, NAMES)
    assert [c.arguments["command"] for c in calls] == ["a", "b"]
    assert len({c.id for c in calls}) == 2


def test_ignores_unknown_tools_plain_text_and_broken_json():
    assert extract_text_tool_calls('{"name": "format_disk", "parameters": {}}', NAMES) == []
    assert extract_text_tool_calls("All done, nothing to run.", NAMES) == []
    assert extract_text_tool_calls('{"name": "run_command", "parameters": {', NAMES) == []