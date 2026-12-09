import os

import numpy as np
import pandas as pd

from station_voronoi import impute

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


def could_be_station(stops, wiki):
    """Named, not a tourist, disused, historic or miniature railway, and for bus, an item with an English article that
    isn't a rail station's."""
    rail = stops["mode"] == "rail"
    rail_items = stops.wikidata[rail & (stops.wikidata != "")]
    working = (stops.usage != "tourism") & (stops.disused != "yes") & (stops.historic != "yes") & (stops.station != "miniature")
    return (stops.name != "") & working & (rail | (~stops.wikidata.isin(rail_items) & stops.wikidata.isin(wiki.index)))


def build(data_dir):
    stops = pd.read_csv(os.path.join(data_dir, "stops.csv"), dtype=str, keep_default_na=False)
    stops[["lon", "lat"]] = stops[["lon", "lat"]].astype(float)
    wiki = pd.read_csv(os.path.join(data_dir, "wikipedia.csv")).set_index("wikidata")

    stops["mode"] = np.where(stops.railway != "", "rail", "bus")
    stops["views"] = stops.wikidata.map(wiki.views).fillna(0).astype(int)
    stops["boardings"] = stops.wikidata.map(wiki.daily_boardings)
    stops["boardings_source"] = stops.wikidata.map(wiki.boardings_original_unit).fillna("")
    stops = impute.fill_boardings(stops[could_be_station(stops, wiki)])
    stops = stops.rename(columns={"boardings": "daily_boardings"})
    stops[FIELDS].to_csv(os.path.join(data_dir, "stops_with_importance.csv"), index=False, lineterminator="\n")
