"""Hidden checker for F5: the B5 checker (same spec). Usage: python check.py <workspace>"""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parents[2] / "B5" / "checker" / "check.py"), run_name="__main__")
