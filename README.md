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

### `station-voronoi fetch-squares`

`squares.csv`: one row per OpenStreetMap place named after a square, e.g. `Davis Square`, `Uphams Corner`, `Cleveland Circle`.

- Any `place` tag with a name ending in `Square`, `Corner` or `Circle`
- Left out: `place=square` without a Wikidata item, which are mostly plazas and memorial intersections
- Columns:
  - `osm_type`, `osm_id`, `name`, `lon`, `lat`, `wikidata`
  - `place`: OpenStreetMap `place` tag, e.g. `neighbourhood`, `hamlet`
  - `views`: page views of its English Wikipedia article over the last 60 days, 0 without one

### `station-voronoi neighborhoods`

`neighborhoods.csv`: one row per neighborhood. Every station and square gets one, and they overlap freely.

- Name: the place's name without the parts between dashes that are streets, e.g. `Union Square` for `14th Street–Union Square`
- Left out: places whose whole name is a street, e.g. `Buckeye/Central Ave`, `Canal Street`, and places in no tract
- Tracts: the place's own tract, plus each tract with at least half its area within 1.2 km of the place, kept only if connected to
  the place's own tract through such tracts
- Merging, so these are one neighborhood:
  - places within 2 km with the same name, e.g. Union Square station and Union Square: the less important one takes the other's tracts
  - places with the identical set of tracts, e.g. Davis station and Davis Square
- Columns:
  - `neighborhood_id`
  - `name`: its places' names joined with ` / `, most important first: rail, then bus, then squares, then more boardings or views
  - `kind`: `rail`, `bus` or `square`, of its most important place
  - `stations`: space-separated `station_id`s
  - `squares`: space-separated OpenStreetMap `type/id`s
  - `lon`, `lat`: its most important place
  - `tracts`: number of tracts
  - `geoids`: space-separated 2020 census tracts
