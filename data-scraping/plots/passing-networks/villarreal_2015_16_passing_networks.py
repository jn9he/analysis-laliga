#!/usr/bin/env python3
"""Plot first-substitution passing networks for Villarreal's 2015/16 matches.

Creates one SVG per fixture and one combined graph CSV. Graph CSV rows are
typed as nodes or directed edges so the network can be analyzed separately.
Only the Python standard library is required.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape


SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR.parents[1] / "laliga_2015_16_games"
DEFAULT_PLOTS_DIR = SCRIPT_DIR / "villarreal_2015_16"
DEFAULT_GRAPH_CSV = SCRIPT_DIR / "villarreal_2015_16_passing_network_graph.csv"
TEAM_NAME = "Villarreal"
EXPECTED_MATCHES = 38
PITCH_LENGTH = 120.0
PITCH_WIDTH = 80.0
TEAM_COLORS = ("#c62828", "#1769aa")
MISSING = {"", "na", "nan", "none"}
MATCH_NAME = re.compile(r"^match_(?P<match_id>\d+)_.*_event_data\.csv$")

GRAPH_COLUMNS = [
    "record_type",
    "match_id",
    "match_file",
    "team",
    "opponent",
    "cutoff_index",
    "cutoff_minute",
    "cutoff_period",
    "successful_passes",
    "node_id",
    "node_name",
    "node_x",
    "node_y",
    "passes_sent",
    "passes_received",
    "involvement",
    "source_id",
    "source_name",
    "target_id",
    "target_name",
    "pass_count",
    "source_x",
    "source_y",
    "target_x",
    "target_y",
]


def is_missing(value: str | None) -> bool:
    return value is None or value.strip().casefold() in MISSING


def number(row: dict[str, str], column: str) -> float | None:
    value = row.get(column)
    if is_missing(value):
        return None
    try:
        return float(value)
    except ValueError:
        return None


def load_match(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None:
            raise ValueError(f"Event CSV has no header: {path}")
        required = {
            "index",
            "minute",
            "period",
            "type.name",
            "team.name",
            "player.id",
            "player.name",
            "location.x",
            "location.y",
            "pass.recipient.id",
            "pass.recipient.name",
            "pass.end_location.x",
            "pass.end_location.y",
            "pass.outcome.name",
        }
        missing = required.difference(reader.fieldnames)
        if missing:
            raise ValueError(
                f"{path.name} is missing required columns: {', '.join(sorted(missing))}"
            )
        return list(reader), reader.fieldnames


def event_index(row: dict[str, str]) -> int:
    try:
        return int(row["index"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"Invalid event index in row: {row.get('index')!r}") from error


def successful_passes(
    rows: list[dict[str, str]],
    team_name: str,
    cutoff_index: int | None,
) -> list[dict[str, Any]]:
    passes: list[dict[str, Any]] = []
    for row in rows:
        if row.get("type.name") != "Pass" or row.get("team.name") != team_name:
            continue
        if cutoff_index is not None and event_index(row) >= cutoff_index:
            continue
        if not is_missing(row.get("pass.outcome.name")):
            continue

        player_id = row.get("player.id")
        recipient_id = row.get("pass.recipient.id")
        player_name = row.get("player.name")
        recipient_name = row.get("pass.recipient.name")
        start_x = number(row, "location.x")
        start_y = number(row, "location.y")
        end_x = number(row, "pass.end_location.x")
        end_y = number(row, "pass.end_location.y")
        if (
            is_missing(player_id)
            or is_missing(recipient_id)
            or is_missing(player_name)
            or is_missing(recipient_name)
            or None in (start_x, start_y, end_x, end_y)
        ):
            continue
        if player_id == recipient_id:
            continue
        if not (
            0 <= start_x <= PITCH_LENGTH
            and 0 <= end_x <= PITCH_LENGTH
            and 0 <= start_y <= PITCH_WIDTH
            and 0 <= end_y <= PITCH_WIDTH
        ):
            continue

        passes.append(
            {
                "period": row.get("period", ""),
                "player_id": player_id,
                "player_name": player_name,
                "recipient_id": recipient_id,
                "recipient_name": recipient_name,
                "start_x": start_x,
                "start_y": start_y,
                "end_x": end_x,
                "end_y": end_y,
            }
        )

    direction_by_period: dict[str, float] = defaultdict(float)
    pass_count_by_period: Counter[str] = Counter()
    for pass_row in passes:
        period = pass_row["period"]
        direction_by_period[period] += pass_row["end_x"] - pass_row["start_x"]
        pass_count_by_period[period] += 1

    for pass_row in passes:
        period = pass_row["period"]
        if (
            pass_count_by_period[period]
            and direction_by_period[period] / pass_count_by_period[period] < 0
        ):
            pass_row["start_x"] = PITCH_LENGTH - pass_row["start_x"]
            pass_row["end_x"] = PITCH_LENGTH - pass_row["end_x"]
            pass_row["start_y"] = PITCH_WIDTH - pass_row["start_y"]
            pass_row["end_y"] = PITCH_WIDTH - pass_row["end_y"]
    return passes


def network_data(
    passes: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    node_positions: dict[str, list[tuple[float, float]]] = defaultdict(list)
    node_names: dict[str, str] = {}
    sent: Counter[str] = Counter()
    received: Counter[str] = Counter()
    edge_counts: Counter[tuple[str, str]] = Counter()
    edge_names: dict[tuple[str, str], tuple[str, str]] = {}

    for pass_row in passes:
        source_id = pass_row["player_id"]
        target_id = pass_row["recipient_id"]
        node_names.setdefault(source_id, pass_row["player_name"])
        node_names.setdefault(target_id, pass_row["recipient_name"])
        node_positions[source_id].append(
            (pass_row["start_x"], pass_row["start_y"])
        )
        node_positions[target_id].append((pass_row["end_x"], pass_row["end_y"]))
        sent[source_id] += 1
        received[target_id] += 1
        edge = (source_id, target_id)
        edge_counts[edge] += 1
        edge_names.setdefault(
            edge, (pass_row["player_name"], pass_row["recipient_name"])
        )

    nodes: list[dict[str, Any]] = []
    for node_id, positions in node_positions.items():
        nodes.append(
            {
                "id": node_id,
                "name": node_names[node_id],
                "x": sum(point[0] for point in positions) / len(positions),
                "y": sum(point[1] for point in positions) / len(positions),
                "passes_sent": sent[node_id],
                "passes_received": received[node_id],
                "involvement": sent[node_id] + received[node_id],
            }
        )

    node_by_id = {node["id"]: node for node in nodes}
    edges = [
        {
            "source_id": source_id,
            "source_name": edge_names[(source_id, target_id)][0],
            "target_id": target_id,
            "target_name": edge_names[(source_id, target_id)][1],
            "pass_count": pass_count,
            "source_x": node_by_id[source_id]["x"],
            "source_y": node_by_id[source_id]["y"],
            "target_x": node_by_id[target_id]["x"],
            "target_y": node_by_id[target_id]["y"],
        }
        for (source_id, target_id), pass_count in edge_counts.items()
    ]
    return edges, nodes


def svg_text(x: float, y: float, text: str, **attributes: Any) -> str:
    attrs = " ".join(
        f'{key.replace("_", "-")}="{escape(str(value), {chr(34): "&quot;"})}"'
        for key, value in attributes.items()
    )
    return f'<text x="{x:.2f}" y="{y:.2f}" {attrs}>{escape(text)}</text>'


def pitch_svg(
    x: float,
    y: float,
    team_name: str,
    color: str,
    passes: list[dict[str, Any]],
) -> list[str]:
    width = 640.0
    height = width * PITCH_WIDTH / PITCH_LENGTH
    scale_x = width / PITCH_LENGTH
    scale_y = height / PITCH_WIDTH

    def point(px: float, py: float) -> tuple[float, float]:
        return x + px * scale_x, y + (PITCH_WIDTH - py) * scale_y

    edges, nodes = network_data(passes)
    elements = [
        svg_text(
            x,
            y - 22,
            f"{team_name} | {len(passes)} successful passes",
            font_size="21",
            font_weight="bold",
            fill="#17251d",
        ),
        f'<rect x="{x:.2f}" y="{y:.2f}" width="{width:.2f}" height="{height:.2f}" fill="#e8efe8" stroke="#52675b" stroke-width="2"/>',
    ]
    mid_x = x + width / 2
    mid_y = y + height / 2
    elements.extend(
        [
            f'<line x1="{mid_x:.2f}" y1="{y:.2f}" x2="{mid_x:.2f}" y2="{y + height:.2f}" stroke="#52675b" stroke-width="1.5"/>',
            f'<circle cx="{mid_x:.2f}" cy="{mid_y:.2f}" r="{9.15 * scale_x:.2f}" fill="none" stroke="#52675b" stroke-width="1.5"/>',
            f'<circle cx="{mid_x:.2f}" cy="{mid_y:.2f}" r="3" fill="#52675b"/>',
        ]
    )
    for box_x in (x, x + width - 16.5 * scale_x):
        elements.append(
            f'<rect x="{box_x:.2f}" y="{y + 18 * scale_y:.2f}" width="{16.5 * scale_x:.2f}" height="{44 * scale_y:.2f}" fill="none" stroke="#52675b" stroke-width="1.5"/>'
        )
    for box_x in (x, x + width - 5.5 * scale_x):
        elements.append(
            f'<rect x="{box_x:.2f}" y="{y + 30 * scale_y:.2f}" width="{5.5 * scale_x:.2f}" height="{20 * scale_y:.2f}" fill="none" stroke="#52675b" stroke-width="1.5"/>'
        )

    max_edge = max((edge["pass_count"] for edge in edges), default=1)
    for edge in sorted(edges, key=lambda item: item["pass_count"]):
        x1, y1 = point(edge["source_x"], edge["source_y"])
        x2, y2 = point(edge["target_x"], edge["target_y"])
        ratio = edge["pass_count"] / max_edge
        elements.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{color}" stroke-width="{0.8 + 3.2 * ratio:.2f}" stroke-opacity="{0.28 + 0.55 * ratio:.2f}" marker-end="url(#arrow)"/>'
        )

    max_involvement = max((node["involvement"] for node in nodes), default=1)
    for node in nodes:
        cx, cy = point(node["x"], node["y"])
        radius = 6.0 + 5.0 * math.sqrt(node["involvement"] / max_involvement)
        elements.append(
            f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{radius:.2f}" fill="{color}" stroke="white" stroke-width="2"/>'
        )
        short_name = str(node["name"]).split()[-1]
        elements.append(
            svg_text(
                cx,
                cy - radius - 4,
                short_name,
                text_anchor="middle",
                font_size="12",
                fill="#17251d",
            )
        )

    if not passes:
        elements.append(
            svg_text(
                x + width / 2,
                y + height / 2 + 5,
                "No successful passes before cutoff",
                text_anchor="middle",
                font_size="16",
                fill="#52675b",
            )
        )
    return elements


def write_plot(
    output: Path,
    match_title: str,
    cutoff_minute: str | None,
    teams: list[str],
    passes_by_team: dict[str, list[dict[str, Any]]],
) -> None:
    width = 1360
    height = 560
    cutoff_label = (
        f"First substitution at {cutoff_minute}' — events before the substitution"
        if cutoff_minute is not None
        else "No substitution recorded — full match"
    )
    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto" markerUnits="strokeWidth"><path d="M0,0 L8,4 L0,8 z" fill="#52675b"/></marker></defs>',
        '<rect width="100%" height="100%" fill="#f7f8f4"/>',
        svg_text(36, 42, "PASS NETWORK  /  LA LIGA 2015-16", font_size="14", font_weight="bold", fill="#52675b"),
        svg_text(36, 78, match_title, font_size="25", font_weight="bold", fill="#17251d"),
        svg_text(36, 108, cutoff_label, font_size="16", fill="#52675b"),
    ]

    for team_index, team in enumerate(teams):
        elements.extend(
            pitch_svg(
                36 + team_index * 676,
                175,
                team,
                TEAM_COLORS[team_index % len(TEAM_COLORS)],
                passes_by_team[team],
            )
        )
    elements.append(
        svg_text(
            width - 36,
            height - 24,
            "Arrow direction: passer to receiver | node size: pass involvement",
            text_anchor="end",
            font_size="13",
            fill="#52675b",
        )
    )
    elements.append("</svg>")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(elements), encoding="utf-8")


def match_graph(
    path: Path,
    team_name: str = TEAM_NAME,
) -> tuple[list[dict[str, Any]], list[str], dict[str, Any]]:
    match = MATCH_NAME.match(path.name)
    if match is None:
        raise ValueError(f"Unexpected match filename format: {path.name}")
    rows, _ = load_match(path)
    match_ids = {row.get("match_id") for row in rows if not is_missing(row.get("match_id"))}
    if match_ids and match_ids != {match.group("match_id")}:
        raise ValueError(f"Match ID in filename does not match event data: {path.name}")

    substitution_rows = [
        row for row in rows if row.get("type.name") == "Substitution"
    ]
    first_substitution = min(substitution_rows, key=event_index) if substitution_rows else None
    cutoff_index = event_index(first_substitution) if first_substitution else None
    cutoff_minute = (
        first_substitution.get("minute")
        if first_substitution and not is_missing(first_substitution.get("minute"))
        else None
    )
    cutoff_period = (
        first_substitution.get("period")
        if first_substitution and not is_missing(first_substitution.get("period"))
        else None
    )

    teams = list(
        dict.fromkeys(
            row.get("team.name", "")
            for row in rows
            if row.get("type.name") == "Starting XI"
            and not is_missing(row.get("team.name"))
        )
    )
    if len(teams) != 2:
        teams = list(
            dict.fromkeys(
                row.get("team.name", "")
                for row in rows
                if not is_missing(row.get("team.name"))
            )
        )
    if team_name not in teams or len(teams) != 2:
        raise ValueError(f"Expected {team_name} and one opponent in {path.name}")

    passes_by_team = {
        team: successful_passes(rows, team, cutoff_index) for team in teams
    }
    return rows, teams, {
        "match_id": match.group("match_id"),
        "cutoff_index": cutoff_index,
        "cutoff_minute": cutoff_minute,
        "cutoff_period": cutoff_period,
        "passes_by_team": passes_by_team,
    }


def graph_records(
    path: Path,
    teams: list[str],
    match_data: dict[str, Any],
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for team in teams:
        opponent = next(other for other in teams if other != team)
        passes = match_data["passes_by_team"][team]
        edges, nodes = network_data(passes)
        common = {
            "match_id": match_data["match_id"],
            "match_file": path.name,
            "team": team,
            "opponent": opponent,
            "cutoff_index": match_data["cutoff_index"],
            "cutoff_minute": match_data["cutoff_minute"],
            "cutoff_period": match_data["cutoff_period"],
            "successful_passes": len(passes),
        }
        records.extend(
            {
                **common,
                "record_type": "node",
                "node_id": node["id"],
                "node_name": node["name"],
                "node_x": round(node["x"], 4),
                "node_y": round(node["y"], 4),
                "passes_sent": node["passes_sent"],
                "passes_received": node["passes_received"],
                "involvement": node["involvement"],
            }
            for node in nodes
        )
        records.extend(
            {
                **common,
                "record_type": "edge",
                "source_id": edge["source_id"],
                "source_name": edge["source_name"],
                "target_id": edge["target_id"],
                "target_name": edge["target_name"],
                "pass_count": edge["pass_count"],
                "source_x": round(edge["source_x"], 4),
                "source_y": round(edge["source_y"], 4),
                "target_x": round(edge["target_x"], 4),
                "target_y": round(edge["target_y"], 4),
            }
            for edge in edges
        )
    return records


def match_title(path: Path) -> str:
    description = path.stem.removeprefix("match_")
    description = re.sub(r"_event_data$", "", description)
    description = re.sub(r"(?<!\d)_(\d+)-(\d+)_(?!\d)", r" \1-\2 ", description)
    return description.replace("_", " ")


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

    paths = sorted(args.input_dir.glob(f"*{TEAM_NAME}*_event_data.csv"))
    if len(paths) != EXPECTED_MATCHES:
        parser.error(
            f"Expected {EXPECTED_MATCHES} {TEAM_NAME} matches in "
            f"{args.input_dir}, found {len(paths)}."
        )

    graph_rows: list[dict[str, Any]] = []
    try:
        for path in paths:
            _, teams, match_data = match_graph(path)
            output = args.plots_dir / f"passing-network-{path.stem.removesuffix('_event_data')}.svg"
            write_plot(
                output,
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
