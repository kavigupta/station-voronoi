import pandas as pd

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
