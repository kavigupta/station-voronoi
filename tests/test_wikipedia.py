from station_voronoi import wikipedia


def test_views_follow_redirects_and_sum_days(monkeypatch):
    response = {
        "query": {
            "redirects": [{"from": "Davis station", "to": "Davis station (MBTA)"}],
            "pages": [
                {"title": "Davis station (MBTA)", "pageviews": {"2026-01-01": 3, "2026-01-02": None, "2026-01-03": 4}},
                {"title": "Porter station", "pageviews": {"2026-01-01": 5}},
            ],
        }
    }
    monkeypatch.setattr(wikipedia, "get", lambda url, params, cache_dir: response)
    assert wikipedia.views(["Davis station", "Porter station", "Missing"], "unused") == {
        "Davis station": 7,
        "Porter station": 5,
        "Missing": 0,
    }


def test_boardings_sum_systems_and_convert_units():
    rows = [
        ("General information", "Platforms", "2 side platforms"),
        ("Passengers", "FY2019", "15,646 daily boardings (Orange Line)"),
        ("Passengers", "2024", "6,786 daily boardings (Commuter Rail)"),
        ("Passengers", "FY 2025", "1,460,000 annual boardings and alightings (Amtrak)"),
        ("Passengers", "Rank", "7 of 13"),
    ]
    assert wikipedia.boardings(rows) == (15646 + 6786 + 2000, "annual; daily")


def test_unlabeled_counts_are_guessed_by_size():
    assert wikipedia.boardings([("Passengers", "2025", "704,657 8.1%")]) == (704657 / 365, "guessed annual")
    assert wikipedia.boardings([("Passengers", "2012—2014", "3,354")]) == (3354, "guessed daily")
    assert wikipedia.boardings([("Traffic", "Rank", "133 out of 423")]) is None


def test_passenger_snippet_keeps_only_passenger_fields():
    text = (
        "{{Infobox station\n| name = A\n| passengers = {{BART ridership|A}}<ref>x</ref>\n"
        "| pass_year = 2020\n| services = {{Adjacent stations|a=b}}\n}}"
    )
    assert (
        wikipedia.passenger_snippet("A station", text) == "{{Infobox station\n| passengers = {{BART ridership|A}}\n| pass_year = 2020\n}}"
    )
    assert wikipedia.passenger_snippet("B station", "{{Infobox station\n| name = B\n}}") is None
    nycs = wikipedia.passenger_snippet("C station", "{{Infobox NYCS\n| name = C\n}}")
    assert "{{Infobox New York City Subway station/ridership|C station|}}" in nycs


def test_alightings_and_embedded_boxes_are_not_counted():
    rows = [
        ("Passengers", "2017", "12,122 boardings, 12,122 alightings (weekday average)"),
        ("Passengers", "NRHP reference No.", "100003609"),
    ]
    assert wikipedia.boardings(rows) == (12122, "daily")


def test_lines_in_one_row_are_summed():
    rows = [("Passengers", "May 2025", "Red Line: 1,851 (avg. weekday) Green Line: 883 (avg. weekday)"), ("Passengers", "2019", "9,999")]
    assert wikipedia.boardings(rows) == (1851 + 883, "daily")


def test_ranks_and_alternative_units_are_not_counted():
    rows = [
        ("Passengers", "undated", "NJ Transit 2025 168 (average weekday) Rank 104 of 153 PATCO 2025 2,079 (average weekday) Rank 3 of 14")
    ]
    assert wikipedia.boardings(rows) == (168 + 2079, "daily")
    rows = [("Passengers", "undated", "47 daily weekday boardings (2025) 11,999 total boardings (2025)")]
    assert wikipedia.boardings(rows) == (47, "daily")
    assert wikipedia.boardings([("Passengers", "2014", "55 (weekday), 476 (weekend)")]) == (55, "daily")


def test_row_unit_applies_to_counts_without_one():
    rows = [("Passengers", "2017", "400 boardings 486 alightings (Terminal A) 425 boardings 387 alightings (Terminal B) (weekday average)")]
    assert wikipedia.boardings(rows) == (825, "daily")
