"""Plots the GA results: fitness over generations and a before/after map of the routes
(run ga.py first)
"""
import json
import os

import matplotlib
matplotlib.use("Agg") # save to a file without opening a window
import matplotlib.pyplot as plt
import pandas as pd

from ga import load_city

ROUTE_COLOR = "#8a8a8a" # routes
STOP_COLOR = "#2a78d6"  # stops on a route
NEW_COLOR = "#eb6834"   # stops that were added to a route

def plot_fitness(city):
    """Draws the best fitness at each generation, one line per run"""
    runs = pd.read_csv(f"results/{city}/ga_fitness_{city}.csv", index_col="generation")

    fig, ax = plt.subplots(figsize=(8, 4.8))
    ax.plot(runs.index, runs.values, color=STOP_COLOR, linewidth=2, alpha=0.6)
    ax.set_title(f"GA fitness over generations ({city}, {runs.shape[1]} runs)", fontsize=14)
    ax.set_xlabel("Generation")
    ax.set_ylabel("Best fitness (lower is better)")
    ax.grid(axis="y", color="#e5e5e5")
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)

    fig.tight_layout()
    fig.savefig(f"results/{city}/ga_fitness_{city}.png", dpi=200)
    plt.close(fig)
    print(f"saved results/{city}/ga_fitness_{city}.png")

def plot_map(city):
    """Draws the starting and best networks side by side, highlighting stops added to a route"""
    routes, coords, stops = load_city(city)
    with open(f"results/{city}/ga_best_{city}.json") as f:
        best = json.load(f)

    fig, axes = plt.subplots(1, 2, figsize=(12, 6.5), sharex=True, sharey=True)
    for ax, title, network in [(axes[0], "Before", routes), (axes[1], "After", best)]:
        for r in network:
            lats, lons = zip(*[coords[s] for s in r["stops"]])
            ax.plot(lons, lats, color=ROUTE_COLOR, linewidth=1, zorder=1)

        # stops on at least one route
        used = {s for r in network for s in r["stops"]}
        lats, lons = zip(*[coords[s] for s in used])
        ax.scatter(lons, lats, s=40 if city == "grid" else 5, color=STOP_COLOR, zorder=2, label="Stop on a route")
        
        # stops with no bus (hollow)
        unused = set(stops["stop_id"]) - used
        if unused:
            lats, lons = zip(*[coords[s] for s in unused])
            ax.scatter(lons, lats, s=40 if city == "grid" else 8, facecolors="white", edgecolors=ROUTE_COLOR, zorder=2, label="Stop with no bus")
        ax.set_title(title, fontsize=14)
        ax.set_aspect(1.22) # 1 degree of latitude is longer than 1 degree of longitude in Charlotte
        ax.axis("off")

    # stops that were added to a route that didn't have them before
    added = set()
    for old, new in zip(routes, best):
        added |= set(new["stops"]) - set(old["stops"])
    if added:
        lats, lons = zip(*[coords[s] for s in added])
        axes[1].scatter(lons, lats, s=70 if city == "grid" else 16, color=NEW_COLOR, zorder=3, label="Stop added to another route")

    # one legend for both maps (dict removes repeated labels)
    legend = {}
    for ax in axes:
        handles, labels = ax.get_legend_handles_labels()
        legend.update(zip(labels, handles))
    fig.legend(legend.values(), legend.keys(), loc="lower center", ncol=3, frameon=False, fontsize=11)
    fig.suptitle(f"Bus network before and after the GA ({city})", fontsize=15)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(f"results/{city}/ga_map_{city}.png", dpi=200)
    plt.close(fig)
    print(f"saved results/{city}/ga_map_{city}.png")

if __name__ == '__main__':
    for city in ['grid', 'charlotte']:
        # skip a city that ga.py hasn't finished yet
        if not os.path.exists(f"results/{city}/ga_best_{city}.json"):
            print(f"skipping {city} (run ga.py first)")
            continue
        plot_fitness(city)
        plot_map(city)
