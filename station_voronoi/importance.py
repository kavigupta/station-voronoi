import os

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from station_voronoi import impute
from station_voronoi.spatial import components, unit_xyz

LINE_METERS = 200
FIELDS = [
    "source",
    "osm_type",
    "osm_id",
    "wikidata",
    "name",
    "mode",
    "lon",
    "lat",
    "line_ids",
    "lines",
    "views",
    "daily_boardings",
    "boardings_source",
    "dropped",
]


def line_groups(routes):
    """Each stop's line, with routes that share any stop node (interlined routes) as one line."""
    ids, route_index = np.unique(routes.route_id.values, return_inverse=True)
    by_node = pd.Series(route_index).groupby(routes.node_id.values).unique()
    pairs = {(a[0], b) for a in by_node for b in a[1:]}
    return ids[components(len(ids), pairs)][route_index]


def nearby_lines(stops, routes):
    """Space-separated lines with a stop within LINE_METERS of each stop, each named by one of its route relations."""
    line = line_groups(routes)
    tree = cKDTree(unit_xyz(routes.lon.values, routes.lat.values))
    near = tree.query_ball_point(unit_xyz(stops.lon.values, stops.lat.values), LINE_METERS)
    return np.array([" ".join(map(str, sorted(set(line[i])))) for i in near], dtype=object)


def why_dropped(stops, wiki):
    rail = stops["mode"] == "rail"
    rail_items = stops.wikidata[rail & (stops.wikidata != "")]
    return np.select(
        [
            stops.name == "",
            stops.usage == "tourism",
            stops.disused == "yes",
            stops.historic == "yes",
            stops.station == "miniature",
            ~rail & stops.wikidata.isin(rail_items),
            ~rail & ~stops.wikidata.isin(wiki.index),
        ],
        [
            "no name",
            "tourist railway",
            "disused",
            "historic",
            "miniature railway",
            "bus item is a rail station's",
            "no English article",
        ],
        "",
    )


def build(data_dir):
    stops = pd.read_csv(os.path.join(data_dir, "stops.csv"), dtype=str, keep_default_na=False)
    stops[["lon", "lat"]] = stops[["lon", "lat"]].astype(float)
    routes = pd.read_csv(os.path.join(data_dir, "routes.csv"))
    wiki = pd.read_csv(os.path.join(data_dir, "wikipedia.csv")).set_index("wikidata")

    stops["mode"] = np.where(stops.railway != "", "rail", "bus")
    stops["line_ids"] = np.where(stops["mode"] == "rail", nearby_lines(stops, routes), "")
    stops["lines"] = stops.line_ids.str.split().str.len()
    stops["views"] = stops.wikidata.map(wiki.views).fillna(0).astype(int)
    stops["boardings"] = stops.wikidata.map(wiki.daily_boardings)
    stops["boardings_source"] = stops.wikidata.map(wiki.boardings_original_unit).fillna("")
    stops["dropped"] = why_dropped(stops, wiki)
    kept = stops.dropped == ""
    stops.loc[kept, ["boardings", "boardings_source"]] = impute.fill_boardings(stops[kept])[["boardings", "boardings_source"]]
    stops.loc[~kept, ["boardings", "boardings_source"]] = [np.nan, ""]
    stops = stops.rename(columns={"boardings": "daily_boardings"})
    stops[FIELDS].to_csv(os.path.join(data_dir, "stops_with_importance.csv"), index=False, lineterminator="\n")
