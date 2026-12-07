# CSC 370 - Machine Reasoning
## Final Project: Improved Bus Network for CLT
An optimizer that decides where to add or move bus stops in Charlotte's CATS bus network without needing to add more buses.

A genetic algorithm (GA) evolves sets of routes and stops. Each candidate network is scored by simulating rider trips with Uniform Cost Search (UCS) and A* search, which we also compare by nodes expanded and runtime. The graph uses stops as nodes and bus segments as edges, weighted by scheduled travel times from the CATS GTFS feed. Riders can transfer at shared stops. To ensure correctness, we initially test on a small grid city, then run on real Charlotte data.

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
- `demand_at(lat, lon, radius_m=400)`: Returns the population of census block groups within about a quarter mile of a location. Used to score new or moved stops.
- `sample_trips(n, seed=370)`: Returns `n` rider trips as (origin, destination) pairs. Origins are weighted by average boardings and destinations by average alightings. The fixed seed gives the same trips every run.

### src/grid_city.py

Builds a small 4x4 test city with three one-way routes and made-up demand, saved in the same format as the Charlotte data (`grid_stops.csv`, `grid_routes.json`).

## Data Files

- `data/Charlotte_Bus_Stops.csv`: Bus stops from the City of Charlotte Open Data Portal, with coordinates, routes, and average daily boardings and alightings per stop.
- `data/GTFS/`: The CATS GTFS feed from transit.land (`agency.txt`, `calendar_dates.txt`, `routes.txt`, `shapes.txt`, `stop_times.txt`, `stops.txt`, `trips.txt`).
- `data/CenPop2020_Mean_BG37.csv`: U.S. Census Bureau 2020 Centers of Population by block group for North Carolina.
- `data/clean/stops.csv`: Every stop used by a bus route, with coordinates and ridership.
- `data/clean/routes.json`: Each route and direction with its ordered stops and travel minutes between them.
- `data/clean/meck_block_groups.csv`: Mecklenburg County census block groups with population and coordinates.
- `data/clean/grid_stops.csv`, `data/clean/grid_routes.json`: The grid city test data.

## How to Run

Requires Python 3, pandas and NumPy.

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