import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from station_voronoi import neighborhoods


def strips(*edges):
    """A tract between each pair of consecutive longitudes, each touching the next."""
    boxes = [shapely.box(west, -0.001, east, 0.001) for west, east in zip(edges, edges[1:], strict=False)]
    tracts = gpd.GeoDataFrame({"geoid": [str(i) for i in range(len(boxes))]}, geometry=boxes, crs="EPSG:4326")
    return tracts, [(i, i + 1) for i in range(len(boxes) - 1)]


def table(rows):
    stations = pd.DataFrame([r for r in rows if r[0] != "square"], columns=["mode", "station_id", "name", "lon", "boardings"]).assign(
        lat=0.0
    )
    squares = pd.DataFrame([(r[1], r[2], r[3], r[4]) for r in rows if r[0] == "square"], columns=["osm_id", "name", "lon", "views"]).assign(
        osm_type="node", lat=0.0
    )
    return neighborhoods.places(stations, squares)


def shapes(rows, tracts, edges):
    out = neighborhoods.neighborhoods(table(rows), tracts, edges)
    return sorted(zip(out.name, out.kind, out.geoids, strict=True))


def test_tracts_mostly_within_radius_are_eligible():
    # 0.009 degrees is about 1 km at the equator; both tracts start 1 km east of the place
    near = shapely.box(0.009, -0.0005, 0.0099, 0.0005)
    far = shapely.box(0.009, -0.0005, 0.018, 0.0005)
    assert neighborhoods.eligible(np.array([near, far]), np.array([0.0]), np.array([0.0])) == [(0, 0)]


def test_neighborhoods_overlap_and_identical_ones_are_merged():
    # 0.005 degrees is about 560 m
    tracts, edges = strips(*np.arange(-0.0025, 0.04, 0.005))
    rows = [("rail", 0, "A", 0.0, 100), ("bus", 1, "B", 0.03, 5000), ("square", 2, "A Square", 0.0, 900), ("rail", 3, "C", 0.015, 10)]
    assert shapes(rows, tracts, edges) == [
        ("A / A Square", "rail", "0 1 2"),
        ("B", "bus", "4 5 6 7"),
        ("C", "rail", "1 2 3 4 5"),
    ]


def test_places_with_the_same_name_merge_nearby_only():
    tracts, edges = strips(*np.arange(-0.0025, 0.04, 0.005))
    rows = [("bus", 0, "A", 0.015, 10), ("square", 1, "A", 0.0, 900), ("square", 2, "A", 0.035, 900)]
    out = neighborhoods.neighborhoods(table(rows), tracts, edges)
    assert sorted(zip(out.stations, out.squares, out.geoids, strict=True)) == [("", "node/2", "5 6 7"), ("0", "node/1", "1 2 3 4 5")]


def test_tracts_cut_off_from_the_place_are_left_out():
    tracts, _ = strips(*np.arange(-0.0025, 0.02, 0.005))
    assert shapes([("rail", 0, "A", 0.0, 1)], tracts, [(0, 1), (2, 3)]) == [("A", "rail", "0 1")]


def test_places_named_after_streets_are_left_out():
    tracts, edges = strips(-0.005, 0.005, 0.015, 0.025, 0.035, 0.045)
    names = ["Buckeye/Central Ave", "Canal Street", "St. George", "Dr. Martin Luther King, Jr.", "Gallery Place"]
    rows = [("rail", i, name, 0.01 * i, 1) for i, name in enumerate(names)]
    assert [name for name, _, _ in shapes(rows, tracts, edges)] == ["Dr. Martin Luther King, Jr.", "St. George"]


def test_street_parts_of_dashed_names_are_dropped():
    expected = {
        "14th Street–Union Square": "Union Square",
        "Jackson Heights–Roosevelt Avenue": "Jackson Heights",
        "Grapevine-Main Street": "Grapevine",
        "55th-56th-57th Street": "",
        "Wilkes-Barre": "Wilkes-Barre",
    }
    assert {name: neighborhoods.neighborhood_name(name) for name in expected} == expected
