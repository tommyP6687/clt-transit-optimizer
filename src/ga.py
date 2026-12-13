"""Executes a genetic algorithm to evolve a bus network that serves more riders without needing more buses
"""
import csv
import json
import os
import random
import time

import pandas as pd

from demand import sample_trips
from evaluate import evaluate
from graph_search import load_stops, load_routes, find_walks
from network import Network

# set constants (population size, # of generations, # of survivors at each generation, and mutation/crossover rates)
POP_SIZE = 50
GEN = 40
SURVIVORS = 10
EXTERNAL = 5 # fresh random networks added every generation (promote diversity)
MUTATION_RATE = 0.5

# rider trips used to score networks
N_TRIPS = 300

# how much average trip time counts compared to riders served
TIME_WEIGHT = 0.2

# penalty for longer (zigzagging) routes
PEN = 0.1

# penalty for each bus over what the starting network needs
BUS_PEN = 0.05

# Charlotte: only evolve the busiest routes (the whole city is too slow)
CHARLOTTE_ROUTES = 10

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

def ga(city):
    # 0) load data
    routes, coords, stops = load_city(city)
    riders = dict(zip(stops["stop_id"], stops["Avg_Board"] + stops["Avg_Alight"]))
    Network.setup(routes, coords, riders)
    start = Network(routes)
    walks = find_walks(coords) # riders can walk between nearby stops
    
    # train trips (evolve network) and test trips (different riders, check for overfitting)
    train = sample_trips(N_TRIPS, seed=370, stops_df=stops)
    test = sample_trips(N_TRIPS, seed=371, stops_df=stops)
    
    # scores of the starting network, so fitness is relative to it
    start_train = evaluate(start.routes, train, coords, walks)
    start_test = evaluate(start.routes, test, coords, walks)
    
    scores = {} # fitness of networks already scored (survivors don't need to be scored again)
    
    def penalized_fitness(n):
        """Share of riders not served + average trip time + penalties for long routes and extra buses (lower is better)"""
        key = n.key()
        if key not in scores:
            score = evaluate(n.routes, train, coords, walks)
            if score["avg_minutes"] is None: # no trip is possible
                scores[key] = float("inf")
            else:
                not_served = 1 - score["served"] / score["total"]
                avg_time = score["avg_minutes"] / start_train["avg_minutes"]
                length = n.total_minutes() / start.total_minutes()
                extra_buses = max(0, score["buses"] - start_train["buses"])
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
    
    best_train = evaluate(best.routes, train, coords, walks)
    best_test = evaluate(best.routes, test, coords, walks)
    
    # compare starting and best network on train and test trips
    print(f"Fitness: {history[0]:.4f} (first generation) -> {history[-1]:.4f} (last generation)")
    for name, before, after in [("Train", start_train, best_train), ("Test", start_test, best_test)]:
        print(f"{name} riders served: {before['served']} -> {after['served']} of {after['total']}")
        print(f"{name} average trip time: {before['avg_minutes']:.1f} -> {after['avg_minutes']:.1f} min")
    print(f"Buses needed: {start_train['buses']} -> {best_train['buses']}")
    
    return best, history, start_test, best_test

if __name__ == '__main__':
    os.makedirs("results", exist_ok=True)
    
    # run both cities (multiple runs to test how reliable the results are, fewer for Charlotte since it takes ~7 min per run)
    for city, RUNS in [
        ('grid', 5),
        ('charlotte', 3)
        ]:
        results = [] # (last fitness, run #, best network, history, test scores) for each run
        
        for run in range(RUNS):
            random.seed(run) # same seed = same run every time
            print(f"\n{city}, run {run + 1}/{RUNS}:")
            
            start_time = time.time()
            best, history, start_test, best_test = ga(city)
            results.append((history[-1], run + 1, best, history, best_test))
            print(f"Run time: {time.time() - start_time:.1f} s")
        
        # select overall best network across runs by train fitness (test trips are only for checking)
        best_fitness, best_run, best, history, best_test = min(results, key=lambda r: r[0])
        
        # per-city summary
        print(f"\n-----{city} summary ({RUNS} runs)-----")
        print(f"Final fitness: {[round(r[0], 4) for r in results]}")
        print(f"Test riders served: {[r[4]['served'] for r in results]} (starting network: {start_test['served']} of {start_test['total']})")
        print(f"Best network: run {best_run}, fitness = {best_fitness:.4f}")
        
        # save best network and the fitness of every run (for plots)
        with open(f"results/ga_best_{city}.json", "w") as f:
            json.dump(best.routes, f, indent=2)
        with open(f"results/ga_fitness_{city}.csv", "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["generation"] + [f"run{r[1]}" for r in results])
            for g in range(len(history)):
                writer.writerow([g] + [r[3][g] for r in results])
        print(f"saved results/ga_best_{city}.json and results/ga_fitness_{city}.csv")
