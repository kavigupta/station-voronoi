from station_voronoi import squares


def test_plazas_without_an_item_are_left_out():
    elements = [
        {"type": "node", "id": 1, "lat": 42.4, "lon": -71.1, "tags": {"place": "neighbourhood", "name": "Davis Square"}},
        {"type": "way", "id": 2, "center": {"lat": 42.3, "lon": -71.0}, "tags": {"place": "square", "name": "Dewey Square"}},
        {"type": "node", "id": 3, "lat": 42.3, "lon": -71.0, "tags": {"place": "square", "name": "Copley Square", "wikidata": "Q1"}},
    ]
    assert [r["name"] for r in squares.rows(elements)] == ["Davis Square", "Copley Square"]
