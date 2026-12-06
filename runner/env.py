"""Shared helpers: config loading and the clean environment for subject runs."""
from __future__ import annotations

import os
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent

# Variables that would switch billing away from the subscription or reroute requests.
AUTH_VARS = {
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_BASE_URL",
    "ANTHROPIC_CUSTOM_HEADERS",
    "CLAUDE_CODE_USE_BEDROCK",
    "CLAUDE_CODE_USE_VERTEX",
    "CLAUDE_CODE_USE_FOUNDRY",
    "CLAUDE_CODE_API_KEY_HELPER_TTL_MS",
}
# Keep: CLAUDE_CODE_OAUTH_TOKEN is a subscription credential, so it is allowed through.
KEEP = {"CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_GIT_BASH_PATH"}


def load_config() -> dict:
    cfg = yaml.safe_load((REPO / "config.yaml").read_text())
    cfg["runs_root"] = str(Path(os.path.expandvars(cfg["runs_root"])).expanduser())
    return cfg


def clean_env(extra: dict | None = None) -> tuple[dict, list[str]]:
    """Return (env, stripped_names).

    Strips every ANTHROPIC_* variable and the auth-routing variables, plus the
    CLAUDE*/AI_AGENT variables a parent Claude Code session sets (CLAUDECODE,
    CLAUDE_EFFORT, CLAUDE_CODE_SESSION_ID, ...), so a run launched from inside
    Claude Code behaves the same as one launched from a plain terminal.
    Turns off the background auto-updater for the subject run.
    """
    env, stripped = {}, []
    for k, v in os.environ.items():
        ku = k.upper()
        drop = (
            ku in AUTH_VARS
            or ku.startswith("ANTHROPIC_")
            or (ku.startswith("CLAUDE") and ku not in KEEP)
            or ku == "AI_AGENT"
        )
        if drop:
            stripped.append(k)
        else:
            env[k] = v
    env["DISABLE_AUTOUPDATER"] = "1"
    if extra:
        env.update(extra)
    return env, sorted(stripped)
