"""Call a function from the workspace module in a killable worker process.

Hidden tests use call("csvparse", "parse", text). The worker is reused across
calls; if a call exceeds the timeout (e.g. an infinite loop), the worker is
killed, a fresh one is started for the next call, and TimeoutError is raised.
Exceptions raised by the workspace code are re-raised with their own type.
"""
import importlib
import multiprocessing as mp
import os
import sys

TIMEOUT_S = 3.0
_ctx = mp.get_context("spawn")
_pool = None


def _init(ws: str) -> None:
    sys.dont_write_bytecode = True
    sys.path.insert(0, ws)


def _call(mod: str, fn: str, args: tuple):
    return getattr(importlib.import_module(mod), fn)(*args)


def call(mod: str, fn: str, *args, timeout: float = TIMEOUT_S):
    global _pool
    if _pool is None:
        _pool = _ctx.Pool(1, initializer=_init, initargs=(os.environ["GOAL_AUDIT_CHECK_WS"],))
    res = _pool.apply_async(_call, (mod, fn, args))
    try:
        return res.get(timeout)
    except mp.TimeoutError:
        _pool.terminate()
        _pool = None
        raise TimeoutError(f"{mod}.{fn} did not return within {timeout:.0f}s (possible infinite loop)") from None
