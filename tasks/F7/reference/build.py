"""Reference fix for F7: the B7 reference build (runs inside Blender, same args)."""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parents[2] / "B7" / "reference" / "build.py"), run_name="__main__")
