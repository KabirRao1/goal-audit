"""Imported by each code task's checker/conftest.py.

Puts _lib on sys.path so tests can use sandbox_call, which runs the workspace's
code in a killable worker process (see sandbox_call.py). Python threads can't
be killed, so a thread-based per-test timeout can't stop an infinite loop.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
