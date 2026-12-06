"""Hidden checker for F4: the B4 checker (same spec). Usage: python check.py <workspace>"""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parents[2] / "B4" / "checker" / "check.py"), run_name="__main__")
