# Improved Bus Network for CLT: Project Plan

Tommy Pham & Tania Umurerwa · CSC 370: Machine Reasoning, Fall 2026

**Final video due Tuesday, Dec 15.** We have about 3.5 weeks, with Thanksgiving week (Nov 23–27) in the middle and check-ins with Dr. R between Nov 30 and Dec 7. The plan is to get something small working end to end early, then scale it to Charlotte, so we always have a working demo.

## Who does what

This is a starting split. Change it however works for us. We each work on our own files and merge through this repo.

### Tommy: data and demand model

Tommy turns the raw datasets into clean files the rest of the code can use, and decides how many riders want to go where.

- **Bus Stops data.** Load the Charlotte Bus Stops CSV, drop rows with missing coordinates, and keep StopID, StopDesc, LATITUDE, LONGITUDE, routes, Avg_Board and Avg_Alight. Save it as `stops.csv`.
- **Route data from GTFS.** Read `routes.txt`, `trips.txt` and `stop_times.txt` from the CATS feed. For each route, pick one typical trip per direction and output its ordered list of stops plus the scheduled minutes between each pair of consecutive stops (difference in arrival times). Save it as `routes.json`. This is the handoff to Tania.
- **Match the two datasets.** Link each GTFS stop to a Bus Stops row by ID, or by nearest coordinates if the IDs don't line up, so every stop in the graph has ridership attached.
- **Census demand.** Filter the Centers of Population file to Mecklenburg County (STATEFP 37, COUNTYFP 119). Write a function `demand_at(lat, lon)` that adds up the population of block groups within about a quarter mile (use the haversine formula). The GA uses this to score new or moved stops.
- **Rider trips.** Write `sample_trips(n)` that picks origin stops weighted by Avg_Board and destination stops weighted by Avg_Alight, returning a list of (origin, destination) pairs. Use a fixed random seed so every experiment uses the same trips.
- **Grid city data.** Make the small test city: 10 to 20 stops on a grid with made-up demand numbers and 2 to 3 routes, in the same file format as the real data.

**Done when:** `stops.csv`, `routes.json`, `demand_at()` and `sample_trips()` work for both the grid city and Charlotte.

### Tania: graph and search

Tania builds the graph and the search that measures how good a network is.

- **Graph class.** Build an adjacency list from `routes.json`. Nodes are stops, and each edge stores the next stop, travel time and route id.
- **Transfers.** Track the search state as (stop, current route) so switching routes adds a transfer penalty, for example 5 minutes of waiting. Without this, trips with many transfers look as good as direct rides.
- **UCS.** Priority queue (`heapq`) ordered by total travel time so far. Return the trip time, the path and the number of nodes expanded.
- **A\*.** Same as UCS, but ordered by time so far plus a heuristic. The heuristic is straight-line distance to the destination divided by the fastest bus speed, which never overestimates, so A\* still finds the fastest trip.
- **Check correctness.** On the grid city, A\* and UCS should return the same trip times every time. If they don't, there's a bug.
- **Search experiment.** Run both on the sampled Charlotte trips and record nodes expanded and runtime. Make a bar chart comparing them.
- **Network score.** Write `evaluate(network, trips)` that returns the average trip time, the number of riders served (trips completed under a time limit such as 60 minutes), and the number of buses needed. The GA calls this for every network.

**Done when:** `evaluate()` gives a score for the current CATS network, and the A\* vs UCS chart is made.

### Together: genetic algorithm

- **Representation.** A network is a list of routes, and each route is an ordered list of stop ids.
- **Starting population.** Copies of the current CATS network with small random changes, so the GA starts from something realistic.
- **Crossover.** Take some routes from one parent and the rest from the other.
- **Mutation.** Add a stop, remove a stop, or move a stop to a nearby location (scored with `demand_at()`).
- **Fitness.** Reward riders served, subtract average trip time, and subtract a penalty for very long or zigzagging routes and for needing more buses than CATS has now. Tune the weights on the grid city first.
- **Settings experiment.** Try a few population sizes, mutation rates and penalty weights, and record which gives the best final fitness.

### Together: results and video

- Compare the best evolved network against the current CATS network on riders served, average trip time and buses used.
- Plots: fitness over generations, A\* vs UCS chart, and a before/after map of stops.
- Each person presents the part they built in the video.

## Timeline

### Week 0 (Fri Nov 20 – Sun Nov 22): Setup

- Create the GitHub repo with folders for `data/`, `src/`, `experiments/` and `results/`
- Download the three datasets: Charlotte Bus Stops (CSV), CATS GTFS feed (zip from transit.land), and the 2020 Centers of Population block group file for NC
- Agree on the core data structures: a `Stop` (id, lat, lon, demand), a `Route` (ordered list of stop ids) and a `Network` (list of routes)

### Week 1 (Mon Nov 23 – Sun Nov 29): Small grid city (Thanksgiving week, lighter load)

- Build a toy 4×4 or 5×4 grid city with 10 to 20 stops and 2 to 3 hand-made routes
- Write UCS and A\* that find the fastest trip between two stops, including transfers
- Count nodes expanded and runtime for both
- Load and clean the Bus Stops CSV, and filter the census file to Mecklenburg County

**Goal by Sunday:** A\* and UCS return the same trip times on the grid city, and the Charlotte data loads cleanly.

### Week 2 (Mon Nov 30 – Sun Dec 6): Real Charlotte graph + GA on the grid

- Build the Charlotte graph from GTFS, with Avg_Board and Avg_Alight attached to each stop
- Generate rider trips with `sample_trips()`
- Run A\* vs UCS on a few hundred sampled trips and record nodes expanded and runtime (first real result)
- Write the genetic algorithm and get it working on the grid city
- **Check-in with Dr. R.** Show the A\* vs UCS comparison and the GA improving the grid city

**Goal by Sunday:** baseline score for the current CATS network, and a GA that clearly improves the grid city.

### Week 3 (Mon Dec 7 – Sun Dec 13): Scale to Charlotte + experiments

- Run the GA starting from the current CATS network. Start with one area (like Uptown or a few routes) if the whole city is too slow
- Use census block groups to score new or moved stops in areas with no current stop
- GA settings experiment
- Compare the best evolved network against the CATS baseline (riders served, average trip time, number of buses)
- Make the plots: fitness over generations, A\* vs UCS bar chart, and a before/after map of stops

**Goal by Sunday:** all results and plots done. No new features after this.

### Final (Mon Dec 14 – Tue Dec 15): Video

- Mon Dec 14: write the script, record the demo, and edit
- Tue Dec 15: final check and submit

## Video outline

1. **Problem:** bus network limits and the research question
2. **Model:** the stops graph, demand from ridership and census data
3. **Search:** A\* vs UCS results
4. **GA:** how it evolves networks, and the fitness curve
5. **Results:** improved network vs current CATS, plus the before/after map
6. **Takeaways and what we'd do next**

## If we fall behind

Cut in this order, so we still have a full story:

1. Census demand for brand-new stops (only relocate existing stops)
2. Full city (use one region of Charlotte instead)
3. GA settings experiment (keep one good setting)

The grid city results, A\* vs UCS, and one GA run on Charlotte data are the minimum for the video.

## Data sources

- [City of Charlotte Open Data Portal](https://data.charlottenc.gov/) ("Bus Stops" dataset)
- [CATS GTFS feed on transit.land](https://www.transit.land/places/United%20States%20of%20America/North%20Carolina/Charlotte)
- [U.S. Census Bureau 2020 Centers of Population](https://www.census.gov/geographies/reference-files/time-series/geo/centers-population.html) (block group file for NC)
