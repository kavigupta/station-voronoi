from station_voronoi.wikipedia import station_pages


def test_redirects_are_kept_only_into_station_pages():
    page_of = {
        "Radnor station (SEPTA Regional Rail)": "Radnor station",
        "Cortlandt Street (BMT Broadway Line)": "Chambers Street–World Trade Center",
        "Chambers Street–World Trade Center": "Chambers Street–World Trade Center",
        "Custis station": "Metroway",
    }
    assert station_pages(page_of, set(page_of)) == {
        "Radnor station (SEPTA Regional Rail)",
        "Cortlandt Street (BMT Broadway Line)",
        "Chambers Street–World Trade Center",
    }
