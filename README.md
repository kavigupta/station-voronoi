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

- Left out: redirects to a page that is neither another item's article nor titled as a station, e.g. a stop's redirect to its line's article
- Columns:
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

`stops_with_importance.csv`: one row per stop in `stops.csv` that could be a station.

- Left out:
  - stops with no name
  - tourist, disused, historic and miniature railways
  - bus stops whose Wikidata item is a rail station's, or has no English article
  - Wikidata bus stops whose item has OpenStreetMap objects
- Wikidata items that are referenced by any pair of stops that are 1 km apart from each other are removed from all stops they correspond to. We assume these are lines, agencies, streets, etc.
- Columns:
  - `source`, `osm_type`, `osm_id`, `wikidata`, `name`, `lon`, `lat`: from `stops.csv`
  - `mode`: `rail`, or `bus` for stops with no `railway`
  - `views`: from `wikipedia.csv`, 0 without an article
  - `daily_boardings`: from `wikipedia.csv`, else estimated
    - estimate: isotonic fit of log boardings on views, separately for rail and bus
    - infobox counts over 100× the estimate are replaced by it
  - `boardings_source`: the infobox unit, `estimated from views`, or `estimated from views, infobox implausible`

### `station-voronoi stations`

`stations.csv`: one row per station.

- Stops in `stops_with_importance.csv` of one mode with the same name within 500 m
- Columns:
  - `station_id`
  - `name`, `lon`, `lat`
  - `mode`: `rail` or `bus`
  - `views`, `boardings`, `boardings_source`, `wikidata`: of its stop with the most views
  - `osm_ids`: space-separated `type/id`s

### `station-voronoi neighborhood-stations`

`neighborhood_stations.csv`: one row per station, saying whether it gets its own neighborhood.

- Neighborhood name: the station's name without the parts between dashes that are streets, e.g. `Union Square` for `14th Street–Union Square`
- Left out: stations whose whole name is a street, e.g. `Buckeye/Central Ave`, `Canal Street`
- Ranking: rail before bus, then more boardings
- Merging: going down the ranking, keep each other station unless a kept station is
  - in its tract: merge into that station
  - otherwise within 2 km with the same neighborhood name: merge into that station
  - otherwise within 600 m: merge into the closest such station
- Columns:
  - `station_id`, `name`
  - `neighborhood`: neighborhood name, blank for `street name` and `in no tract`
  - `geoid`: 2020 census tract, blank if outside every tract
  - `merged_into`: winning `station_id`, or -1
  - `merge_reason`: `same tract`, `same name`, `within 600 m`, `street name`, `in no tract`, or blank if kept

### `station-voronoi assign`

`tract_stations.csv`: one row per tract with a station.

- Each station kept in `neighborhood_stations.csv` gets its own tract
- Any other tract goes to the closest station that has at least half the tract's area within 1.2 km
  - distance is to the tract's closest point
  - ties go to the higher-ranked station in `neighborhood-stations`
- A tract that would be cut off from its station's shape goes to its next choice
- Columns: `geoid`, `station_id`, `name` (the station's neighborhood name)
