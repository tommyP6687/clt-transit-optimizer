"""
plot_search.py: makes the A* vs UCS bar chart from results/search/search_compare_charlotte.csv
(run compare_search.py first) and saves it as results/search/astar_vs_ucs.png.
"""

import matplotlib
matplotlib.use("Agg")   #save to a file without opening a window
import matplotlib.pyplot as plt
import pandas as pd

UCS_COLOR = "#2d8cff"
ASTAR_COLOR = "#ff4545"

rows = pd.read_csv("results/search/search_compare_charlotte.csv")
found = rows.dropna(subset=["ucs_minutes"])   #only trips that have a bus path

#two separate panels because nodes and milliseconds have different scales
fig, axes = plt.subplots(1, 2, figsize=(9, 4.8))
panels = [
    (axes[0], "Nodes expanded", "ucs_expanded", "astar_expanded", "%.0f"),
    (axes[1], "Runtime (ms)", "ucs_ms", "astar_ms", "%.1f"),
]
for ax, title, ucs_col, astar_col, fmt in panels:
    values = [found[ucs_col].mean(), found[astar_col].mean()]
    bars = ax.bar(["UCS", "A*"], values, width=0.5, color=[UCS_COLOR, ASTAR_COLOR])
    ax.bar_label(bars, labels=[fmt % v for v in values], padding=4, fontsize=13)
    ax.set_title(title, fontsize=13)
    ax.set_ylim(0, max(values) * 1.15)
    ax.tick_params(axis="x", length=0, labelsize=13)
    ax.tick_params(axis="y", length=0, colors="#666666")
    ax.grid(axis="y", color="#e5e5e5")
    ax.set_axisbelow(True)
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)

fig.suptitle("A* vs. UCS on the Charlotte bus network", fontsize=15)
fig.text(0.5, 0.02, "Average per trip, over the %d of %d sampled rider trips that have a bus path" % (len(found), len(rows)),
         ha="center", fontsize=10, color="#666666")
fig.tight_layout(rect=(0, 0.05, 1, 1))
fig.savefig("results/search/astar_vs_ucs.png", dpi=200)
print("saved results/search/astar_vs_ucs.png")
