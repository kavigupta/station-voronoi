import os
import re

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

EARTH_RADIUS = 6_371_000
# entries under one name this close are one station, e.g. a station's node, platform way and relation
SAME_STATION_METERS = 500
LINE_METERS = 200
STREET = re.compile(r"\b(?:Street|St|Road|Rd|Avenue|Ave|Boulevard|Blvd|Drive|Lane|Way|Place|Parkway|Highway)\b")
FIELDS = ["station_id", "name", "lon", "lat", "lines", "views", "wikidata", "osm_ids", "dropped"]


def unit_xyz(lon, lat):
    """Points on a sphere of EARTH_RADIUS, so chord lengths are distances in meters at station scales."""
    lon, lat = np.radians(lon), np.radians(lat)
    return EARTH_RADIUS * np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], axis=1)


def components(n, pairs):
    pairs = np.asarray(sorted(pairs), dtype=int).reshape(-1, 2)
    return connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n)), directed=False)[1]


def why_dropped(entries):
    return np.select(
        [
            entries.name == "",
            entries.usage == "tourism",
            entries.disused == "yes",
            entries.historic == "yes",
            entries.station == "miniature",
        ],
        ["no name", "tourist railway", "disused", "historic", "miniature railway"],
        "",
    )


def group(entries, views):
    """One row per station: entries sharing a name within SAME_STATION_METERS of each other."""
    xyz = unit_xyz(entries.lon.values, entries.lat.values)
    pairs = [(i, j) for i, j in cKDTree(xyz).query_pairs(SAME_STATION_METERS) if entries.name.iat[i] == entries.name.iat[j]]
    entries = entries.assign(station=components(len(entries), pairs), views=entries.wikidata.map(views).fillna(0).astype(int))
    # the entry with the most views supplies the wikidata item
    entries = entries.sort_values(["station", "views"], ascending=[True, False])
    return entries.groupby("station", sort=False).agg(
        name=("name", "first"),
        lon=("lon", "mean"),
        lat=("lat", "mean"),
        views=("views", "max"),
        wikidata=("wikidata", "first"),
        osm_ids=("osm_key", lambda keys: " ".join(sorted(keys))),
    )


def line_groups(stops):
    """Each stop's line, with routes that share any stop node (interlined routes) as one line."""
    routes = stops.route_id.values
    ids, route_index = np.unique(routes, return_inverse=True)
    by_node = pd.Series(route_index).groupby(stops.node_id.values).unique()
    pairs = {(a[0], b) for a in by_node for b in a[1:]}
    return ids[components(len(ids), pairs)][route_index]


def count_lines(stations, stops):
    line = line_groups(stops)
    tree = cKDTree(unit_xyz(stops.lon.values, stops.lat.values))
    near = tree.query_ball_point(unit_xyz(stations.lon.values, stations.lat.values), LINE_METERS)
    return np.array([len(set(line[i])) for i in near])


def build(data_dir):
    entries = pd.read_csv(os.path.join(data_dir, "osm_stations.csv"), dtype=str, keep_default_na=False)
    entries[["lon", "lat"]] = entries[["lon", "lat"]].astype(float)
    entries["osm_key"] = entries.osm_type + "/" + entries.osm_id
    stops = pd.read_csv(os.path.join(data_dir, "line_stops.csv"))
    views = pd.read_csv(os.path.join(data_dir, "pageviews.csv")).set_index("wikidata").views

    reason = why_dropped(entries)
    stations = group(entries[reason == ""].reset_index(drop=True), views)
    stations["lines"] = count_lines(stations, stops)
    stations["dropped"] = np.where(stations.name.str.contains(STREET) & (stations.lines < 2), "street name, not a transfer", "")
    dropped = entries[reason != ""].assign(dropped=reason[reason != ""], lines=0, views=0, osm_ids=lambda e: e.osm_key)
    table = pd.concat([stations, dropped], ignore_index=True)
    table = table.sort_values(["dropped", "lat", "lon", "name"]).reset_index(drop=True)
    table["station_id"] = np.arange(len(table))
    table[FIELDS].to_csv(os.path.join(data_dir, "stations.csv"), index=False, lineterminator="\n")
