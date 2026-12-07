import pandas as pd

from station_voronoi import importance


def routes_frame(rows):
    return pd.DataFrame(rows, columns=["route_id", "node_id", "lon", "lat"])


def test_interlined_routes_are_one_line():
    # routes 1 and 2 share node 10 somewhere, route 3 never shares a node
    stops = routes_frame([(1, 10, 0, 0), (2, 10, 0, 0), (2, 11, 0, 0.01), (3, 12, 0, 0.01)])
    line = importance.line_groups(stops)
    assert line[0] == line[1] == line[2] != line[3]


def test_count_lines_within_radius():
    stops = routes_frame([(1, 10, 0, 0), (2, 11, 0, 0.001), (3, 12, 0, 0.01)])
    places = pd.DataFrame({"lon": [0.0], "lat": [0.0]})
    # 0.001 degrees of latitude is about 111 m, 0.01 is about 1.1 km
    assert importance.count_lines(places, stops).tolist() == [2]


def test_bus_stops_of_rail_items_or_without_articles_are_dropped():
    stops = pd.DataFrame(
        {
            "name": ["Davis", "Davis busway", "Nubian", "Stop A", "Elm Street"],
            "mode": ["rail", "bus", "bus", "bus", "rail"],
            "wikidata": ["Q1", "Q1", "Q9", "Q7", ""],
            "lines": [2, 0, 0, 0, 1],
        }
    ).assign(usage="", disused="", historic="", station="")
    wiki = pd.DataFrame({"views": [5, 6, 7]}, index=["Q1", "Q9", "Q8"])
    assert importance.why_dropped(stops, wiki).tolist() == [
        "",
        "bus item is a rail station's",
        "",
        "no English article",
        "street name, not a transfer",
    ]
