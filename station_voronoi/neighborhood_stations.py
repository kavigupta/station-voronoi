import os
import re

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from station_voronoi.spatial import unit_xyz

MERGE_METERS = 600
SAME_NAME_METERS = 2000
FIELDS = ["station_id", "name", "neighborhood", "geoid", "merged_into", "merge_reason"]
# St and Dr followed by a name are Saint and Doctor
STREET = re.compile(
    r"\b(?:Street|St(?!\.? [A-Z])|Road|Rd|Avenue|Ave|Av|Boulevard|Blvd|Drive|Dr(?!\.? [A-Z])|Lane|Way|Place|Parkway|Highway)\b"
)
# a hyphen only between a lowercase and an uppercase letter, so 55th-56th-57th Street stays whole
DASH = re.compile(r"\s*[–—]\s*|\s+-\s+|(?<=[a-z])-(?=[A-Z])")


def neighborhood_name(name):
    """The name's parts between dashes that aren't streets, or "" if all are."""
    parts = DASH.split(name)
    kept = [part for part in parts if not STREET.search(part)]
    return name if len(kept) == len(parts) else "–".join(kept)


def ranking(stations):
    """Stations sorted most important first: rail before bus, then more boardings."""
    return stations.assign(rail=stations["mode"] == "rail").sort_values(["rail", "boardings", "station_id"], ascending=[False, False, True])


def merged_into(stations):
    """The station each one is merged into and why: going down the ranking, a station is kept unless one already kept is in its
    tract, has its neighborhood name within SAME_NAME_METERS, or, failing those, is within MERGE_METERS, in which case it's merged
    into the closest."""
    xyz = unit_xyz(stations.lon.values, stations.lat.values)
    tree = cKDTree(xyz)
    names = stations.neighborhood.values
    into, reason = np.full(len(stations), -1), np.full(len(stations), "", dtype=object)
    kept, kept_in = np.zeros(len(stations), bool), {}
    for i in ranking(stations.reset_index(drop=True)).index:
        near = [j for j in tree.query_ball_point(xyz[i], MERGE_METERS) if kept[j]]
        named = [j for j in tree.query_ball_point(xyz[i], SAME_NAME_METERS) if kept[j] and names[j] == names[i]]
        if stations.geoid.iat[i] in kept_in:
            into[i], reason[i] = kept_in[stations.geoid.iat[i]], "same tract"
        elif named:
            into[i], reason[i] = named[0], "same name"
        elif near:
            into[i], reason[i] = min(near, key=lambda j: np.linalg.norm(xyz[i] - xyz[j])), f"within {MERGE_METERS} m"
        else:
            kept[i], kept_in[stations.geoid.iat[i]] = True, i
    return np.where(into >= 0, stations.station_id.values[into], -1), reason


def neighborhood_stations(stations, tracts):
    """Each station's tract, and the station it was merged into and why."""
    points = gpd.GeoDataFrame(stations, geometry=gpd.points_from_xy(stations.lon, stations.lat), crs="EPSG:4326")
    inside = gpd.sjoin(points, tracts[["geoid", "geometry"]], predicate="within").drop_duplicates("station_id").reset_index(drop=True)
    inside["neighborhood"] = inside.name.map(neighborhood_name)
    # streets are often not neighborhoods
    street = inside.neighborhood == ""
    into, reason = merged_into(inside[~street].reset_index(drop=True))
    columns = ["station_id", "name", "neighborhood", "geoid"]
    table = pd.concat(
        [
            inside[~street][columns].assign(merged_into=into, merge_reason=reason),
            inside[street][columns].assign(merged_into=-1, merge_reason="street name"),
        ]
    )
    outside = stations[~stations.station_id.isin(inside.station_id)][["station_id", "name"]].assign(
        neighborhood="", geoid="", merged_into=-1, merge_reason="in no tract"
    )
    return pd.concat([table, outside]).sort_values("station_id")[FIELDS]


def build(data_dir, tracts):
    stations = pd.read_csv(os.path.join(data_dir, "stations.csv"), dtype={"wikidata": str})
    neighborhood_stations(stations, tracts).to_csv(os.path.join(data_dir, "neighborhood_stations.csv"), index=False, lineterminator="\n")
