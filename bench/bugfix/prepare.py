"""Copy the seed project into a fresh workspace folder.

Usage: python bench/bugfix/prepare.py LABEL [--runs-dir C:/dev/runs]
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

SEED = Path(__file__).resolve().parent / "seed"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("label")
    parser.add_argument("--runs-dir", default="C:/dev/runs")
    args = parser.parse_args()
    target = Path(args.runs_dir) / args.label
    if target.exists():
        print(f"{target} already exists. Pick a new label so runs stay separate.")
        return 1
    shutil.copytree(SEED, target)
    print(f"workspace ready: {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())