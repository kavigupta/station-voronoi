import pandas as pd

from station_voronoi import importance


def stops_frame(columns):
    return pd.DataFrame(columns).assign(usage="", disused="", historic="", station="", lat=0.0)


def test_bus_stops_of_rail_items_without_articles_or_in_osm_cannot_be_stations():
    stops = stops_frame(
        {
            "source": ["osm", "osm", "wikidata", "osm", "osm", "osm"],
            "name": ["Davis", "Davis busway", "Nubian station", "Nubian", "Stop A", "Elm Street"],
            "mode": ["rail", "bus", "bus", "bus", "bus", "rail"],
            "wikidata": ["Q1", "Q1", "Q9", "Q9", "Q7", ""],
        }
    ).assign(lon=0.0)
    wiki = pd.DataFrame({"views": [5, 6, 7]}, index=["Q1", "Q9", "Q8"])
    assert importance.could_be_station(stops, wiki).tolist() == [True, False, False, True, False, True]


def test_system_items_are_spread_over_osm_objects():
    stops = stops_frame(
        {
            "source": ["wikidata", "osm", "osm", "osm", "osm"],
            "wikidata": ["Q9", "Q9", "Q7", "Q7", ""],
            "lon": [1.0, 1.001, 2.0, 2.1, 3.0],
        }
    )
    assert importance.system_items(stops).tolist() == ["Q7"]
