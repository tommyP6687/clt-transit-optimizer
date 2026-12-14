# CSC 370 - Machine Reasoning
## Final Project: Improved Bus Network for CLT
An optimizer that decides where to add or move bus stops in Charlotte's CATS bus network without needing to add more buses.

A genetic algorithm (GA) evolves sets of routes and stops. Each candidate network is scored by simulating rider trips with Uniform Cost Search (UCS). We also implement A* search and compare the two by nodes expanded and runtime. The graph uses stops as nodes and bus segments as edges, weighted by scheduled travel times from the CATS GTFS feed. Riders can transfer at shared stops or walk to another stop within 150 m. To ensure correctness, we initially test on a small grid city, then run on real Charlotte data.

Contributors: Tommy Pham and Tania Umurerwa

## Files and Functions

### src/data_prep.py

Turns the raw downloads in `data/` into clean files in `data/clean/`.

- **Step 1:** Cleans the Charlotte Bus Stops CSV. Keeps the stop ID, description, coordinates, routes, and average boardings and alightings, and drops rows with missing coordinates.
- **Step 2a:** Reads the GTFS feed and keeps bus routes only (no light rail). For each route and direction, it uses the trip with the most stops as the typical trip and saves its ordered stops and the scheduled minutes between consecutive stops to `routes.json`.
- **Step 2b:** Matches each GTFS stop to the Bus Stops data by ID to attach ridership, and saves `stops.csv`.
- **Step 3:** Filters the 2020 census block groups to Mecklenburg County and saves `meck_block_groups.csv`.

### src/demand.py

Estimates rider demand from the cleaned ridership and census data.

- `haversine_m(lat1, lon1, lat2, lon2)`: Returns the distance in meters between two points on Earth.
- `demand_at(lat, lon, radius_m=400)`: Returns the population of census block groups within about a quarter mile of a location. Can be used to score locations with no current stop (the GA doesn't use it yet).
- `sample_trips(n, seed=370, stops_df=None)`: Returns `n` rider trips as (origin, destination) pairs. Origins are weighted by average boardings and destinations by average alightings. The fixed seed gives the same trips every run. Uses the Charlotte stops unless another stops table is given (e.g., the grid city).

### src/grid_city.py

Builds a small 4x4 test city with three two-way routes and made-up demand, saved in the same format as the Charlotte data (`grid_stops.csv`, `grid_routes.json`). The four middle stops have no bus, so the GA has something to improve.

### src/graph_search.py

Builds the bus network graph and finds the fastest trip between two stops.

- `load_stops(path)`, `load_routes(path)`: Read the cleaned stops and routes files.
- `haversine_km(lat1, lon1, lat2, lon2)`: Returns the distance in kilometers between two points on Earth.
- `find_walks(coords)`: Returns every pair of stops within 150 m of each other and the minutes to walk between them.
- `Graph(routes, coords, walks=None)`: Adjacency list where each edge stores the next stop, travel minutes, and route. Hops scheduled as 0 minutes count as 0.5 minutes.
- `ucs(graph, origin, dest)`: Uniform Cost Search. Returns the trip minutes, path, nodes expanded, and runtime. Each transfer adds a 5-minute wait.
- `astar(graph, origin, dest)`: Same as UCS, but also uses a heuristic: the straight-line distance to the destination divided by the fastest bus speed in the network.

### src/compare_search.py

Runs UCS and A* on the same rider trips from `sample_trips()`, checks that they find the same trip times, and compares nodes expanded and runtime. Saves every trip to `results/search/`.

### src/plot_search.py

Makes the A* vs. UCS bar chart from the saved Charlotte comparison.

### src/evaluate.py

Scores a bus network. Run on its own, it scores the grid city and the current CATS network.

- `buses_needed(network)`: Estimates the number of buses needed, assuming a bus every 30 minutes on every route.
- `evaluate(network, trips, coords, walks=None)`: Returns the average trip time, riders served (trips of 60 minutes or less), trips with no path, and buses needed.

### src/network.py

Represents a bus network (list of routes) as one individual for the GA.

- `random_network(start, max_changes=10)`: Copies the starting network and makes a few random changes.
- `mutate()`: Returns a copy with one stop added, removed, or moved. Busier stops are more likely to be added, and only stops within 1 km can be used.
- `crossover(other)`: Returns two children that each take some routes from one parent and the rest from the other.

### src/ga.py

Evolves the bus network to serve more riders without needing more buses, on the grid city and all 62 Charlotte routes.

- **Fitness (lower is better):** Share of riders not served, plus average trip time, plus penalties for longer routes and extra buses.
- **Each generation:** Keeps the best networks, adds a few random ones, and fills the rest with mutation and crossover.
- **Train and test trips:** Networks evolve on the train trips and are checked on the test trips to catch overfitting.

To test other settings, change the values at the top of the file:

| Setting | Baseline | Other values tested |
| --- | --- | --- |
| `GEN` (generations) | 50 | 25, 100 |
| `N_TRAIN` (train trips out of `N_TRIPS` = 1000) | 600 | 500, 700 |
| `POP_SIZE` (population size) | 100 | 50, 200 |
| `SURVIVORS` (best networks kept each generation) | 20 | |
| `EXTERNAL` (new random networks each generation) | 10 | |
| `MUTATION_RATE` (the rest is crossover) | 0.5 | |
| `RUNS` (independent runs) | 5 (grid), 2 (Charlotte) | |
| `CHARLOTTE_ROUTES` (busiest routes to evolve, 62 = all) | 62 | |
| `CORES` (cores used to score networks) | 4 | |

**Final Charlotte settings:** `GEN = 25`, `N_TRAIN = 500`, `POP_SIZE = 50`, and 10 runs. Every setting served about the same number of test riders, so we picked the fastest ones.

### src/plot_ga.py

Makes the fitness curve and the before/after map for each city from the saved GA results.

## Data Files

- `data/Charlotte_Bus_Stops.csv`: Bus stops from the City of Charlotte Open Data Portal, with coordinates, routes, and average daily boardings and alightings per stop.
- `data/GTFS/`: The CATS GTFS feed from transit.land (`agency.txt`, `calendar_dates.txt`, `routes.txt`, `shapes.txt`, `stop_times.txt`, `stops.txt`, `trips.txt`).
- `data/CenPop2020_Mean_BG37.csv`: U.S. Census Bureau 2020 Centers of Population by block group for North Carolina.
- `data/clean/stops.csv`: Every stop used by a bus route, with coordinates and ridership.
- `data/clean/routes.json`: Each route and direction with its ordered stops and travel minutes between them.
- `data/clean/meck_block_groups.csv`: Mecklenburg County census block groups with population and coordinates.
- `data/clean/grid_stops.csv`, `data/clean/grid_routes.json`: The grid city test data.

## Results Files

- `results/search/`: A* vs. UCS
  - `search_compare_<city>.csv`: Trip time, nodes expanded, and runtime of UCS and A* for every trip (`<city>` is `grid` or `charlotte`).
  - `astar_vs_ucs.png`: Bar chart comparing A* and UCS on Charlotte.
- `results/walking/walking_transfers.csv`: The current CATS network scored with same-stop transfers only and with walking transfers.
- `results/grid/`: Grid city results (5 runs, baseline settings)
  - `ga_best_grid.json`: The best network the GA found, in the same format as `routes.json`.
  - `ga_fitness_grid.csv`, `ga_fitness_grid.png`: Best fitness at each generation for every run.
  - `ga_map_grid.png`: Map of the routes before and after the GA.
- `results/charlotte/`: Final Charlotte results (10 runs, final settings)
  - `summary.csv`: One row per run with fitness, riders served, trip time, buses, and convergence.
  - `ga_best_charlotte.json`, `ga_fitness_charlotte.csv`, `ga_fitness_charlotte.png`, `ga_map_charlotte.png`: Same as the grid city files. The best network is run 6.
  - `runs/`: The best network and printed output of every run.
- `results/charlotte_tests/`: Tests that change one setting at a time (2 runs each)
  - `summary.csv`: One row per run, same columns as above.
  - `baseline/`, `generations_25/`, `generations_100/`, `split_50_50/`, `split_70_30/`, `population_50/`, `population_200/`: The fitness, best networks, and printed output for each setting.
- `results/slide_figures/`: The charts and maps used in our slides, named by figure number.

Convergence times in the summaries are estimated from the generation each run converged at and its total run time.

## How to Run

Requires Python 3, pandas, NumPy and Matplotlib.

Install the requirements:

```bash
python3 -m pip install -r requirements.txt
```

Run everything from the repository's root directory.

Clean the raw data:

```bash
python3 src/data_prep.py
```

Check the demand functions:

```bash
python3 src/demand.py
```

Build the grid city:

```bash
python3 src/grid_city.py
```

Compare UCS and A*, then make the chart:

```bash
python3 src/compare_search.py
python3 src/plot_search.py
```

Score the current CATS network:

```bash
python3 src/evaluate.py
```

Run the GA on the grid city (a few minutes), then make its plots:

```bash
python3 src/ga.py grid
python3 src/plot_ga.py
```

Run the GA on Charlotte (takes hours, so we ran it on a cluster). This replaces the files in `results/charlotte/`, and uses the baseline settings unless you change them at the top of `src/ga.py`:

```bash
python3 src/ga.py charlotte
```
