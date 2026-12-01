"""
Cleans the relevant raw data in data/ and saves the results in data/clean/
(stops.csv, routes.json and meck_block_groups.csv).
"""
import json
import os

import pandas as pd

os.makedirs("data/clean", exist_ok=True)

#--- 1) Clean City of Charlotte Open Data Portal's "Bus Stops" CSV dataset ---#
# + read StopID as a String so entries like "00040" keeps their leading 0s (matches GTFS stop_id)

# read in "Bus Stops" CSV, change data type of all entries under "StopID" column to str
bus = pd.read_csv("data/Charlotte_Bus_Stops.csv", dtype={"StopID": str})

# only keep relevant columns
keep = ["StopID", "StopDesc", "LATITUDE", "LONGITUDE", "routes", "Avg_Board", "Avg_Alight"]
bus = bus[keep]

# discard any rows where the latitude or longitude are missing
bus = bus.dropna(subset=["LATITUDE", "LONGITUDE"])

# convert all entries under specified columns into numbers, replacing text errors or missing values with 0
bus["Avg_Board"] = pd.to_numeric(bus["Avg_Board"], errors="coerce").fillna(0)
bus["Avg_Alight"] = pd.to_numeric(bus["Avg_Alight"], errors="coerce").fillna(0)

# discard duplicate rows with the same "StopID" value
bus = bus.drop_duplicates(subset="StopID")

# step 1 check 
print("1) ", len(bus), "bus stops cleaned")


#--- 2a) GTFS (CATS network) -> routes.json ---#
G = "data/GTFS/"

# read IDs in relevant files as str so they keep leading 0s (same as before)
routes = pd.read_csv(G + "routes.txt", dtype=str)
trips = pd.read_csv(G + "trips.txt", dtype=str)
st = pd.read_csv(G + "stop_times.txt", dtype={"trip_id": str, "stop_id": str}) # only ID columns as str to save memory


# only keep bus routes (route_type=3) --> discard Blue Line and Gold Line 
bus_routes = routes[routes["route_type"] == "3"] 
trips = trips[trips["route_id"].isin(bus_routes["route_id"])]
st = st[st["trip_id"].isin(trips["trip_id"])]


def to_minutes(t):
    # GTFS times can go past 24:00 (e.g., "24:02:00"), so we can't use datetime and convert by hand instead
    h, m, s = str(t).strip().split(":")
    return int(h) * 60 + int(m) + int(s) / 60


st = st.dropna(subset=["arrival_time"]) # remove rows with blank arrival times
st["minutes"] = st["arrival_time"].apply(to_minutes) # create a new "minutes" column and populate each row entry
st["stop_sequence"] = st["stop_sequence"].astype(int) # make entries under "stop_sequence" whole #s

# for each route + direction, use the trip with the most stops as the "typical" trip
stops_per_trip = st.groupby("trip_id").size().rename("n_stops")
trips = trips.join(stops_per_trip, on="trip_id")
typical = trips.sort_values("n_stops", ascending=False).drop_duplicates(["route_id", "direction_id"])

# lookup from route_id to its short name (e.g. "1" -> "1")
name_of = dict(zip(routes["route_id"], routes["route_short_name"]))

# group stop_times by trip once so each trip's stops can be accessed efficiently
st_by_trip = st.groupby("trip_id")

# build one entry per typical trip (route + direction)
out = []
for _, row in typical.iterrows():
    # this trip's stops in order
    t = st_by_trip.get_group(row["trip_id"]).sort_values("stop_sequence")
    stop_ids = t["stop_id"].tolist()
    times = t["minutes"].tolist()
    
    # minutes between each pair of consecutive stops (one less than stops)
    segment_minutes = [round(times[i + 1] - times[i], 2) for i in range(len(times) - 1)]
    out.append({
        "route_id": row["route_id"],
        "route_name": name_of.get(row["route_id"], row["route_id"]),
        "direction": row["direction_id"],
        "stops": stop_ids,
        "segment_minutes": segment_minutes,
    })

# save all routes to routes.json
with open("data/clean/routes.json", "w") as f:
    json.dump(out, f, indent=2)
print("2a) ", len(out), "route-directions saved to data/clean/routes.json")

# negative check: travel times shouldn't be < 0
negatives = sum(1 for r in out for m in r["segment_minutes"] if m < 0)
if negatives:
    print("Negative: ", negatives, "<0 travel times, check data")

#--- 2b) Attach ridership to each GTFS stop -> stops.csv ---#
gstops = pd.read_csv(G + "stops.txt", dtype=str, skipinitialspace=True) # skipinitialspace=True since stops.txt has a space before each lat/lon entry

# keep only stops that at least one bus route in routes.json uses
used = {s for r in out for s in r["stops"]}
gstops = gstops[gstops["stop_id"].isin(used)].copy()

# coordinates as numbers so we can compute distances later
gstops["stop_lat"] = gstops["stop_lat"].astype(float)
gstops["stop_lon"] = gstops["stop_lon"].astype(float)

# GTFS "stop_id" and Bus Stops "StopID" use the same IDs (e.g. "00040"), so copy it over to match
gstops["StopID"] = gstops["stop_id"]

# how many GTFS stops have ridership data
matched = gstops["StopID"].isin(bus["StopID"]).sum()
print("2b) matched", matched, "of", len(gstops), "stops to ridership data")

# attach ridership (drop the Bus Stops coordinates since GTFS already has them)
final = gstops.merge(bus.drop(columns=["LATITUDE", "LONGITUDE"]), on="StopID", how="left")

# stops with no ridership match get 0 instead of blank
final["Avg_Board"] = final["Avg_Board"].fillna(0)
final["Avg_Alight"] = final["Avg_Alight"].fillna(0)

# save only relevant columns
final[["stop_id", "stop_name", "stop_lat", "stop_lon", "routes", "Avg_Board", "Avg_Alight"]] \
    .to_csv("data/clean/stops.csv", index=False)
print("saved data/clean/stops.csv")

#--- 3) Filter census to Mecklenburg County ---#

# read ID columns as str so codes keep leading 0s (e.g., county "001", tract "020100")
cen = pd.read_csv("data/CenPop2020_Mean_BG37.csv",
                  dtype={"STATEFP": str, "COUNTYFP": str, "TRACTCE": str, "BLKGRPCE": str})

# keep only Mecklenburg County (county code 119), where Charlotte is
meck = cen[cen["COUNTYFP"] == "119"]

# save the filtered block groups (population + center lat/lon) for demand_at()
meck.to_csv("data/clean/meck_block_groups.csv", index=False)
print("3) ", len(meck), "Mecklenburg block groups saved")