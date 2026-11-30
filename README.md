# station-voronoi

## Install

```
pip install -e .
```

## Data

Each step reads the previous steps' files in `data/` and writes its own there.

- `station-voronoi fetch-stops` writes `stops.csv`, every stop that might be a station, and `line_stops.csv`, the stops of every subway, light rail and tram route in the US and Puerto Rico. `stops.csv` has every OpenStreetMap rail station, halt and tram stop; every named OpenStreetMap bus stop, bus station or bus platform with a Wikidata item, found through QLever's OpenStreetMap endpoint; and every Wikidata bus station or bus stop with coordinates and an English Wikipedia article. `source` says where each row came from, and `bus` marks the bus ones.
