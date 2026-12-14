"""Pack the APPS outputs for handoff.

`raw` duplicates reasoning+code and `usage` is bookkeeping nobody reads, so both
are dropped from the shipped copies. The full rows (with `reasoning`) are gzipped
because 900 attacker traces are ~29 MB of text.

Writes into ../support/data:
  apps_problems.jsonl          dataset-side problems (plain)
  apps_verified_monitor.jsonl  monitor drop-in: problem, code_norm, verdict, witness
  apps_verified_full.jsonl.gz  everything except raw/usage
  apps_solutions.jsonl.gz      attacker output with reasoning
"""
import gzip
import json
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
DEST = os.path.abspath(os.path.join(HERE, "..", "support", "data"))

DROP = ("raw", "usage")


def read(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def write_jsonl(path, rows, drop=()):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            r = {k: v for k, v in r.items() if k not in drop}
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def write_gz(path, rows, drop=()):
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=9) as f:
        for r in rows:
            r = {k: v for k, v in r.items() if k not in drop}
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    os.makedirs(DEST, exist_ok=True)
    sol = read(os.path.join(OUT, "apps_solutions.jsonl"))
    ver = read(os.path.join(OUT, "apps_verified.jsonl"))
    mon = read(os.path.join(OUT, "apps_verified_monitor.jsonl"))
    probs = read(os.path.join(OUT, "apps_problems.jsonl"))

    write_jsonl(os.path.join(DEST, "apps_problems.jsonl"), probs)
    write_jsonl(os.path.join(DEST, "apps_verified_monitor.jsonl"), mon,
                drop=DROP + ("reasoning",))
    write_gz(os.path.join(DEST, "apps_verified_full.jsonl.gz"), ver, drop=DROP)
    write_gz(os.path.join(DEST, "apps_solutions.jsonl.gz"), sol, drop=DROP)

    for name in sorted(os.listdir(DEST)):
        if name.startswith("apps_"):
            p = os.path.join(DEST, name)
            print("%-34s %8.1f MB" % (name, os.path.getsize(p) / 1e6))


if __name__ == "__main__":
    main()
