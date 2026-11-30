from station_voronoi import wikidata


def binding(item, name, point):
    return {"item": {"value": f"http://www.wikidata.org/entity/{item}"}, "name": {"value": name}, "point": {"value": point}}


def test_rows_parse_points_and_sort_by_item():
    bindings = [binding("Q5178506", "Courthouse", "Point(-71.0466 42.3523)"), binding("Q537041", "Nubian", "Point(-71.084 42.3295)")]
    assert wikidata.rows(bindings) == [
        dict(source="wikidata", name="Nubian", lon=-71.084, lat=42.3295, bus="yes", wikidata="Q537041"),
        dict(source="wikidata", name="Courthouse", lon=-71.0466, lat=42.3523, bus="yes", wikidata="Q5178506"),
    ]
