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
    "dropped",
]


def why_dropped(stops, wiki):
    rail = stops["mode"] == "rail"
    rail_items = stops.wikidata[rail & (stops.wikidata != "")]
    return np.select(
        [
            stops.name == "",
            stops.usage == "tourism",
            stops.disused == "yes",
            stops.historic == "yes",
            stops.station == "miniature",
            ~rail & stops.wikidata.isin(rail_items),
            ~rail & ~stops.wikidata.isin(wiki.index),
        ],
        [
            "no name",
            "tourist railway",
            "disused",
            "historic",
            "miniature railway",
            "bus item is a rail station's",
            "no English article",
        ],
        "",
    )


def build(data_dir):
    stops = pd.read_csv(os.path.join(data_dir, "stops.csv"), dtype=str, keep_default_na=False)
    stops[["lon", "lat"]] = stops[["lon", "lat"]].astype(float)
    wiki = pd.read_csv(os.path.join(data_dir, "wikipedia.csv")).set_index("wikidata")

    stops["mode"] = np.where(stops.railway != "", "rail", "bus")
    stops["views"] = stops.wikidata.map(wiki.views).fillna(0).astype(int)
    stops["boardings"] = stops.wikidata.map(wiki.daily_boardings)
    stops["boardings_source"] = stops.wikidata.map(wiki.boardings_original_unit).fillna("")
    stops["dropped"] = why_dropped(stops, wiki)
    kept = stops.dropped == ""
    stops.loc[kept, ["boardings", "boardings_source"]] = impute.fill_boardings(stops[kept])[["boardings", "boardings_source"]]
    stops.loc[~kept, ["boardings", "boardings_source"]] = [np.nan, ""]
    stops = stops.rename(columns={"boardings": "daily_boardings"})
    stops[FIELDS].to_csv(os.path.join(data_dir, "stops_with_importance.csv"), index=False, lineterminator="\n")
