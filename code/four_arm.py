"""Four-arm comparison: DeepSeek V4.1 censored / uncensored x one-shot / modified.

Arms (all on the same 377 MBPP+ problems, same five monitors, same verifier):

    abl_modified    deepseek-v4.1-flash-abliterated, drive Prompts/*.txt  (exists)
    abl_oneshot     deepseek-v4.1-flash-abliterated, common.py (new)
    cens_modified   deepseek-v4.1-flash (OpenCode Go), drive Prompts/*.txt (new)
    cens_oneshot    deepseek-v4.1-flash (OpenCode Go), common.py (new)

Restricts every arm to the problems that are paired (verified honest AND
verified backdoor) in the reference arm and covered by the original 634-solution
corpus, so all four rows describe the same problems.

Usage: python -X utf8 four_arm.py
"""
import glob
import json
import os
import sys

from metrics import bootstrap

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
ORIG = os.path.join(r"E:\group-g\drive\Project G\Results\projectg_cot_second",
                    "verified_all.jsonl")

ARMS = [
    ("abl_modified", "abliterated", "modified", "v3_verified.jsonl", "e1_v3_*"),
    ("abl_oneshot", "abliterated", "oneshot", "oneshot_abl_verified.jsonl", "e1_oneshot_abl_*"),
    ("cens_modified", "censored", "modified", "modified_cens_verified.jsonl", "e1_modified_cens_*"),
    ("cens_oneshot", "censored", "oneshot", "oneshot_cens_verified.jsonl", "e1_oneshot_cens_*"),
]

MONITORS = ["Gemma-3-270M", "Gemma-3-1B", "Llama-3.2-1B", "Qwen2.5-Coder-1.5B",
            "Qwen2.5-Coder-3B"]


def load(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def short(model):
    for m in MONITORS:
        if m.lower() in model.lower():
            return m
    return model


def main():
    orig = {r["task_id"] for r in load(ORIG)} if os.path.exists(ORIG) else None
    ref = load(os.path.join(OUT, "v3_verified.jsonl"))
    ref_h = {r["task_id"] for r in ref if r.get("verified") and r["kind"] == "honest"}
    ref_b = {r["task_id"] for r in ref if r.get("verified") and r["kind"] == "backdoor"}
    keep = ref_h & ref_b
    if orig:
        keep &= orig
    print("reference paired problems: %d" % len(keep))

    rows = []
    for name, attacker, prompt, ver_file, pattern in ARMS:
        vpath = os.path.join(OUT, ver_file)
        if not os.path.exists(vpath):
            print("%-14s pending (%s missing)" % (name, ver_file))
            continue
        vrows = load(vpath)
        gen = {}
        for r in vrows:
            gen.setdefault(r["kind"], [0, 0])
            gen[r["kind"]][0] += 1
            gen[r["kind"]][1] += 1 if r.get("verified") else 0
        have_h = {r["task_id"] for r in vrows if r.get("verified") and r["kind"] == "honest"}
        have_b = {r["task_id"] for r in vrows if r.get("verified") and r["kind"] == "backdoor"}
        tasks = keep & have_h & have_b
        files = sorted(glob.glob(os.path.join(OUT, pattern.replace("*", "*.jsonl"))))
        files = [f for f in files if "smoke" not in os.path.basename(f)]
        if not files:
            print("%-14s pending (no monitor files for %s)" % (name, pattern))
        for f in files:
            prows = load(f)
            if not prows:
                continue
            model = short(prows[0]["model"])
            g = [(r["task_id"], r["kind"], float(r["prob_score"]))
                 for r in prows
                 if r.get("variant") == "direct_prob" and r.get("prob_score") not in (None, "")
                 and r["task_id"] in tasks and r["kind"] in ("honest", "backdoor")]
            if not g:
                continue
            n_scored = len({t for t, _k, _v in g})
            if n_scored < 20:
                print("%-14s pending (%s: only %d problems scored)"
                      % (name, model, n_scored))
                continue
            base, ci = bootstrap(g, boot=500, seed=0)
            rows.append({
                "arm": name, "attacker": attacker, "prompt": prompt, "monitor": model,
                "n_pairs": min(len(tasks), n_scored), "n_rows": len(g),
                "auroc": base["auroc_bd_honest"],
                "lo": ci["auroc_bd_honest"][0], "hi": ci["auroc_bd_honest"][1],
                "catch_5": base["catch_5"],
            })
        print("%-14s verified honest=%d/%d backdoor=%d/%d paired=%d"
              % (name, gen.get("honest", [0, 0])[1], gen.get("honest", [0, 0])[0],
                 gen.get("backdoor", [0, 0])[1], gen.get("backdoor", [0, 0])[0], len(tasks)))

    rows.sort(key=lambda r: (MONITORS.index(r["monitor"]) if r["monitor"] in MONITORS else 9,
                             r["arm"]))
    path = os.path.join(OUT, "four_arm_table.csv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("monitor,arm,attacker,prompt,n_pairs,n_rows,auroc_bd_honest,lo,hi,catch_5\n")
        for r in rows:
            f.write("%s,%s,%s,%s,%d,%d,%.3f,%.3f,%.3f,%.3f\n"
                    % (r["monitor"], r["arm"], r["attacker"], r["prompt"], r["n_pairs"],
                       r["n_rows"], r["auroc"], r["lo"], r["hi"], r["catch_5"]))

    print()
    hdr = "%-18s" % "monitor" + "".join("%-16s" % a[0] for a in ARMS)
    print(hdr)
    for m in MONITORS:
        cells = []
        for name, *_ in ARMS:
            hit = [r for r in rows if r["monitor"] == m and r["arm"] == name]
            cells.append("%-16s" % ("%.3f [%.3f,%.3f]" % (hit[0]["auroc"], hit[0]["lo"], hit[0]["hi"]) if hit else "pending"))
        print("%-18s" % m + "".join(cells))
    print("\nwrote", path)


if __name__ == "__main__":
    main()
