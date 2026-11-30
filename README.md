# station-voronoi

## Install

```
pip install -e .
```

## Data

Each step reads the previous steps' files in `data/` and writes its own there.

- `station-voronoi fetch-stops` writes `stops.csv`, every stop that might be a station, and `line_stops.csv`, the stops of every subway, light rail and tram route in the US and Puerto Rico. `stops.csv` has every OpenStreetMap rail station, halt and tram stop; every named OpenStreetMap bus stop, bus station or bus platform with a Wikidata item, found through QLever's OpenStreetMap endpoint; and every Wikidata bus station or bus stop with coordinates and an English Wikipedia article. `source` says where each row came from, and `bus` marks the bus ones.
- `station-voronoi fetch-wikipedia` writes `wikipedia.csv`, the English Wikipedia views over the last 60 days of each station and bus station with a Wikidata item, and the daily boardings in its infobox. Counts given per year or month are converted to per day, and Amtrak's counts, which include alightings, are halved. `boardings_unit` says how each count's unit was decided: stated (`daily`, `monthly`, `annual`) or, when the infobox doesn't say, guessed from its size (`guessed annual` at 20,000 or more, else `guessed daily`).
- `station-voronoi stations` writes `stations.csv`. OpenStreetMap entries with the same name within 500 m are one station, and `lines` counts the subway, light rail and tram lines with a stop within 200 m, with routes that share a stop counted as one line. Each station has its infobox boardings, or where there are none, boardings estimated from its views by a nondecreasing fit of log boardings on log views. A count more than 100 times what its views predict is taken to be an infobox mistake and estimated instead. Bus stops in `stops.csv` are added with `mode` `bus` and no lines, so street-named ones are dropped too, one per Wikidata item with an English article that isn't also a rail station's. Items tagged on OpenStreetMap objects more than 500 m apart are skipped, since those are agencies or streets. Missing bus boardings come from a separate fit on bus stations. `boardings_source` is the infobox unit or says the count was estimated. Rows with a `dropped` reason are kept for reference but are not stations.
