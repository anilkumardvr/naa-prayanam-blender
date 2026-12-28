"""Environment registry. An environment is `build(coll, params) -> dict of animatable handles`."""
from importlib import import_module

REGISTRY = {"village_lane": "village_lane"}
# Planned; validation rejects these until they are actually built, so an episode can never silently render an empty set.
PLANNED = ["classroom", "college_campus", "playground", "bus_stop", "railway_station", "indian_city", "airport", "toronto_street",
           "apartment", "office", "gym", "indian_house_interior"]


def build(name, coll, params=None):
    if name not in REGISTRY:
        raise ValueError(f"environment '{name}' is not built yet; available: {sorted(REGISTRY)}")
    return import_module(f".{REGISTRY[name]}", __name__).build(coll, params or {})
