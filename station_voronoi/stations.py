import os

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from station_voronoi.spatial import components, unit_xyz

# stops under one name this close are one station, e.g. a station's node, platform way and relation
SAME_STATION_METERS = 500
# a route's stop this close to one of a station's stops is that station
ROUTE_STOP_METERS = 200
# a line's direction is toward where it is this far from the station, so platforms a little to either side don't matter
EXIT_METERS = 1000
SAME_DIRECTION_DEGREES = 5
FIELDS = ["station_id", "name", "mode", "lon", "lat", "degree", "views", "boardings", "boardings_source", "wikidata", "osm_ids"]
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


def exit_bearings(routes, stops, station, stations):
    """Each route's ways out of each station it stops at: the bearing to where it first gets EXIT_METERS away, and the
    stations it reaches up to the first one at least that far away."""
    routes = routes.sort_values(["route_id", "sequence"]).reset_index(drop=True)
    ids = routes.route_id.values
    start, end = np.searchsorted(ids, ids, side="left"), np.searchsorted(ids, ids, side="right")
    route_xyz = unit_xyz(routes.lon.values, routes.lat.values)
    distance, nearest = cKDTree(unit_xyz(stops.lon.values, stops.lat.values)).query(route_xyz, distance_upper_bound=ROUTE_STOP_METERS)
    served = np.flatnonzero(np.isfinite(distance))
    node_station = np.full(len(routes), -1)
    node_station[served] = station[nearest[served]]
    center_xyz = unit_xyz(stations.lon.values, stations.lat.values)
    visits = pd.DataFrame({"route_id": ids[served], "station": node_station[served], "node": served})
    visits["off"] = np.linalg.norm(route_xyz[served] - center_xyz[visits.station], axis=1)
    # each route's node closest to the station's center stands for its stop there
    visits = visits.loc[visits.groupby(["route_id", "station"]).off.idxmin()]
    found = []
    for s, i in zip(visits.station, visits.node, strict=True):
        away = np.linalg.norm(route_xyz - center_xyz[s], axis=1)
        for step in (-1, 1):
            j, out, reached = i + step, None, set()
            while start[i] <= j < end[i]:
                if out is None and away[j] >= EXIT_METERS:
                    out = j
                if node_station[j] not in (-1, s):
                    reached.add(node_station[j])
                    if out is not None:
                        break
                j += step
            if out is not None:
                k = out - step
                t = (EXIT_METERS - away[k]) / (away[out] - away[k])
                lon = routes.lon.iat[k] + t * (routes.lon.iat[out] - routes.lon.iat[k])
                lat = routes.lat.iat[k] + t * (routes.lat.iat[out] - routes.lat.iat[k])
                found.append((s, bearing(stations.lon.iat[s], stations.lat.iat[s], lon, lat), frozenset(reached)))
    return pd.DataFrame(found, columns=["station", "bearing", "reached"])


def bearing(lon0, lat0, lon1, lat1):
    """Compass bearing in degrees from the first point to the second."""
    east = np.radians(lon1 - lon0) * np.cos(np.radians(lat0))
    return np.degrees(np.arctan2(east, np.radians(lat1 - lat0))) % 360


def degree(exits):
    """Half the number of directions lines leave in; ways out within SAME_DIRECTION_DEGREES of each other, or reaching
    a station in common, are one direction."""
    if len(exits) == 0:
        return 0.0
    exits = exits.sort_values("bearing")
    bearings, reached = exits.bearing.values, exits.reached.values
    gaps = np.diff(np.append(bearings, bearings[0] + 360))
    pairs = {(k, (k + 1) % len(exits)) for k in np.flatnonzero(gaps <= SAME_DIRECTION_DEGREES)}
    pairs |= {(a, b) for a in range(len(exits)) for b in range(a) if reached[a] & reached[b]}
    return len(np.unique(components(len(exits), pairs))) / 2


def build(data_dir):
    stops = pd.read_csv(os.path.join(data_dir, "stops_with_importance.csv"), dtype=str, keep_default_na=False)
    stops = stops[stops.dropped == ""].astype(dict(lon=float, lat=float, views=int))
    stops["daily_boardings"] = stops.daily_boardings.astype(float)
    stops["osm_key"] = stops.osm_type + "/" + stops.osm_id
    routes = pd.read_csv(os.path.join(data_dir, "routes.csv"))
    rail_stops, bus_stops = (stops[stops["mode"] == mode].reset_index(drop=True) for mode in ("rail", "bus"))

    station = rail_station_of(rail_stops)
    rail = rail_stations(rail_stops, station)
    exits = exit_bearings(routes, rail_stops, station, rail)
    rail["degree"] = pd.Series({s: degree(e) for s, e in exits.groupby("station")}).reindex(rail.index, fill_value=0.0)
    stations = pd.concat([rail.assign(mode="rail"), bus_stations(bus_stops).assign(mode="bus", degree=0.0)], ignore_index=True)
    stations = stations.sort_values(["lat", "lon", "name"]).reset_index(drop=True)
    stations["station_id"] = np.arange(len(stations))
    stations[FIELDS].to_csv(os.path.join(data_dir, "stations.csv"), index=False, lineterminator="\n")
