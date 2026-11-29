import argparse

from station_voronoi import osm


def main():
    parser = argparse.ArgumentParser(prog="station-voronoi")
    parser.add_argument("--data", default="data")
    parser.add_argument("--cache", default="cache")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch-osm", help="fetch stations and rail transit routes for every state, Puerto Rico and DC")
    args = parser.parse_args()
    if args.command == "fetch-osm":
        osm.fetch(args.data, f"{args.cache}/overpass")


if __name__ == "__main__":
    main()
