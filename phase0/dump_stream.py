"""Print a readable digest of a probe's stream-json transcript."""
import json, sys
d = sys.argv[1]
for l in open(d + "/transcript.jsonl", encoding="utf-8"):
    try: e = json.loads(l)
    except Exception: continue
    t = e.get("type")
    if t == "assistant":
        for c in e["message"]["content"]:
            if c["type"] == "text": print("ASSIST:", c["text"][:300].replace("\n", " | "))
            elif c["type"] == "tool_use": print("TOOL:", c["name"], json.dumps(c["input"])[:150])
    elif t == "user":
        m = e["message"]["content"]
        if isinstance(m, str): print("USER:", m[:400])
        else:
            for c in m:
                if c.get("type") == "text": print("USER-TEXT:", c["text"][:400].replace("\n", " | "))
    elif t == "system" and e.get("subtype") not in ("init", "thinking_tokens"):
        print("SYS:", json.dumps(e)[:500])
    elif t == "result":
        print("RESULT:", e.get("subtype"), "turns", e.get("num_turns"), "dur_ms", e.get("duration_ms"), "cost", e.get("total_cost_usd"))
    elif t not in ("rate_limit_event", "system"):
        print("OTHER:", t, json.dumps(e)[:300])
