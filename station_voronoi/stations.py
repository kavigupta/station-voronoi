import os
import re

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from station_voronoi.spatial import components, unit_xyz

# stops under one name this close are one station, e.g. a station's node, platform way and relation
SAME_STATION_METERS = 500
STREET = re.compile(r"\b(?:Street|St|Road|Rd|Avenue|Ave|Boulevard|Blvd|Drive|Lane|Way|Place|Parkway|Highway)\b")
FIELDS = ["station_id", "name", "mode", "lon", "lat", "lines", "views", "boardings", "boardings_source", "wikidata", "osm_ids"]
SCORES = dict(
    name=("name", "first"),
    lon=("lon", "mean"),
    lat=("lat", "mean"),
    lines=("line_ids", lambda ids: len(set(" ".join(ids).split()))),
    views=("views", "max"),
    boardings=("daily_boardings", "first"),
    boardings_source=("boardings_source", "first"),
    wikidata=("wikidata", "first"),
    osm_ids=("osm_key", lambda keys: " ".join(sorted(k for k in keys if k != "/"))),
)


def rail_stations(stops):
    """One row per station: stops sharing a name within SAME_STATION_METERS of each other, scored by the stop with the most views."""
    xyz = unit_xyz(stops.lon.values, stops.lat.values)
    pairs = [(i, j) for i, j in cKDTree(xyz).query_pairs(SAME_STATION_METERS) if stops.name.iat[i] == stops.name.iat[j]]
    stops = stops.assign(station=components(len(stops), pairs)).sort_values(["station", "views"], ascending=[True, False])
    return stops.groupby("station", sort=False).agg(**SCORES)


def bus_stations(stops):
    """One row per Wikidata item, placed at its OpenStreetMap objects when it has any."""
    in_osm = stops.wikidata.isin(stops.wikidata[stops.source == "osm"])
    stops = stops[(stops.source == "osm") | ~in_osm].sort_values(["wikidata", "osm_type", "osm_id"])
    xyz = unit_xyz(stops.lon.values, stops.lat.values)
    center = pd.DataFrame(xyz).groupby(stops.wikidata.values).transform("mean").values
    # items tagged on objects far apart are agencies or streets, not stops
    spread = pd.Series(np.linalg.norm(xyz - center, axis=1)).groupby(stops.wikidata.values).max()
    stops = stops[stops.wikidata.map(spread).values <= SAME_STATION_METERS]
    return stops.groupby("wikidata", as_index=False).agg(**SCORES)


def build(data_dir):
    stops = pd.read_csv(os.path.join(data_dir, "stops_with_importance.csv"), dtype=str, keep_default_na=False)
    stops = stops[stops.dropped == ""].astype(dict(lon=float, lat=float, views=int))
    stops["daily_boardings"] = stops.daily_boardings.astype(float)
    stops["osm_key"] = stops.osm_type + "/" + stops.osm_id
    rail, bus = (stops[stops["mode"] == mode].reset_index(drop=True) for mode in ("rail", "bus"))
    stations = pd.concat([rail_stations(rail).assign(mode="rail"), bus_stations(bus).assign(mode="bus")], ignore_index=True)
    # a street-named stop that isn't a transfer is usually a bus or streetcar stop rather than a station
    stations = stations[~(stations.name.str.contains(STREET) & (stations.lines < 2))]
    stations = stations.sort_values(["lat", "lon", "name"]).reset_index(drop=True)
    stations["station_id"] = np.arange(len(stations))
    stations[FIELDS].to_csv(os.path.join(data_dir, "stations.csv"), index=False, lineterminator="\n")
