from station_voronoi import osm


def test_station_rows_use_way_centers_and_flags():
    elements = [
        {"type": "node", "id": 1, "lat": 42.0, "lon": -71.0, "tags": {"railway": "station", "name": "Davis", "wikidata": "Q1"}},
        {"type": "way", "id": 2, "center": {"lat": 42.1, "lon": -71.1}, "tags": {"railway": "halt", "disused:railway": "halt"}},
        {"type": "way", "id": 3, "tags": {"railway": "station"}},
    ]
    rows = osm.station_rows(elements)
    assert [(r["osm_id"], r["name"], r["lat"], r["disused"]) for r in rows] == [(1, "Davis", 42.0, ""), (2, "", 42.1, "yes")]


def test_station_rows_mark_bus_stops():
    elements = [
        {"type": "node", "id": 1, "lat": 34.2, "lon": -118.5, "tags": {"amenity": "bus_station", "name": "Balboa", "wikidata": "Q4850196"}},
        {"type": "node", "id": 2, "lat": 34.2, "lon": -118.5, "tags": {"railway": "station", "public_transport": "station", "bus": "yes"}},
        {"type": "node", "id": 3, "lat": 34.2, "lon": -118.5, "tags": {"railway": "tram_stop"}},
    ]
    assert [(r["railway"], r["bus"]) for r in osm.station_rows(elements)] == [("", "yes"), ("station", "yes"), ("tram_stop", "")]


def test_stop_rows_keep_node_members_only():
    elements = [
        {
            "type": "relation",
            "id": 10,
            "tags": {"route": "light_rail", "ref": "Green-B"},
            "members": [{"type": "node", "ref": 1}, {"type": "way", "ref": 5}, {"type": "node", "ref": 2}],
        },
        {"type": "node", "id": 1, "lat": 42.0, "lon": -71.0},
    ]
    assert osm.stop_rows(elements) == [dict(route_id=10, route="light_rail", ref="Green-B", node_id=1, lon=-71.0, lat=42.0)]


def test_write_csv_dedupes_and_sorts(tmp_path):
    rows = [dict(a=2, b="x"), dict(a=1, b="y"), dict(a=2, b="z")]
    path = tmp_path / "out.csv"
    osm.write_csv(str(path), rows, ["a", "b"], ("a",))
    assert path.read_text() == "a,b\n1,y\n2,z\n"
