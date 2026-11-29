import argparse

from station_voronoi import bus, osm, wikipedia


def main():
    parser = argparse.ArgumentParser(prog="station-voronoi")
    parser.add_argument("--data", default="data")
    parser.add_argument("--cache", default="cache")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch-osm", help="fetch stations and rail transit routes in the US and Puerto Rico")
    commands.add_parser("fetch-bus", help="fetch US bus stations and stops with an English Wikipedia article from Wikidata")
    commands.add_parser("fetch-wikipedia", help="fetch English Wikipedia views and infobox boardings of stations with a Wikidata item")
    args = parser.parse_args()
    if args.command == "fetch-osm":
        osm.fetch(args.data, f"{args.cache}/overpass")
    elif args.command == "fetch-bus":
        bus.fetch(args.data, f"{args.cache}/sparql")
    elif args.command == "fetch-wikipedia":
        wikipedia.fetch(args.data, args.cache)


if __name__ == "__main__":
    main()
