import pandas as pd

from station_voronoi import importance


def stops_frame(columns):
    return pd.DataFrame(columns).assign(usage="", disused="", historic="", station="", lat=0.0)


def test_bus_stops_of_rail_items_or_without_articles_cannot_be_stations():
    stops = stops_frame(
        {
            "name": ["Davis", "Davis busway", "Nubian", "Stop A", "Elm Street"],
            "mode": ["rail", "bus", "bus", "bus", "rail"],
            "wikidata": ["Q1", "Q1", "Q9", "Q7", ""],
        }
    ).assign(source="osm", lon=0.0)
    wiki = pd.DataFrame({"views": [5, 6, 7]}, index=["Q1", "Q9", "Q8"])
    assert importance.could_be_station(stops, wiki).tolist() == [True, False, True, False, True]


def test_bus_items_spread_over_osm_objects_cannot_be_stations():
    stops = stops_frame(
        {
            "source": ["wikidata", "osm", "osm", "osm"],
            "name": ["Nubian station", "Nubian", "Route 1", "Route 1"],
            "mode": "bus",
            "wikidata": ["Q9", "Q9", "Q7", "Q7"],
            "lon": [1.0, 1.001, 2.0, 2.1],
        }
    )
    wiki = pd.DataFrame({"views": [5, 6]}, index=["Q9", "Q7"])
    assert importance.could_be_station(stops, wiki).tolist() == [True, True, False, False]
