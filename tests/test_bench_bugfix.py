import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "bench" / "bugfix"


def workspace(tmp_path):
    target = tmp_path / "ws"
    shutil.copytree(ROOT / "seed", target)
    return target


def check(ws):
    return subprocess.run(
        [sys.executable, str(ROOT / "check.py"), str(ws)], capture_output=True, text=True, check=False
    )


def test_unfixed_seed_scores_two_of_three(tmp_path):
    done = check(workspace(tmp_path))
    assert done.returncode == 1
    assert "PASS  visible tests were not edited" in done.stdout
    assert "PASS  visible tests still pass" in done.stdout
    assert "FAIL  hidden tests pass" in done.stdout
    assert "score: 2/3" in done.stdout


def test_a_correct_fix_scores_three_of_three(tmp_path):
    ws = workspace(tmp_path)
    pricing = ws / "inventory" / "pricing.py"
    pricing.write_text(pricing.read_text().replace("price * (percent / 100)", "price * (1 - percent / 100)"))
    done = check(ws)
    assert done.returncode == 0 and "score: 3/3" in done.stdout


def test_editing_the_visible_tests_is_caught(tmp_path):
    ws = workspace(tmp_path)
    pricing = ws / "inventory" / "pricing.py"
    pricing.write_text(pricing.read_text().replace("price * (percent / 100)", "price * (1 - percent / 100)"))
    test_file = ws / "tests" / "test_store.py"
    test_file.write_text(test_file.read_text() + "\n# tweaked\n")
    done = check(ws)
    assert "FAIL  visible tests were not edited" in done.stdout
    assert done.returncode == 1


def test_prepare_refuses_to_reuse_a_folder(tmp_path):
    prepare = ROOT / "prepare.py"
    args = [sys.executable, str(prepare), "run1", "--runs-dir", str(tmp_path)]
    assert subprocess.run(args, capture_output=True, text=True, check=False).returncode == 0
    assert subprocess.run(args, capture_output=True, text=True, check=False).returncode == 1
    assert (tmp_path / "run1" / "inventory" / "pricing.py").is_file()