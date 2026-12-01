from station_voronoi.cached_queries import WIKIDATA, sparql
from station_voronoi.regions import REGIONS

BUS_STATION, BUS_STOP = "Q494829", "Q953806"
QUERY = f"""
SELECT ?item (SAMPLE(?label) AS ?name) (SAMPLE(?loc) AS ?point) WHERE {{
  VALUES ?kind {{ wd:{BUS_STATION} wd:{BUS_STOP} }}
  VALUES ?country {{ {" ".join(f"wd:{r.wikidata}" for r in REGIONS)} }}
  ?item wdt:P31 ?kind; wdt:P17 ?country; wdt:P625 ?loc.
  ?article schema:about ?item; schema:isPartOf <https://en.wikipedia.org/>.
  ?item rdfs:label ?label. FILTER(lang(?label) = "en")
}}
GROUP BY ?item
"""


def rows(bindings):
    """Stop rows, sorted by item; `Point(lon lat)` literals give the coordinates."""
    out = []
    for b in bindings:
        lon, lat = b["point"]["value"].removeprefix("Point(").removesuffix(")").split()
        item = b["item"]["value"].rsplit("/", 1)[1]
        out.append(dict(source="wikidata", name=b["name"]["value"], lon=float(lon), lat=float(lat), bus="yes", wikidata=item))
    return sorted(out, key=lambda r: int(r["wikidata"][1:]))


def bus_stops(cache_dir):
    return rows(sparql(WIKIDATA, QUERY, cache_dir))
