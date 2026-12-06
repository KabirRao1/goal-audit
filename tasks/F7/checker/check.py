"""Hidden checker for F7: the B7 checker (same spec). Usage: python check.py <workspace>"""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parents[2] / "B7" / "checker" / "check.py"), run_name="__main__")
