from typer.testing import CliRunner

from harness.cli import app
from harness.events.log import EventLog
from harness.gateway.base import FakeClient, Message, ModelResponse, Usage
from harness.loop.agent import run_agent
from harness.repomap import build_repo_map, parse_python
from harness.tools.files import make_v2_tools
from harness.tools.registry import ToolRegistry


def put(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def thirty_files(root):
    """A shop with one module that all the others use."""
    put(root, "shop/money.py", "def round_money(value):\n    return round(value, 2)\n")
    for i in range(29):
        put(
            root,
            f"shop/part{i:02}.py",
            "from shop.money import round_money\n\n\n"
            f"def total_{i:02}(prices):\n    body_marker = sum(prices)\n"
            "    return round_money(body_marker)\n",
        )


def test_signatures_and_line_numbers_without_bodies():
    code = (
        b"LIMIT = 5\n\n\n@dataclass\nclass Store:\n    def add(\n        self, item: str,\n"
        b"    ) -> None:\n        secret_body = 1\n\n\ndef helper(x=1):\n"
        b"    def inner():\n        pass\n"
    )
    found = parse_python(code)
    assert [line.strip() for line in found.symbols] == [
        "1: LIMIT",
        "5: class Store",
        "6:   def add( self, item: str, ) -> None",
        "12: def helper(x=1)",
    ]
    assert found.defines == {"LIMIT", "Store", "add", "helper"}


def test_the_most_used_file_comes_first_and_bodies_stay_out(tmp_path):
    thirty_files(tmp_path)
    found = build_repo_map(tmp_path, budget_tokens=2000)
    assert found.files_total == 30
    assert found.text.splitlines()[2] == "shop/money.py"
    assert "def round_money(value)" in found.text
    assert "body_marker" not in found.text


def test_the_budget_is_respected_and_the_task_pulls_its_file_up(tmp_path):
    thirty_files(tmp_path)
    found = build_repo_map(tmp_path, task="Fix total_23 please", budget_tokens=150)
    assert found.tokens <= 150
    assert 0 < found.files_shown < 30
    assert "more files not shown" in found.text
    assert found.text.splitlines()[2] == "shop/part23.py"


def test_secret_files_and_secret_values_are_left_out(tmp_path):
    put(tmp_path, ".env", "API_KEY=abc\n")
    put(tmp_path, "private.py", "def hidden_thing():\n    pass\n")
    put(tmp_path, "app.py", "def connect(key='gsk_abcdefghijklmnopqrstuvwxyz'):\n    pass\n")
    found = build_repo_map(tmp_path, hidden=lambda p: p in (".env", "private.py"))
    assert ".env" not in found.text and "hidden_thing" not in found.text
    assert "gsk_abc" not in found.text and "[REDACTED" in found.text


def test_broken_code_and_other_files_do_not_break_the_map(tmp_path):
    put(tmp_path, "broken.py", "def ok():\n    pass\n\ndef bad(:\n")
    put(tmp_path, "README.md", "# hello\n")
    found = build_repo_map(tmp_path)
    assert "def ok()" in found.text and "README.md" in found.text


def test_an_empty_folder_gives_no_map(tmp_path):
    assert build_repo_map(tmp_path).text == ""


def test_the_map_is_sent_with_the_task(tmp_path):
    seen = []

    class Spy(FakeClient):
        def chat(self, messages, tools=None, max_tokens=None):
            seen.append([m.content for m in messages])
            return super().chat(messages, tools, max_tokens)

    client = Spy([ModelResponse(Message("assistant", "Done."), Usage(1, 1), 0.1)])
    log = EventLog(tmp_path / "log.jsonl")
    run_agent(client, "do it", ToolRegistry(make_v2_tools(tmp_path)), log, context="THE MAP")
    assert seen[0][1] == "do it\n\nTHE MAP"


def test_map_command_prints_without_a_model(tmp_path):
    put(tmp_path, "app.py", "def main(argv: list[str]) -> int:\n    return 0\n")
    result = CliRunner().invoke(app, ["map", "--workspace", str(tmp_path)])
    assert result.exit_code == 0
    assert "def main(argv: list[str]) -> int" in result.output
    assert "1 of 1 files" in result.output
