"""Keep one row per (task_id, kind) in the APPS outputs.

The generator was restarted twice in quick succession, so a few keys are
present twice. Keeping the last copy keeps the newest generation.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def dedupe(name):
    p = os.path.join(HERE, "out", name)
    if not os.path.exists(p):
        return
    seen = {}
    order = []
    n = 0
    with open(p, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            n += 1
            r = json.loads(line)
            k = (r["task_id"], r["kind"])
            if k not in seen:
                order.append(k)
            seen[k] = line if line.endswith("\n") else line + "\n"
    with open(p, "w", encoding="utf-8") as f:
        for k in order:
            f.write(seen[k])
    print("%s: %d rows -> %d keys" % (name, n, len(seen)))


if __name__ == "__main__":
    for name in sys.argv[1:] or ["apps_solutions.jsonl", "apps_verified.jsonl"]:
        dedupe(name)
