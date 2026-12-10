import os

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from station_voronoi.spatial import unit_xyz

MERGE_METERS = 600
FIELDS = ["station_id", "name", "geoid", "merged_into", "merge_reason"]


def ranking(stations):
    """Stations sorted most important first: rail before bus, then more boardings."""
    return stations.assign(rail=stations["mode"] == "rail").sort_values(["rail", "boardings", "station_id"], ascending=[False, False, True])


def merge_close(stations):
    """The station each one is merged into, or -1: in ranking order, the closest kept station within MERGE_METERS, if any."""
    xyz = unit_xyz(stations.lon.values, stations.lat.values)
    tree = cKDTree(xyz)
    merged = np.full(len(stations), -1)
    kept = np.zeros(len(stations), bool)
    for i in ranking(stations.reset_index(drop=True)).index:
        near = [j for j in tree.query_ball_point(xyz[i], MERGE_METERS) if kept[j]]
        if near:
            merged[i] = min(near, key=lambda j: np.linalg.norm(xyz[i] - xyz[j]))
        else:
            kept[i] = True
    return merged


def dedupe(stations, tracts):
    """Each kept station's tract, and for each other station the station it was merged into and why."""
    points = gpd.GeoDataFrame(stations, geometry=gpd.points_from_xy(stations.lon, stations.lat), crs="EPSG:4326")
    inside = gpd.sjoin(points, tracts[["geoid", "geometry"]], predicate="within").drop_duplicates("station_id")
    best = ranking(inside).drop_duplicates("geoid")
    winner = inside.geoid.map(best.set_index("geoid").station_id)
    table = inside[["station_id", "name", "geoid"]].assign(merged_into=np.where(winner != inside.station_id, winner, -1), merge_reason="")
    table.loc[table.merged_into >= 0, "merge_reason"] = "same tract"
    kept = inside[table.merged_into.values < 0].reset_index(drop=True)
    into = merge_close(kept)
    close = table.station_id.isin(kept.station_id[into >= 0])
    table.loc[close, "merged_into"] = table.loc[close, "station_id"].map(
        dict(zip(kept.station_id, np.where(into >= 0, kept.station_id.values[into], -1), strict=True))
    )
    table.loc[close, "merge_reason"] = f"within {MERGE_METERS} m"
    outside = stations[~stations.station_id.isin(inside.station_id)][["station_id", "name"]].assign(
        geoid="", merged_into=-1, merge_reason="in no tract"
    )
    return pd.concat([table, outside]).sort_values("station_id")[FIELDS]


def build(data_dir, tracts):
    stations = pd.read_csv(os.path.join(data_dir, "stations.csv"), dtype={"wikidata": str})
    dedupe(stations, tracts).to_csv(os.path.join(data_dir, "station_tracts.csv"), index=False, lineterminator="\n")
