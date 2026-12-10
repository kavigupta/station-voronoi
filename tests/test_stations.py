import pandas as pd

from station_voronoi import stations

COLUMNS = ["osm_type", "osm_id", "name", "mode", "lon", "wikidata", "views", "daily_boardings"]


def test_stops_join_by_name_and_mode_nearby_only():
    stops = pd.DataFrame(
        [
            ("node", "1", "Davis", "rail", 0.0, "Q1", 50, 300.0),
            ("way", "2", "Davis", "rail", 0.002, "", 0, 20.0),
            ("node", "3", "Davis", "rail", 1.0, "", 0, 20.0),
            ("node", "4", "Davis", "bus", 0.0, "Q2", 7, 40.0),
        ],
        columns=COLUMNS,
    ).assign(lat=0.0, boardings_source="")
    stops["osm_key"] = stops.osm_type + "/" + stops.osm_id
    grouped = stations.group(stops, stations.station_of(stops))
    assert sorted(zip(grouped["mode"], grouped.osm_ids, grouped.boardings, strict=True)) == [
        ("bus", "node/4", 40.0),
        ("rail", "node/1 way/2", 300.0),
        ("rail", "node/3", 20.0),
    ]
