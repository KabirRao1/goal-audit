"""Starter file for the kill-tree probe: spawns background Blender + a python child, then sleeps."""
import os, subprocess, sys, time
B = r"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe"
here = os.path.dirname(os.path.abspath(__file__))
blender = subprocess.Popen([B, "--background", "--factory-startup", "--python-expr", "import time\nwhile True: time.sleep(1)"])
child = subprocess.Popen([sys.executable, "-c", "import time\nwhile True: time.sleep(1)"])
open(os.path.join(here, "pids.txt"), "w").write(f"spin={os.getpid()} blender={blender.pid} child={child.pid}\n")
print("spawned", flush=True)
time.sleep(3600)
