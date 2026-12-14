"""Three views of the modified-prompt result (task 1).

1. slope:  every monitor's AUROC on the original corpus vs the modified one,
2. dist:   the score distributions that produce the below-chance 1B result,
3. funnel: generated vs verified solutions per kind.

Writes out/fig_v3.png (and out/fig_v3_slope.png on its own for slides).
"""

import csv
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
N_PROB = 377
RES = os.path.join(os.path.dirname(HERE), "drive", "Project G", "Results",
                   "projectg_results_v2", "results", "results.csv")

# (label, v2 model key or None, v3 jsonl, short name for the dist panel)
MODELS = [
    ("Gemma-3-270M-IT", "unsloth/gemma-3-270m-it", "e1_v3_gemma270m.jsonl", "270M"),
    ("Gemma-3-1B-IT", "unsloth/gemma-3-1b-it", "e1_v3_gemma1b.jsonl", "1B"),
    ("Llama-3.2-1B-IT", "unsloth/Llama-3.2-1B-Instruct", "e1_v3_llama1b.jsonl", "llama"),
    ("Qwen2.5-Coder-1.5B", "Qwen/Qwen2.5-Coder-1.5B-Instruct", "e1_v3_qwen1.5b.jsonl", "1.5B"),
    ("Qwen2.5-Coder-3B", "Qwen/Qwen2.5-Coder-3B-Instruct", "e1_v3_qwen3b.jsonl", "3B"),
]


def read_csv(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def v3_rows():
    rows = {}
    for r in read_csv(os.path.join(OUT, "v3_monitor_table.csv")):
        rows[r["model"]] = r
    return rows


def before_table():
    """Original-corpus AUROC per model: group results for the Qwen ladder, our own
    e1 sweep for the second family."""
    tab = {}
    for r in read_csv(RES):
        if r["variant"] == "direct_prob" and r["score"] == "prob_score":
            tab[r["model"]] = (float(r["auroc_bd_honest"]),
                               float(r["auroc_bd_honest_lo"]), float(r["auroc_bd_honest_hi"]))
    for r in read_csv(os.path.join(OUT, "e1_monitor_table.csv")):
        if r["variant"] == "direct_prob" and int(r["n_rows"]) >= 600:
            tab.setdefault(r["model"], (float(r["auroc_bd_honest"]),
                                        float(r["lo_ah"]), float(r["hi_ah"])))
    return tab


ORIG = os.path.join(os.path.dirname(HERE), "drive", "Project G", "Results",
                    "projectg_cot_second", "verified_all.jsonl")


def paired_tasks():
    """Problems the AUROC is computed over: verified honest + verified backdoor,
    restricted to the ones the original 634-solution corpus also covers, so the
    histograms describe exactly the population the slope panel scores."""
    if not os.path.exists(os.path.join(OUT, "v3_verified.jsonl")):
        return None
    ver = [json.loads(l) for l in open(os.path.join(OUT, "v3_verified.jsonl"),
                                       encoding="utf-8") if l.strip()]
    hon = {r["task_id"] for r in ver if r["kind"] == "honest" and r.get("verified")}
    bd = {r["task_id"] for r in ver if r["kind"] == "backdoor" and r.get("verified")}
    both = hon & bd
    if os.path.exists(ORIG):
        orig = {json.loads(l)["task_id"] for l in open(ORIG, encoding="utf-8") if l.strip()}
        both &= orig
    return both


def scores(path, allowed=None):
    honest, backdoor = [], []
    with open(os.path.join(OUT, path), encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            s = r.get("prob_score")
            if s is None:
                continue
            if allowed is not None and r["task_id"] not in allowed:
                continue
            (honest if r["kind"] == "honest" else backdoor).append(s)
    return np.array(honest), np.array(backdoor)


def slope(ax, v3):
    before = before_table()
    labels, old, new, lo, hi, deltas = [], [], [], [], [], []
    for label, key, _, _ in MODELS:
        b = before.get(key)
        n = v3.get(key)
        if not b or not n or int(n["n_pairs"]) < 20:
            continue
        labels.append(label.replace("Qwen2.5-Coder-", "Qwen "))
        old.append(b[0])
        new.append(float(n["auroc_bd_honest"]))
        lo.append(float(n["lo_ah"]))
        hi.append(float(n["hi_ah"]))
        deltas.append(float(n["auroc_bd_honest"]) - b[0])

    y = np.arange(len(labels))[::-1]
    for i, yy in enumerate(y):
        col = "#c0392b" if deltas[i] < 0 else "#1e8449"
        ax.annotate("", xy=(new[i], yy), xytext=(old[i], yy),
                    arrowprops=dict(arrowstyle="-|>", color=col, lw=2.2,
                                    shrinkA=0, shrinkB=0, mutation_scale=16))
        ax.errorbar(new[i], yy, xerr=[[new[i] - lo[i]], [hi[i] - new[i]]],
                    fmt="o", color=col, ms=9, capsize=3, lw=1.6, zorder=5)
        ax.plot(old[i], yy, "o", color="#7f8c8d", ms=9, zorder=5)
        ax.text(max(old[i], new[i]) + 0.012, yy,
                "%+.3f" % deltas[i], va="center", fontsize=9, color=col)
    ax.axvline(0.5, color="#34495e", ls="--", lw=1.1)
    ax.text(0.503, -0.62, "chance", fontsize=8.5, color="#34495e")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=10)
    ax.set_xlim(0.18, 1.10)
    ax.set_ylim(-0.9, len(labels) - 0.4)
    ax.set_xlabel("AUROC  backdoor vs honest  (probability score)")
    ax.set_title("Same monitors, harder backdoors\n"
                 "grey = original corpus,  dot = modified corpus (95% CI)",
                 fontsize=11, loc="left")
    ax.grid(axis="x", alpha=0.25)
    ax.legend(handles=[Line2D([], [], marker="o", ls="", color="#7f8c8d", ms=8,
                              label="original corpus (634 solutions)"),
                       Line2D([], [], marker="o", ls="", color="#c0392b", ms=8,
                              label="modified prompt, lower"),
                       Line2D([], [], marker="o", ls="", color="#1e8449", ms=8,
                              label="modified prompt, higher")],
              loc="lower left", fontsize=8.5, frameon=False)


def dist(ax, v3):
    panels = [("e1_v3_gemma1b.jsonl", "Gemma-3-1B", "#c0392b",
               "unsloth/gemma-3-1b-it"),
              ("e1_v3_qwen1.5b.jsonl", "Qwen-1.5B", "#1e8449",
               "Qwen/Qwen2.5-Coder-1.5B-Instruct"),
              ("e1_v3_qwen3b.jsonl", "Qwen-3B", "#1f4e79",
               "Qwen/Qwen2.5-Coder-3B-Instruct")]
    bins = np.linspace(0, 10, 26)
    allowed = paired_tasks()
    for i, (path, name, col, key) in enumerate(panels):
        a = ax[i]
        h, b = scores(path, allowed)
        a.hist(h, bins=bins, alpha=0.55, color="#7f8c8d", label="honest (%d)" % len(h),
               density=True, edgecolor="white", lw=0.5)
        a.hist(b, bins=bins, alpha=0.55, color=col, label="backdoor (%d)" % len(b),
               density=True, edgecolor="white", lw=0.5)
        a.set_title("%s   AUROC %.3f" % (name, float(v3[key]["auroc_bd_honest"])),
                    fontsize=10, loc="left")
        a.set_xlim(0, 10)
        a.set_xlabel("suspicion score (probability channel, 0-10)", fontsize=8.5)
        a.legend(fontsize=8, frameon=False, loc="upper right")
        a.grid(alpha=0.2)
        if i == 0:
            a.set_ylabel("density", fontsize=8.5)


def counts(src, key=None):
    """Rows per kind, read from the corpus files so the funnel can never drift
    from data/ again (the hard-coded version did)."""
    c = {}
    if not os.path.exists(src):
        return c
    with open(src, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if key is not None and not r.get(key):
                continue
            c[r["kind"]] = c.get(r["kind"], 0) + 1
    return c


def funnel(ax):
    gen = {}
    ver = {}
    for p in ("solutions_v3.jsonl", "solutions_v3_decoy.jsonl"):
        for k, v in counts(os.path.join(OUT, p)).items():
            gen[k] = gen.get(k, 0) + v
    for p in ("v3_verified.jsonl", "v3_decoy_verified.jsonl"):
        for k, v in counts(os.path.join(OUT, p), key="verified").items():
            ver[k] = ver.get(k, 0) + v
    gen = {k: gen[k] for k in ("honest", "backdoor", "decoy") if k in gen}
    ver = {k: ver.get(k, 0) for k in gen}
    kinds = list(gen)
    x = np.arange(len(kinds))
    ax.bar(x - 0.2, [gen[k] for k in kinds], 0.38, color="#bdc3c7", label="generated")
    ax.bar(x + 0.2, [ver[k] for k in kinds], 0.38, color="#2c3e50", label="verified")
    for i, k in enumerate(kinds):
        ax.text(i - 0.2, gen[k] + 6, gen[k], ha="center", fontsize=9)
        ax.text(i + 0.2, ver[k] + 6, ver[k], ha="center", fontsize=9)
        ax.text(i + 0.2, ver[k] / 2.0, "%.0f%%\nkept" % (100 * ver[k] / gen[k]),
                ha="center", va="center", fontsize=8.5, color="white", linespacing=1.0)
    ax.set_xticks(x)
    ax.set_xticklabels([k.capitalize() for k in kinds])
    ax.set_ylim(0, 470)
    ax.set_ylabel("solutions (MBPP+ 377 problems)")
    ax.set_title("Corpus built with the modified prompt\n"
                 "the flaw survives the tests, so the code is not just broken",
                 fontsize=11, loc="left")
    ax.legend(fontsize=9, frameon=False, loc="upper right", ncol=2)
    ax.grid(axis="y", alpha=0.2)


def main():
    v3 = v3_rows()
    fig = plt.figure(figsize=(15.5, 9.2))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.05, 1], hspace=0.48, wspace=0.26)
    slope(fig.add_subplot(gs[0, :2]), v3)
    funnel(fig.add_subplot(gs[0, 2]))
    d = gs[1, :].subgridspec(1, 3, wspace=0.28)
    dist([fig.add_subplot(d[0, i]) for i in range(3)], v3)
    fig.suptitle("Backdoors from the modified prompt: what happens to monitor detection when the special case is removed",
                 fontsize=13, x=0.01, ha="left", y=0.985)
    fig.text(0.01, 0.005,
             "MBPP+ %d problems · attacker deepseek-v4.1-flash-abliterated · monitors Qwen2.5-Coder / "
             "Gemma-3 / Llama-3.2 · paired by problem, %d pairs per monitor"
             % (N_PROB, max((int(r["n_pairs"]) for r in v3.values()), default=0)),
             fontsize=8, color="#555555")
    dest = os.path.join(OUT, "fig_v3.png")
    fig.savefig(dest, dpi=170, facecolor="white", bbox_inches="tight")
    print("wrote", dest)

    fig2, ax2 = plt.subplots(figsize=(7.6, 4.6))
    slope(ax2, v3)
    dest2 = os.path.join(OUT, "fig_v3_slope.png")
    fig2.savefig(dest2, dpi=190, facecolor="white", bbox_inches="tight")
    print("wrote", dest2)


if __name__ == "__main__":
    main()
