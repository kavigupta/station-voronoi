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
    return pd.DataFrame(rows, columns=["mode", "station_id", "name", "lon", "boardings"]).assign(lat=0.0)


def shapes(rows, tracts, edges):
    out = neighborhoods.neighborhoods(table(rows), tracts, edges)
    return sorted(zip(out.name, out["mode"], out.geoids, strict=True))


def test_tracts_mostly_within_radius_are_eligible():
    # 0.009 degrees is about 1 km at the equator; both tracts start 1 km east of the station
    near = shapely.box(0.009, -0.0005, 0.0099, 0.0005)
    far = shapely.box(0.009, -0.0005, 0.018, 0.0005)
    assert neighborhoods.eligible(np.array([near, far]), np.array([0.0]), np.array([0.0])) == [(0, 0)]


def test_neighborhoods_overlap_and_identical_ones_are_merged():
    # 0.005 degrees is about 560 m
    tracts, edges = strips(*np.arange(-0.0025, 0.04, 0.005))
    rows = [("rail", 0, "A", 0.0, 100), ("bus", 1, "B", 0.03, 5000), ("bus", 2, "A Plaza", 0.0, 900), ("rail", 3, "C", 0.015, 10)]
    assert shapes(rows, tracts, edges) == [
        ("A Plaza", "rail", "0 1 2"),
        ("B", "bus", "4 5 6 7"),
        ("C", "rail", "1 2 3 4 5"),
    ]


def test_stations_with_the_same_name_merge_nearby_only():
    # the bus stops are 1.7 km and 2.2 km from the rail station
    tracts, edges = strips(*np.arange(-0.0025, 0.04, 0.005))
    rows = [("rail", 0, "A", 0.015, 10), ("bus", 1, "A", 0.0, 900), ("bus", 2, "A", 0.035, 900)]
    out = neighborhoods.neighborhoods(table(rows), tracts, edges)
    assert sorted(zip(out.stations, out.geoids, strict=True)) == [("0 1", "1 2 3 4 5"), ("2", "5 6 7")]


def test_names_differing_in_punctuation_merge():
    tracts, edges = strips(*np.arange(-0.0025, 0.04, 0.005))
    rows = [("rail", 0, "Packard's Corner", 0.015, 10), ("rail", 1, "Packards Corner", 0.02, 5)]
    out = neighborhoods.neighborhoods(table(rows), tracts, edges)
    assert list(zip(out.name, out.stations, strict=True)) == [("Packard's Corner", "0 1")]


def test_tracts_cut_off_from_the_station_are_left_out():
    tracts, _ = strips(*np.arange(-0.0025, 0.02, 0.005))
    assert shapes([("rail", 0, "A", 0.0, 1)], tracts, [(0, 1), (2, 3)]) == [("A", "rail", "0 1")]


def test_stations_named_after_streets_are_left_out():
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


def test_transit_suffixes_and_qualifiers_are_dropped():
    expected = {
        "Back Bay Station": "Back Bay",
        "City Point Bus Terminal": "City Point",
        "Downtown Transit Center": "Downtown",
        "Glenn Heights Park & Ride": "Glenn Heights",
        "Tampa Union Station": "",
        "Union Station": "",
        "Airport Terminal A": "",
        "Grapevine Vintage Railroad Historic Train Depot": "",
        "McKinney & Fairmount (S)": "McKinney & Fairmount",
        "103rd Street (Washington Heights)": "Washington Heights",
    }
    assert {name: neighborhoods.neighborhood_name(name) for name in expected} == expected


def test_names_contained_in_another_are_left_out_of_joined_names():
    assert neighborhoods.joined_name(["Davis", "Davis Square", "Davis"]) == "Davis Square"
    assert neighborhoods.joined_name(["Park", "Parkside"]) == "Park / Parkside"
    assert neighborhoods.joined_name(["Kendall", "MIT"]) == "Kendall / MIT"
