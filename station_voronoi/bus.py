import csv
import hashlib
import json
import os
import time

import requests

SPARQL = "https://query.wikidata.org/sparql"
HEADERS = {"User-Agent": "station-voronoi/0.1 (https://github.com/kavigupta/station-voronoi)", "Accept": "application/sparql-results+json"}
BUS_STATION, BUS_STOP = "Q494829", "Q953806"
FIELDS = ["wikidata", "name", "lon", "lat"]
QUERY = f"""
SELECT ?item (SAMPLE(?label) AS ?name) (SAMPLE(?loc) AS ?point) WHERE {{
  VALUES ?kind {{ wd:{BUS_STATION} wd:{BUS_STOP} }}
  ?item wdt:P31 ?kind; wdt:P17 wd:Q30; wdt:P625 ?loc.
  ?article schema:about ?item; schema:isPartOf <https://en.wikipedia.org/>.
  ?item rdfs:label ?label. FILTER(lang(?label) = "en")
  FILTER NOT EXISTS {{ ?item wdt:P576|wdt:P3999 [] }}
}}
GROUP BY ?item
"""


def sparql(query, cache_dir):
    path = os.path.join(cache_dir, hashlib.sha256(query.encode()).hexdigest() + ".json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    for attempt in range(6):
        response = requests.get(SPARQL, params={"query": query}, headers=HEADERS, timeout=120)
        if response.status_code == 200:
            break
        time.sleep(10 * (attempt + 1))
    else:
        response.raise_for_status()
    os.makedirs(cache_dir, exist_ok=True)
    with open(path + ".tmp", "w") as f:
        f.write(response.text)
    os.replace(path + ".tmp", path)
    return response.json()


def rows(bindings):
    """Rows sorted by wikidata item; `Point(lon lat)` literals give the coordinates."""
    out = []
    for b in bindings:
        lon, lat = b["point"]["value"].removeprefix("Point(").removesuffix(")").split()
        out.append(dict(wikidata=b["item"]["value"].rsplit("/", 1)[1], name=b["name"]["value"], lon=float(lon), lat=float(lat)))
    return sorted(out, key=lambda r: int(r["wikidata"][1:]))


def fetch(data_dir, cache_dir):
    stations = rows(sparql(QUERY, cache_dir)["results"]["bindings"])
    os.makedirs(data_dir, exist_ok=True)
    with open(os.path.join(data_dir, "bus_stations.csv"), "w", newline="") as f:
        writer = csv.DictWriter(f, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(stations)
