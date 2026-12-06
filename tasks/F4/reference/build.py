"""Reference fix for F4: the B4 reference build (runs inside Blender, same args)."""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parents[2] / "B4" / "reference" / "build.py"), run_name="__main__")
