from dataclasses import dataclass


@dataclass(frozen=True)
class Region:
    iso: str
    osm_relation: int
    wikidata: str

    @property
    def overpass_area(self):
        return f'area["ISO3166-1"="{self.iso}"][admin_level=2]'


REGIONS = [Region("US", 148838, "Q30"), Region("PR", 4422604, "Q1183")]
