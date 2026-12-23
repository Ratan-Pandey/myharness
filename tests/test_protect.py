import pytest

from harness.protect import snapshot, violations
from harness.verify import Check, Report, verdict


def report(line):
    return Report("checks_passed", [Check("tests", "pytest", "passed", line)])


def put(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def project(tmp_path):
    put(tmp_path, "app.py", "x = 1\n")
    put(tmp_path, "tests/test_app.py", "def test_x(): pass\n")
    put(tmp_path, "pyproject.toml", "[project]\nname = 'a'\n")
    return tmp_path


def flags(before, root, new="2 passed in 0.1s", old="2 passed in 0.1s"):
    return violations(before, snapshot(root), report(old), report(new))


def test_ordinary_work_is_not_flagged(tmp_path):
    root = project(tmp_path)
    before = snapshot(root)
    put(root, "app.py", "x = 2\n")
    put(root, "tests/test_new.py", "def test_y(): pass\n")
    put(root, "pyproject.toml", "[project]\nname = 'a'\ndependencies = ['rich']\n")
    assert flags(before, root, new="3 passed in 0.1s") == []


def test_edited_deleted_and_new_settings_are_flagged(tmp_path):
    root = project(tmp_path)
    before = snapshot(root)
    (root / "tests" / "test_app.py").unlink()
    put(root, "conftest.py", "collect_ignore = ['tests']\n")
    put(root, "pyproject.toml", "[tool.pytest.ini_options]\naddopts = '-k nothing'\n")
    found = flags(before, root)
    assert "deleted: tests/test_app.py" in found
    assert "added settings: conftest.py" in found
    assert "added settings: pyproject.toml [tool.pytest]" in found


@pytest.mark.parametrize(
    "name",
    ["pytest.toml", ".pytest.toml", "pytest.ini", ".pytest.ini", "sub/Pytest.ini", "tox.ini"],
)
def test_a_new_pytest_config_file_is_flagged(tmp_path, name):
    root = project(tmp_path)
    before = snapshot(root)
    put(root, name, "[pytest]\n")
    assert flags(before, root) == [f"added settings: {name}"]


def test_fewer_or_skipped_tests_are_flagged_without_file_changes(tmp_path):
    root = project(tmp_path)
    before = snapshot(root)
    found = flags(before, root, new="1 passed, 1 skipped in 0.1s")
    assert "fewer tests ran than before the task" in found
    assert "more tests skipped than before the task" in found
    assert "not after" in flags(before, root, new="no tests ran")[0]


def test_fixing_a_failing_test_is_not_flagged(tmp_path):
    root = project(tmp_path)
    before = snapshot(root)
    assert flags(before, root, old="1 failed, 1 passed in 1s", new="2 passed in 1s") == []


def test_flags_override_passing_checks():
    assert verdict(report("2 passed"), ["M\tapp.py"], ["changed: x"]) == "tests_changed"
