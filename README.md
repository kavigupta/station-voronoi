# station-voronoi

## Install

```
pip install -e .
```

## Data

Each step reads the previous steps' files in `data/` and writes its own there.

- `station-voronoi fetch-osm` writes `osm_stations.csv`, every OpenStreetMap rail station, halt and tram stop in the US and Puerto Rico, and `line_stops.csv`, the stops of every subway, light rail and tram route.
- `station-voronoi fetch-bus` writes `bus_stations.csv`, every Wikidata bus station or bus stop in the US with an English Wikipedia article and coordinates, except those with a closing date.
