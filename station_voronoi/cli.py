import argparse

from station_voronoi import dedupe, importance, osm, routes, stations, tracts, wikipedia


def main():
    parser = argparse.ArgumentParser(prog="station-voronoi")
    parser.add_argument("--data", default="data")
    parser.add_argument("--cache", default="cache")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch-stops", help="fetch rail and bus stops in the US and Puerto Rico")
    commands.add_parser("fetch-routes", help="fetch the stops of subway, light rail and tram routes")
    commands.add_parser("fetch-wikipedia", help="fetch English Wikipedia views and infobox boardings of stations with a Wikidata item")
    commands.add_parser("importance", help="count the lines at each stop and estimate missing boardings")
    commands.add_parser("stations", help="group stops of one station into one row")
    commands.add_parser("dedupe", help="keep one station per tract, then merge stations too close to each other")
    args = parser.parse_args()
    if args.command == "fetch-stops":
        osm.fetch(args.data, args.cache)
    elif args.command == "fetch-routes":
        routes.fetch(args.data, args.cache)
    elif args.command == "fetch-wikipedia":
        wikipedia.fetch(args.data, args.cache)
    elif args.command == "importance":
        importance.build(args.data)
    elif args.command == "stations":
        stations.build(args.data)
    elif args.command == "dedupe":
        dedupe.build(args.data, tracts.load(args.cache)[0])


if __name__ == "__main__":
    main()
