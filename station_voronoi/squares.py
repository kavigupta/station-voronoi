import os

from station_voronoi import wikipedia
from station_voronoi.cached_queries import overpass
from station_voronoi.osm import write_csv
from station_voronoi.regions import REGIONS

FIELDS = ["osm_type", "osm_id", "name", "place", "wikidata", "lon", "lat", "views"]


def query(area):
    return f'[out:json][timeout:900];{area}->.a;nwr["place"]["name"~"(Square|Corner|Circle)$"](area.a);out center tags;'


def rows(elements):
    result = []
    for e in elements:
        tags, point = e["tags"], e.get("center", e)
        # most place=square objects are plazas or memorial intersections; the ones with an item are neighborhoods
        if "lat" not in point or (tags["place"] == "square" and "wikidata" not in tags):
            continue
        result.append(
            dict(
                osm_type=e["type"],
                osm_id=e["id"],
                name=tags["name"],
                place=tags["place"],
                wikidata=tags.get("wikidata", ""),
                lon=point["lon"],
                lat=point["lat"],
            )
        )
    return result


def fetch(data_dir, cache_dir):
    squares = []
    for region in REGIONS:
        print(f"fetching {region.iso}", flush=True)
        squares += rows(overpass(query(region.overpass_area), os.path.join(cache_dir, "overpass"))["elements"])
    qids = sorted({s["wikidata"] for s in squares if s["wikidata"].startswith("Q")})
    title = wikipedia.titles(qids, os.path.join(cache_dir, "wikidata"))
    views = wikipedia.views(sorted(set(title.values())), os.path.join(cache_dir, "pageviews"))
    for s in squares:
        s["views"] = views.get(title.get(s["wikidata"]), 0)
    write_csv(os.path.join(data_dir, "squares.csv"), squares, FIELDS, ("osm_type", "osm_id"))
