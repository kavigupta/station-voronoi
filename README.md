# station-voronoi

## Install

```
pip install -e .
```

## Data

Each step reads the previous steps' files in `data/` and writes its own there.

- `station-voronoi fetch-osm` writes `osm_stations.csv`, every OpenStreetMap rail station, halt and tram stop in the US and Puerto Rico, and `line_stops.csv`, the stops of every subway, light rail and tram route.
- `station-voronoi fetch-bus` writes `bus_stations.csv`, every Wikidata bus station or bus stop in the US with an English Wikipedia article and coordinates, except those with a closing date.
- `station-voronoi fetch-wikipedia` writes `wikipedia.csv`, the English Wikipedia views over the last 60 days of each station and bus station with a Wikidata item, and the daily boardings in its infobox. Counts given per year or month are converted to per day, and Amtrak's counts, which include alightings, are halved. `boardings_unit` says how each count's unit was decided: stated (`daily`, `monthly`, `annual`) or, when the infobox doesn't say, guessed from its size (`guessed annual` at 20,000 or more, else `guessed daily`).
