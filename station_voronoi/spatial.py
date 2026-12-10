import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

EARTH_RADIUS = 6_371_000


def unit_xyz(lon, lat):
    """Points on a sphere of EARTH_RADIUS, so chord lengths are distances in meters at station scales."""
    lon, lat = np.radians(lon), np.radians(lat)
    return EARTH_RADIUS * np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], axis=1)


def components(n, pairs):
    pairs = np.asarray(sorted(pairs), dtype=int).reshape(-1, 2)
    return connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n)), directed=False)[1]
