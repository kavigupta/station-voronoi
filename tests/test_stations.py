import numpy as np
import pandas as pd
import pytest

from station_voronoi import stations

COLUMNS = ["source", "osm_type", "osm_id", "name", "lon", "wikidata", "views", "daily_boardings"]


def stops_frame(rows):
    stops = pd.DataFrame(rows, columns=COLUMNS).assign(lat=0.0, boardings_source="")
    stops["osm_key"] = stops.osm_type + "/" + stops.osm_id
    return stops


def test_rail_stops_join_by_name_nearby_only():
    stops = stops_frame(
        [
            ("osm", "node", "1", "Davis", 0.0, "Q1", 50, 300.0),
            ("osm", "way", "2", "Davis", 0.002, "", 0, 20.0),
            ("osm", "node", "3", "Davis", 1.0, "", 0, 20.0),
            ("osm", "node", "4", "Porter", 0.0, "Q2", 7, 40.0),
        ]
    )
    grouped = stations.rail_stations(stops, stations.rail_station_of(stops))
    assert sorted(zip(grouped.name, grouped.osm_ids, grouped.boardings, strict=True)) == [
        ("Davis", "node/1 way/2", 300.0),
        ("Davis", "node/3", 20.0),
        ("Porter", "node/4", 40.0),
    ]


def test_bus_stations_prefer_osm_and_skip_spread_items():
    stops = stops_frame(
        [
            ("wikidata", "", "", "Nubian station", 1.0, "Q9", 876, 3128.0),
            ("osm", "node", "5", "Nubian", 1.001, "Q9", 876, 3128.0),
            ("osm", "node", "6", "Stop A", 2.0, "Q7", 3, 5.0),
            ("osm", "node", "7", "Stop B", 2.1, "Q7", 3, 5.0),
        ]
    )
    found = stations.bus_stations(stops)
    assert found[["name", "lon", "osm_ids", "views", "boardings"]].values.tolist() == [["Nubian", 1.001, "node/5", 876, 3128.0]]


def test_exits_point_where_the_route_gets_far_away_and_skip_short_ends():
    # stations 0.02 degrees (about 2.2 km) apart on a north-south line; route 2 ends 330 m north of station 1
    places = pd.DataFrame({"lon": [0.0, 0.0, 0.0], "lat": [-0.02, 0.0, 0.02]})
    routes = pd.DataFrame({"route_id": [1, 1, 1, 2, 2], "sequence": [0, 1, 2, 0, 1], "lon": 0.0, "lat": [-0.02, 0.0, 0.02, 0.0, 0.003]})
    exits = stations.exit_bearings(routes, places, np.arange(3), places)
    middle = exits[exits.station == 1].sort_values("bearing")
    assert middle.bearing.tolist() == pytest.approx([0, 180])
    assert middle.reached.tolist() == [{2}, {0}]


def test_degree_merges_close_bearings_and_shared_stations():
    exits = pd.DataFrame({"bearing": [10.0, 13.0, 90.0, 120.0, 250.0, 300.0], "reached": [{1}, {2}, {3}, {3, 4}, {5}, {6}]})
    # 10 and 13 are within 5 degrees, and 90 and 120 both reach station 3
    assert stations.degree(exits) == 2
    assert stations.degree(exits.iloc[:0]) == 0
