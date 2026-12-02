# station-voronoi

## Install

```
pip install -e .
```

## Steps

Each step reads earlier steps' files in `data/` and writes its own there.

### `station-voronoi fetch-stops`

Covers the US and Puerto Rico.

`stops.csv`: one row per possible station.

- Sources:
  - OpenStreetMap rail stations, halts and tram stops
  - OpenStreetMap bus stops, stations and platforms with a name and a Wikidata item, via QLever
  - Wikidata bus stations and stops with coordinates and an English Wikipedia article
- Columns:
  - `source`: `osm` or `wikidata`
  - `osm_type`, `osm_id`: OpenStreetMap object (blank for Wikidata rows)
  - `name`, `lon`, `lat`
  - `railway`: `station`, `halt`, `tram_stop`, or blank for bus
  - `station`: OpenStreetMap `station` tag, e.g. `subway`
  - `bus`: `yes` for bus stops
  - `network`, `operator`, `wikidata`
  - `usage`: OpenStreetMap `usage` tag, e.g. `tourism`
  - `disused`: `yes` if tagged disused or abandoned
  - `historic`: `yes` if tagged as a historic railway station

### `station-voronoi fetch-routes`

`routes.csv`: one row per stop of each subway, light rail and tram route in the US and Puerto Rico.

- `route_id`: OpenStreetMap route relation
- `route`: `subway`, `light_rail` or `tram`
- `ref`: route ref, or name
- `node_id`, `lon`, `lat`: the stop
