import pandas as pd

from station_voronoi import importance


def test_bus_stops_of_rail_items_or_without_articles_are_dropped():
    stops = pd.DataFrame(
        {
            "name": ["Davis", "Davis busway", "Nubian", "Stop A", "Elm Street"],
            "mode": ["rail", "bus", "bus", "bus", "rail"],
            "wikidata": ["Q1", "Q1", "Q9", "Q7", ""],
        }
    ).assign(usage="", disused="", historic="", station="")
    wiki = pd.DataFrame({"views": [5, 6, 7]}, index=["Q1", "Q9", "Q8"])
    assert importance.why_dropped(stops, wiki).tolist() == [
        "",
        "bus item is a rail station's",
        "",
        "no English article",
        "",
    ]
