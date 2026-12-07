import pandas as pd

from station_voronoi import stations


def routes_frame(rows):
    return pd.DataFrame(rows, columns=["route_id", "node_id", "lon", "lat"])


def test_interlined_routes_are_one_line():
    # routes 1 and 2 share node 10 somewhere, route 3 never shares a node
    stops = routes_frame([(1, 10, 0, 0), (2, 10, 0, 0), (2, 11, 0, 0.01), (3, 12, 0, 0.01)])
    line = stations.line_groups(stops)
    assert line[0] == line[1] == line[2] != line[3]


def test_count_lines_within_radius():
    stops = routes_frame([(1, 10, 0, 0), (2, 11, 0, 0.001), (3, 12, 0, 0.01)])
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
    wiki = pd.DataFrame(
        {"views": [50, 7], "daily_boardings": [300.0, None], "boardings_original_unit": ["daily", None]}, index=["Q1", "Q2"]
    )
    grouped = stations.group(entries, wiki)
    assert sorted(zip(grouped.name, grouped.views, grouped.osm_ids, strict=True)) == [
        ("Davis", 0, "node/3"),
        ("Davis", 50, "node/1 way/2"),
        ("Porter", 7, "node/4"),
    ]


def test_bus_stations_prefer_osm_and_skip_rail_and_spread_items():
    rows = [
        ("wikidata", "", "", "Davis busway", 0.0, "Q1"),
        ("wikidata", "", "", "Nubian station", 1.0, "Q9"),
        ("osm", "node", "5", "Nubian", 1.001, "Q9"),
        ("osm", "node", "6", "Stop A", 2.0, "Q7"),
        ("osm", "node", "7", "Stop B", 2.1, "Q7"),
    ]
    bus = pd.DataFrame(rows, columns=["source", "osm_type", "osm_id", "name", "lon", "wikidata"]).assign(lat=0.0)
    bus["osm_key"] = bus.osm_type + "/" + bus.osm_id
    wiki = pd.DataFrame(
        {"views": [50, 876, 3], "daily_boardings": [None, 3128.0, None], "boardings_original_unit": [None, "daily", None]},
        index=["Q1", "Q9", "Q7"],
    )
    found = stations.bus_stations(bus, pd.Series(["Q1", ""]), wiki)
    assert found[["name", "lon", "osm_ids", "views", "boardings", "lines"]].values.tolist() == [["Nubian", 1.001, "node/5", 876, 3128.0, 0]]
