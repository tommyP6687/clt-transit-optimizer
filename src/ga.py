"""Executes a genetic algorithm to evolve a bus network that serves more riders without needing more buses
(to test other settings, change the values below)
"""
import csv
import json
import os
import random
import sys
import time
from multiprocessing import Pool

import pandas as pd

from demand import sample_trips
from evaluate import TIME_LIMIT, buses_needed
from graph_search import Graph, load_stops, load_routes, find_walks, ucs
from network import Network

# set constants (population size, # of generations, # of survivors at each generation, and mutation/crossover rates)
POP_SIZE = 100
GEN = 50
SURVIVORS = 20
EXTERNAL = 10 # fresh random networks added every generation (promote diversity)
MUTATION_RATE = 0.5

# total rider trips, and how many of them are train trips (the rest are test trips)
N_TRIPS = 1000
N_TRAIN = 600

# independent runs for each city (fewer for Charlotte since each run takes hours)
RUNS = {"grid": 5, "charlotte": 2}

# how much average trip time counts compared to riders served
TIME_WEIGHT = 0.2

# penalty for longer (zigzagging) routes
PEN = 0.1

# penalty for each bus over what the starting network needs
BUS_PEN = 0.05

# Charlotte: evolve this many of the busiest routes (62 = the whole city)
CHARLOTTE_ROUTES = 62

# # of cores used to score networks (1 = no parallel scoring)
CORES = 4
pool = None

def load_city(city):
    """Loads the starting network, stop locations, and stops table for the grid city or Charlotte"""
    prefix = "grid_" if city == "grid" else ""
    coords = load_stops(f"data/clean/{prefix}stops.csv")
    routes = load_routes(f"data/clean/{prefix}routes.json")
    stops = pd.read_csv(f"data/clean/{prefix}stops.csv", dtype={"stop_id": str})
    
    if city == "charlotte":
        # add up the riders at each route's stops and keep the busiest routes
        riders = dict(zip(stops["stop_id"], stops["Avg_Board"] + stops["Avg_Alight"]))
        totals = {}
        for r in routes:
            totals[r["route_id"]] = totals.get(r["route_id"], 0) + sum(riders[s] for s in r["stops"])
        busiest = sorted(totals, key=totals.get, reverse=True)[:CHARLOTTE_ROUTES]
        routes = [r for r in routes if r["route_id"] in busiest]
        
        # only use stops on those routes
        used = {s for r in routes for s in r["stops"]}
        stops = stops[stops["stop_id"].isin(used)]
    
    return routes, coords, stops

def trip_minutes(network, trips, coords, walks):
    """Finds the minutes of every trip with UCS (None if there's no bus path)"""
    graph = Graph(network, coords, walks)
    return [ucs(graph, o, d)[0] for o, d in trips]

def all_minutes(network, trips, coords, walks):
    """Same as trip_minutes, but splits the trips between cores so it's faster"""
    if pool is None:
        return trip_minutes(network, trips, coords, walks)
    size = -(-len(trips) // CORES) # rounds up
    parts = pool.starmap(trip_minutes, [(network, trips[i:i + size], coords, walks) for i in range(0, len(trips), size)])
    return [m for part in parts for m in part]

def count_served(minutes):
    """# of trips within the time limit"""
    return sum(m is not None and m <= TIME_LIMIT for m in minutes)

def average(minutes):
    """Average trip time, skipping trips with no bus path (None if no trip is possible)"""
    times = [m for m in minutes if m is not None]
    return sum(times) / len(times) if times else None

def compare(name, before, after):
    """Prints how the starting and best networks do on the same trips"""
    # average trip time only uses trips that are possible in both networks
    both = [(a, b) for a, b in zip(before, after) if a is not None and b is not None]
    print(f"{name} riders served: {count_served(before)} -> {count_served(after)} of {len(after)}")
    print(f"{name} trips with no bus path: {before.count(None)} -> {after.count(None)}")
    print(f"{name} average trip time: {average([a for a, b in both]):.1f} -> {average([b for a, b in both]):.1f} min")

def ga(city):
    # 0) load data
    routes, coords, stops = load_city(city)
    riders = dict(zip(stops["stop_id"], stops["Avg_Board"] + stops["Avg_Alight"]))
    Network.setup(routes, coords, riders)
    start = Network(routes)
    walks = find_walks(coords) # riders can walk between nearby stops
    
    # split trips into train (evolve network) and test (check for overfitting)
    # sample extra, since trips that start and end at the same stop are dropped
    trips = sample_trips(N_TRIPS + 100, seed=370, stops_df=stops)[:N_TRIPS]
    train, test = trips[:N_TRAIN], trips[N_TRAIN:]
    
    # scores of the starting network, so fitness is relative to it
    start_train = all_minutes(start.routes, train, coords, walks)
    start_time, start_buses = average(start_train), buses_needed(start.routes)
    
    scores = {} # fitness of networks already scored (survivors don't need to be scored again)
    
    def penalized_fitness(n):
        """Share of riders not served + average trip time + penalties for long routes and extra buses (lower is better)"""
        key = n.key()
        if key not in scores:
            minutes = all_minutes(n.routes, train, coords, walks)
            if average(minutes) is None: # no trip is possible
                scores[key] = float("inf")
            else:
                not_served = 1 - count_served(minutes) / len(train)
                avg_time = average(minutes) / start_time
                length = n.total_minutes() / start.total_minutes()
                extra_buses = max(0, buses_needed(n.routes) - start_buses)
                scores[key] = not_served + TIME_WEIGHT * avg_time + PEN * length + BUS_PEN * extra_buses
        return scores[key]
    
    # 1) build initial population: the starting network and copies with random changes & add set to prevent duplicates
    population = [start]
    seen = {start.key()}
    
    while len(population) < POP_SIZE:
        network = Network.random_network(start)
        if network.key() not in seen:
            seen.add(network.key())
            population.append(network)
    
    # 2) iterate through each generation
    history = [] # best fitness at each generation (for the fitness plot)
    for g in range(GEN):
        # rank each network by fitness score (lowest first)
        population.sort(key=penalized_fitness)
        history.append(penalized_fitness(population[0]))
        
        # keep best networks
        survivors = population[:SURVIVORS]
        population = list(survivors)
        
        # add fresh random networks every generation to retain diversity
        for e in range(EXTERNAL):
            network = Network.random_network(start)
            if network.key() not in seen:
                seen.add(network.key())
                population.append(network)
        
        # prevent infinite loop
        attempts = 0
        
        # generate children using survivors until full
        while len(population) < POP_SIZE:
            attempts += 1
            
            # stuck (survivors only produce duplicates) --> add a fresh random network
            if attempts > 10 * POP_SIZE:
                children = [Network.random_network(start)]
            
            # mutation
            elif random.random() < MUTATION_RATE:
                children = [random.choice(survivors).mutate()]
            
            # crossover
            else:
                parent1, parent2 = random.sample(survivors, 2)
                children = parent1.crossover(parent2)
            
            for child in children:
                if child.key() not in seen and len(population) < POP_SIZE:
                    seen.add(child.key())
                    population.append(child)
    
    # 3) output best network
    population.sort(key=penalized_fitness)
    best = population[0]
    history.append(penalized_fitness(best))
    
    # compare starting and best network on train and test trips
    start_test = all_minutes(start.routes, test, coords, walks)
    best_test = all_minutes(best.routes, test, coords, walks)
    
    print(f"Fitness: {history[0]:.4f} (first generation) -> {history[-1]:.4f} (last generation)")
    compare("Train", start_train, all_minutes(best.routes, train, coords, walks))
    compare("Test", start_test, best_test)
    print(f"Buses needed: {start_buses} -> {buses_needed(best.routes)}")
    
    # converged = first generation within 1% of the final fitness
    print(f"Converged at generation {next(g for g, f in enumerate(history) if f <= history[-1] * 1.01)}")
    
    return best, history, count_served(start_test), count_served(best_test), len(test)

if __name__ == '__main__':
    os.makedirs("results/grid", exist_ok=True)
    os.makedirs("results/charlotte", exist_ok=True)
    
    if CORES > 1:
        pool = Pool(CORES)
    
    # run one city (e.g. python src/ga.py grid) or both
    for city in sys.argv[1:] or ["grid", "charlotte"]:
        results = [] # (last fitness, run #, best network, history, test riders served) for each run
        
        for run in range(RUNS[city]):
            random.seed(run) # same seed = same run every time
            print(f"\n{city}, run {run + 1}/{RUNS[city]}:")
            
            start_time = time.time()
            best, history, start_served, best_served, n_test = ga(city)
            results.append((history[-1], run + 1, best, history, best_served))
            print(f"Run time: {time.time() - start_time:.1f} s")
        
        # select overall best network across runs by train fitness (test trips are only for checking)
        best_fitness, best_run, best, history, best_served = min(results, key=lambda r: r[0])
        
        # per-city summary
        print(f"\n-----{city} summary ({RUNS[city]} runs)-----")
        print(f"Final fitness: {[round(r[0], 4) for r in results]}")
        print(f"Test riders served: {[r[4] for r in results]} (starting network: {start_served} of {n_test})")
        print(f"Best network: run {best_run}, fitness = {best_fitness:.4f}")
        
        # save best network and the fitness of every run (for plots)
        with open(f"results/{city}/ga_best_{city}.json", "w") as f:
            json.dump(best.routes, f, indent=2)
        with open(f"results/{city}/ga_fitness_{city}.csv", "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["generation"] + [f"run{r[1]}" for r in results])
            for g in range(len(history)):
                writer.writerow([g] + [r[3][g] for r in results])
        print(f"saved results/{city}/ga_best_{city}.json and results/{city}/ga_fitness_{city}.csv")
