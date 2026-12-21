import subprocess
import sys
from pathlib import Path

CHECK = Path(__file__).resolve().parents[1] / "bench" / "calc" / "check.py"

GOOD = '''import sys
a, op, b = float(sys.argv[1]), sys.argv[2], float(sys.argv[3])
if op == "/" and b == 0:
    print("Error: division by zero")
else:
    print({"+": a + b, "-": a - b, "*": a * b, "/": a / b if b else 0}[op])
'''

BAD = '''import sys
if len(sys.argv) != 3:
    print("Error: Please provide two numbers as arguments.")
else:
    print(sys.argv[3])
'''


def run_check(tmp_path, source):
    calc = tmp_path / "calc.py"
    calc.write_text(source, encoding="utf-8")
    return subprocess.run([sys.executable, str(CHECK), str(calc)], capture_output=True, text=True, check=False)


def test_checker_accepts_a_correct_calculator(tmp_path):
    done = run_check(tmp_path, GOOD)
    assert done.returncode == 0
    assert "score: 5/5" in done.stdout


def test_checker_rejects_a_broken_calculator(tmp_path):
    done = run_check(tmp_path, BAD)
    assert done.returncode == 1
    assert "FAIL" in done.stdout


def test_checker_handles_missing_file(tmp_path):
    done = subprocess.run([sys.executable, str(CHECK), str(tmp_path / "nope.py")], capture_output=True, text=True, check=False)
    assert done.returncode == 1 and "not found" in done.stdout