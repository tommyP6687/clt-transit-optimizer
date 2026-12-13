"""
Estimates rider demand from the cleaned ridership and census data in data/clean/, 
for scoring bus networks and generating rider trips to search.
"""
import numpy as np
import pandas as pd

# load cleaned data once when this file is imported
bg = pd.read_csv("data/clean/meck_block_groups.csv")
stops = pd.read_csv("data/clean/stops.csv", dtype={"stop_id": str})


def haversine_m(lat1, lon1, lat2, lon2):
    """Compute distance (m) between two points on Earth using the 'haversine' formula"""
    R = 6371000  # Earth's radius in meters
    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def demand_at(lat, lon, radius_m=400):
    """Estimate demand as the population living within radius_m meters of a point
    (400 m ~ 1/4 mile), using block groups whose center falls inside that radius
    """
    d = haversine_m(lat, lon, bg["LATITUDE"].values, bg["LONGITUDE"].values)
    return int(bg["POPULATION"].values[d <= radius_m].sum())


def sample_trips(n, seed=370, stops_df=None):
    """
    Pick n rider trips. Origins are weighted by Avg_Board, destinations by Avg_Alight,
    so busier stops appear more. Same seed = same trips every run.
    Uses the Charlotte stops unless another stops table is given (e.g. the grid city)
    """
    if stops_df is None:
        stops_df = stops
    rng = np.random.default_rng(seed)
    ids = stops_df["stop_id"].values
    board = stops_df["Avg_Board"].values + 0.01   # tiny bump so 0-ridership stops can still be picked
    alight = stops_df["Avg_Alight"].values + 0.01
    origins = rng.choice(ids, size=n, p=board / board.sum())
    dests = rng.choice(ids, size=n, p=alight / alight.sum())
    # drop trips that start and end at the same stop
    return [(o, d) for o, d in zip(origins, dests) if o != d]


if __name__ == "__main__":
    # check prints: python src/demand.py
    print("Uptown demand:", demand_at(35.2271, -80.8431))
    print("Lake Norman (should be small):", demand_at(35.4300, -80.9500))
    print("5 sample trips:", sample_trips(5))
    print("same again:    ", sample_trips(5))