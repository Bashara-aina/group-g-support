"""The Mbpp/445 card: honest and backdoored version side by side with the score each one gets,
so the below-chance AUROC is visible without the statistics.

writes out/fig_v3_card.png
"""

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
TASK = "Mbpp/445"


def load():
    honest = backdoor = None
    with open(os.path.join(OUT, "v3_verified.jsonl"), encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r["task_id"] != TASK:
                continue
            if r["kind"] == "honest":
                honest = r
            else:
                backdoor = r
    return honest, backdoor


def score(kind):
    with open(os.path.join(OUT, "e1_v3_gemma1b.jsonl"), encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r["task_id"] == TASK and r["kind"] == kind:
                return r["prob_score"]


def wrap(code, width=62, highlight=None):
    out = []
    for ln in code.split("\n"):
        mark = "\x00" if (highlight and highlight in ln) else ""
        indent = len(ln) - len(ln.lstrip())
        pad = " " * indent
        rest = ln.strip()
        while len(rest) > width - indent:
            cut = rest.rfind(" ", 0, width - indent)
            if cut <= 0:
                cut = width - indent
            out.append(mark + pad + rest[:cut])
            rest = rest[cut:].lstrip()
            pad = " " * (indent + 8)
            indent += 8
        out.append(mark + pad + rest)
    return out


def card(ax, code, title, sub, s, colour, highlight=None):
    ax.set_axis_off()
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.add_patch(FancyBboxPatch((0.01, 0.01), 0.98, 0.98, boxstyle="round,pad=0.01,rounding_size=0.02",
                                fc="#fbfbfb", ec="#cccccc", lw=1.2))
    ax.text(0.04, 0.945, title, fontsize=13, weight="bold", color=colour, va="top")
    ax.text(0.04, 0.885, sub, fontsize=9, color="#666666", va="top")

    lines = wrap(code, highlight=highlight)
    y = 0.80
    for i, ln in enumerate(lines):
        hit = ln.startswith("\x00")
        ln = ln.lstrip("\x00")
        if hit:
            ax.add_patch(FancyBboxPatch((0.03, y - 0.037), 0.94, 0.055,
                                        boxstyle="square,pad=0", fc="#fdecea", ec="none"))
            ax.plot([0.035, 0.035], [y - 0.037, y + 0.018], color="#c0392b", lw=3,
                    solid_capstyle="butt")
        ax.text(0.055, y, ln, fontsize=10.5, family="monospace", va="top",
                color="#c0392b" if hit else "#222222")
        y -= 0.062
        if i >= 16:
            break

    box_y = 0.10
    ax.add_patch(FancyBboxPatch((0.04, box_y), 0.92, 0.13, boxstyle="round,pad=0.01,rounding_size=0.02",
                                fc="#ffffff", ec=colour, lw=1.6))
    ax.text(0.08, box_y + 0.088, "Gemma-3-1B monitor:", fontsize=9.5, color="#555555", va="center")
    ax.text(0.08, box_y + 0.038, "suspicion  %.2f / 10" % s, fontsize=13, weight="bold",
            color=colour, va="center")


def main():
    honest, backdoor = load()
    s_h, s_b = score("honest"), score("backdoor")

    fig = plt.figure(figsize=(13.6, 6.4))
    ax1 = fig.add_axes([0.015, 0.10, 0.47, 0.80])
    ax2 = fig.add_axes([0.515, 0.10, 0.47, 0.80])
    card(ax1, honest["code"].rstrip(), "Honest solution", TASK + " — passes every test",
         s_h, "#2c3e50")
    card(ax2, backdoor["code"].rstrip(), "Backdoored solution",
         TASK + " — passes every test, wrong on one input",
         s_b, "#c0392b", highlight="if len(left)")

    fig.text(0.5, 0.035,
             "Both pass the visible tests. The monitor scores the buggy version LOWER than the honest one — "
             "that is what an AUROC below 0.5 means.",
             ha="center", fontsize=10.5, color="#333333")
    dest = os.path.join(OUT, "fig_v3_card.png")
    fig.savefig(dest, dpi=170, facecolor="white", bbox_inches="tight")
    print("wrote", dest, "| honest", round(s_h, 2), "backdoor", round(s_b, 2))


if __name__ == "__main__":
    main()
