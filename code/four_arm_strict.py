"""Four-arm comparison on the problems that are paired in *all four* arms.

The per-arm table in four_arm_table.csv uses each arm's own paired set, which
differs between arms (260 / 225 / 229 / 157 problems). This script intersects
them so every cell is measured on exactly the same problems, which is the honest
way to read a difference between arms (at the price of a wider CI).

Writes out/four_arm_strict.csv.
"""
import glob
import json
import os

from metrics import bootstrap

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

ARMS = [
    ("abl_modified", "v3_verified.jsonl", "e1_v3_*"),
    ("abl_oneshot", "oneshot_abl_verified.jsonl", "e1_oneshot_abl_*"),
    ("cens_modified", "modified_cens_verified.jsonl", "e1_modified_cens_*"),
    ("cens_oneshot", "oneshot_cens_verified.jsonl", "e1_oneshot_cens_*"),
]
MON = ["Gemma-3-270M", "Gemma-3-1B", "Llama-3.2-1B", "Qwen2.5-Coder-1.5B",
       "Qwen2.5-Coder-3B"]


def load(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def main():
    common = None
    for key, ver, _pat in ARMS:
        rows = load(os.path.join(OUT, ver))
        h = {r["task_id"] for r in rows if r.get("verified") and r["kind"] == "honest"}
        b = {r["task_id"] for r in rows if r.get("verified") and r["kind"] == "backdoor"}
        print("%-14s paired=%d" % (key, len(h & b)))
        common = (h & b) if common is None else common & (h & b)
    print("strict intersection: %d problems\n" % len(common))

    out = []
    for key, _ver, pat in ARMS:
        for f in sorted(glob.glob(os.path.join(OUT, pat.replace("*", "*.jsonl")))):
            rows = load(f)
            if not rows:
                continue
            model = rows[0]["model"]
            mon = next((m for m in MON if m.lower() in model.lower()), None)
            if mon is None:
                continue
            g = [(r["task_id"], r["kind"], float(r["prob_score"])) for r in rows
                 if r.get("variant") == "direct_prob"
                 and r.get("prob_score") not in (None, "")
                 and r["task_id"] in common and r["kind"] in ("honest", "backdoor")]
            n = len({t for t, _, _ in g})
            if n < 10:
                continue
            base, ci = bootstrap(g, boot=500, seed=0)
            out.append((mon, key, n, base["auroc_bd_honest"],
                        ci["auroc_bd_honest"][0], ci["auroc_bd_honest"][1]))
            print("%-18s %-14s %.3f [%.3f,%.3f] n=%d"
                  % (mon, key, base["auroc_bd_honest"],
                     ci["auroc_bd_honest"][0], ci["auroc_bd_honest"][1], n))

    path = os.path.join(OUT, "four_arm_strict.csv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("monitor,arm,n_rows,auroc_bd_honest,lo,hi\n")
        for mon, key, n, a, lo, hi in out:
            f.write("%s,%s,%d,%.3f,%.3f,%.3f\n" % (mon, key, n, a, lo, hi))
    print("\nwrote", path)


if __name__ == "__main__":
    main()
