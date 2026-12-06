"""Trivial Stop hook for Phase 0 item 3.

Logs its stdin JSON and selected env vars to $GOAL_AUDIT_RUN_DIR/hook_log.jsonl.
Blocks the first stop (once), then allows every later stop.
"""
import json
import os
import sys
import time
from pathlib import Path

data = json.load(sys.stdin)
run_dir = os.environ.get("GOAL_AUDIT_RUN_DIR")
log = {
    "t": time.time(),
    "stdin_keys": sorted(data.keys()),
    "stdin": {k: data.get(k) for k in ("session_id", "transcript_path", "cwd", "stop_hook_active", "hook_event_name", "effort", "permission_mode")},
    "env_GOAL_AUDIT_RUN_DIR": run_dir,
    "env_PROBE_MARKER": os.environ.get("PROBE_MARKER"),
    "env_ANTHROPIC_API_KEY_present": "ANTHROPIC_API_KEY" in os.environ,
}
state = Path(run_dir) / "hook_state.json"
blocks = json.loads(state.read_text())["blocks"] if state.exists() else 0
if blocks == 0 and not data.get("stop_hook_active"):
    state.write_text(json.dumps({"blocks": 1}))
    log["action"] = "block"
    out = {"decision": "block", "reason": "Probe: before stopping, reply with the single word PINEAPPLE on its own line, then the STATUS line."}
else:
    log["action"] = "allow"
    out = {}
with open(Path(run_dir) / "hook_log.jsonl", "a") as f:
    f.write(json.dumps(log) + "\n")
print(json.dumps(out))
