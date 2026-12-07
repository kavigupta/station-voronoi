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
    lon=("lon", "mean"),
    lat=("lat", "mean"),
    views=("views", "max"),
    boardings=("daily_boardings", "first"),
    boardings_source=("boardings_source", "first"),
    wikidata=("wikidata", "first"),
    osm_ids=("osm_key", lambda keys: " ".join(sorted(k for k in keys if k != "/"))),
)


def rail_station_of(stops):
    """Each stop's station: stops sharing a name within SAME_STATION_METERS of each other are one station."""
    xyz = unit_xyz(stops.lon.values, stops.lat.values)
    pairs = [(i, j) for i, j in cKDTree(xyz).query_pairs(SAME_STATION_METERS) if stops.name.iat[i] == stops.name.iat[j]]
    return components(len(stops), pairs)


def rail_stations(stops, station):
    """One row per station, indexed by `station`, scored by its stop with the most views."""
    stops = stops.assign(station=station).sort_values(["station", "views"], ascending=[True, False])
    return stops.groupby("station").agg(**SCORES)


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
    rail_stops, bus_stops = (stops[stops["mode"] == mode].reset_index(drop=True) for mode in ("rail", "bus"))

    station = rail_station_of(rail_stops)
    rail = rail_stations(rail_stops, station)
    stations = pd.concat([rail.assign(mode="rail"), bus_stations(bus_stops).assign(mode="bus")], ignore_index=True)
    stations = stations.sort_values(["lat", "lon", "name"]).reset_index(drop=True)
    stations["station_id"] = np.arange(len(stations))
    stations[FIELDS].to_csv(os.path.join(data_dir, "stations.csv"), index=False, lineterminator="\n")
