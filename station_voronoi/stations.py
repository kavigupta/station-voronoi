import os
import re

import numpy as np
import pandas as pd
from scipy.optimize import isotonic_regression
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

EARTH_RADIUS = 6_371_000
# entries under one name this close are one station, e.g. a station's node, platform way and relation
SAME_STATION_METERS = 500
LINE_METERS = 200
# a stated count this many times what the station's views predict is taken to be a mistake in the infobox
IMPLAUSIBLE = 100
STREET = re.compile(r"\b(?:Street|St|Road|Rd|Avenue|Ave|Boulevard|Blvd|Drive|Lane|Way|Place|Parkway|Highway)\b")
FIELDS = ["station_id", "name", "mode", "lon", "lat", "lines", "views", "boardings", "boardings_source", "wikidata", "osm_ids", "dropped"]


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


def group(entries, wiki):
    """One row per station: entries sharing a name within SAME_STATION_METERS of each other."""
    xyz = unit_xyz(entries.lon.values, entries.lat.values)
    pairs = [(i, j) for i, j in cKDTree(xyz).query_pairs(SAME_STATION_METERS) if entries.name.iat[i] == entries.name.iat[j]]
    entries = entries.assign(
        station=components(len(entries), pairs),
        views=entries.wikidata.map(wiki.views).fillna(0).astype(int),
        boardings=entries.wikidata.map(wiki.boardings),
        boardings_source=entries.wikidata.map(wiki.boardings_unit).fillna(""),
    )
    # the entry with the most views supplies the wikidata item
    entries = entries.sort_values(["station", "views"], ascending=[True, False])
    return entries.groupby("station", sort=False).agg(
        name=("name", "first"),
        lon=("lon", "mean"),
        lat=("lat", "mean"),
        views=("views", "max"),
        boardings=("boardings", "first"),
        boardings_source=("boardings_source", "first"),
        wikidata=("wikidata", "first"),
        osm_ids=("osm_key", lambda keys: " ".join(sorted(keys))),
    )


def bus_stations(bus, rail_items, wiki):
    """One row per Wikidata item of the bus stops that is not a rail station's and has an English article."""
    bus = bus[~bus.wikidata.isin(rail_items) & bus.wikidata.isin(wiki.index)]
    # an item's OpenStreetMap objects, when it has any, give its name and position
    in_osm = bus.wikidata.isin(bus.wikidata[bus.source == "osm"])
    bus = bus[(bus.source == "osm") | ~in_osm].sort_values(["wikidata", "osm_type", "osm_id"])
    xyz = unit_xyz(bus.lon.values, bus.lat.values)
    center = pd.DataFrame(xyz).groupby(bus.wikidata.values).transform("mean").values
    # items tagged on objects far apart are agencies or streets, not stops
    spread = pd.Series(np.linalg.norm(xyz - center, axis=1)).groupby(bus.wikidata.values).max()
    bus = bus[bus.wikidata.map(spread).values <= SAME_STATION_METERS]
    grouped = bus.groupby("wikidata", as_index=False).agg(
        name=("name", "first"),
        lon=("lon", "mean"),
        lat=("lat", "mean"),
        osm_ids=("osm_key", lambda keys: " ".join(k for k in keys if k != "/")),
    )
    return grouped.assign(
        views=grouped.wikidata.map(wiki.views).fillna(0).astype(int),
        boardings=grouped.wikidata.map(wiki.boardings),
        boardings_source=grouped.wikidata.map(wiki.boardings_unit).fillna(""),
        lines=0,
    )


def views_fit(views, boardings):
    """Boardings predicted from views by the nondecreasing fit of log boardings on log views."""
    known = np.isfinite(boardings) & (boardings > 0)
    x, y = np.log1p(views[known]), np.log(boardings[known])
    order = np.argsort(x, kind="stable")
    fit = isotonic_regression(y[order]).x
    # equal views must get one estimate, so the fit is averaged over ties before interpolating
    xs, inverse = np.unique(x[order], return_inverse=True)
    ys = np.bincount(inverse, fit) / np.bincount(inverse)
    return np.exp(np.interp(np.log1p(views), xs, ys))


def impute_boardings(views, boardings):
    """Boardings, and whether each was estimated from views because it was missing or implausible."""
    predicted = views_fit(views, boardings)
    estimated = ~(boardings > 0) | (boardings > IMPLAUSIBLE * predicted)
    predicted = views_fit(views, np.where(estimated, np.nan, boardings))
    return np.where(estimated, predicted, boardings), estimated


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
    all_stops = pd.read_csv(os.path.join(data_dir, "stops.csv"), dtype=str, keep_default_na=False)
    all_stops[["lon", "lat"]] = all_stops[["lon", "lat"]].astype(float)
    all_stops["osm_key"] = all_stops.osm_type + "/" + all_stops.osm_id
    entries = all_stops[all_stops.railway != ""].reset_index(drop=True)
    stops = pd.read_csv(os.path.join(data_dir, "line_stops.csv"))
    wiki = pd.read_csv(os.path.join(data_dir, "wikipedia.csv")).set_index("wikidata")

    reason = why_dropped(entries)
    stations = group(entries[reason == ""].reset_index(drop=True), wiki)
    stations["lines"] = count_lines(stations, stops)
    bus = bus_stations(all_stops[(all_stops.railway == "") & (all_stops.bus == "yes")], entries.wikidata, wiki)
    stations = pd.concat([stations.assign(mode="rail"), bus.assign(mode="bus")], ignore_index=True)
    stations["dropped"] = np.where(stations.name.str.contains(STREET) & (stations.lines < 2), "street name, not a transfer", "")
    # bus and rail ridership relate to views differently, so each mode gets its own fit
    boardings, estimated = np.empty(len(stations)), np.empty(len(stations), bool)
    for mode in ("rail", "bus"):
        rows = (stations["mode"] == mode).values
        boardings[rows], estimated[rows] = impute_boardings(stations.views.values[rows], stations.boardings.values[rows])
    stations["boardings"] = boardings.round(1)
    stations["boardings_source"] = np.where(
        stations.boardings_source == "",
        "estimated from views",
        np.where(estimated, "estimated from views, infobox implausible", stations.boardings_source),
    )
    dropped = entries[reason != ""].assign(dropped=reason[reason != ""], mode="rail", lines=0, views=0, osm_ids=lambda e: e.osm_key)
    table = pd.concat([stations, dropped], ignore_index=True)
    table = table.sort_values(["dropped", "lat", "lon", "name"]).reset_index(drop=True)
    table["station_id"] = np.arange(len(table))
    table[FIELDS].to_csv(os.path.join(data_dir, "stations.csv"), index=False, lineterminator="\n")
