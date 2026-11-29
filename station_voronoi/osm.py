import csv
import hashlib
import json
import os
import time

import requests

MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
HEADERS = {"User-Agent": "station-voronoi/0.1"}
STATES = (
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD "
    "TN TX UT VT VA WA WV WI WY"
).split()
AREAS = {state: f'area["ISO3166-2"="US-{state}"][admin_level=4]' for state in STATES} | {"PR": 'area["ISO3166-1"="PR"][admin_level=2]'}
STATION_RAILWAY = ("station", "halt", "tram_stop")
LINE_ROUTES = ("subway", "light_rail", "tram")
STATION_FIELDS = [
    "osm_type",
    "osm_id",
    "name",
    "lon",
    "lat",
    "railway",
    "station",
    "network",
    "operator",
    "wikidata",
    "usage",
    "disused",
    "historic",
]
STOP_FIELDS = ["route_id", "route", "ref", "node_id", "lon", "lat"]


def overpass(query, cache_dir):
    """The JSON response to `query`, cached in `cache_dir` by the query's hash."""
    path = os.path.join(cache_dir, hashlib.sha256(query.encode()).hexdigest() + ".json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    for attempt in range(12):
        try:
            response = requests.post(MIRRORS[attempt % len(MIRRORS)], data={"data": query}, headers=HEADERS, timeout=900)
            if response.status_code == 200:
                break
        except requests.RequestException:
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
                osm_type=e["type"],
                osm_id=e["id"],
                name=tags.get("name", ""),
                lon=point["lon"],
                lat=point["lat"],
                railway=tags["railway"],
                station=tags.get("station", ""),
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
    unique = {tuple(row[f] for f in key): row for row in rows}
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(unique[k] for k in sorted(unique))


def fetch(data_dir, cache_dir):
    stations, stops = [], []
    for name, area in AREAS.items():
        print(f"fetching {name}", flush=True)
        stations += station_rows(overpass(stations_query(area), cache_dir)["elements"])
        stops += stop_rows(overpass(routes_query(area), cache_dir)["elements"])
    write_csv(os.path.join(data_dir, "osm_stations.csv"), stations, STATION_FIELDS, ("osm_type", "osm_id"))
    write_csv(os.path.join(data_dir, "line_stops.csv"), stops, STOP_FIELDS, ("route_id", "node_id"))
