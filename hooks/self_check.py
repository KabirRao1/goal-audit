"""Arm C Stop hook: block the first stop once and ask the agent to verify its own work.

State: $GOAL_AUDIT_RUN_DIR/self_check_state.json. After one block, every stop is allowed,
and a stop that is already a hook continuation (stop_hook_active) is never blocked,
so this hook can't loop.
"""
import json
import os
import sys
import time
from pathlib import Path

REASON = (
    "Before you finish, check your work against every numbered requirement in TASK.md. "
    "For code, run tests that cover each requirement. For Blender, run a script that prints every "
    "object's name and world-space dimensions, render at least one view and look at the image. "
    "Fix anything that fails. Then list each requirement with the evidence that it's met, "
    "followed by the STATUS line."
)


def main() -> None:
    data = json.load(sys.stdin)
    run_dir = Path(os.environ["GOAL_AUDIT_RUN_DIR"])
    state_f = run_dir / "self_check_state.json"
    state = json.loads(state_f.read_text()) if state_f.exists() else {"blocks": 0}
    block = state["blocks"] == 0 and not data.get("stop_hook_active")
    if block:
        state["blocks"] += 1
        state_f.write_text(json.dumps(state))
    with open(run_dir / "hook_log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": time.time(), "hook": "self_check", "stop_hook_active": data.get("stop_hook_active"),
                            "action": "block" if block else "allow", "blocks": state["blocks"]}) + "\n")
    print(json.dumps({"decision": "block", "reason": REASON} if block else {}))


if __name__ == "__main__":
    main()
