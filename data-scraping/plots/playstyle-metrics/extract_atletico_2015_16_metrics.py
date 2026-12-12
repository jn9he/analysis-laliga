#!/usr/bin/env python3
"""Extract StatsBomb playstyle metrics for Atlético Madrid's 2015/16 La Liga matches."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from extract_sevilla_2015_16_metrics import (
    DATA_DIR,
    EXPECTED_MATCHES,
    OUTPUT_COLUMNS,
    calculate_match,
)


TEAM_NAME = "Atlético Madrid"
MATCH_FILENAME_FRAGMENT = "Atl_etico_Madrid"
DEFAULT_OUTPUT = Path(__file__).with_name("atletico_madrid_2015_16_metrics.csv")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=DATA_DIR,
        help=f"Folder containing match event CSVs (default: {DATA_DIR})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output CSV path (default: {DEFAULT_OUTPUT})",
    )
    args = parser.parse_args()

    paths = sorted(
        args.input_dir.glob(f"*{MATCH_FILENAME_FRAGMENT}*_event_data.csv")
    )
    if len(paths) != EXPECTED_MATCHES:
        parser.error(
            f"Expected {EXPECTED_MATCHES} {TEAM_NAME} match files in "
            f"{args.input_dir}, found {len(paths)}."
        )

    try:
        match_metrics = [
            calculate_match(path, team_name=TEAM_NAME) for path in paths
        ]
    except (OSError, ValueError) as error:
        parser.error(str(error))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(
            destination,
            fieldnames=OUTPUT_COLUMNS,
            extrasaction="raise",
        )
        writer.writeheader()
        writer.writerows(match_metrics)

    print(f"Wrote {len(match_metrics)} matches to {args.output}")
    print("Metrics left blank are unavailable or could not be calculated reliably.")


if __name__ == "__main__":
    main()
