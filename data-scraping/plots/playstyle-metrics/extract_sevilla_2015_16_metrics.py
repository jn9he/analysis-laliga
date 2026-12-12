#!/usr/bin/env python3
"""Extract StatsBomb playstyle metrics for Sevilla's 2015/16 La Liga matches.

Uses only Python's standard library. The source CSVs do not contain every field
in the StatsBomb dictionary; metrics requiring absent fields are written blank.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import unicodedata
from pathlib import Path
from typing import Any


DATA_DIR = Path(__file__).resolve().parents[2] / "laliga_2015_16_games"
DEFAULT_OUTPUT = Path(__file__).with_name("sevilla_2015_16_metrics.csv")
TEAM_NAME = "Sevilla"
SEASON_ID = "27"
EXPECTED_MATCHES = 38
FINAL_THIRD_X = 80.0
PENALTY_AREA_X = 102.0
PENALTY_AREA_Y_MIN = 18.0
PENALTY_AREA_Y_MAX = 62.0
LONG_PASS_LENGTH = 35.0
MISSING_VALUES = {"", "na", "nan", "none"}
SET_PIECE_PASS_TYPES = {"corner", "free kick", "throw-in"}
NON_OPEN_PLAY_PASS_TYPES = SET_PIECE_PASS_TYPES | {"goal kick", "kick off"}
SET_PIECE_PATTERNS = {"from corner", "from free kick", "from throw in"}
COUNTER_PATTERN = "from counter"
REQUIRED_COLUMNS = {
    "match_id",
    "season_id",
    "team.name",
    "possession_team.name",
    "possession",
    "type.name",
    "location.x",
    "location.y",
    "pass.length",
    "pass.type.name",
    "pass.outcome.name",
    "pass.end_location.x",
    "pass.end_location.y",
    "pass.cross",
    "pass.switch",
    "shot.statsbomb_xg",
    "shot.type.name",
    "shot.outcome.name",
    "play_pattern.name",
    "DistToGoal",
    "AngleToGoal",
    "under_pressure",
    "carry.end_location.x",
    "dribble.outcome.name",
    "goalkeeper.type.name",
    "position.name",
    "clearance.aerial_won",
    "duel.type.name",
    "duel.outcome.name",
}
MATCH_FILENAME = re.compile(
    r"^match_(?P<match_id>\d+)_(?P<home>.+?)_"
    r"(?P<home_score>\d+)-(?P<away_score>\d+)_(?P<away>.+)_event_data\.csv$"
)

OUTPUT_COLUMNS = [
    "match_id",
    "season_id",
    "match_file",
    "team",
    "opponent",
    "venue",
    "home_score",
    "away_score",
    "goals_for",
    "goals_against",
    "goal_difference",
    "possession_count",
    "possession_count_share_pct",
    "possession_share_by_passes_pct",
    "passes_for",
    "passes_against",
    "successful_passes",
    "pass_completion_pct",
    "open_play_passes",
    "passes_per_possession",
    "pass_length_avg",
    "long_passes",
    "long_pass_rate_pct",
    "switches",
    "through_balls",
    "cutbacks",
    "crosses",
    "successful_crosses",
    "cross_completion_pct",
    "passes_into_box",
    "final_third_entries",
    "carries",
    "carries_per_possession",
    "dribbles",
    "successful_dribbles",
    "dribble_completion_pct",
    "actions_per_possession",
    "possessions_with_shot_pct",
    "directness_for_shot_possessions_pct",
    "key_passes",
    "shot_assists",
    "goal_assists",
    "shots_for",
    "shots_against",
    "npxg_for",
    "npxg_against",
    "npxg_per_shot",
    "shot_distance_avg_for",
    "shot_distance_avg_against",
    "shot_angle_avg_for",
    "shot_angle_avg_against",
    "shots_under_pressure_pct",
    "open_play_shots_for",
    "open_play_xg_for",
    "open_play_shots_against",
    "open_play_xg_against",
    "set_piece_shots_for",
    "set_piece_xg_for",
    "set_piece_shots_against",
    "set_piece_xg_against",
    "counter_attack_shots_for",
    "counter_attack_xg_for",
    "counter_attack_shots_against",
    "counter_attack_xg_against",
    "corners_for",
    "free_kicks_for",
    "throw_ins_for",
    "pressures",
    "pressures_in_opposition_half",
    "pressures_in_opposition_half_pct",
    "pressures_per_100_opposition_passes",
    "counterpressures",
    "counterpress_share_pct",
    "ball_recoveries",
    "high_regains",
    "interceptions",
    "tackles",
    "clearances",
    "clearance_aerial_wins",
    "defensive_action_avg_x",
    "goalkeeper_actions",
    "goalkeeper_passes",
    "goalkeeper_pass_length_avg",
    "goalkeeper_long_pass_rate_pct",
    "goalkeeper_pass_completion_pct",
    "high_press_shots_for",
    "one_on_one_shots_for",
    "open_goal_shots_for",
    "through_ball_attempts_available",
]


def is_missing(value: str | None) -> bool:
    return value is None or value.strip().casefold() in MISSING_VALUES


def number(row: dict[str, str], column: str) -> float | None:
    value = row.get(column)
    if is_missing(value):
        return None
    try:
        parsed = float(value)
    except ValueError as error:
        raise ValueError(f"Invalid number in {column}: {value!r}") from error
    if not math.isfinite(parsed):
        raise ValueError(f"Non-finite number in {column}: {value!r}")
    return parsed


def flag(row: dict[str, str], column: str) -> bool:
    return (row.get(column) or "").strip().casefold() in {"true", "1", "yes"}


def average(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


def percentage(
    numerator: int | float | None, denominator: int | float | None
) -> float | None:
    if numerator is None or denominator is None or denominator == 0:
        return None
    return round(100 * numerator / denominator, 2)


def rounded(value: float | None) -> float | None:
    return round(value, 4) if value is not None else None


def normalized_team_name(value: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return "".join(character for character in ascii_name.casefold() if character.isalnum())


def is_complete_pass(row: dict[str, str]) -> bool:
    # In StatsBomb event data, a missing pass outcome denotes a completed pass.
    outcome = row.get("pass.outcome.name")
    return is_missing(outcome) or outcome.strip().casefold() == "complete"


def x_y_in_box(x: float | None, y: float | None) -> bool:
    return (
        x is not None
        and y is not None
        and x >= PENALTY_AREA_X
        and PENALTY_AREA_Y_MIN <= y <= PENALTY_AREA_Y_MAX
    )


def sum_xg(shots: list[dict[str, str]]) -> float | None:
    if not shots:
        return 0.0
    values = [number(row, "shot.statsbomb_xg") for row in shots]
    if any(value is None for value in values):
        return None
    return round(sum(value for value in values if value is not None), 4)


def read_match(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None:
            raise ValueError(f"Event CSV has no header: {path}")
        missing = REQUIRED_COLUMNS.difference(reader.fieldnames)
        if missing:
            raise ValueError(
                f"{path.name} is missing required columns: {', '.join(sorted(missing))}"
            )
        return list(reader), reader.fieldnames


def count_true(
    rows: list[dict[str, str]], column: str, fieldnames: list[str]
) -> int | None:
    if column not in fieldnames:
        return None
    return sum(flag(row, column) for row in rows)


def count_non_missing(
    rows: list[dict[str, str]], column: str, fieldnames: list[str]
) -> int | None:
    if column not in fieldnames:
        return None
    return sum(not is_missing(row.get(column)) for row in rows)


def calculate_match(path: Path, team_name: str = TEAM_NAME) -> dict[str, Any]:
    match = MATCH_FILENAME.match(path.name)
    if match is None:
        raise ValueError(f"Unexpected match filename format: {path.name}")

    rows, fieldnames = read_match(path)
    match_ids = {row["match_id"] for row in rows if not is_missing(row["match_id"])}
    season_ids = {row["season_id"] for row in rows if not is_missing(row["season_id"])}
    teams = {row["team.name"] for row in rows if not is_missing(row["team.name"])}
    if match_ids != {match.group("match_id")}:
        raise ValueError(f"Match ID in filename does not match event data: {path.name}")
    if season_ids != {SEASON_ID}:
        raise ValueError(
            f"{path.name} has season IDs {sorted(season_ids)}, expected {SEASON_ID}"
        )
    if team_name not in teams:
        raise ValueError(f"{team_name} is not present in {path.name}")
    opponents = teams.difference({team_name})
    if len(opponents) != 1:
        raise ValueError(f"Expected one opponent in {path.name}, found {sorted(opponents)}")
    opponent = opponents.pop()

    normalized_team = normalized_team_name(team_name)
    home_slug = normalized_team_name(match.group("home"))
    away_slug = normalized_team_name(match.group("away"))
    if normalized_team in home_slug:
        venue = "home"
    elif normalized_team in away_slug:
        venue = "away"
    else:
        raise ValueError(f"Could not determine {team_name}'s venue from {path.name}")

    team_rows = [row for row in rows if row["team.name"] == team_name]
    opponent_rows = [row for row in rows if row["team.name"] == opponent]
    team_passes = [row for row in team_rows if row["type.name"] == "Pass"]
    opponent_passes = [row for row in opponent_rows if row["type.name"] == "Pass"]
    team_shots = [
        row
        for row in team_rows
        if row["type.name"] == "Shot"
        and (row.get("shot.type.name") or "").casefold() != "penalty"
    ]
    opponent_shots = [
        row
        for row in opponent_rows
        if row["type.name"] == "Shot"
        and (row.get("shot.type.name") or "").casefold() != "penalty"
    ]
    goals_for = sum(
        row["type.name"] == "Shot" and row.get("shot.outcome.name") == "Goal"
        for row in team_rows
    ) + sum(row["type.name"] == "Own Goal For" for row in team_rows)
    goals_against = sum(
        row["type.name"] == "Shot" and row.get("shot.outcome.name") == "Goal"
        for row in opponent_rows
    ) + sum(row["type.name"] == "Own Goal Against" for row in team_rows)

    team_possession_ids = {
        row["possession"]
        for row in rows
        if row["possession_team.name"] == team_name and not is_missing(row["possession"])
    }
    all_possession_ids = {
        row["possession"]
        for row in rows
        if not is_missing(row["possession"])
        and not is_missing(row["possession_team.name"])
    }
    passes_completed = sum(is_complete_pass(row) for row in team_passes)
    crosses = count_true(team_passes, "pass.cross", fieldnames)
    successful_crosses = sum(
        flag(row, "pass.cross") and is_complete_pass(row) for row in team_passes
    ) if "pass.cross" in fieldnames else None
    carries = [row for row in team_rows if row["type.name"] == "Carry"]
    dribbles = [row for row in team_rows if row["type.name"] == "Dribble"]
    successful_dribbles = sum(
        (row.get("dribble.outcome.name") or "").casefold() == "complete"
        for row in dribbles
    )

    open_play_passes = sum(
        (row.get("pass.type.name") or "").strip().casefold()
        not in NON_OPEN_PLAY_PASS_TYPES
        for row in team_passes
    )
    pass_lengths = [
        value
        for row in team_passes
        if (value := number(row, "pass.length")) is not None
    ]
    long_passes = sum(length >= LONG_PASS_LENGTH for length in pass_lengths)
    pass_endpoints = [
        row
        for row in team_passes
        if x_y_in_box(
            number(row, "pass.end_location.x"),
            number(row, "pass.end_location.y"),
        )
    ]

    final_third_entries = 0
    for row in team_passes:
        start_x = number(row, "location.x")
        end_x = number(row, "pass.end_location.x")
        if (
            is_complete_pass(row)
            and start_x is not None
            and end_x is not None
            and start_x < FINAL_THIRD_X <= end_x
        ):
            final_third_entries += 1
    for row in carries:
        start_x = number(row, "location.x")
        end_x = number(row, "carry.end_location.x")
        if start_x is not None and end_x is not None and start_x < FINAL_THIRD_X <= end_x:
            final_third_entries += 1

    possessions_with_shot = {
        row["possession"]
        for row in team_shots
        if not is_missing(row["possession"])
    }
    team_actions = [
        row
        for row in team_rows
        if row["type.name"] in {"Pass", "Carry", "Dribble"}
    ]
    pressure_rows = [row for row in team_rows if row["type.name"] == "Pressure"]
    high_pressures = sum(
        (x := number(row, "location.x")) is not None and x >= 60
        for row in pressure_rows
    )
    counterpressures = count_true(pressure_rows, "counterpress", fieldnames)
    defensive_types = {
        "Pressure",
        "Interception",
        "Block",
        "Dribbled Past",
        "Foul Committed",
        "Clearance",
        "Ball Recovery",
    }
    defensive_rows = [
        row
        for row in team_rows
        if row["type.name"] in defensive_types
        or (
            row["type.name"] == "Duel"
            and (row.get("duel.type.name") or "").casefold() == "tackle"
        )
    ]
    defensive_x = [
        value
        for row in defensive_rows
        if (value := number(row, "location.x")) is not None
    ]
    set_piece_shots = [
        row
        for row in team_shots
        if (row.get("play_pattern.name") or "").strip().casefold()
        in SET_PIECE_PATTERNS
    ]
    counter_shots = [
        row
        for row in team_shots
        if (row.get("play_pattern.name") or "").strip().casefold() == COUNTER_PATTERN
    ]
    open_play_shots = [
        row
        for row in team_shots
        if (row.get("shot.type.name") or "").strip().casefold() == "open play"
    ]
    opponent_open_play_shots = [
        row
        for row in opponent_shots
        if (row.get("shot.type.name") or "").strip().casefold() == "open play"
    ]
    opponent_set_piece_shots = [
        row
        for row in opponent_shots
        if (row.get("play_pattern.name") or "").strip().casefold()
        in SET_PIECE_PATTERNS
    ]
    opponent_counter_shots = [
        row
        for row in opponent_shots
        if (row.get("play_pattern.name") or "").strip().casefold()
        == COUNTER_PATTERN
    ]
    possession_events: dict[str, list[dict[str, str]]] = {}
    for row in team_rows:
        possession_id = row.get("possession")
        if (
            row["type.name"] in {"Pass", "Carry", "Shot"}
            and row.get("possession_team.name") == team_name
            and not is_missing(possession_id)
        ):
            possession_events.setdefault(possession_id, []).append(row)
    directness_scores: list[float] = []
    for events in possession_events.values():
        ordered = sorted(
            events,
            key=lambda row: int(row["index"]) if row.get("index", "").isdigit() else 0,
        )
        ordered_shots = [row for row in ordered if row["type.name"] == "Shot"]
        if not ordered_shots:
            continue
        start_x = number(ordered[0], "location.x")
        finish_x = number(ordered_shots[-1], "location.x")
        path_length = 0.0
        has_distance = False
        for row in events:
            if row["type.name"] == "Pass" and is_complete_pass(row):
                length = number(row, "pass.length")
                if length is not None:
                    path_length += length
                    has_distance = True
            elif row["type.name"] == "Carry":
                start = number(row, "location.x")
                end = number(row, "carry.end_location.x")
                start_y = number(row, "location.y")
                end_y = number(row, "carry.end_location.y")
                if None not in (start, end, start_y, end_y):
                    path_length += math.hypot(end - start, end_y - start_y)
                    has_distance = True
        if start_x is not None and finish_x is not None and has_distance and path_length:
            directness_scores.append(
                min(1.0, max(0.0, finish_x - start_x) / path_length)
            )
    pressures_in_opp_half = percentage(high_pressures, len(pressure_rows))
    opposition_passes = len(opponent_passes)
    possession_count = len(team_possession_ids)
    possession_shot_rate = percentage(
        len(possessions_with_shot), possession_count
    )
    shot_pressure_pct = (
        percentage(
            sum(flag(row, "under_pressure") for row in team_shots), len(team_shots)
        )
        if "under_pressure" in fieldnames
        else None
    )

    goals_in_filename = (
        int(match.group("home_score")),
        int(match.group("away_score")),
    )
    if venue == "home":
        expected_goals = goals_in_filename
        event_goals = (goals_for, goals_against)
    else:
        expected_goals = (goals_in_filename[1], goals_in_filename[0])
        event_goals = (goals_for, goals_against)
    if event_goals != expected_goals:
        raise ValueError(
            f"Goal-event totals for {path.name} are {event_goals}, "
            f"but the filename score is {expected_goals}"
        )

    return {
        "match_id": match.group("match_id"),
        "season_id": SEASON_ID,
        "match_file": path.name,
        "team": team_name,
        "opponent": opponent,
        "venue": venue,
        "home_score": goals_in_filename[0],
        "away_score": goals_in_filename[1],
        "goals_for": goals_for,
        "goals_against": goals_against,
        "goal_difference": goals_for - goals_against,
        "possession_count": possession_count,
        "possession_count_share_pct": percentage(
            possession_count, len(all_possession_ids)
        ),
        "possession_share_by_passes_pct": percentage(
            len(team_passes), len(team_passes) + len(opponent_passes)
        ),
        "passes_for": len(team_passes),
        "passes_against": len(opponent_passes),
        "successful_passes": passes_completed,
        "pass_completion_pct": percentage(passes_completed, len(team_passes)),
        "open_play_passes": open_play_passes,
        "passes_per_possession": rounded(
            len(team_passes) / possession_count if possession_count else None
        ),
        "pass_length_avg": average(pass_lengths),
        "long_passes": long_passes,
        "long_pass_rate_pct": percentage(long_passes, len(team_passes)),
        "switches": count_true(team_passes, "pass.switch", fieldnames),
        "through_balls": count_true(team_passes, "pass.through_ball", fieldnames),
        "cutbacks": count_true(team_passes, "pass.cut_back", fieldnames),
        "crosses": crosses,
        "successful_crosses": successful_crosses,
        "cross_completion_pct": percentage(successful_crosses, crosses),
        "passes_into_box": sum(is_complete_pass(row) for row in pass_endpoints),
        "final_third_entries": final_third_entries,
        "carries": len(carries),
        "carries_per_possession": rounded(
            len(carries) / possession_count if possession_count else None
        ),
        "dribbles": len(dribbles),
        "successful_dribbles": successful_dribbles,
        "dribble_completion_pct": percentage(successful_dribbles, len(dribbles)),
        "actions_per_possession": rounded(
            len(team_actions) / possession_count if possession_count else None
        ),
        "possessions_with_shot_pct": possession_shot_rate,
        "directness_for_shot_possessions_pct": percentage(
            sum(directness_scores), len(directness_scores)
        ),
        "key_passes": count_non_missing(
            team_passes, "pass.assisted_shot_id", fieldnames
        ),
        "shot_assists": count_true(team_passes, "pass.shot_assist", fieldnames),
        "goal_assists": count_true(team_passes, "pass.goal_assist", fieldnames),
        "shots_for": len(team_shots),
        "shots_against": len(opponent_shots),
        "npxg_for": sum_xg(team_shots),
        "npxg_against": sum_xg(opponent_shots),
        "npxg_per_shot": (
            rounded(sum_xg(team_shots) / len(team_shots))
            if team_shots and sum_xg(team_shots) is not None
            else None
        ),
        "shot_distance_avg_for": average(
            [
                value
                for row in team_shots
                if (value := number(row, "DistToGoal")) is not None
            ]
        ),
        "shot_distance_avg_against": average(
            [
                value
                for row in opponent_shots
                if (value := number(row, "DistToGoal")) is not None
            ]
        ),
        "shot_angle_avg_for": average(
            [
                value
                for row in team_shots
                if (value := number(row, "AngleToGoal")) is not None
            ]
        ),
        "shot_angle_avg_against": average(
            [
                value
                for row in opponent_shots
                if (value := number(row, "AngleToGoal")) is not None
            ]
        ),
        "shots_under_pressure_pct": shot_pressure_pct,
        "open_play_shots_for": len(open_play_shots),
        "open_play_xg_for": sum_xg(open_play_shots),
        "open_play_shots_against": len(opponent_open_play_shots),
        "open_play_xg_against": sum_xg(opponent_open_play_shots),
        "set_piece_shots_for": len(set_piece_shots),
        "set_piece_xg_for": sum_xg(set_piece_shots),
        "set_piece_shots_against": len(opponent_set_piece_shots),
        "set_piece_xg_against": sum_xg(opponent_set_piece_shots),
        "counter_attack_shots_for": len(counter_shots),
        "counter_attack_xg_for": sum_xg(counter_shots),
        "counter_attack_shots_against": len(opponent_counter_shots),
        "counter_attack_xg_against": sum_xg(opponent_counter_shots),
        "corners_for": sum(
            (row.get("pass.type.name") or "").strip().casefold() == "corner"
            for row in team_passes
        ),
        "free_kicks_for": sum(
            (row.get("pass.type.name") or "").strip().casefold() == "free kick"
            for row in team_passes
        ),
        "throw_ins_for": sum(
            (row.get("pass.type.name") or "").strip().casefold() == "throw-in"
            for row in team_passes
        ),
        "pressures": len(pressure_rows),
        "pressures_in_opposition_half": high_pressures,
        "pressures_in_opposition_half_pct": pressures_in_opp_half,
        "pressures_per_100_opposition_passes": rounded(
            100 * len(pressure_rows) / opposition_passes if opposition_passes else None
        ),
        "counterpressures": counterpressures,
        "counterpress_share_pct": percentage(counterpressures, len(pressure_rows)),
        "ball_recoveries": sum(row["type.name"] == "Ball Recovery" for row in team_rows),
        "high_regains": sum(
            row["type.name"] == "Ball Recovery"
            and (x := number(row, "location.x")) is not None
            and x >= 60
            for row in team_rows
        ),
        "interceptions": sum(row["type.name"] == "Interception" for row in team_rows),
        "tackles": sum(
            row["type.name"] == "Duel"
            and (row.get("duel.type.name") or "").casefold() == "tackle"
            for row in team_rows
        ),
        "clearances": sum(row["type.name"] == "Clearance" for row in team_rows),
        "clearance_aerial_wins": count_true(
            [
                row
                for row in team_rows
                if row["type.name"] == "Clearance"
            ],
            "clearance.aerial_won",
            fieldnames,
        ),
        "defensive_action_avg_x": average(defensive_x),
        "goalkeeper_actions": sum(
            row["type.name"] == "Goal Keeper" for row in team_rows
        ),
        "goalkeeper_passes": sum(
            row["type.name"] == "Pass"
            and "goalkeeper" in (row.get("position.name") or "").casefold()
            for row in team_rows
        ),
        "goalkeeper_pass_length_avg": average(
            [
                value
                for row in team_passes
                if "goalkeeper" in (row.get("position.name") or "").casefold()
                and (value := number(row, "pass.length")) is not None
            ]
        ),
        "goalkeeper_long_pass_rate_pct": percentage(
            sum(
                (value := number(row, "pass.length")) is not None
                and value >= LONG_PASS_LENGTH
                for row in team_passes
                if "goalkeeper" in (row.get("position.name") or "").casefold()
            ),
            sum(
                row["type.name"] == "Pass"
                and "goalkeeper" in (row.get("position.name") or "").casefold()
                for row in team_rows
            ),
        ),
        "goalkeeper_pass_completion_pct": percentage(
            sum(
                is_complete_pass(row)
                for row in team_passes
                if "goalkeeper" in (row.get("position.name") or "").casefold()
            ),
            sum(
                row["type.name"] == "Pass"
                and "goalkeeper" in (row.get("position.name") or "").casefold()
                for row in team_rows
            ),
        ),
        # These metrics cannot be inferred reliably from the available fields.
        "high_press_shots_for": None,
        "one_on_one_shots_for": count_true(
            team_shots, "shot.one_on_one", fieldnames
        ),
        "open_goal_shots_for": count_true(
            team_shots, "shot.open_goal", fieldnames
        ),
        "through_ball_attempts_available": (
            "yes" if "pass.through_ball" in fieldnames else "no"
        ),
    }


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

    paths = sorted(args.input_dir.glob(f"*{TEAM_NAME}*_event_data.csv"))
    if len(paths) != EXPECTED_MATCHES:
        parser.error(
            f"Expected {EXPECTED_MATCHES} {TEAM_NAME} match files in "
            f"{args.input_dir}, found {len(paths)}."
        )

    try:
        match_metrics = [calculate_match(path) for path in paths]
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
