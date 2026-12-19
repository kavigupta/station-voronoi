import os
import pickle

import geopandas as gpd
import numpy as np
import requests
import shapely

SHAPES = "https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_tract_500k.zip"
HEADERS = {"User-Agent": "station-voronoi/0.1"}


def download(url, path):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with requests.get(url, headers=HEADERS, stream=True, timeout=600) as response:
            response.raise_for_status()
            with open(path + ".tmp", "wb") as f:
                for chunk in response.iter_content(1 << 20):
                    f.write(chunk)
        os.replace(path + ".tmp", path)
    return path


def adjacency(geoms):
    """Pairs (i, j), i < j, of polygons sharing a boundary of positive length."""
    a, b = shapely.STRtree(geoms).query(geoms, predicate="touches")
    a, b = a[a < b], b[a < b]
    shared = shapely.length(shapely.intersection(geoms[a], geoms[b]))
    return np.stack([a[shared > 0], b[shared > 0]], axis=1)


def load(cache_dir):
    """Every 2020 tract with its GEOID and geometry in lon/lat, and the tract adjacency pairs."""
    path = os.path.join(cache_dir, "tracts.pkl")
    if os.path.exists(path):
        with open(path, "rb") as f:
            return pickle.load(f)
    shapes = gpd.read_file(download(SHAPES, os.path.join(cache_dir, os.path.basename(SHAPES)))).to_crs("EPSG:4326")
    tracts = shapes[["GEOID", "geometry"]].rename(columns={"GEOID": "geoid"}).sort_values("geoid").reset_index(drop=True)
    tracts["geometry"] = tracts.geometry.make_valid()
    result = tracts, adjacency(np.asarray(tracts.geometry.values))
    with open(path + ".tmp", "wb") as f:
        pickle.dump(result, f)
    os.replace(path + ".tmp", path)
    return result
