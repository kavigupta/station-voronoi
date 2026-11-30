import csv
import hashlib
import json
import os
import re
import time

import requests

from station_voronoi import wikidata
from station_voronoi.sparql import sparql

MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
HEADERS = {"User-Agent": "station-voronoi/0.1"}
AREAS = {"US": 'area["ISO3166-1"="US"][admin_level=2]', "PR": 'area["ISO3166-1"="PR"][admin_level=2]'}
QLEVER = "https://qlever.dev/api/osm-planet"
# relations 148838 and 4422604 are the US and Puerto Rico
BUS_QUERY = """
PREFIX osmkey: <https://www.openstreetmap.org/wiki/Key:>
PREFIX geo: <http://www.opengis.net/ont/geosparql#>
PREFIX ogc: <http://www.opengis.net/rdf#>
PREFIX osmrel: <https://www.openstreetmap.org/relation/>
SELECT DISTINCT ?osm ?name ?wd ?wkt ?railway ?network ?operator WHERE {
  VALUES ?country { osmrel:148838 osmrel:4422604 }
  { ?osm osmkey:highway "bus_stop" } UNION { ?osm osmkey:amenity "bus_station" } UNION { ?osm osmkey:bus "yes" }
  ?osm osmkey:wikidata ?wd ; osmkey:name ?name ; ogc:sfIntersects ?country ; geo:hasGeometry/geo:asWKT ?wkt .
  OPTIONAL { ?osm osmkey:railway ?railway }
  OPTIONAL { ?osm osmkey:network ?network }
  OPTIONAL { ?osm osmkey:operator ?operator }
}
"""
STATION_RAILWAY = ("station", "halt", "tram_stop")
LINE_ROUTES = ("subway", "light_rail", "tram")
FIELDS = [
    "source",
    "osm_type",
    "osm_id",
    "name",
    "lon",
    "lat",
    "railway",
    "station",
    "bus",
    "network",
    "operator",
    "wikidata",
    "usage",
    "disused",
    "historic",
]
LINE_STOP_FIELDS = ["route_id", "route", "ref", "node_id", "lon", "lat"]


def overpass(query, cache_dir):
    """The JSON response to `query`, cached in `cache_dir` by the query's hash."""
    path = os.path.join(cache_dir, hashlib.sha256(query.encode()).hexdigest() + ".json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    for attempt in range(12):
        try:
            response = requests.post(MIRRORS[attempt % len(MIRRORS)], data={"data": query}, headers=HEADERS, timeout=900)
            # a query that runs out of time or memory still answers 200, with the error in a remark
            if response.status_code == 200 and "runtime error" not in response.json().get("remark", ""):
                break
        except (requests.RequestException, ValueError):
            pass
        # busy servers answer 429, 502 or 504, or not at all
        time.sleep(10 * (attempt + 1))
    else:
        raise RuntimeError(f"no Overpass mirror answered {query}")
    os.makedirs(cache_dir, exist_ok=True)
    with open(path + ".tmp", "w") as f:
        f.write(response.text)
    os.replace(path + ".tmp", path)
    return response.json()


def stations_query(area):
    railway = "|".join(STATION_RAILWAY)
    return f'[out:json][timeout:900];{area}->.a;nwr["railway"~"^({railway})$"](area.a);out center tags;'


def bus_rows(cache_dir):
    """Named bus stops, stations and platforms with a Wikidata item, from QLever, since Overpass times out filtering every US bus stop."""
    bindings = sparql(QLEVER, BUS_QUERY, cache_dir)["results"]["bindings"]
    rows = []
    for b in bindings:
        osm_type, osm_id = b["osm"]["value"].rsplit("/", 2)[1:]
        lon, lat = centroid(b["wkt"]["value"])
        tags = {k: b[k]["value"] for k in ("railway", "network", "operator") if k in b}
        rows.append(
            dict(
                source="osm",
                osm_type=osm_type,
                osm_id=int(osm_id),
                name=b["name"]["value"],
                lon=lon,
                lat=lat,
                bus="yes",
                wikidata=b["wd"]["value"],
                **tags,
            )
        )
    return rows


def centroid(wkt):
    """The mean of a WKT geometry's vertices, which is close enough to its center for a stop."""
    xy = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", wkt)]
    return sum(xy[0::2]) / (len(xy) // 2), sum(xy[1::2]) / (len(xy) // 2)


def routes_query(area):
    routes = "|".join(LINE_ROUTES)
    return f'[out:json][timeout:900];{area}->.a;rel["route"~"^({routes})$"](area.a)->.r;.r out body;node(r.r);out;'


def station_rows(elements):
    rows = []
    for e in elements:
        tags, point = e.get("tags", {}), e.get("center", e)
        if "lat" not in point:
            continue
        rows.append(
            dict(
                source="osm",
                osm_type=e["type"],
                osm_id=e["id"],
                name=tags.get("name", ""),
                lon=point["lon"],
                lat=point["lat"],
                railway=tags.get("railway", ""),
                station=tags.get("station", ""),
                bus="yes" if tags.get("highway") == "bus_stop" or tags.get("amenity") == "bus_station" or tags.get("bus") == "yes" else "",
                network=tags.get("network", ""),
                operator=tags.get("operator", ""),
                wikidata=tags.get("wikidata", ""),
                usage=tags.get("usage", ""),
                disused="yes" if any(k.startswith(("disused", "abandoned")) for k in tags) else "",
                historic="yes" if "railway:historic" in tags or tags.get("historic") == "railway_station" else "",
            )
        )
    return rows


def stop_rows(elements):
    """One row per node member of each route relation."""
    nodes = {e["id"]: e for e in elements if e["type"] == "node"}
    rows = []
    for r in elements:
        if r["type"] != "relation":
            continue
        tags = r.get("tags", {})
        for m in r.get("members", []):
            if m["type"] == "node" and m["ref"] in nodes:
                node = nodes[m["ref"]]
                rows.append(
                    dict(
                        route_id=r["id"],
                        route=tags.get("route", ""),
                        ref=tags.get("ref") or tags.get("name", ""),
                        node_id=node["id"],
                        lon=node["lon"],
                        lat=node["lat"],
                    )
                )
    return rows


def write_csv(path, rows, fields, key):
    """Writes rows without duplicates, sorted by `key` so reruns give identical files."""
    unique = {tuple(row.get(f, "") for f in key): row for row in rows}
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fields, restval="", lineterminator="\n")
        writer.writeheader()
        writer.writerows(unique[k] for k in sorted(unique))


def fetch(data_dir, cache_dir):
    stops, line_stops = wikidata.bus_stops(os.path.join(cache_dir, "sparql")), []
    for name, area in AREAS.items():
        print(f"fetching {name}", flush=True)
        overpass_cache = os.path.join(cache_dir, "overpass")
        stops += station_rows(overpass(stations_query(area), overpass_cache)["elements"])
        line_stops += stop_rows(overpass(routes_query(area), overpass_cache)["elements"])
    rail = {(r["osm_type"], r["osm_id"]) for r in stops if r["source"] == "osm"}
    stops += [r for r in bus_rows(os.path.join(cache_dir, "sparql")) if (r["osm_type"], r["osm_id"]) not in rail]
    write_csv(os.path.join(data_dir, "stops.csv"), stops, FIELDS, ("source", "osm_type", "osm_id", "wikidata"))
    write_csv(os.path.join(data_dir, "line_stops.csv"), line_stops, LINE_STOP_FIELDS, ("route_id", "node_id"))
