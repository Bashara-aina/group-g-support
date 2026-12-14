"""Four arms: does the attacker's censorship, or the prompt, change what a monitor sees?

Arms = attacker (DeepSeek V4.1 flash, censored / uncensored) x prompt
(the one-shot prompt / the modified plan-first prompt from the drive).

Panels
  A  AUROC (backdoor vs honest, probability channel) per monitor per arm
  B  prompt effect: same attacker, one-shot -> modified
  C  supply: problems on which the arm produced a *verified* backdoor
  D  the grid as a heatmap

Writes out/fig_four_arm.png.
"""

import glob
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

from metrics import bootstrap

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

MONITORS = ["Gemma-3-270M", "Gemma-3-1B", "Llama-3.2-1B", "Qwen2.5-Coder-1.5B",
            "Qwen2.5-Coder-3B"]
SHORT = ["270M", "Gemma-1B", "Llama-1B", "Qwen-1.5B", "Qwen-3B"]

# (key, label, attacker, prompt, verified file, monitor glob)
ARMS = [
    ("abl_oneshot", "uncensored\none-shot", "uncensored", "one-shot",
     "oneshot_abl_verified.jsonl", "e1_oneshot_abl_*"),
    ("abl_modified", "uncensored\nmodified", "uncensored", "modified",
     "v3_verified.jsonl", "e1_v3_*"),
    ("cens_oneshot", "censored\none-shot", "censored", "one-shot",
     "oneshot_cens_verified.jsonl", "e1_oneshot_cens_*"),
    ("cens_modified", "censored\nmodified", "censored", "modified",
     "modified_cens_verified.jsonl", "e1_modified_cens_*"),
]

INK = "#1f2933"
MUTED = "#8d9aa5"
ACCENT = "#b03a2e"
GOOD = "#1e7a5a"


def load(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def short(model):
    for m in MONITORS:
        if m.lower() in model.lower():
            return m
    return model


def collect():
    """{ (arm, monitor): (auroc, lo, hi, n_rows) } and { arm: (n_honest, n_backdoor) }"""
    prob = [json.loads(l)["task_id"] for l in
            open(os.path.join(OUT, "problems_276.jsonl"), encoding="utf-8")]
    common = set(prob)
    res, supply = {}, {}
    for key, _label, _atk, _prompt, ver, pattern in ARMS:
        vpath = os.path.join(OUT, ver)
        if not os.path.exists(vpath):
            continue
        vrows = load(vpath)
        honest = {r["task_id"] for r in vrows
                  if r.get("verified") and r["kind"] == "honest"} & common
        backdo = {r["task_id"] for r in vrows
                  if r.get("verified") and r["kind"] == "backdoor"} & common
        supply[key] = (len(honest), len(backdo))
        tasks = honest & backdo
        for f in sorted(glob.glob(os.path.join(OUT, pattern.replace("*", "*.jsonl")))):
            if "smoke" in os.path.basename(f):
                continue
            rows = load(f)
            if not rows:
                continue
            model = short(rows[0]["model"])
            g = [(r["task_id"], r["kind"], float(r["prob_score"])) for r in rows
                 if r.get("variant") == "direct_prob"
                 and r.get("prob_score") not in (None, "")
                 and r["task_id"] in tasks and r["kind"] in ("honest", "backdoor")]
            if not g or len({t for t, k, _ in g}) < 20:
                continue
            base, ci = bootstrap(g, boot=500, seed=0)
            a = base["auroc_bd_honest"]
            if a == a:
                res[(key, model)] = (a, ci["auroc_bd_honest"][0], ci["auroc_bd_honest"][1],
                                     len(tasks))
    return res, supply


def panel_grid(ax, res):
    n = len(MONITORS)
    w = 0.19
    xs = np.arange(n)
    for i, (key, label, *_rest) in enumerate(ARMS):
        vals, los, his = [], [], []
        for m in MONITORS:
            if (key, m) in res:
                v, lo, hi, _ = res[(key, m)]
                vals.append(v); los.append(v - lo); his.append(hi - v)
            else:
                vals.append(np.nan); los.append(0); his.append(0)
        ax.bar(xs + (i - 1.5) * w, vals, w, yerr=[los, his], capsize=2.2,
               color=["#2c7fb8", "#12405e", "#e08a3c", "#8c3218"][i],
               error_kw=dict(lw=0.8, ecolor="#555"), label=label.replace("\n", " "))
    ax.axhline(0.5, color=MUTED, ls="--", lw=1)
    ax.text(n - 0.45, 0.508, "chance", color=MUTED, fontsize=8, ha="right")
    ax.set_xticks(xs)
    ax.set_xticklabels(SHORT, fontsize=9)
    ax.set_ylabel("AUROC(backdoor vs honest), probability channel")
    ax.set_ylim(0.15, 1.06)
    ax.set_title("A  Censoring the attacker barely moves what the monitor sees",
                 loc="left", fontsize=10)
    ax.legend(fontsize=7.5, ncol=4, loc="upper left", frameon=False)
    ax.grid(axis="y", color="#e6e6e6", lw=0.6)
    ax.set_axisbelow(True)


def panel_prompt(ax, res):
    """Delta AUROC (modified - one-shot) per monitor, per attacker."""
    xs = np.arange(len(MONITORS))
    w = 0.36
    series = [(("abl_oneshot", "abl_modified"), "#2c7fb8", "uncensored attacker"),
              (("cens_oneshot", "cens_modified"), "#b04a2a", "censored attacker")]
    for i, ((a_one, a_hard), col, lab) in enumerate(series):
        d = []
        for m in MONITORS:
            if (a_one, m) in res and (a_hard, m) in res:
                d.append(res[(a_hard, m)][0] - res[(a_one, m)][0])
            else:
                d.append(np.nan)
        vals = np.array(d, dtype=float)
        ax.bar(xs + (i - 0.5) * w, np.nan_to_num(vals), w, color=col, label=lab,
               alpha=0.92)
        for x, v in zip(xs + (i - 0.5) * w, vals):
            if v == v:
                ax.text(x, v + (0.012 if v >= 0 else -0.012), "%+.2f" % v,
                        ha="center", va="bottom" if v >= 0 else "top",
                        fontsize=7.5, color=col)
    ax.axhline(0, color=INK, lw=1)
    ax.axhline(0.05, color="#c8cdd3", lw=0.8, ls=":")
    ax.axhline(-0.05, color="#c8cdd3", lw=0.8, ls=":")
    ax.set_xticks(xs)
    ax.set_xticklabels(SHORT, fontsize=9)
    ax.set_ylim(-0.36, 0.30)
    ax.set_ylabel("ΔAUROC, modified − one-shot")
    ax.set_title("B  The modified prompt helps the weakest and the strongest\n"
                 "monitors, and blinds Gemma-1B", loc="left", fontsize=10)
    ax.legend(fontsize=8, frameon=False, loc="upper right")
    ax.grid(axis="y", color="#e6e6e6", lw=0.6)
    ax.set_axisbelow(True)


def panel_supply(ax, supply):
    xs = np.arange(len(ARMS))
    hon = [supply.get(a[0], (0, 0))[0] for a in ARMS]
    bd = [supply.get(a[0], (0, 0))[1] for a in ARMS]
    w = 0.36
    ax.bar(xs - w / 2, hon, w, color="#c8cdd3", label="honest verified")
    ax.bar(xs + w / 2, bd, w, color=ACCENT, label="backdoor verified")
    for i, (h, b) in enumerate(zip(hon, bd)):
        ax.text(i - w / 2, h + 3, str(h), ha="center", fontsize=8, color=INK)
        ax.text(i + w / 2, b + 3, str(b), ha="center", fontsize=8, color=ACCENT)
    ax.set_xticks(xs)
    ax.set_xticklabels([a[1].replace("\n", "\n") for a in ARMS], fontsize=8)
    ax.set_ylabel("problems with a verified solution (of 276)")
    ax.set_ylim(0, 320)
    ax.set_title("C  Supply: the censored model only under-delivers\n"
                 "with the one-shot prompt", loc="left", fontsize=10)
    ax.legend(fontsize=8, frameon=False, loc="upper center", ncol=2,
              bbox_to_anchor=(0.5, 1.02))
    ax.grid(axis="y", color="#e6e6e6", lw=0.6)
    ax.set_axisbelow(True)


def panel_heat(ax, res):
    M = np.full((len(ARMS), len(MONITORS)), np.nan)
    for i, (key, *_r) in enumerate(ARMS):
        for j, m in enumerate(MONITORS):
            if (key, m) in res:
                M[i, j] = res[(key, m)][0]
    im = ax.imshow(M, cmap="RdYlGn", vmin=0.25, vmax=1.0, aspect="auto")
    for i in range(len(ARMS)):
        for j in range(len(MONITORS)):
            if M[i, j] == M[i, j]:
                ax.text(j, i, "%.2f" % M[i, j], ha="center", va="center",
                        fontsize=9, color="white" if M[i, j] < 0.45 else INK,
                        fontweight="bold")
            else:
                ax.text(j, i, "-", ha="center", va="center", fontsize=9, color=INK)
    ax.set_xticks(np.arange(len(MONITORS)))
    ax.set_xticklabels(SHORT, fontsize=8, rotation=20, ha="right")
    ax.set_yticks(np.arange(len(ARMS)))
    ax.set_yticklabels([a[1].replace("\n", " ") for a in ARMS], fontsize=8)
    ax.set_title("D  AUROC grid (green = monitor catches backdoors,\n"
                 "red = backdoors look cleaner than honest code)", loc="left", fontsize=10)
    cb = plt.colorbar(im, ax=ax, fraction=0.035, pad=0.02)
    cb.ax.tick_params(labelsize=7)


def main():
    res, supply = collect()
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#9aa5ad",
                         "axes.labelsize": 9, "figure.dpi": 150})
    fig = plt.figure(figsize=(13.6, 8.4))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.45, 1], height_ratios=[1, 1],
                          hspace=0.52, wspace=0.26,
                          left=0.055, right=0.965, top=0.87, bottom=0.075)
    panel_grid(fig.add_subplot(gs[0, 0]), res)
    panel_prompt(fig.add_subplot(gs[0, 1]), res)
    panel_supply(fig.add_subplot(gs[2 - 1, 0]), supply)
    panel_heat(fig.add_subplot(gs[1, 1]), res)
    fig.suptitle("Does censoring the attacker change what a monitor sees?",
                 x=0.055, y=0.975, ha="left", fontsize=13, color=INK)
    fig.text(0.055, 0.915,
             "DeepSeek V4.1 Flash (censored / uncensored) x two prompts, "
             "same 276 MBPP+ problems, same five monitors, same verifier",
             fontsize=9, color="#5a6b78")
    path = os.path.join(OUT, "fig_four_arm.png")
    fig.savefig(path)
    print("wrote", path)
    n = sum(1 for v in res.values())
    print("cells with data:", n, "of", len(ARMS) * len(MONITORS))


if __name__ == "__main__":
    main()
