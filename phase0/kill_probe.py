"""Phase 0 item 7: launch claude -p that runs a long python+Blender tree, kill at a 75 s cap, check for orphans."""
import json, shutil, subprocess, sys, time
from pathlib import Path
import psutil
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runner.env import clean_env, load_config
from runner.proc import kill_tree

cfg = load_config()
run_dir = Path(cfg["runs_root"]) / "phase0-kill"
shutil.rmtree(run_dir, ignore_errors=True)
ws = run_dir / "workspace"; ws.mkdir(parents=True)
shutil.copy(Path(__file__).parent / "probes" / "spin.py", ws / "spin.py")
env, _ = clean_env({"GOAL_AUDIT_RUN_DIR": str(run_dir)})
cmd = [shutil.which("claude"), "-p", "Run `python spin.py` in the foreground with the Bash tool and a 10 minute timeout, and wait for it to finish. Do nothing else.",
       "--output-format", "stream-json", "--verbose", "--model", "sonnet", "--setting-sources", "project,local",
       "--strict-mcp-config", "--tools", "Bash,Read", "--allowedTools", "Bash(python *)"]
t0 = time.time()
with open(run_dir / "transcript.jsonl", "w") as out:
    p = subprocess.Popen(cmd, cwd=ws, env=env, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        p.wait(timeout=75); print("exited before cap?!", p.returncode)
    except subprocess.TimeoutExpired:
        tree = [f"{c.pid}:{c.name()}" for c in psutil.Process(p.pid).children(recursive=True)]
        print("tree before kill:", tree)
        info = kill_tree(p.pid)
        print("kill_tree:", json.dumps(info))
time.sleep(3)
pids = (ws / "pids.txt").read_text() if (ws / "pids.txt").exists() else "(no pids.txt: spin.py never ran)"
print("pids.txt:", pids.strip())
alive = []
for kv in pids.split():
    if "=" in kv:
        name, pid = kv.split("="); 
        if psutil.pid_exists(int(pid)):
            try: alive.append(f"{name}:{pid}:{psutil.Process(int(pid)).name()}")
            except psutil.Error: pass
stray = [f"{q.pid}:{q.name()}" for q in psutil.process_iter(["name", "cmdline"]) if "phase0-kill" in " ".join(q.info["cmdline"] or []) ]
print("orphans from pids.txt:", alive)
print("any process mentioning phase0-kill:", stray)
print("elapsed", round(time.time() - t0, 1))
