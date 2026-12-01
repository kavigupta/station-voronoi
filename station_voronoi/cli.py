import argparse

from station_voronoi import osm, routes


def main():
    parser = argparse.ArgumentParser(prog="station-voronoi")
    parser.add_argument("--data", default="data")
    parser.add_argument("--cache", default="cache")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch-stops", help="fetch rail and bus stops in the US and Puerto Rico")
    commands.add_parser("fetch-routes", help="fetch the stops of subway, light rail and tram routes")
    args = parser.parse_args()
    if args.command == "fetch-stops":
        osm.fetch(args.data, args.cache)
    elif args.command == "fetch-routes":
        routes.fetch(args.data, args.cache)


if __name__ == "__main__":
    main()
