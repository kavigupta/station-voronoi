from dataclasses import dataclass


@dataclass(frozen=True)
class Region:
    iso: str
    osm_relation: int
    wikidata: str


REGIONS = [Region("US", 148838, "Q30"), Region("PR", 4422604, "Q1183")]
