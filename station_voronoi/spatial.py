import numpy as np

EARTH_RADIUS = 6_371_000


def unit_xyz(lon, lat):
    """Points on a sphere of EARTH_RADIUS, so chord lengths are distances in meters at station scales."""
    lon, lat = np.radians(lon), np.radians(lat)
    return EARTH_RADIUS * np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], axis=1)
