# station-voronoi

Assigns US census tracts to the rail transit station they belong to.

## Install

```
pip install -e .
```

## Data

Each step reads the previous steps' files in `data/` and writes its own there.

- `station-voronoi fetch-osm` writes `osm_stations.csv`, every OpenStreetMap rail station, halt and tram stop in the US and Puerto Rico, and `line_stops.csv`, the stops of every subway, light rail and tram route.
