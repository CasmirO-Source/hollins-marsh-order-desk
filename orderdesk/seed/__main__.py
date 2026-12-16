"""Write the demo data to the local workbook or the real Google Sheet.

    python -m orderdesk.seed --store local --reset
    python -m orderdesk.seed --store sheets --reset

Why the refusal without --reset: the Google Sheet may hold the team's real
edits. Wiping it must be a deliberate choice, never an accident.
"""
import argparse
import random
import sys

from orderdesk.config import load_settings
from orderdesk.seed.generate import build_seed
from orderdesk.store import get_store

SEED = 42  # same number, same demo data, every time


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m orderdesk.seed", description="Fill the Sheet with demo data.")
    parser.add_argument("--store", choices=["local", "sheets"], required=True, help="where to write")
    parser.add_argument("--reset", action="store_true", help="replace whatever is there already")
    args = parser.parse_args(argv)

    settings = load_settings()
    settings.store = args.store
    store = get_store(settings)
    store.ensure_tabs()
    if not args.reset and store.read("Orders"):
        print("Sheet already has data; use --reset", file=sys.stderr)
        return 1

    for tab, rows in build_seed(random.Random(SEED)).items():
        store.replace_all(tab, rows)
        print(f"{tab:<17} {len(rows):>4} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
