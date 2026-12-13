"""
evaluate.py: scores a bus network, so we can compare networks (and so the GA can pick the better ones).

A network is a list of routes in the same format as routes.json.
"""

import math
import time

import pandas as pd

from demand import sample_trips
from graph_search import load_stops, load_routes, Graph, ucs, find_walks


TIME_LIMIT = 60.0   #a rider counts as "served" if their trip takes this many minutes or less
HEADWAY = 30.0      #we assume a bus comes every 30 minutes on every route (the typical gap in the CATS schedule)


def buses_needed(network):
    #a bus has to drive the whole round trip before it can start again, so a route needs
    #round trip minutes / headway buses, rounded up. e.g. a 70 min round trip with a bus every 30 min needs 3 buses.
    directions = {}   #route_id --> list of minutes, one for each direction of that route
    for route in network:
        route_id = route["route_id"]
        if route_id not in directions:
            directions[route_id] = []
        directions[route_id].append(sum(route["segment_minutes"]))

    total = 0
    for route_id in directions:
        minutes = directions[route_id]
        round_trip = sum(minutes)
        if len(minutes) == 1:   #one-way route: the bus still has to drive back, so count it twice
            round_trip = round_trip * 2
        total = total + max(1, math.ceil(round_trip / HEADWAY))
    return total


def evaluate(network, trips, coords, walks=None):
    """
    Runs every trip through the network and returns a dictionary with:
      avg_minutes: average trip time of the trips that have a bus path (None if there are none)
      served:      how many trips take TIME_LIMIT minutes or less
      no_path:     how many trips can't be made by bus at all
      total:       how many trips we tried
      buses:       how many buses the network needs
    coords is the dictionary from load_stops(), and walks is the one from find_walks().
    """
    graph = Graph(network, coords, walks)
    times = []
    served = 0

    for origin, dest in trips:
        #UCS and A* give the same minutes, and UCS ran faster in our comparison, so we use UCS here
        minutes, path, expanded, runtime = ucs(graph, origin, dest)
        if minutes is None:
            continue
        times.append(minutes)
        if minutes <= TIME_LIMIT:
            served = served + 1

    avg_minutes = None
    if len(times) > 0:
        avg_minutes = sum(times) / len(times)

    return {
        "avg_minutes": avg_minutes,
        "served": served,
        "no_path": len(trips) - len(times),
        "total": len(trips),
        "buses": buses_needed(network),
    }


if __name__ == "__main__":
    #score the grid city and the current CATS network (this is the baseline the GA has to beat)
    maps = [
        ("grid", "data/clean/grid_stops.csv", "data/clean/grid_routes.json"),
        ("current CATS network", "data/clean/stops.csv", "data/clean/routes.json"),
    ]
    for name, stops_path, routes_path in maps:
        coords = load_stops(stops_path)
        network = load_routes(routes_path)
        trips = sample_trips(300, stops_df=pd.read_csv(stops_path, dtype={"stop_id": str}))

        walks = find_walks(coords)

        start_time = time.perf_counter()
        score = evaluate(network, trips, coords, walks)
        seconds = time.perf_counter() - start_time

        print()
        print("=== " + name + " ===")
        print("average trip time: %.1f min" % score["avg_minutes"])
        print("served within %d min: %d of %d" % (TIME_LIMIT, score["served"], score["total"]))
        print("no bus path: %d of %d" % (score["no_path"], score["total"]))
        print("buses needed:", score["buses"])
        print("time to score: %.2f seconds" % seconds)
