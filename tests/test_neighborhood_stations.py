import geopandas as gpd
import pandas as pd
import shapely

from station_voronoi import neighborhood_stations


def frame(rows, mode="rail"):
    return pd.DataFrame(rows, columns=["station_id", "name", "lon", "lat", "boardings"]).assign(mode=mode)


def strips(*edges):
    """A tract between each pair of consecutive longitudes."""
    boxes = [shapely.box(west, -1, east, 1) for west, east in zip(edges, edges[1:], strict=False)]
    return gpd.GeoDataFrame({"geoid": [str(i) for i in range(len(boxes))]}, geometry=boxes, crs="EPSG:4326")


def merges(stations, tracts):
    table = neighborhood_stations.neighborhood_stations(stations, tracts).set_index("station_id")
    return list(zip(table.merged_into, table.merge_reason, strict=True))


def test_merges_into_the_closest_better_kept_station():
    # 0.001 degrees of longitude at the equator is about 111 m
    stations = frame([(0, "A", 0.0, 0, 100), (1, "B", 0.004, 0, 50), (2, "C", 0.007, 0, 200)])
    assert merges(stations, strips(-0.001, 0.002, 0.0055, 0.01)) == [(-1, ""), (2, "within 600 m"), (-1, "")]


def test_merges_do_not_chain():
    # B loses to A, so C, which is only close to B, stays
    stations = frame([(0, "A", 0.0, 0, 300), (1, "B", 0.004, 0, 200), (2, "C", 0.008, 0, 100)])
    assert merges(stations, strips(-0.002, 0.002, 0.006, 0.01)) == [(-1, ""), (0, "within 600 m"), (-1, "")]


def test_keeps_best_station_per_tract():
    stations = frame([(0, "A", 0.02, 0.05, 10), (1, "B", 0.08, 0.05, 20), (2, "C", 0.15, 0.05, 1), (3, "D", 5, 5, 1)])
    assert merges(stations, strips(0, 0.1, 0.2)) == [(1, "same tract"), (-1, ""), (-1, ""), (-1, "in no tract")]


def test_rail_beats_busier_bus():
    stations = pd.concat([frame([(0, "A", 0.0, 0, 10)]), frame([(1, "B", 0.001, 0, 5000)], "bus")], ignore_index=True)
    assert merges(stations, strips(-0.01, 0.01)) == [(-1, ""), (0, "same tract")]


def test_stations_named_after_streets_are_left_out():
    names = ["Buckeye/Central Ave", "Canal Street", "St. George", "Dr. Martin Luther King, Jr.", "Gallery Place"]
    stations = frame([(i, name, 0.01 * i, 0, 100 - i) for i, name in enumerate(names)])
    reasons = [reason for _, reason in merges(stations, strips(-0.005, 0.005, 0.015, 0.025, 0.035, 0.045))]
    assert reasons == ["street name", "street name", "", "", "street name"]


def test_street_parts_of_dashed_names_are_dropped():
    expected = {
        "14th Street–Union Square": "Union Square",
        "Jackson Heights–Roosevelt Avenue": "Jackson Heights",
        "Grapevine-Main Street": "Grapevine",
        "55th-56th-57th Street": "",
        "Wilkes-Barre": "Wilkes-Barre",
    }
    assert {name: neighborhood_stations.neighborhood_name(name) for name in expected} == expected


def test_nearby_stations_with_the_same_name_merge():
    stations = frame([(0, "Woodlawn", 0.0, 0, 100), (1, "Woodlawn", 0.01, 0, 50)])
    assert merges(stations, strips(-0.005, 0.005, 0.015)) == [(-1, ""), (0, "same name")]


def test_stations_with_the_same_neighborhood_name_merge():
    stations = frame([(0, "Jackson Heights–Roosevelt Avenue", 0.0, 0, 100), (1, "82nd Street–Jackson Heights", 0.01, 0, 50)])
    assert merges(stations, strips(-0.005, 0.005, 0.015)) == [(-1, ""), (0, "same name")]


def test_far_apart_stations_with_the_same_name_stay():
    stations = frame([(0, "Union Station", 0.0, 0, 100), (1, "Union Station", 0.03, 0, 50)])
    assert merges(stations, strips(-0.01, 0.01, 0.04)) == [(-1, ""), (-1, "")]
