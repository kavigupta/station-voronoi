import os
import re
from collections import defaultdict

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from scipy.spatial import cKDTree

from station_voronoi.spatial import EARTH_RADIUS, unit_xyz

# a tract joins a station's neighborhood when at least SHARE of its area is within RADIUS of the station
RADIUS = 1200
SHARE = 0.5
SAMPLES = 400
SAME_NAME_METERS = 2000
FIELDS = ["neighborhood_id", "name", "mode", "stations", "lon", "lat", "tracts", "geoids"]
# St and Dr followed by a name are Saint and Doctor
STREET = re.compile(
    r"\b(?:Street|St(?!\.? [A-Z])|Road|Rd|Avenue|Ave|Av|Boulevard|Blvd|Drive|Dr(?!\.? [A-Z])|Lane|Way|Place|Parkway|Highway)\b"
)
# a hyphen only between a lowercase and an uppercase letter, so 55th-56th-57th Street stays whole
DASH = re.compile(r"\s*[–—]\s*|\s+-\s+|(?<=[a-z])-(?=[A-Z])")


MODE = r"(?:Amtrak|Bus|Ferry|Intermodal|Light Rail|Metro|Monorail|Rail|Railroad|Railway|Subway|Train|Tram|Transit|Transportation)"
STATION = rf"(?:{MODE}\s+)?(?:Passenger\s+)?(?:[Ss]tation|Depot|Terminal|Stop|Platform)"
TRANSIT_SUFFIX = re.compile(rf"\s+(?:{STATION}|(?:{MODE}|Transfer)\s+Cent(?:er|re)|Park (?:&|and) Ride)$")
# what's left of e.g. Union Station, Tampa Union Station or Boston North Station isn't a place
GENERIC = {"", "Main", "Terminal", "The"}
GENERIC_LAST = {"Central", "East", "Lower", "North", "Penn", "Pennsylvania", "South", "Union", "Upper", "West"}
STATION_WORD = re.compile(r"(?:[Ss]tation|Depot|Terminals?)\b")
# heritage, tourist, amusement and zoo railways
ATTRACTION = re.compile(
    r"\b(?:Railroad|Railway|Rail Road|Trains?|Trolley|Tram|Monorail|Express|Safari|Scenic|Steamers|Historical|Narrow Gauge)\b"
)
PARENTHESIZED = re.compile(r"^(.*?)\s*\(([^)]*)\)$")
# e.g. (S), (northbound), (Metrorail), (Jackson, Mississippi); others, like (Hyde Park), name the neighborhood
QUALIFIER = re.compile(
    r"^(?:[A-Z]{1,4}|.*[Bb]ound.*|.*,.*|.*/.*|.* Line|Metro\w*|Rail\w*|Auto Train|Park Train|Zoo Stop|Near|Far|under construction)$"
)


def without_transit_suffix(name):
    """The name without trailing words saying it's a station, e.g. Back Bay for Back Bay Station, or "" if only a generic name is left."""
    shorter = name
    while (stripped := TRANSIT_SUFFIX.sub("", shorter)) != shorter:
        shorter = stripped
    if shorter != name and (shorter in GENERIC or shorter.split()[-1] in GENERIC_LAST):
        return ""
    return shorter


def neighborhood_name(name):
    """
    The name without a transit suffix or a qualifier in parentheses, keeping its parts between dashes or in parentheses that aren't
    streets, or "" if all are, or if it still names a station or names a tourist railway.
    """
    if match := PARENTHESIZED.match(name):
        name = match[1] if QUALIFIER.match(match[2]) else f"{match[1]} – {match[2]}"
    name = without_transit_suffix(name)
    if STATION_WORD.search(name) or ATTRACTION.search(name):
        return ""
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
    """Pairs (tract, station) where the tract can join the station's neighborhood."""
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


def ranking(stations):
    """Stations sorted most important first: rail before bus, then more boardings."""
    stations = stations.assign(rail=stations["mode"] == "rail")
    return stations.sort_values(["rail", "boardings", "station_id"], ascending=[False, False, True]).reset_index(drop=True)


def name_key(name):
    return re.sub(r"[^\w\s]", "", name).casefold()


def same_name(names, lon, lat):
    """
    The station each one, in ranking order, merges into: the first earlier one with its name, ignoring case and punctuation, within
    SAME_NAME_METERS, or itself.
    """
    names = [name_key(n) for n in names]
    xyz = unit_xyz(lon, lat)
    tree = cKDTree(xyz)
    into = np.arange(len(names))
    for i in range(len(names)):
        named = [j for j in tree.query_ball_point(xyz[i], SAME_NAME_METERS) if j < i and into[j] == j and names[j] == names[i]]
        if named:
            into[i] = min(named)
    return into


def joined_name(names):
    """The names joined by " / ", leaving out repeats ignoring case and punctuation and any that appears as whole words in another."""
    first = {}
    for n in names:
        first.setdefault(name_key(n), n)
    names = list(first.values())
    return " / ".join(n for n in names if not any(m != n and re.search(rf"\b{re.escape(n)}\b", m) for m in names))


def neighborhoods(stations, tracts, edges):
    """
    One row per distinct set of tracts: each station not named after a street gets its own tract and the eligible tracts connected to
    it, unless it merges into a more important station of the same name.
    """
    table = ranking(stations).assign(neighborhood=lambda t: t.name.map(neighborhood_name))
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
                name=joined_name(table.neighborhood[ps]),
                mode=top["mode"],
                stations=" ".join(str(table.station_id[p]) for p in ps),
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
    table = neighborhoods(stations, tracts, edges)
    table.to_csv(os.path.join(data_dir, "neighborhoods.csv"), index=False, lineterminator="\n")
