import pandas as pd

from station_voronoi import stations


def stops_frame(rows):
    return pd.DataFrame(rows, columns=["route_id", "node_id", "lon", "lat"])


def test_interlined_routes_are_one_line():
    # routes 1 and 2 share node 10 somewhere, route 3 never shares a node
    stops = stops_frame([(1, 10, 0, 0), (2, 10, 0, 0), (2, 11, 0, 0.01), (3, 12, 0, 0.01)])
    line = stations.line_groups(stops)
    assert line[0] == line[1] == line[2] != line[3]


def test_count_lines_within_radius():
    stops = stops_frame([(1, 10, 0, 0), (2, 11, 0, 0.001), (3, 12, 0, 0.01)])
    places = pd.DataFrame({"lon": [0.0], "lat": [0.0]})
    # 0.001 degrees of latitude is about 111 m, 0.01 is about 1.1 km
    assert stations.count_lines(places, stops).tolist() == [2]


def test_group_joins_same_name_nearby_only():
    entries = pd.DataFrame(
        {
            "name": ["Davis", "Davis", "Davis", "Porter"],
            "lon": [0.0, 0.002, 1.0, 0.0],
            "lat": [0.0, 0.0, 0.0, 0.0],
            "wikidata": ["Q1", "", "", "Q2"],
            "osm_key": ["node/1", "way/2", "node/3", "node/4"],
        }
    )
    grouped = stations.group(entries, pd.Series({"Q1": 50, "Q2": 7}))
    assert sorted(zip(grouped.name, grouped.views, grouped.osm_ids, strict=True)) == [
        ("Davis", 0, "node/3"),
        ("Davis", 50, "node/1 way/2"),
        ("Porter", 7, "node/4"),
    ]
