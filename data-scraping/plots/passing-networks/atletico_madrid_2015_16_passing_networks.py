#!/usr/bin/env python3
"""Plot first-substitution passing networks for Atlético Madrid's 2015/16 matches."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from villarreal_2015_16_passing_networks import (
    DATA_DIR,
    EXPECTED_MATCHES,
    GRAPH_COLUMNS,
    graph_records,
    match_graph,
    match_title,
    write_plot,
)


SCRIPT_DIR = Path(__file__).resolve().parent
TEAM_NAME = "Atlético Madrid"
MATCH_FILENAME_FRAGMENT = "Atl_etico_Madrid"
DEFAULT_PLOTS_DIR = SCRIPT_DIR / "atletico_madrid_2015_16"
DEFAULT_GRAPH_CSV = (
    DEFAULT_PLOTS_DIR / "atletico_madrid_2015_16_passing_network_graph.csv"
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=DATA_DIR,
        help=f"Folder containing match event CSVs (default: {DATA_DIR})",
    )
    parser.add_argument(
        "--plots-dir",
        type=Path,
        default=DEFAULT_PLOTS_DIR,
        help=f"Directory for match SVG plots (default: {DEFAULT_PLOTS_DIR})",
    )
    parser.add_argument(
        "--graph-output",
        type=Path,
        default=DEFAULT_GRAPH_CSV,
        help=f"Combined graph CSV path (default: {DEFAULT_GRAPH_CSV})",
    )
    args = parser.parse_args()

    paths = sorted(
        args.input_dir.glob(f"*{MATCH_FILENAME_FRAGMENT}*_event_data.csv")
    )
    if len(paths) != EXPECTED_MATCHES:
        parser.error(
            f"Expected {EXPECTED_MATCHES} {TEAM_NAME} matches in "
            f"{args.input_dir}, found {len(paths)}."
        )

    graph_rows: list[dict[str, object]] = []
    try:
        for path in paths:
            _, teams, match_data = match_graph(path, team_name=TEAM_NAME)
            plot_path = (
                args.plots_dir
                / f"passing-network-{path.stem.removesuffix('_event_data')}.svg"
            )
            write_plot(
                plot_path,
                match_title(path),
                match_data["cutoff_minute"],
                teams,
                match_data["passes_by_team"],
            )
            graph_rows.extend(graph_records(path, teams, match_data))
    except (OSError, ValueError) as error:
        parser.error(str(error))

    args.graph_output.parent.mkdir(parents=True, exist_ok=True)
    with args.graph_output.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(destination, fieldnames=GRAPH_COLUMNS)
        writer.writeheader()
        writer.writerows(graph_rows)

    print(f"Wrote {len(paths)} match plots to {args.plots_dir}")
    print(f"Wrote {len(graph_rows)} node/edge records to {args.graph_output}")
    print("Both teams' networks stop immediately before the first substitution.")


if __name__ == "__main__":
    main()
