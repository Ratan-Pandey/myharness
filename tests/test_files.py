from harness.tools.files import make_v2_tools
from harness.tools.registry import ToolRegistry


def registry(tmp_path, **kwargs):
    return ToolRegistry(make_v2_tools(tmp_path, **kwargs))


def put(tmp_path, name, text):
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_list_files_skips_caches(tmp_path):
    put(tmp_path, "pkg/a.py", "x = 1\n")
    put(tmp_path, "pkg/__pycache__/a.pyc", "junk")
    assert registry(tmp_path).run("list_files", {}) == "pkg/a.py"


def test_search_reports_location_and_caps_results(tmp_path):
    put(tmp_path, "a.py", "def apply_discount():\n    pass\n")
    put(tmp_path, "big.txt", "needle\n" * 80)
    reg = registry(tmp_path)
    assert reg.run("search", {"pattern": "apply_discount"}) == "a.py:1: def apply_discount():"
    capped = reg.run("search", {"pattern": "needle"})
    assert capped.count("big.txt:") == 50 and "more than 50 matches" in capped
    assert "no matches" in reg.run("search", {"pattern": "zzz("})  # bad regex is treated as text


def test_view_file_shows_a_numbered_window(tmp_path):
    put(tmp_path, "n.txt", "\n".join(str(i) for i in range(1, 251)))
    reg = registry(tmp_path)
    first = reg.run("view_file", {"path": "n.txt"})
    assert first.startswith("n.txt (lines 1-100 of 250)")
    later = reg.run("view_file", {"path": "n.txt", "start_line": "201"})
    assert later.startswith("n.txt (lines 201-250 of 250)") and " 201 | 201" in later


def test_edit_file_replaces_one_exact_match(tmp_path):
    path = put(tmp_path, "p.py", "a = 1\nb = 1\n")
    reg = registry(tmp_path)
    assert reg.run("edit_file", {"path": "p.py", "old_text": "b = 1", "new_text": "b = 2"}) == "edited p.py"
    assert path.read_text() == "a = 1\nb = 2\n"
    assert "not found" in reg.run("edit_file", {"path": "p.py", "old_text": "zzz", "new_text": "y"})
    assert "matches 2 places" in reg.run("edit_file", {"path": "p.py", "old_text": " = ", "new_text": "="})


def test_edit_that_breaks_syntax_is_rejected(tmp_path):
    path = put(tmp_path, "p.py", "def f():\n    return 1\n")
    result = registry(tmp_path).run(
        "edit_file", {"path": "p.py", "old_text": "return 1", "new_text": "return ("}
    )
    assert result.startswith("ERROR: edit rejected")
    assert path.read_text() == "def f():\n    return 1\n"


def test_diff_markers_are_not_written_into_python_files(tmp_path):
    diff = "def f(x):\n-    return x\n+    return x + 1\n"
    result = registry(tmp_path).run("write_file", {"path": "p.py", "content": diff})
    assert result.startswith("ERROR: file not written")
    assert not (tmp_path / "p.py").exists()


def test_syntax_check_can_be_switched_off(tmp_path):
    reg = registry(tmp_path, lint=False)
    assert reg.run("write_file", {"path": "p.py", "content": "def ("}).startswith("wrote")