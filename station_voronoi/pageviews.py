import csv
import hashlib
import json
import os
import time

import requests

HEADERS = {"User-Agent": "station-voronoi/0.1"}
WIKIDATA = "https://www.wikidata.org/w/api.php"
WIKIPEDIA = "https://en.wikipedia.org/w/api.php"
DAYS = 60
# larger pageview batches come back with continuations that drop titles
PAGEVIEW_BATCH = 10
WIKIDATA_BATCH = 50


def get(url, params, cache_dir):
    """The JSON response to a GET, cached in `cache_dir` by its parameters."""
    key = json.dumps([url, sorted(params.items())])
    path = os.path.join(cache_dir, hashlib.sha256(key.encode()).hexdigest() + ".json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    for attempt in range(6):
        response = requests.get(url, params=params, headers=HEADERS, timeout=60)
        if response.status_code != 429:
            break
        time.sleep(10 * (attempt + 1))
    response.raise_for_status()
    os.makedirs(cache_dir, exist_ok=True)
    with open(path + ".tmp", "w") as f:
        f.write(response.text)
    os.replace(path + ".tmp", path)
    return response.json()


def titles(qids, cache_dir):
    """English Wikipedia title of each Wikidata item that has one."""
    result = {}
    for i in range(0, len(qids), WIKIDATA_BATCH):
        params = dict(
            action="wbgetentities", ids="|".join(qids[i : i + WIKIDATA_BATCH]), props="sitelinks", sitefilter="enwiki", format="json"
        )
        for qid, entity in get(WIKIDATA, params, cache_dir)["entities"].items():
            link = entity.get("sitelinks", {}).get("enwiki")
            if link:
                result[qid] = link["title"]
    return result


def views(batch, cache_dir):
    """Views over the last DAYS days of each title in `batch`, following redirects."""
    params = dict(action="query", prop="pageviews", pvipdays=DAYS, titles="|".join(batch), redirects=1, format="json", formatversion=2)
    query = get(WIKIPEDIA, params, cache_dir)["query"]
    target = {t: t for t in batch}
    for step in query.get("normalized", []) + query.get("redirects", []):
        for title, now in target.items():
            if now == step["from"]:
                target[title] = step["to"]
    totals = {page["title"]: sum(v or 0 for v in page.get("pageviews", {}).values()) for page in query["pages"]}
    return {title: totals.get(now, 0) for title, now in target.items()}


def fetch(data_dir, cache_dir):
    with open(os.path.join(data_dir, "osm_stations.csv")) as f:
        qids = sorted({row["wikidata"] for row in csv.DictReader(f) if row["wikidata"].startswith("Q")})
    title = titles(qids, os.path.join(cache_dir, "wikidata"))
    names = sorted(set(title.values()))
    total = {}
    for i in range(0, len(names), PAGEVIEW_BATCH):
        total |= views(names[i : i + PAGEVIEW_BATCH], os.path.join(cache_dir, "pageviews"))
    # batches sometimes leave a page's views out, so zeros are asked for again one title at a time
    for name in [n for n, v in total.items() if v == 0]:
        total |= views([name], os.path.join(cache_dir, "pageviews_single"))
    with open(os.path.join(data_dir, "pageviews.csv"), "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["wikidata", "title", "views"])
        writer.writerows((qid, title[qid], total[title[qid]]) for qid in qids if qid in title)
