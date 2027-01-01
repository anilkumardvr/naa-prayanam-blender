"""Environment registry. An environment is `build(coll, params) -> dict of animatable handles`."""
from importlib import import_module

REGISTRY = {n: n for n in ("village_lane", "school_yard", "school_gate", "home_interior", "neighbour_tv", "village_road", "guava_garden", "railway_banyan")}
# Planned; validation rejects these until they are actually built, so an episode can never silently render an empty set.
PLANNED = ["classroom", "college_campus", "bus_stop", "railway_station", "indian_city", "airport", "toronto_street",
           "apartment", "office", "gym"]


def build(name, coll, params=None):
    if name not in REGISTRY:
        raise ValueError(f"environment '{name}' is not built yet; available: {sorted(REGISTRY)}")
    return import_module(f".{REGISTRY[name]}", __name__).build(coll, params or {})
