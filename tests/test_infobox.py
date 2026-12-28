from station_voronoi.infobox import ridership


def page(rows):
    """Lead-section HTML with an infobox of (header, label, data) rows."""
    trs, last = [], None
    for header, label, data in rows:
        if header != last:
            trs.append(f'<tr><th class="infobox-header">{header}</th></tr>')
            last = header
        trs.append(f'<tr><th class="infobox-label">{label}</th><td class="infobox-data">{data}</td></tr>')
    return f'<p>Intro</p><table class="infobox">{"".join(trs)}</table>'


def test_boardings_sum_systems_and_convert_units():
    rows = [
        ("General information", "Platforms", "2 side platforms"),
        ("Passengers", "FY2019", "15,646 daily boardings (Orange Line)"),
        ("Passengers", "2024", "6,786 daily boardings (Commuter Rail)"),
        ("Passengers", "FY 2025", "1,460,000 annual boardings and alightings (Amtrak)"),
        ("Passengers", "Rank", "7 of 13"),
    ]
    assert ridership(page(rows)) == (15646 + 6786 + 2000, "annual; daily")


def test_unlabeled_counts_are_guessed_by_size():
    assert ridership(page([("Passengers", "2025", "704,657 8.1%")])) == (704657 / 365, "guessed annual")
    assert ridership(page([("Passengers", "2012—2014", "3,354")])) == (3354, "guessed daily")
    assert ridership(page([("Traffic", "Rank", "133 out of 423")])) is None


def test_alightings_and_embedded_boxes_are_not_counted():
    rows = [
        ("Passengers", "2017", "12,122 boardings, 12,122 alightings (weekday average)"),
        ("Passengers", "NRHP reference No.", "100003609"),
    ]
    assert ridership(page(rows)) == (12122, "daily")


def test_lines_in_one_row_are_summed():
    rows = [("Passengers", "May 2025", "Red Line: 1,851 (avg. weekday) Green Line: 883 (avg. weekday)"), ("Passengers", "2019", "9,999")]
    assert ridership(page(rows)) == (1851 + 883, "daily")


def test_ranks_and_alternative_units_are_not_counted():
    rows = [("Passengers", "2025", "NJ Transit 2025 168 (average weekday) Rank 104 of 153 PATCO 2025 2,079 (average weekday) Rank 3 of 14")]
    assert ridership(page(rows)) == (168 + 2079, "daily")
    rows = [("Passengers", "2025", "47 daily weekday boardings (2025) 11,999 total boardings (2025)")]
    assert ridership(page(rows)) == (47, "daily")
    assert ridership(page([("Passengers", "2014", "55 (weekday), 476 (weekend)")])) == (55, "daily")


def test_row_unit_applies_to_counts_without_one():
    rows = [("Passengers", "2017", "400 boardings 486 alightings (Terminal A) 425 boardings 387 alightings (Terminal B) (weekday average)")]
    assert ridership(page(rows)) == (825, "daily")


def test_footnotes_and_other_tables_are_ignored():
    html = page([("Passengers", "2024", "6,786<sup>[1]</sup> daily")])
    assert ridership('<table class="wikitable"><tr><td>5</td></tr></table>' + html) == (6786, "daily")
    assert ridership("<p>No infobox</p>") is None


def test_full_width_rows_under_passengers_are_counted():
    html = (
        '<table class="infobox"><tr><th colspan="2" class="infobox-header">Passengers</th></tr>'
        '<tr class="infobox-hiddenrow"><td colspan="2" class="infobox-full-data"><link/></td></tr>'
        '<tr><td colspan="2" class="infobox-full-data">3,645 boardings (projected)<sup>[1]</sup></td></tr>'
        "</table>"
    )
    assert ridership(html) == (3645, "guessed daily")
    subbox = '<td colspan="2" class="infobox-full-data"><table class="infobox-subbox"><tr><td>12 (Route 9)</td></tr></table></td>'
    html = (
        '<table class="infobox"><tr><th class="infobox-header">Passengers</th></tr>'
        f"<tr>{subbox}</tr>"
        '<tr><th class="infobox-label">2025</th><td class="infobox-data">1,397,190</td></tr>'
        '<tr><td colspan="2" class="infobox-full-data">9th Avenue Station</td></tr></table>'
    )
    assert ridership(html) == (1397190 / 365, "guessed annual")
    assert ridership(page([("Passengers", "", "50,000/year (1928) 4,000/day (1957) 22/day (2004)")])) == (22, "daily")
