import csv
import os
import re

from station_voronoi.cached_queries import mediawiki, mediawiki_entities, mediawiki_pages
from station_voronoi.infobox import ridership

WIKIDATA = "https://www.wikidata.org/w/api.php"
WIKIPEDIA = "https://en.wikipedia.org/w/api.php"
DAYS = 60
STATION = re.compile(r"\bstations?\b", re.I)


def titles(qids, cache_dir):
    """English Wikipedia title of each Wikidata item that has one."""
    entities = mediawiki_entities(WIKIDATA, dict(props="sitelinks", sitefilter="enwiki"), qids, cache_dir)
    return {qid: e["sitelinks"]["enwiki"]["title"] for qid, e in entities.items() if "enwiki" in e.get("sitelinks", {})}


def views(names, cache_dir):
    """Views over the last DAYS days of each title in `names` whose page is about stations."""
    pages = mediawiki_pages(WIKIPEDIA, dict(prop="pageviews", pvipdays=DAYS), names, cache_dir)
    kept = station_pages({title: page["title"] for title, page in pages.items()}, names)
    return {title: sum(v or 0 for v in page.get("pageviews", {}).values()) for title, page in pages.items() if title in kept}


def station_pages(page_of, names):
    """Titles whose page, after redirects, is one of `names` or has station in its title."""
    # other redirects lead to a line's or system's article, e.g. a bus rapid transit stop's
    return {title for title, page in page_of.items() if page in names or STATION.search(page)}


def lead_html(title, cache_dir):
    """Rendered HTML of the page's lead section, which holds its infobox."""
    params = dict(action="parse", page=title, prop="text", section=0, redirects=1, disablelimitreport=1, format="json", formatversion=2)
    return mediawiki(WIKIPEDIA, params, cache_dir)["parse"]["text"]


def fetch(data_dir, cache_dir):
    with open(os.path.join(data_dir, "stops.csv")) as f:
        qids = sorted({row["wikidata"] for row in csv.DictReader(f) if row["wikidata"].startswith("Q")})
    title = titles(qids, os.path.join(cache_dir, "wikidata"))
    names = sorted(set(title.values()))
    total = views(names, os.path.join(cache_dir, "pageviews"))
    found = {name: ridership(lead_html(name, os.path.join(cache_dir, "lead"))) for name in total}
    with open(os.path.join(data_dir, "wikipedia.csv"), "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["wikidata", "title", "views", "daily_boardings", "boardings_original_unit"])
        for qid in qids:
            if title.get(qid) in total:
                daily = found[title[qid]]
                writer.writerow([qid, title[qid], total[title[qid]], *(daily and (round(daily[0], 1), daily[1]) or ("", ""))])
