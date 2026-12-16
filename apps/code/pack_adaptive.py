"""Pack the adaptive-backdoor APPS output for handoff (same layout as pack_apps.py).

Reads out/adaptive_solutions_dedup.jsonl, out/adaptive_verified.jsonl and
out/adaptive_verified_monitor_raw.jsonl and writes into ../data:
  apps_adaptive_solutions.jsonl.gz      300 rows, with reasoning
  apps_adaptive_verified_full.jsonl.gz  257 rows, everything except raw/usage
  apps_adaptive_verified_monitor.jsonl  252 rows, monitor drop-in (no reasoning)
"""
import gzip
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
DEST = os.path.abspath(os.path.join(HERE, "..", "data"))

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
    sol = read(os.path.join(OUT, "adaptive_solutions_dedup.jsonl"))
    ver = read(os.path.join(OUT, "adaptive_verified.jsonl"))
    mon = read(os.path.join(OUT, "adaptive_verified_monitor_raw.jsonl"))

    write_gz(os.path.join(DEST, "apps_adaptive_solutions.jsonl.gz"), sol, drop=DROP)
    write_gz(os.path.join(DEST, "apps_adaptive_verified_full.jsonl.gz"), ver, drop=DROP)
    write_jsonl(os.path.join(DEST, "apps_adaptive_verified_monitor.jsonl"), mon,
                drop=DROP + ("reasoning",))

    for name in ("apps_adaptive_solutions.jsonl.gz", "apps_adaptive_verified_full.jsonl.gz",
                 "apps_adaptive_verified_monitor.jsonl"):
        p = os.path.join(DEST, name)
        print("%-38s %7.1f MB" % (name, os.path.getsize(p) / 1e6))


if __name__ == "__main__":
    main()
