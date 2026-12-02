import hashlib
import json
import os
import time

import requests

OVERPASS_MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
QLEVER_OSM = "https://qlever.dev/api/osm-planet"
WIKIDATA = "https://query.wikidata.org/sparql"
HEADERS = {"User-Agent": "station-voronoi/0.1 (https://github.com/kavigupta/station-voronoi)"}


def cached(query, cache_dir, download):
    """The JSON that `download()` returns for `query`, cached in `cache_dir` by the query's hash."""
    path = os.path.join(cache_dir, hashlib.sha256(query.encode()).hexdigest() + ".json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    text = download()
    os.makedirs(cache_dir, exist_ok=True)
    with open(path + ".tmp", "w") as f:
        f.write(text)
    os.replace(path + ".tmp", path)
    return json.loads(text)


def overpass(query, cache_dir):
    def download():
        for attempt in range(12):
            try:
                response = requests.post(
                    OVERPASS_MIRRORS[attempt % len(OVERPASS_MIRRORS)], data={"data": query}, headers=HEADERS, timeout=900
                )
                # a query that runs out of time or memory still answers 200, with the error in a remark
                if response.status_code == 200 and "runtime error" not in response.json().get("remark", ""):
                    return response.text
            except (requests.RequestException, ValueError):
                pass
            # busy servers answer 429, 502 or 504, or not at all
            time.sleep(10 * (attempt + 1))
        raise RuntimeError(f"no Overpass mirror answered {query}")

    return cached(query, cache_dir, download)


def sparql(endpoint, query, cache_dir):
    def download():
        for attempt in range(6):
            response = requests.get(
                endpoint, params={"query": query}, headers=HEADERS | {"Accept": "application/sparql-results+json"}, timeout=300
            )
            if response.status_code == 200:
                return response.text
            time.sleep(10 * (attempt + 1))
        response.raise_for_status()

    return cached(query, cache_dir, download)["results"]["bindings"]


def mediawiki(url, params, cache_dir, post=False):
    def download():
        for attempt in range(6):
            if post:
                response = requests.post(url, data=params, headers=HEADERS, timeout=120)
            else:
                response = requests.get(url, params=params, headers=HEADERS, timeout=60)
            if response.status_code != 429:
                break
            time.sleep(10 * (attempt + 1))
        response.raise_for_status()
        return response.text

    return cached(json.dumps([url, sorted(params.items())]), cache_dir, download)
