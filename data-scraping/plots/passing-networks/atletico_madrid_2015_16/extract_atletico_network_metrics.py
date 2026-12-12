#!/usr/bin/env python3
"""Calculate match-level network metrics from Atlético Madrid's 2015/16 graph CSV."""

from __future__ import annotations

import argparse
import csv
import importlib.util
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
TEAM_NAME = "Atlético Madrid"
EXPECTED_MATCHES = 38
DEFAULT_INPUT = SCRIPT_DIR / "atletico_madrid_2015_16_passing_network_graph.csv"
DEFAULT_OUTPUT = SCRIPT_DIR / "atletico_madrid_2015_16_network_metrics.csv"
METRICS_SCRIPT = (
    SCRIPT_DIR.parent
    / "villarreal_2015_16"
    / "extract_villarreal_network_metrics.py"
)

spec = importlib.util.spec_from_file_location(
    "villarreal_network_metrics", METRICS_SCRIPT
)
if spec is None or spec.loader is None:
    raise ImportError(f"Unable to load shared network metric logic from {METRICS_SCRIPT}")
metrics_core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(metrics_core)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help=f"Combined graph CSV (default: {DEFAULT_INPUT})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Metrics CSV path (default: {DEFAULT_OUTPUT})",
    )
    args = parser.parse_args()

    try:
        graphs = metrics_core.load_graphs(args.input, team_name=TEAM_NAME)
        if len(graphs) != EXPECTED_MATCHES:
            raise ValueError(
                f"Expected {EXPECTED_MATCHES} {TEAM_NAME} match graphs in "
                f"{args.input}, found {len(graphs)}"
            )
        metrics: list[dict[str, Any]] = [
            metrics_core.analyze_graph(key, graph, team_name=TEAM_NAME)
            for key, graph in sorted(graphs.items(), key=lambda item: item[0][0])
        ]
    except (OSError, ValueError) as error:
        parser.error(str(error))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(
            destination,
            fieldnames=metrics_core.OUTPUT_COLUMNS,
        )
        writer.writeheader()
        writer.writerows(metrics)

    print(f"Wrote {len(metrics)} match metric rows to {args.output}")
    print(
        "Pass length, forward distance, and channel shares are omitted because "
        "they require individual pass events, not the aggregated graph CSV."
    )


if __name__ == "__main__":
    main()
