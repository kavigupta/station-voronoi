import os

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from station_voronoi.spatial import components, unit_xyz

# stops under one name this close are one station, e.g. a station's node, platform way and relation
SAME_STATION_METERS = 500
FIELDS = ["station_id", "name", "mode", "lon", "lat", "views", "boardings", "boardings_source", "wikidata", "osm_ids"]
SCORES = dict(
    name=("name", "first"),
    mode=("mode", "first"),
    lon=("lon", "mean"),
    lat=("lat", "mean"),
    views=("views", "max"),
    boardings=("daily_boardings", "first"),
    boardings_source=("boardings_source", "first"),
    wikidata=("wikidata", "first"),
    osm_ids=("osm_key", lambda keys: " ".join(sorted(k for k in keys if k != "/"))),
)


def station_of(stops):
    """Each stop's station: stops of one mode sharing a name within SAME_STATION_METERS of each other are one station."""
    xyz = unit_xyz(stops.lon.values, stops.lat.values)
    key = stops.name + "|" + stops["mode"]
    pairs = [(i, j) for i, j in cKDTree(xyz).query_pairs(SAME_STATION_METERS) if key.iat[i] == key.iat[j]]
    return components(len(stops), pairs)


def group(stops, station):
    """One row per station, indexed by `station`, scored by its stop with the most views."""
    stops = stops.assign(station=station).sort_values(["station", "views"], ascending=[True, False])
    return stops.groupby("station").agg(**SCORES)


def build(data_dir):
    stops = pd.read_csv(os.path.join(data_dir, "stops_with_importance.csv"), dtype=str, keep_default_na=False)
    stops = stops.astype(dict(lon=float, lat=float, views=int))
    stops["daily_boardings"] = stops.daily_boardings.astype(float)
    stops["osm_key"] = stops.osm_type + "/" + stops.osm_id
    stations = group(stops, station_of(stops))
    stations = stations.sort_values(["lat", "lon", "name"]).reset_index(drop=True)
    stations["station_id"] = np.arange(len(stations))
    stations[FIELDS].to_csv(os.path.join(data_dir, "stations.csv"), index=False, lineterminator="\n")
