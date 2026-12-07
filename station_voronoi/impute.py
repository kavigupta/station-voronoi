import numpy as np
from scipy.optimize import isotonic_regression

# a stated count this many times what the station's views predict is taken to be a mistake in the infobox
IMPLAUSIBLE = 100


def fill_boardings(stations):
    """`stations` with missing and implausible boardings estimated from views, each mode by its own fit."""
    boardings, estimated = stations.boardings.values.astype(float), np.zeros(len(stations), bool)
    for mode in stations["mode"].unique():
        rows = (stations["mode"] == mode).values
        boardings[rows], estimated[rows] = estimate(stations.views.values[rows], boardings[rows])
    source = np.where(
        stations.boardings_source == "",
        "estimated from views",
        np.where(estimated, "estimated from views, infobox implausible", stations.boardings_source),
    )
    return stations.assign(boardings=boardings.round(1), boardings_source=source)


def estimate(views, boardings):
    predicted = fit(views, boardings)
    estimated = ~(boardings > 0) | (boardings > IMPLAUSIBLE * predicted)
    predicted = fit(views, np.where(estimated, np.nan, boardings))
    return np.where(estimated, predicted, boardings), estimated


def fit(views, boardings):
    """Boardings predicted from views by the nondecreasing fit of log boardings on log views."""
    known = np.isfinite(boardings) & (boardings > 0)
    x, y = np.log1p(views[known]), np.log(boardings[known])
    order = np.argsort(x, kind="stable")
    fitted = isotonic_regression(y[order]).x
    # equal views must get one estimate, so the fit is averaged over ties before interpolating
    xs, inverse = np.unique(x[order], return_inverse=True)
    ys = np.bincount(inverse, fitted) / np.bincount(inverse)
    return np.exp(np.interp(np.log1p(views), xs, ys))
