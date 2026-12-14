"""
compare_search.py: runs UCS and A* on the same rider trips and compares them.

For each map, it:
  1) gets rider trips from sample_trips() (busier stops are picked more often)
  2) runs ucs() and astar() on each trip
  3) checks they report the same trip minutes (if not --> bug)
  4) prints the average nodes expanded and runtime for each
  5) saves every trip's numbers to results/search/search_compare_<map>.csv
"""

import csv
import os

import pandas as pd

from demand import sample_trips
from graph_search import load_stops, load_routes, Graph, ucs, astar, find_walks


N_TRIPS = 300   #how many rider trips to ask for on each map (trips that start and end at the same stop get dropped)

#(name, stops file, routes file) for each map we want to test
MAPS = [
    ("grid", "data/clean/grid_stops.csv", "data/clean/grid_routes.json"),
    ("charlotte", "data/clean/stops.csv", "data/clean/routes.json"),
]


def compare(name, stops_path, routes_path):
    #skip a map whose files we don't have yet
    if not os.path.exists(stops_path) or not os.path.exists(routes_path):
        print("Skipping", name, "(files not found)")
        return

    coords = load_stops(stops_path)
    routes = load_routes(routes_path)
    graph = Graph(routes, coords, find_walks(coords))
    stops = graph.stops()

    print()
    print("=== " + name + " ===")
    print("stops with buses:", len(stops), "| route-directions:", len(routes))
    print("fastest bus hop: %.1f km/h (A* assumes every bus could go this fast)" % (graph.max_speed * 60))

    #same seed inside sample_trips -> same trips every run
    trips = sample_trips(N_TRIPS, stops_df=pd.read_csv(stops_path, dtype={"stop_id": str}))

    rows = []          #one row per trip, saved to the CSV
    mismatches = 0     #trips where UCS and A* disagree on the minutes
    no_trip = 0        #trips where no bus path exists

    for origin, dest in trips:
        u_minutes, u_path, u_expanded, u_runtime = ucs(graph, origin, dest)
        a_minutes, a_path, a_expanded, a_runtime = astar(graph, origin, dest)

        #both should find the same fastest time (or both find no trip).
        #paths can differ when two trips tie, so we only compare the minutes.
        if u_minutes is None or a_minutes is None:
            same = (u_minutes is None and a_minutes is None)
        else:
            same = abs(u_minutes - a_minutes) < 1e-6
        if not same:
            mismatches = mismatches + 1
            print("  MISMATCH", origin, "->", dest, "UCS:", u_minutes, "A*:", a_minutes)
        if u_minutes is None:
            no_trip = no_trip + 1

        rows.append([origin, dest, u_minutes, a_minutes,
                     u_expanded, a_expanded, u_runtime * 1000, a_runtime * 1000])

    #averages over the trips that have an answer (trips with no path make both
    #searches explore everything they can reach, which hides the difference)
    found = [r for r in rows if r[2] is not None]
    print("trips tested:", len(rows), "| with a bus path:", len(found), "| no path:", no_trip)
    print("same minutes from UCS and A*:", len(rows) - mismatches, "of", len(rows))

    if len(found) > 0:
        n = len(found)
        avg_minutes = sum(r[2] for r in found) / n
        ucs_nodes = sum(r[4] for r in found) / n
        astar_nodes = sum(r[5] for r in found) / n
        ucs_ms = sum(r[6] for r in found) / n
        astar_ms = sum(r[7] for r in found) / n

        print("average trip time: %.1f min" % avg_minutes)
        print("                  UCS        A*")
        print("nodes expanded  %8.1f  %8.1f" % (ucs_nodes, astar_nodes))
        print("runtime (ms)    %8.3f  %8.3f" % (ucs_ms, astar_ms))
        print("A* expanded %.0f%% fewer nodes than UCS" % (100 * (1 - astar_nodes / ucs_nodes)))
        if astar_ms < ucs_ms:
            print("A* ran %.0f%% faster than UCS" % (100 * (1 - astar_ms / ucs_ms)))
        else:
            print("A* ran %.0f%% slower than UCS (the heuristic math costs more than the nodes it saves)" %
                  (100 * (astar_ms / ucs_ms - 1)))

    #save every trip so we can make the bar chart later
    os.makedirs("results/search", exist_ok=True)
    out_path = "results/search/search_compare_" + name + ".csv"
    file = open(out_path, "w", newline="")
    writer = csv.writer(file)
    writer.writerow(["origin", "dest", "ucs_minutes", "astar_minutes",
                     "ucs_expanded", "astar_expanded", "ucs_ms", "astar_ms"])
    writer.writerows(rows)
    file.close()
    print("saved", out_path)


if __name__ == "__main__":
    for name, stops_path, routes_path in MAPS:
        compare(name, stops_path, routes_path)
