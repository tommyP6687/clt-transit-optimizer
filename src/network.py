"""Represents a bus network (list of routes) as one individual for the genetic algorithm
"""
import random
from graph_search import haversine_km, MIN_EDGE_MINUTES

# a stop can only be added to a route (or moved) if it's within this many km of the route's current stop
MAX_STEP_KM = 1.0

class Network:
    # shared by every network (filled in once by setup)
    coords = {}   # stop_id -> (lat, lon)
    riders = {}   # stop_id -> average boardings + alightings
    nearby = {}   # stop_id -> list of stops within MAX_STEP_KM
    avg_speed = 0 # average speed of the starting network (km/min)
    
    def __init__(self, routes):
        # same format as routes.json, so it can go straight into evaluate()
        self.routes = routes
    
    @classmethod
    def setup(cls, routes, coords, riders):
        """Stores the data that every network needs (stop locations, ridership, nearby stops, average speed)"""
        cls.coords = coords
        cls.riders = riders
        cls.nearby = {
            a: [b for b in riders if b != a and cls.distance(a, b) <= MAX_STEP_KM]
            for a in riders
        }
        km = sum(cls.distance(a, b) for r in routes for a, b in zip(r["stops"], r["stops"][1:]))
        minutes = sum(max(m, MIN_EDGE_MINUTES) for r in routes for m in r["segment_minutes"])
        cls.avg_speed = km / minutes
    
    @classmethod
    def distance(cls, a, b):
        """Distance (km) between two stops"""
        return haversine_km(*cls.coords[a], *cls.coords[b])
    
    @classmethod
    def random_network(cls, start, max_changes=10):
        """Copies the starting network and makes 1 to max_changes random changes to it"""
        network = start
        for _ in range(random.randint(1, max_changes)):
            network = network.mutate()
        return network
    
    def copy(self):
        """Copies the network so changing a child never changes its parent"""
        return Network([
            {**r, "stops": list(r["stops"]), "segment_minutes": list(r["segment_minutes"])}
            for r in self.routes
        ])
    
    def key(self):
        """Every route's stops in order, for spotting duplicate networks (like inorder() for trees)"""
        return tuple(tuple(r["stops"]) for r in self.routes)
    
    def total_minutes(self):
        """Minutes to drive every route once (like tree_size() for trees)"""
        return sum(sum(r["segment_minutes"]) for r in self.routes)
    
    def mutate(self):
        """Returns a copy with one random change: add a stop, remove a stop, or move a stop"""
        child = self.copy()
        route = random.choice(child.routes)
        change = random.choice(["add", "remove", "move"])
        
        if change == "add":
            child.add_stop(route, random.randrange(len(route["stops"]) - 1))
        elif change == "remove":
            child.remove_stop(route, random.randrange(len(route["stops"])))
        elif len(route["stops"]) > 2:
            # move = remove a middle stop, then add a nearby one in the same spot
            i = random.randrange(1, len(route["stops"]) - 1)
            old_stop = route["stops"][i]
            child.remove_stop(route, i)
            child.add_stop(route, i - 1, near=old_stop, skip=old_stop)
        return child
    
    def add_stop(self, route, i, near=None, skip=None):
        """Adds a nearby stop between stops i and i + 1 of a route (busier stops are picked more often)"""
        a, b = route["stops"][i], route["stops"][i + 1]
        options = [s for s in self.nearby[near or a] if s not in route["stops"] and s != skip]
        if not options:
            return
        new = random.choices(options, weights=[self.riders[s] + 0.01 for s in options])[0]
        
        # the bus drives the detour at the speed it had on this hop, but never faster than average
        # (0-minute hops in the schedule look very fast, so detours there would be almost free)
        minutes = max(route["segment_minutes"][i], MIN_EDGE_MINUTES)
        speed = min(self.distance(a, b) / minutes, self.avg_speed) or self.avg_speed
        
        route["stops"].insert(i + 1, new)
        route["segment_minutes"][i:i + 1] = [
            max(self.distance(a, new) / speed, MIN_EDGE_MINUTES),
            max(self.distance(new, b) / speed, MIN_EDGE_MINUTES),
        ]
    
    def remove_stop(self, route, i):
        """Removes stop i from a route (a route always keeps at least 2 stops)"""
        stops, minutes = route["stops"], route["segment_minutes"]
        if len(stops) <= 2:
            return
        
        if i == 0:
            minutes.pop(0)
        elif i == len(stops) - 1:
            minutes.pop()
        else:
            # join the two hops around the stop, driving at the same speed as before
            a, old, b = stops[i - 1], stops[i], stops[i + 1]
            km = self.distance(a, old) + self.distance(old, b)
            joined = sum(max(m, MIN_EDGE_MINUTES) for m in minutes[i - 1:i + 1])
            if km > 0:
                joined = joined * self.distance(a, b) / km
            minutes[i - 1:i + 1] = [max(joined, MIN_EDGE_MINUTES)]
        stops.pop(i)
    
    def crossover(self, other):
        """Returns two children: each route comes from one parent in child 1 and from the other parent in child 2"""
        child1, child2 = self.copy(), other.copy()
        for i in range(len(child1.routes)):
            if random.random() < 0.5:
                child1.routes[i], child2.routes[i] = child2.routes[i], child1.routes[i]
        return child1, child2
