import numpy as np
import pandas as pd
import pytest

from station_voronoi import impute


def test_missing_boardings_follow_views_monotonically():
    views = np.array([10, 100, 1000, 50, 5000, 0, 100])
    boardings = np.array([20.0, 200.0, 2000.0, np.nan, np.nan, np.nan, 1e6])
    table = pd.DataFrame(dict(mode="rail", views=views, boardings=boardings, boardings_source=["daily"] * 3 + [""] * 3 + ["daily"]))
    filled = impute.fill_boardings(table)
    result = filled.boardings.values
    assert filled.boardings_source.tolist() == ["daily"] * 3 + ["estimated from views"] * 3 + ["estimated from views, infobox implausible"]
    assert result[:3].tolist() == [20, 200, 2000]
    assert result[6] == pytest.approx(200)
    assert 20 < result[3] < 200
    assert result[4] == pytest.approx(2000)
    assert result[5] == pytest.approx(20)


def test_modes_are_fit_separately():
    table = pd.DataFrame(
        dict(
            mode=["rail", "rail", "bus", "bus"],
            views=[10, 100, 10, 100],
            boardings=[1000.0, np.nan, 10.0, np.nan],
            boardings_source=["daily", "", "daily", ""],
        )
    )
    assert impute.fill_boardings(table).boardings.tolist() == [1000, 1000, 10, 10]
