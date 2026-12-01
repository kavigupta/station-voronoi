import csv
import os
import re

from station_voronoi import wikidata
from station_voronoi.cached_queries import QLEVER_OSM, overpass, sparql
from station_voronoi.regions import REGIONS

BUS_QUERY = f"""
PREFIX osmkey: <https://www.openstreetmap.org/wiki/Key:>
PREFIX geo: <http://www.opengis.net/ont/geosparql#>
PREFIX ogc: <http://www.opengis.net/rdf#>
PREFIX osmrel: <https://www.openstreetmap.org/relation/>
SELECT DISTINCT ?osm ?name ?wd ?wkt ?railway ?network ?operator WHERE {{
  VALUES ?country {{ {' '.join(f'osmrel:{r.osm_relation}' for r in REGIONS)} }}
  {{ ?osm osmkey:highway "bus_stop" }} UNION {{ ?osm osmkey:amenity "bus_station" }} UNION {{ ?osm osmkey:bus "yes" }}
  ?osm osmkey:wikidata ?wd ; osmkey:name ?name ; ogc:sfIntersects ?country ; geo:hasGeometry/geo:asWKT ?wkt .
  OPTIONAL {{ ?osm osmkey:railway ?railway }}
  OPTIONAL {{ ?osm osmkey:network ?network }}
  OPTIONAL {{ ?osm osmkey:operator ?operator }}
}}
"""
STATION_RAILWAY = ("station", "halt", "tram_stop")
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


def stations_query(area):
    railway = "|".join(STATION_RAILWAY)
    return f'[out:json][timeout:900];{area}->.a;nwr["railway"~"^({railway})$"](area.a);out center tags;'


def bus_rows(cache_dir):
    """Named bus stops, stations and platforms with a Wikidata item, from QLever, since Overpass times out filtering every US bus stop."""
    rows = []
    for b in sparql(QLEVER_OSM, BUS_QUERY, cache_dir):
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


def write_csv(path, rows, fields, key):
    """Writes rows without duplicates, sorted by `key` so reruns give identical files."""
    unique = {tuple(row.get(f, "") for f in key): row for row in rows}
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fields, restval="", lineterminator="\n")
        writer.writeheader()
        writer.writerows(unique[k] for k in sorted(unique))


def fetch(data_dir, cache_dir):
    stops = wikidata.bus_stops(os.path.join(cache_dir, "sparql"))
    for region in REGIONS:
        print(f"fetching {region.iso}", flush=True)
        stops += station_rows(overpass(stations_query(region.overpass_area), os.path.join(cache_dir, "overpass"))["elements"])
    rail = {(r["osm_type"], r["osm_id"]) for r in stops if r["source"] == "osm"}
    stops += [r for r in bus_rows(os.path.join(cache_dir, "sparql")) if (r["osm_type"], r["osm_id"]) not in rail]
    write_csv(os.path.join(data_dir, "stops.csv"), stops, FIELDS, ("source", "osm_type", "osm_id", "wikidata"))
