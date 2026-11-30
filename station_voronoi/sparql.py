import hashlib
import json
import os
import time

import requests

HEADERS = {"User-Agent": "station-voronoi/0.1 (https://github.com/kavigupta/station-voronoi)", "Accept": "application/sparql-results+json"}


def sparql(endpoint, query, cache_dir):
    """The JSON response to `query`, cached in `cache_dir` by the query's hash."""
    path = os.path.join(cache_dir, hashlib.sha256(query.encode()).hexdigest() + ".json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    for attempt in range(6):
        response = requests.get(endpoint, params={"query": query}, headers=HEADERS, timeout=300)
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
