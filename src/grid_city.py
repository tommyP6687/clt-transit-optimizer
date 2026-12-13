"""
Builds a small 4x4 test city (16 stops, 3 routes) and saves it in data/clean/ 
(grid_stops.csv and grid_routes.json), for testing search algorithms (A* & UCS)
and the GA before scaling up to Charlotte data.
"""
import json
import random

import pandas as pd

# fixed seed so the made-up ridership is the same every run
random.seed(370)

# 4x4 grid of stops, IDs like "G00" (row 0, col 0) to "G33"
rows, cols = 4, 4
grid = []
for r in range(rows):
    for c in range(cols):
        grid.append({
            "stop_id": f"G{r}{c}",
            "stop_lat": 35.20 + r * 0.0045,   # ~500 m between rows
            "stop_lon": -80.85 + c * 0.0055,  # ~500 m between columns
            "Avg_Board": random.randint(5, 50),   # made-up ridership
            "Avg_Alight": random.randint(5, 50),
        })

# save stops in the same format as data/clean/stops.csv
pd.DataFrame(grid).to_csv("data/clean/grid_stops.csv", index=False)

# 3 artificial routes, 3 min between stops
# A runs along the top row, B down the left column, C along the bottom and up the right side
# A and B share G00, A and C share G03, B and C share G30, so riders can transfer
grid_routes = [
    {"route_id": "A", "route_name": "A", "direction": "0",
     "stops": ["G00", "G01", "G02", "G03"], "segment_minutes": [3, 3, 3]},
    {"route_id": "B", "route_name": "B", "direction": "0",
     "stops": ["G00", "G10", "G20", "G30"], "segment_minutes": [3, 3, 3]},
    {"route_id": "C", "route_name": "C", "direction": "0",
     "stops": ["G30", "G31", "G32", "G33", "G23", "G13", "G03"], "segment_minutes": [3, 3, 3, 3, 3, 3]},
]

# add the return direction of each route (same stops backwards), so riders can travel both ways
for route in list(grid_routes):
    grid_routes.append({
        "route_id": route["route_id"], "route_name": route["route_name"], "direction": "1",
        "stops": route["stops"][::-1], "segment_minutes": route["segment_minutes"][::-1],
    })

# save routes in the same format as data/clean/routes.json
with open("data/clean/grid_routes.json", "w") as f:
    json.dump(grid_routes, f, indent=2)
print("grid city saved:", len(grid), "stops,", len(grid_routes), "route-directions")