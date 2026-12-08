import argparse

from .server import serve

parser = argparse.ArgumentParser(prog="notes")
commands = parser.add_subparsers(dest="command", required=True)
run = commands.add_parser("serve")
run.add_argument("--port", type=int, default=8791)
run.add_argument("--data", default="./data")
args = parser.parse_args()
serve(args.port, args.data)
