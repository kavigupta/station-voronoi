from station_voronoi.sparql import sparql

ENDPOINT = "https://query.wikidata.org/sparql"
BUS_STATION, BUS_STOP = "Q494829", "Q953806"
QUERY = f"""
SELECT ?item (SAMPLE(?label) AS ?name) (SAMPLE(?loc) AS ?point) WHERE {{
  VALUES ?kind {{ wd:{BUS_STATION} wd:{BUS_STOP} }}
  ?item wdt:P31 ?kind; wdt:P17 wd:Q30; wdt:P625 ?loc.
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
    return rows(sparql(ENDPOINT, QUERY, cache_dir)["results"]["bindings"])
