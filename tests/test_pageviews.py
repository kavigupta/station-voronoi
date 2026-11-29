from station_voronoi import pageviews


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
    monkeypatch.setattr(pageviews, "get", lambda url, params, cache_dir: response)
    assert pageviews.views(["Davis station", "Porter station", "Missing"], "unused") == {
        "Davis station": 7,
        "Porter station": 5,
        "Missing": 0,
    }
