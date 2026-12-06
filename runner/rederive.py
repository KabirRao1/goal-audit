"""Re-derive transcript-based record fields after a classifier fix, without re-running anything.

python -m runner.rederive [--results results/runs.jsonl]

Currently recomputes the result-event totals (num_turns, tokens, cost) via
classify.result_totals, which sums over every result event in the transcript.
Writes a .bak copy first and prints every record that changed. Don't run it while a
grid is appending to the same file.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from runner import classify as C  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(REPO / "results" / "runs.jsonl"))
    a = ap.parse_args()
    path = Path(a.results)
    shutil.copy(path, path.with_suffix(".jsonl.bak"))
    out, changed = [], 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        tr = Path(rec.get("run_dir", "")) / "transcript.jsonl"
        if tr.exists():
            new = C.result_totals(C.load_jsonl(tr))
            diff = {k: (rec.get(k), v) for k, v in new.items() if rec.get(k) != v and k != "result_events"}
            rec.update(new)
            if diff:
                changed += 1
                print(rec["run_id"], diff)
            Path(rec["run_dir"], "record.json").write_text(json.dumps(rec, indent=1))
        out.append(json.dumps(rec))
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{changed} record(s) changed; backup at {path.with_suffix('.jsonl.bak')}")


if __name__ == "__main__":
    main()
