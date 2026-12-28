import os
import re
from collections import defaultdict

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from scipy.spatial import cKDTree

from station_voronoi.spatial import EARTH_RADIUS, unit_xyz

# a tract joins a place's neighborhood when at least SHARE of its area is within RADIUS of the place
RADIUS = 1200
SHARE = 0.5
SAMPLES = 400
SAME_NAME_METERS = 2000
FIELDS = ["neighborhood_id", "name", "kind", "stations", "squares", "lon", "lat", "tracts", "geoids"]
KINDS = ["rail", "bus", "square"]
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


def eligible(geoms, lon, lat):
    """Pairs (tract, place) where the tract can join the place's neighborhood."""
    tree = cKDTree(unit_xyz(lon, lat))
    scale = np.radians(1) * EARTH_RADIUS
    result = []
    for i, geom in enumerate(geoms):
        meters, center = local(geom)
        reach = np.hypot(*shapely.get_coordinates(meters).T).max()
        near = tree.query_ball_point(unit_xyz(np.array([center.x]), np.array([center.y]))[0], RADIUS + reach)
        if not near:
            continue
        offsets = np.stack([(lon[near] - center.x) * scale * np.cos(np.radians(center.y)), (lat[near] - center.y) * scale], axis=1)
        share = (np.linalg.norm(sample(meters)[:, None] - offsets[None], axis=2) < RADIUS).mean(axis=0)
        result += [(i, near[j]) for j in np.flatnonzero(share >= SHARE)]
    return result


def contiguous(members, start, neighbors):
    seen, stack = {start}, [start]
    while stack:
        for j in neighbors[stack.pop()]:
            if j in members and j not in seen:
                seen.add(j)
                stack.append(j)
    return seen


def places(stations, squares):
    """Stations and squares as one table, most important first: rail, then bus, then squares, then more boardings or views."""
    stations = stations.assign(kind=stations["mode"], importance=stations.boardings, place_id=stations.station_id.astype(str))
    squares = squares.assign(kind="square", importance=squares.views, place_id=squares.osm_type + "/" + squares.osm_id.astype(str))
    columns = ["kind", "place_id", "name", "lon", "lat", "importance"]
    table = pd.concat([stations[columns], squares[columns]], ignore_index=True).astype(dict(lon=float, lat=float, importance=float))
    table["rank"] = table.kind.map(KINDS.index)
    return table.sort_values(["rank", "importance", "place_id"], ascending=[True, False, True]).reset_index(drop=True)


def same_name(names, lon, lat):
    """The place each one, in ranking order, merges into: the first earlier place with its name within SAME_NAME_METERS, or itself."""
    xyz = unit_xyz(lon, lat)
    tree = cKDTree(xyz)
    into = np.arange(len(names))
    for i in range(len(names)):
        named = [j for j in tree.query_ball_point(xyz[i], SAME_NAME_METERS) if j < i and into[j] == j and names[j] == names[i]]
        if named:
            into[i] = min(named)
    return into


def neighborhoods(table, tracts, edges):
    """
    One row per distinct set of tracts: each place not named after a street gets its own tract and the eligible tracts connected to it,
    unless it merges into a more important place of the same name.
    """
    table = table.assign(neighborhood=table.name.map(neighborhood_name))
    points = gpd.GeoDataFrame(table, geometry=gpd.points_from_xy(table.lon, table.lat), crs="EPSG:4326")
    inside = gpd.sjoin(points[table.neighborhood != ""], tracts[["geometry"]], predicate="within")
    inside = inside[~inside.index.duplicated()].sort_index()
    into = inside.index.values[same_name(inside.neighborhood.values, inside.lon.values, inside.lat.values)]
    own = dict(zip(inside.index, inside.index_right, strict=True))
    members = defaultdict(set)
    for i, j in eligible(np.asarray(tracts.geometry.values), inside.lon.values, inside.lat.values):
        members[inside.index[j]].add(i)
    neighbors = defaultdict(list)
    for a, b in edges:
        neighbors[a].append(b)
        neighbors[b].append(a)
    groups = defaultdict(list)
    shape_of = {}
    for p, start in own.items():
        if into[inside.index.get_loc(p)] == p:
            shape_of[p] = tuple(sorted(contiguous(members[p] | {start}, start, neighbors)))
    for p, winner in zip(inside.index, into, strict=True):
        groups[shape_of[winner]].append(p)
    rows = []
    for shape, ps in groups.items():
        ps = sorted(ps)
        top = table.loc[ps[0]]
        rows.append(
            dict(
                name=" / ".join(dict.fromkeys(table.neighborhood[ps])),
                kind=top.kind,
                stations=" ".join(table.place_id[p] for p in ps if table.kind[p] != "square"),
                squares=" ".join(table.place_id[p] for p in ps if table.kind[p] == "square"),
                lon=round(top.lon, 6),
                lat=round(top.lat, 6),
                tracts=len(shape),
                geoids=" ".join(tracts.geoid.values[list(shape)]),
            )
        )
    out = pd.DataFrame(rows, columns=FIELDS[1:]).sort_values(["lat", "lon", "name"]).reset_index(drop=True)
    out.insert(0, "neighborhood_id", np.arange(len(out)))
    return out


def build(data_dir, tracts, edges):
    stations = pd.read_csv(os.path.join(data_dir, "stations.csv"), dtype={"wikidata": str})
    squares = pd.read_csv(os.path.join(data_dir, "squares.csv"), dtype={"wikidata": str})
    table = neighborhoods(places(stations, squares), tracts, edges)
    table.to_csv(os.path.join(data_dir, "neighborhoods.csv"), index=False, lineterminator="\n")
