import os

import numpy as np
import pandas as pd

from station_voronoi import impute
from station_voronoi.spatial import unit_xyz

FIELDS = [
    "source",
    "osm_type",
    "osm_id",
    "wikidata",
    "name",
    "mode",
    "lon",
    "lat",
    "views",
    "daily_boardings",
    "boardings_source",
]
SPREAD_METERS = 500


def could_be_station(stops, wiki):
    """Named, not a tourist, disused, historic or miniature railway, and for bus, an item with an English article that
    isn't a rail station's, from Wikidata only when it has no OpenStreetMap object."""
    rail = stops["mode"] == "rail"
    rail_items = stops.wikidata[rail & (stops.wikidata != "")]
    working = (stops.usage != "tourism") & (stops.disused != "yes") & (stops.historic != "yes") & (stops.station != "miniature")
    possible = (stops.name != "") & working & (rail | (~stops.wikidata.isin(rail_items) & stops.wikidata.isin(wiki.index)))
    in_osm = stops.wikidata.isin(stops.wikidata[possible & (stops.source == "osm")])
    return possible & ~((stops.source == "wikidata") & in_osm)


def system_items(stops):
    """Items with a stop over SPREAD_METERS from their center, counting only OpenStreetMap stops when the item has any."""
    stops = stops[stops.wikidata != ""]
    in_osm = stops.wikidata.isin(stops.wikidata[stops.source == "osm"])
    stops = stops[(stops.source == "osm") | ~in_osm]
    xyz = unit_xyz(stops.lon.values, stops.lat.values)
    center = pd.DataFrame(xyz).groupby(stops.wikidata.values).transform("mean").values
    spread = pd.Series(np.linalg.norm(xyz - center, axis=1)).groupby(stops.wikidata.values).max()
    return spread.index[spread > SPREAD_METERS]


def build(data_dir):
    stops = pd.read_csv(os.path.join(data_dir, "stops.csv"), dtype=str, keep_default_na=False)
    stops[["lon", "lat"]] = stops[["lon", "lat"]].astype(float)
    wiki = pd.read_csv(os.path.join(data_dir, "wikipedia.csv")).set_index("wikidata")

    stops["mode"] = np.where(stops.railway != "", "rail", "bus")
    # lines, agencies and streets tagged on many stops
    stops.loc[stops.wikidata.isin(system_items(stops)), "wikidata"] = ""
    stops["views"] = stops.wikidata.map(wiki.views).fillna(0).astype(int)
    stops["boardings"] = stops.wikidata.map(wiki.daily_boardings)
    stops["boardings_source"] = stops.wikidata.map(wiki.boardings_original_unit).fillna("")
    stops = impute.fill_boardings(stops[could_be_station(stops, wiki)])
    stops = stops.rename(columns={"boardings": "daily_boardings"})
    stops[FIELDS].to_csv(os.path.join(data_dir, "stops_with_importance.csv"), index=False, lineterminator="\n")
