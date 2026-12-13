#necessary files and libraries

import csv 
import heapq
import json
import math          #for math operators needed to calculate the distance formula. 
import time          #will be used to measure the runtime for A* vs UCS when we need to compare the two. 

#--Initialize some variables
TRANSFER_PENALTY = 5.0   #this is for how long you wait when you switch buses i.e. extra wait added each time a rider switches buses(transfer).
MIN_EDGE_MINUTES = 0.5   # the GTFS data was rounded to whole minutes, so a "0" hop really took 0-1 minutes.
#why the min_edge_minutes --> In routes.json, about 1/3 of the hops between stops are 0 minutes i.e. it takes 0 minutes to move from one bus stop to another.
#so, having 0 minutes as hop times creates a few issues: 1.) trips would look too fast, 2.) A* would break since we need to calculate distance/time (speed) to know
#how fast a bus travels.
#So, we use a safe midpoint between 0-1 for hop times = 0 in our Charlotte data. 


#--Read the stops.csv file: 

def load_stops(path): 
    #make an empty dictionary to fill in this: stop_id --> (latitude, longitude)
    coords = {}  #the dictionary that acts as a lookup table for each stop's coordinates. Tells us where each stop is on the map. 
                 #the key is the stop ID(text data type e.g. "GOO") while the value is a pair of the latitude and longitude e.g. (30.2, -80.76)
    
    file = open(path)
    reader = csv.DictReader(file) #reads each row in the file as a dictionary.

    for row in reader: 
        stop_id = row["stop_id"]     #grab a cell by the column name. 
        lat = float(row["stop_lat"])  #cast from text to float data type
        lon = float(row["stop_lon"])
        coords[stop_id] = (lat, lon)

    file.close()
    return coords

    #We can look up a stop by its stop id, and get its location in long and lats. 


#--Read the routes file i.e. routes.json:

def load_routes(path):
    file = open(path)
    routes = json.load(file)
    file.close()
    return routes  #now, routes is a list, and each item in the routes list is a dictionary i.e. routes = [ {"": ... , "": ...}, {..}, ...]

    #you can look up elements of a route, by the index in the list e.g. route[0] returns the dictionary of the first route in the list. 
    #the dictionary contains elements of a single route i.e. the route's ID, the direction, the stops, and segment_minutes. 


"""
Testing the above load functions:

coords = load_stops("data/clean/grid_stops.csv")
print(len(coords))      # should print 16
print(coords["G00"])    # should print (35.2, -80.85)


routes = load_routes("data/clean/grid_routes.json")
print(len(routes))                    # should print 3
print(routes[0]["stops"])             # should print ['G00', 'G01', 'G02', 'G03']
print(routes[0]["segment_minutes"])   # should print [3, 3, 3]
"""


#-- Function for calculating distance, using the Haversine formula: 
# returns the straight-line distance between 2 points on Earth, in km: 

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0  #Earth's radius in km

    #convert the angles from degrees to radians, since the formula uses radians. 
    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)
    lon1 = math.radians(lon1)
    lon2 = math.radians(lon2)
    diff_lat = lat2 - lat1
    diff_lon = lon2 - lon1

    #the actual haversine formula: 
    a = (math.sin(diff_lat / 2) ** 2)  + ( math.cos(lat1) * math.cos(lat2) *  (math.sin(diff_lon / 2) **2) )
    distance = 2 * r * math.asin(math.sqrt(a))

    return distance

"""
Test code to check whether the haversine distance formula function works: 

lat1, lon1 = coords["G00"]
lat2, lon2 = coords["G01"]
print(haversine_km(lat1, lon1, lat2, lon2))   # stops side by side: should print about 0.50

lat2, lon2 = coords["G10"]
print(haversine_km(lat1, lon1, lat2, lon2))   # stops one row apart: should also print about 0.50

print(haversine_km(lat1, lon1, lat1, lon1))   # a stop to itself: should print 0.0
"""




"""
Building the graph class i.e. The graph is the map of the bus stops and each edge
is an arrow from one stop to the next stop on a route.
An edge contains this info: the ext stop, how long it takes from one stop to the next i.e. the minutes
for that hop, and which route(i.e. bus line). A route is essentially a bus line that drives the same path over and over.
An edge is a hop essentially. 
Stops are the nodes. 
"""

#--Walking between nearby stops:
WALK_KM = 0.15          #riders can walk between stops this close together (about 2 minutes), e.g. to cross the street and change buses
WALK_SPEED = 5 / 60     #walking speed in km/min (5 km/h)

def find_walks(coords):
    #returns every pair of stops close enough to walk between, as stop_id --> list of (other stop, walking minutes)
    walks = {}
    stops = sorted(coords, key=lambda s: coords[s][0])   #sorted by latitude, so we only compare stops close together
    for i in range(len(stops)):
        a = stops[i]
        for j in range(i + 1, len(stops)):
            b = stops[j]
            if (coords[b][0] - coords[a][0]) * 111 > WALK_KM:   #1 degree of latitude is about 111 km, so the rest are all too far
                break
            km = haversine_km(coords[a][0], coords[a][1], coords[b][0], coords[b][1])
            if km <= WALK_KM:
                walks.setdefault(a, []).append((b, km / WALK_SPEED))
                walks.setdefault(b, []).append((a, km / WALK_SPEED))
    return walks


class Graph: 
    def __init__(self, routes, coords, walks=None):   #walks comes from find_walks(). without it, riders can only change buses at the same stop

        #Initialize essential parts of the graph: 
        self.adj = {}      #This is the graph itself, but stored as a dictionary. The adj means this graph's adjacency list  i.e. it lists which stops are direclty connected to each stop 
                           #Example: self.adj["GOO"] will show the stops you can go to if you're currently at Stop GOO, how long it takes to get there, and on which bus you should be to get there. 
                           #self.adj is essentially a dictionary of lists of tuples
                           #self.adj = {
                           #   "GOO": [("GO1", 3.0, "A:0"), ("G10", 3.0, "B:0")],
                           #   "G03": [(), (),], ....
                           #}
                           #So, self.adj["GOO"] returns a list, which contains tuples. 
        self.coords = coords  #The graph's coordinates i.e. (lat, lon)
        self.max_speed = 0.0  #initialize the max speed to 0 at the start. Its the fastest speed (km/min) of any hop i.e. the max speed of the whole graph. 


        #Add the edges to the graph: 
        for route in routes: 
            route_key = route["route_id"] + ":" + route["direction"]  #An example route id would be "A:0" meaning route A, direction 0. This label goes on every edge in the graph. 
            stops = route["stops"]     #the route's list of stops, in order. 
            minutes = route["segment_minutes"]   #the route's list of hop times (for each stop). 


            #For each route, go through that route's stops in pairs i.e (stop 0, stop 1), (stop 1, stop 2), etc...
            for i in range(len(stops) - 1): #1 less than the nbr of stops because if there are 4 stops, there are only 3 edge spaces between them.
                a = stops[i]      #the current stop
                b = stops[i + 1]  #the next stop
                t = float(minutes[i]) #the minutes between the stops

                #fixing the zero minute hops
                if t < MIN_EDGE_MINUTES:
                    t = MIN_EDGE_MINUTES

                #Then, storing each edge in the graph
                #first make an empty list for a stop if it is the first time we see it (for both the current and adjacent stops, a and b)
                if a not in self.adj: 
                    self.adj[a] = []   
                if b not in self.adj: 
                    self.adj[b] = []

                # add the edge from stop a to stop b
                self.adj[a].append((b, t, route_key))


                #Next, we measure the speed of a hop in km/min.
                lat1, lon1 = coords[a]
                lat2, lon2 = coords[b]
                distance = haversine_km(lat1, lon1, lat2, lon2)
                speed = distance / t

                #update the max_speed value if we find a larger hop speed
                if speed > self.max_speed:
                    self.max_speed = speed    

        #add the walks between nearby stops as edges too (only between stops that have buses)
        for a in (walks or {}):
            for b, t in walks[a]:
                if a in self.adj and b in self.adj:
                    self.adj[a].append((b, t, "walk"))



    def stops(self): 
        #returns a list of all the stops in the graph and not the stops in coords (so only has stops that have buses, not those without any).
        #an easier shortcut for finding every stop that we have in a graph.
        return list(self.adj.keys())

"""
Test code for the graph class: 

coords = load_stops("data/clean/grid_stops.csv")
routes = load_routes("data/clean/grid_routes.json")
g = Graph(routes, coords)
print(g.adj["G00"])        # [('G01', 3.0, 'A:0'), ('G10', 3.0, 'B:0')]
print(g.adj["G03"])        # []
print(g.max_speed * 60)    # about 10
print(len(g.stops()))      # 12

"""

"""
Developing the UCS logic: 

The UCS finds the fastest trip by always exploing the stop you can reach the soonest.
"""

def ucs(graph, origin, dest):   #parameters: the bus network, where the rider is coming from, and where the rider is going. 
    start_time = time.perf_counter()    #this will come in handy when calcualting the runtime of UCS.
                                #it basically works like a stopwatch i.e. once we start the search, we note the current time when we started.

    #if the origin has no buses leaving it, there's nothing to search
    #(also covers a stop that isn't in the graph at all, which would crash graph.adj[stop])
    if origin != dest and origin not in graph.adj:
        runtime = time.perf_counter() - start_time
        return None, [], 0, runtime

    frontier = []     #priority queue of what we've found but haven't explored yet. 
    counter = 0       #a tie-breaker for when we have two entries that have the same minutes (hop minutes). 

    #initialize the starting point of the search, where the rider hasn't moved/traveled yet:
    minutes_so_far = 0.0       #this is the total time the rider has traveled so far OR total time the rider has spent getting from the origin to the current stop (inlcuding the 5minute transfer time). 
                               #When a rider reaches their destination, minutes_so_far reflects the trip time. This is what UCS returns. 
    current_route = None       #None because the rider is not on any bus yet.
    path_so_far = [origin]     #i.e. the trip so far is just the starting stop (where the rider is currently).
                               #the path_so_far is a list of the stops the rider has gone to so far.


    first_entry = (minutes_so_far, counter, origin, current_route, path_so_far)   #the first_entry is just the initial entry of the frontier. 
    heapq.heappush(frontier, first_entry)  #add the first entry instance to the frontier. 

    visited = set()  #the (stop, route) pairs we've already explored
    expanded = 0     #how many (stop, route) pairs we've explored (this will be used to compare with A* later)


    #now, searching through the frontier: 
    while len(frontier) > 0: 
        #pop the entry with the fewest minutes from the priority frontier queue: 
        minutes_so_far, count, stop, current_route, path_so_far = heapq.heappop(frontier)  #stop is the current stop the rider would be at 


        #skip if we already explored this stop on this bus:
        if (stop, current_route) in visited: 
            continue
        visited.add((stop, current_route))
        expanded = expanded + 1   #keep track of how many (stop, route) pairs we've expanded so far. 

        #Check if we reached the destination:
        if stop == dest: 
            runtime = time.perf_counter() - start_time  #calculate runtime
            return minutes_so_far, path_so_far, expanded, runtime 


        #if it's not the destination, then look at every edge leaving the current stop and find its total time, then store it in the frontier, where it will be popped later and explored
        for edge in graph.adj[stop]:     #we use the edge to refer to the tuple containing the adjacent stop and route, and hop_minutes
            next_stop = edge[0]      #where this bus is going next
            hop_minutes = edge[1]    #how long it's gonna take to reach the next stop (how long the hop takes from stop a to stop b)
            next_route = edge[2]     #which bus line(route) the rider or bus is on to get to the next stop
            #remember the format is a list containing the (next stop, the minutes, route to get to that next stop) as declared previously in the steps above.

            #calculate the total time to reach the next_stop i.e. time so far + this hop's minutes (this will be the value in the priority queue) -- Like in a UCS graph search tree worksheet
            new_minutes = minutes_so_far + hop_minutes 


            #if the route changes i.e. the edge we're exploring took us to a different route i.e. this edge we're currently exploring has a new route, 
            #then we must account for the transfer penalty since it means the rider had to switch bus stops and got extra waiting time. 
            if current_route != None and next_route != current_route and next_route != "walk":   #(no wait to start walking, only to board the next bus) 
                new_minutes = new_minutes + TRANSFER_PENALTY


            #add the (next_stop, next_route) pair to the frontier if we haven't explored this (stop, route) yet
            if (next_stop, next_route) not in visited: 
                counter = counter + 1     #update the tie-breaker number.
                new_path = path_so_far + [next_stop]  #the trip so far, plus the current stop. 
                new_entry = (new_minutes, counter, next_stop, next_route, new_path)
                heapq.heappush(frontier, new_entry) #push the new entry to the frontier.


    #this part accounts for the destination is never reached, after exploring all possibilities (mainly because some stops don't have connecting routes between them). 
    #In other words, every possibility was explored and none reached the destination, so no trip exists: we return None for the time but still report the nodes expanded since
    #we actually explored them even though they didn't reach the destination. We also return the runtime for the whole search, despite it being unsuccessful in reaching the destination. 
    runtime = time.perf_counter() - start_time
    return None, [], expanded, runtime

"""
A* Logic:
The estimated minutes left to reach the destination is our A*'s heuristic.
- g(n) = minutes traveled so far.
- h(n) = estimated minutes left until we reach the destination (the heuristic)
- f(n) = g(n) + h(n) --> The priority value the frontier will sort the queue by.

We get the estimated minutes left by using the distance from the current stop to the destination stop,
and dividing it by the max_speed we got from the graph class.

Recall: max_speed is the fastest speed a bus could possibly have in the whole bus network. It's the upper bound. 
"""

#--Start by creating a function to calculate the estimated minutes left (uses the distance)
# The estimated minutes left to reach the destination is our A*'s heuristic.

def estimate_minutes_left(graph, stop, dest): 
    # start by calculating the straight-line distance from the stop to the destination, in km: 
    lat1, lon1 = graph.coords[stop]  #get the coordinates of the current stop
    lat2, lon2 = graph.coords[dest]  #get the coordinates of the destination stop 

    #find the distance between the two stops: 
    distance = haversine_km(lat1, lon1, lat2, lon2)

    #calculate the fastest possible time (estimated time to reach the destination, based on the distance calculated above)
    #returns the value in minutes. 
    return distance / graph.max_speed  



#-- Now, we can define the astar function:  its similar to UCS, with a few differences
def astar(graph, origin, dest): 
    start_time = time.perf_counter()

    #if the origin has no buses leaving it, there's nothing to search
    if origin != dest and origin not in graph.adj:
        runtime = time.perf_counter() - start_time
        return None, [], 0, runtime

    frontier = []
    counter = 0

    minutes_so_far = 0.0       #this is the total time the rider has traveled so far OR total time the rider has spent getting from the origin to the current stop (inlcuding the 5minute transfer time). 
                                   #When a rider reaches their destination, minutes_so_far reflects the trip time. This is what UCS returns. 
    current_route = None       #None because the rider is not on any bus yet.
    path_so_far = [origin]     #i.e. the trip so far is just the starting stop (where the rider is currently).
                                   #the path_so_far is a list of the stops the rider has gone to so far.
    

    #priority value i.e. f(n) since the A* needs this value while going through the search 
    priority_value = minutes_so_far + estimate_minutes_left(graph, origin, dest) #i.e. f(n) = g(n) + h(n)

    #then initialize the first entry tuple:
    first_entry = (priority_value, counter, minutes_so_far, origin, current_route, path_so_far)
    heapq.heappush(frontier, first_entry)

    visited = set()
    expanded = 0
    guesses = {}   #saves the estimate for each stop so we only calculate it once

    while len(frontier) > 0: 
        #pop the values from the frontier:
        priority_value, count, minutes_so_far, stop, current_route, path_so_far = heapq.heappop(frontier)

        if (stop, current_route) in visited:
            continue
        visited.add((stop, current_route))
        expanded = expanded + 1

        #check if we reached the destination then return minutes, path, nbr of nodes expanded, and the runtime
        if stop == dest:
            runtime = time.perf_counter() - start_time
            return minutes_so_far, path_so_far, expanded, runtime


        #if not the destination, then keep exploring the edges of that current stop
        for edge in graph.adj[stop]:
            next_stop   = edge[0]
            hop_minutes = edge[1]
            next_route  = edge[2]

            new_minutes = minutes_so_far + hop_minutes

            #account for bus transfers and add the transfer penalty like in ucs:
            if current_route != None and next_route != current_route and next_route != "walk":   #(no wait to start walking, only to board the next bus)
                new_minutes = new_minutes + TRANSFER_PENALTY


            if (next_stop, next_route) not in visited: 
                counter = counter + 1
                new_path = path_so_far + [next_stop]
                if next_stop not in guesses:
                    guesses[next_stop] = estimate_minutes_left(graph, next_stop, dest)
                new_priority_value = new_minutes + guesses[next_stop] #computing estimated minutes left for the neighbor stop we're about to add.
                new_entry = (new_priority_value, counter, new_minutes, next_stop, next_route, new_path)
                heapq.heappush(frontier, new_entry)

    #case where the A* doesn't get to the destination(just like in ucs): 
    runtime = time.perf_counter() - start_time
    return None, [], expanded, runtime