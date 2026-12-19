import os
from collections import defaultdict

import numpy as np
import pandas as pd
import shapely
from scipy.spatial import cKDTree

from station_voronoi.neighborhood_stations import ranking
from station_voronoi.spatial import EARTH_RADIUS, unit_xyz

# a tract can join a station's shape when at least SHARE of its area is within RADIUS of the station
RADIUS = 1200
SHARE = 0.5
SAMPLES = 400


def local(geom):
    """`geom` in meters east and north of its centroid, and that centroid."""
    center = geom.centroid
    scale = np.radians(1) * EARTH_RADIUS
    return shapely.transform(geom, lambda xy: (xy - [center.x, center.y]) * [scale * np.cos(np.radians(center.y)), scale]), center


def sample(geom):
    """About SAMPLES grid points evenly spread over `geom`."""
    x0, y0, x1, y1 = geom.bounds
    step = np.sqrt(geom.area / SAMPLES)
    gx, gy = np.meshgrid(np.arange(x0 + step / 2, x1, step), np.arange(y0 + step / 2, y1, step))
    inside = shapely.contains_xy(geom, gx.ravel(), gy.ravel())
    if not inside.any():
        p = geom.representative_point()
        return np.array([[p.x, p.y]])
    return np.stack([gx.ravel()[inside], gy.ravel()[inside]], axis=1)


def eligible_distances(geoms, lon, lat):
    """{(tract, station): distance from the station to the tract's closest point} for stations the tract can join."""
    tree = cKDTree(unit_xyz(lon, lat))
    scale = np.radians(1) * EARTH_RADIUS
    result = {}
    for i, geom in enumerate(geoms):
        meters, center = local(geom)
        reach = np.hypot(*shapely.get_coordinates(meters).T).max()
        near = tree.query_ball_point(unit_xyz(np.array([center.x]), np.array([center.y]))[0], RADIUS + reach)
        if not near:
            continue
        offsets = np.stack([(lon[near] - center.x) * scale * np.cos(np.radians(center.y)), (lat[near] - center.y) * scale], axis=1)
        share = (np.linalg.norm(sample(meters)[:, None] - offsets[None], axis=2) < RADIUS).mean(axis=0)
        closest = shapely.distance(meters, shapely.points(offsets))
        result |= {(i, near[j]): closest[j] for j in np.flatnonzero(share >= SHARE)}
    return result


def contiguous(members, start, neighbors):
    seen, stack = {start}, [start]
    while stack:
        for j in neighbors[stack.pop()]:
            if j in members and j not in seen:
                seen.add(j)
                stack.append(j)
    return seen


def assign(n, own, weight, distances, edges):
    """
    The station of each of n tracts, or -1. Each station gets its own tract; any other tract goes to the closest eligible station, with
    the larger weight winning ties. Tracts cut off from their station's own tract are reassigned as if that station didn't exist.
    """
    options = defaultdict(list)
    for (i, k), d in distances.items():
        options[i].append((d, -weight[k], k))
    neighbors = defaultdict(list)
    for a, b in edges:
        neighbors[a].append(b)
        neighbors[b].append(a)
    excluded = set()
    while True:
        shape = np.full(n, -1)
        for i, choices in options.items():
            allowed = [c for c in choices if (i, c[-1]) not in excluded]
            if allowed:
                shape[i] = min(allowed)[-1]
        shape[own] = np.arange(len(own))
        members = defaultdict(set)
        for i in np.flatnonzero(shape >= 0):
            members[shape[i]].add(i)
        cut_off = {(i, k) for k, m in members.items() for i in m - contiguous(m, own[k], neighbors)}
        if not cut_off:
            return shape
        excluded |= cut_off


def build(data_dir, tracts, edges):
    stations = pd.read_csv(os.path.join(data_dir, "stations.csv"), dtype={"wikidata": str}).set_index("station_id")
    kept = pd.read_csv(os.path.join(data_dir, "neighborhood_stations.csv"), dtype={"geoid": str})
    kept = kept[(kept.merged_into == -1) & kept.geoid.notna()]
    kept = kept.join(stations[["mode", "lon", "lat", "boardings"]], on="station_id").reset_index(drop=True)
    importance = np.empty(len(kept))
    importance[ranking(kept).index] = np.arange(len(kept))[::-1]
    own = tracts.reset_index().set_index("geoid")["index"].loc[kept.geoid].values
    distances = eligible_distances(np.asarray(tracts.geometry.values), kept.lon.values, kept.lat.values)
    shape = assign(len(tracts), own, importance, distances, edges)
    out = pd.DataFrame(
        {
            "geoid": tracts.geoid.values,
            "station_id": kept.station_id.values[np.maximum(shape, 0)],
            "name": kept.name.values[np.maximum(shape, 0)],
        }
    )
    out[shape >= 0].to_csv(os.path.join(data_dir, "tract_stations.csv"), index=False, lineterminator="\n")
