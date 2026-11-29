import argparse

from station_voronoi import osm, pageviews, stations


def main():
    parser = argparse.ArgumentParser(prog="station-voronoi")
    parser.add_argument("--data", default="data")
    parser.add_argument("--cache", default="cache")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch-osm", help="fetch stations and rail transit routes for every state, Puerto Rico and DC")
    commands.add_parser("fetch-pageviews", help="fetch English Wikipedia views of stations with a Wikidata item")
    commands.add_parser("stations", help="group OSM entries into stations and count the lines at each")
    args = parser.parse_args()
    if args.command == "fetch-osm":
        osm.fetch(args.data, f"{args.cache}/overpass")
    elif args.command == "fetch-pageviews":
        pageviews.fetch(args.data, args.cache)
    elif args.command == "stations":
        stations.build(args.data)


if __name__ == "__main__":
    main()
