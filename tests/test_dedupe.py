import geopandas as gpd
import pandas as pd
import shapely

from station_voronoi import dedupe


def frame(rows, mode="rail"):
    return pd.DataFrame(rows, columns=["station_id", "name", "lon", "lat", "boardings"]).assign(mode=mode)


def test_merge_close_merges_into_the_closest_better_kept_station():
    # 0.001 degrees of longitude at the equator is about 111 m
    stations = frame([(0, "A", 0.0, 0, 100), (1, "B", 0.004, 0, 50), (2, "C", 0.007, 0, 200)])
    assert dedupe.merge_close(stations).tolist() == [-1, 2, -1]


def test_merge_close_does_not_chain():
    # B loses to A, so C, which is only close to B, stays
    stations = frame([(0, "A", 0.0, 0, 300), (1, "B", 0.004, 0, 200), (2, "C", 0.008, 0, 100)])
    assert dedupe.merge_close(stations).tolist() == [-1, 0, -1]


def test_dedupe_keeps_best_station_per_tract():
    tracts = gpd.GeoDataFrame({"geoid": ["1", "2"]}, geometry=[shapely.box(0, 0, 0.1, 0.1), shapely.box(0.1, 0, 0.2, 0.1)], crs="EPSG:4326")
    stations = frame([(0, "A", 0.02, 0.05, 10), (1, "B", 0.08, 0.05, 20), (2, "C", 0.15, 0.05, 1), (3, "D", 5, 5, 1)])
    table = dedupe.dedupe(stations, tracts).set_index("station_id")
    assert table.merged_into.tolist() == [1, -1, -1, -1]
    assert table.merge_reason.tolist() == ["same tract", "", "", "in no tract"]


def test_rail_beats_busier_bus():
    stations = pd.concat([frame([(0, "A", 0.0, 0, 10)]), frame([(1, "B", 0.001, 0, 5000)], "bus")], ignore_index=True)
    assert dedupe.merge_close(stations).tolist() == [-1, 0]
