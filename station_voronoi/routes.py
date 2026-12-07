import os

from station_voronoi.cached_queries import overpass
from station_voronoi.osm import write_csv
from station_voronoi.regions import REGIONS

LINE_ROUTES = ("subway", "light_rail", "tram")
FIELDS = ["route_id", "route", "ref", "sequence", "node_id", "lon", "lat"]


def query(area):
    routes = "|".join(LINE_ROUTES)
    return f'[out:json][timeout:900];{area}->.a;rel["route"~"^({routes})$"](area.a)->.r;.r out body;node(r.r);out;'


def rows(elements):
    """One row per node member of each route relation, numbered in the relation's order."""
    nodes = {e["id"]: e for e in elements if e["type"] == "node"}
    out = []
    for r in elements:
        if r["type"] != "relation":
            continue
        tags = r.get("tags", {})
        members = [nodes[m["ref"]] for m in r.get("members", []) if m["type"] == "node" and m["ref"] in nodes]
        for sequence, node in enumerate(members):
            out.append(
                dict(
                    route_id=r["id"],
                    route=tags.get("route", ""),
                    ref=tags.get("ref") or tags.get("name", ""),
                    sequence=sequence,
                    node_id=node["id"],
                    lon=node["lon"],
                    lat=node["lat"],
                )
            )
    return out


def fetch(data_dir, cache_dir):
    routes = []
    for region in REGIONS:
        print(f"fetching {region.iso}", flush=True)
        routes += rows(overpass(query(region.overpass_area), os.path.join(cache_dir, "overpass"))["elements"])
    write_csv(os.path.join(data_dir, "routes.csv"), routes, FIELDS, ("route_id", "sequence"))
