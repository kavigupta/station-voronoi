from station_voronoi import osm


def test_station_rows_mark_bus_stops():
    elements = [
        {"type": "node", "id": 1, "lat": 34.2, "lon": -118.5, "tags": {"amenity": "bus_station", "name": "Balboa", "wikidata": "Q4850196"}},
        {"type": "node", "id": 2, "lat": 34.2, "lon": -118.5, "tags": {"railway": "station", "public_transport": "station", "bus": "yes"}},
        {"type": "node", "id": 3, "lat": 34.2, "lon": -118.5, "tags": {"railway": "tram_stop"}},
    ]
    assert [(r["railway"], r["bus"]) for r in osm.station_rows(elements)] == [("", "yes"), ("station", "yes"), ("tram_stop", "")]


def test_write_csv_dedupes_and_sorts(tmp_path):
    rows = [dict(a=2, b="x"), dict(a=1, b="y"), dict(a=2, b="z")]
    path = tmp_path / "out.csv"
    osm.write_csv(str(path), rows, ["a", "b"], ("a",))
    assert path.read_text() == "a,b\n1,y\n2,z\n"
