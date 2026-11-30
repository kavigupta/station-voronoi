import argparse

from station_voronoi import osm


def main():
    parser = argparse.ArgumentParser(prog="station-voronoi")
    parser.add_argument("--data", default="data")
    parser.add_argument("--cache", default="cache")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch-stops", help="fetch rail and bus stops and rail transit routes in the US and Puerto Rico")
    args = parser.parse_args()
    if args.command == "fetch-stops":
        osm.fetch(args.data, args.cache)


if __name__ == "__main__":
    main()
