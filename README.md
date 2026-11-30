# station-voronoi

## Install

```
pip install -e .
```

## Data

Each step reads the previous steps' files in `data/` and writes its own there.

- `station-voronoi fetch-stops` writes `stops.csv`, every stop that might be a station, and `line_stops.csv`, the stops of every subway, light rail and tram route in the US and Puerto Rico. `stops.csv` has every OpenStreetMap rail station, halt and tram stop; every named OpenStreetMap bus stop, bus station or bus platform with a Wikidata item, found through QLever's OpenStreetMap endpoint; and every Wikidata bus station or bus stop with coordinates and an English Wikipedia article. `source` says where each row came from, and `bus` marks the bus ones.
- `station-voronoi fetch-wikipedia` writes `wikipedia.csv`, the English Wikipedia views over the last 60 days of each stop with a Wikidata item, and the daily boardings in its infobox. Counts given per year or month are converted to per day, and Amtrak's counts, which include alightings, are halved. `boardings_unit` says how each count's unit was decided: stated (`daily`, `monthly`, `annual`) or, when the infobox doesn't say, guessed from its size (`guessed annual` at 20,000 or more, else `guessed daily`).
