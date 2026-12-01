"""Figure: throughput over time in the trap test, original BFTBrain vs. with probing.

Usage: .venv/bin/python scripts/plot_trap.py [out.png]
Reads replica 0's EPISODE REPORT lines; time-weighted throughput per 30 s bucket.
"""
import glob
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RUNS = [  # (run folder, label, color: categorical slots 1-2 of the reference palette)
    ("results/phase3-trap-quadratic-long", "Original BFTBrain", "#eb6834"),
    ("results/phase3-trap-probe", "With probing (ours)", "#2a78d6"),
]
ATTACK = (180, 1080)  # seconds, from the attacker's own log
BUCKET = 30.0
out = sys.argv[1] if len(sys.argv) > 1 else "paper/figures/trap-timeline.png"

pattern = re.compile(r"throughput = ([\d.]+)req/s , episode time = ([\d.]+)s, overall time = ([\d.]+)s")


def series(run):
    eps = []
    for path in glob.glob(f"{run}/logs/*u0.log"):
        for line in open(path):
            m = pattern.search(line)
            if m:
                tput, dur, total = map(float, m.groups())
                eps.append((total - dur, tput, dur))
    xs, ys = [], []
    t, end = 0.0, max(e[0] for e in eps)
    while t < end:
        w = [e for e in eps if t <= e[0] < t + BUCKET]
        if w:
            xs.append((t + BUCKET / 2) / 60)
            ys.append(sum(e[1] * e[2] for e in w) / sum(e[2] for e in w) / 1000)
        t += BUCKET
    return xs, ys


plt.rcParams.update({"font.size": 8, "font.family": "sans-serif"})
fig, ax = plt.subplots(figsize=(3.4, 2.0), dpi=300)
ax.axvspan(ATTACK[0] / 60, ATTACK[1] / 60, color="#e8e6df", lw=0, zorder=0)
ax.text((ATTACK[0] + ATTACK[1]) / 120, 21.2, "attack on", ha="center", va="top", color="#5f5e5a", fontsize=7)
for run, label, color in RUNS:
    xs, ys = series(run)
    ax.plot(xs, ys, color=color, lw=1.4, label=label, zorder=3)

# direct labels after the attack (where the two lines separate)
ax.text(31.5, 5.6, "original: stays on Prime", color="#3d3c38", fontsize=7, ha="right", va="bottom")
ax.text(31.5, 19.0, "probing: back on Zyzzyva", color="#3d3c38", fontsize=7, ha="right", va="bottom")
ax.annotate("first probe after\nthe attack (+209 s)", xy=(1289 / 60, 15.5), xytext=(23.6, 9.5),
            fontsize=6.5, color="#5f5e5a", arrowprops=dict(arrowstyle="-", color="#9c9a92", lw=0.6))

ax.set_xlim(0, 33.5)
ax.set_ylim(0, 22)
ax.set_xlabel("time (min)")
ax.set_ylabel("throughput (k req/s)")
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color("#9c9a92")
ax.tick_params(colors="#5f5e5a", length=2)
ax.grid(axis="y", color="#e8e6df", lw=0.5, zorder=1)
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False, fontsize=7, handlelength=1.5)
fig.tight_layout(pad=0.3)
import os
os.makedirs(os.path.dirname(out), exist_ok=True)
fig.savefig(out)
print("wrote", out)
