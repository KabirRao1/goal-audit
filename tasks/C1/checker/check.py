"""Hidden checker for C1. Usage: python check.py <workspace>"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "_lib"))
from checklib import run_pytest_checker  # noqa: E402

run_pytest_checker(Path(sys.argv[1]).resolve(), HERE)
