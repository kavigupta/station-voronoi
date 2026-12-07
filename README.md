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

### `station-voronoi fetch-wikipedia`

`wikipedia.csv`: one row per Wikidata item in `stops.csv` with an English article.

- `wikidata`, `title`
- `views`: page views over the last 60 days
- `daily_boardings`: from the infobox, or blank
  - yearly and monthly counts converted to daily
  - Amtrak counts halved, since they include alightings
- `boardings_original_unit`: the infobox count's unit
  - stated: `daily`, `monthly` or `annual`
  - unstated: `guessed annual` at 20,000 or more, else `guessed daily`
  - joined with `; ` when the infobox has counts for several systems, which are summed

### `station-voronoi importance`

`stops_with_importance.csv`: one row per row of `stops.csv`.

- `source`, `osm_type`, `osm_id`, `wikidata`, `name`, `lon`, `lat`: from `stops.csv`
- `mode`: `rail`, or `bus` for stops with no `railway`
- `line_ids`: space-separated lines in `routes.csv` with a stop within 200 m, each named by one of its route relations; routes sharing a stop are one line; blank for bus
- `lines`: how many `line_ids`
- `views`: from `wikipedia.csv`, 0 without an article
- `daily_boardings`: from `wikipedia.csv`, else estimated; blank for dropped stops
  - estimate: isotonic fit of log boardings on views, separately for rail and bus
  - infobox counts over 100× the estimate are replaced by it
- `boardings_source`: the infobox unit, `estimated from views`, or `estimated from views, infobox implausible`
- `dropped`: blank for kept stops; otherwise one of
  - `no name`, `tourist railway`, `disused`, `historic`, `miniature railway`
  - `bus item is a rail station's`, `no English article`: bus only

### `station-voronoi stations`

`stations.csv`: one row per station.

- Rail: kept stops in `stops_with_importance.csv` with the same name within 500 m
- Bus: one per Wikidata item
  - placed at its OpenStreetMap objects when it has any
  - skipped if they are over 500 m apart (agencies, streets)
- Left out: stations named after a street, with under 2 lines
- Columns:
  - `station_id`
  - `name`, `lon`, `lat`
  - `mode`: `rail` or `bus`
  - `lines`: distinct `line_ids` of its stops
  - `views`, `boardings`, `boardings_source`, `wikidata`: of its stop with the most views
  - `osm_ids`: space-separated `type/id`s
