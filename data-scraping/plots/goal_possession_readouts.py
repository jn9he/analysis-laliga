#!/usr/bin/env python3
"""Create event-sequence plots for the winning team's goals in a StatsBomb match."""

from __future__ import annotations

import argparse
import csv
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Rectangle


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = (
    ROOT
    / "laliga_2015_16_games"
    / "match_3825661_Sevilla_3-2_Real_Madrid_event_data.csv"
)
DEFAULT_OUTPUT_DIR = Path(__file__).with_name("possessions-buildups") / "sevilla_goal_possessions"

FIELD_LENGTH = 120.0
FIELD_WIDTH = 80.0
FIELD_COLOR = "#D6E4C4"
FIELD_LINE = "#FFFFFF"
TEXT_COLOR = "#242424"
TEAM_COLORS = {
    "Sevilla": "#D70F21",
    "Real Madrid": "#245A98",
    "Atlético Madrid": "#262F61",
    "Villarreal": "#005187",
}
TEAM_CODES = {
    "Sevilla": "SEV",
    "Real Madrid": "RMA",
    "Atlético Madrid": "ATM",
    "Villarreal": "VIL",
}
BUILDUP_EVENT_TYPES = {
    "Pass",
    "Carry",
    "Ball Recovery",
    "Interception",
    "Shot",
    "Duel",
    "Dispossessed",
    "Miscontrol",
    "Clearance",
}
BUILDUP_WINDOW_SECONDS = 45.0


@dataclass(frozen=True)
class GoalPossession:
    goal_number: int
    goal_count: int
    goal: dict[str, str]
    events: list[dict[str, str]]
    elapsed_seconds: float
    score_after: str


def parse_number(value: str | None) -> float | None:
    if not value or value.strip().upper() in {"NA", "NAN"}:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def timestamp_seconds(value: str) -> float:
    hours, minutes, seconds = value.split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def load_rows(source: Path) -> list[dict[str, str]]:
    with source.open(newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        required = {
            "index",
            "period",
            "timestamp",
            "possession",
            "possession_team.name",
            "type.name",
            "team.name",
            "player.name",
            "location.x",
            "location.y",
            "shot.outcome.name",
        }
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{source} is missing columns: {', '.join(sorted(missing))}")
        return list(reader)


def find_goal_possessions(
    rows: list[dict[str, str]], scoring_team: str | None = None
) -> list[GoalPossession]:
    goals = [
        (row_index, row)
        for row_index, row in enumerate(rows)
        if row["type.name"] == "Shot" and row["shot.outcome.name"] == "Goal"
    ]
    if not goals:
        raise ValueError("No goals were found in the StatsBomb event data.")

    final_scores: dict[str, int] = {}
    for _, goal in goals:
        final_scores[goal["team.name"]] = final_scores.get(goal["team.name"], 0) + 1
    if not final_scores:
        raise ValueError("No goals were found in the StatsBomb event data.")
    if scoring_team is None:
        highest_score = max(final_scores.values())
        winners = [
            team for team, score in final_scores.items() if score == highest_score
        ]
        if len(winners) != 1:
            raise ValueError(
                "The match has no unique winning team; specify --team to select "
                "which team's goal possessions to plot."
            )
        scoring_team = winners[0]
    if scoring_team not in final_scores:
        raise ValueError(
            f"No goals for {scoring_team!r}; available scoring teams: "
            f"{', '.join(final_scores)}"
        )

    winner = max(final_scores, key=lambda team: final_scores[team])
    match_teams = list(
        dict.fromkeys(
            row["team.name"]
            for row in rows
            if row.get("team.name") not in {"", "NA", "NAN"}
        )
    )
    opponents = [team for team in match_teams if team != winner]
    opponent = opponents[0] if opponents else winner
    scores = {team: 0 for team in match_teams}
    possessions: list[GoalPossession] = []
    selected_goals = [
        (row_index, goal)
        for row_index, goal in goals
        if goal["team.name"] == scoring_team
    ]
    goal_numbers = {
        row["index"]: number
        for number, (_, row) in enumerate(selected_goals, start=1)
    }
    for goal_row_index, goal in goals:
        scores[goal["team.name"]] = scores.get(goal["team.name"], 0) + 1
        if goal["team.name"] != scoring_team:
            continue
        goal_time = timestamp_seconds(goal["timestamp"])
        window_start = goal_time - BUILDUP_WINDOW_SECONDS
        buildup_events = [
            row
            for row in rows[: goal_row_index + 1]
            if row["period"] == goal["period"]
            and window_start <= timestamp_seconds(row["timestamp"]) <= goal_time
            and row["type.name"] in BUILDUP_EVENT_TYPES
        ]
        if not buildup_events or buildup_events[-1]["index"] != goal["index"]:
            raise ValueError(
                f"Could not reconstruct the buildup for {goal['team.name']} "
                f"goal {goal_numbers[goal['index']]}."
            )

        score_after = (
            f"{winner} {scores.get(winner, 0)}–"
            f"{scores.get(opponent, 0)} {opponent}"
        )
        elapsed = (
            goal_time
            + (parse_number(goal.get("duration")) or 0.0)
            - timestamp_seconds(buildup_events[0]["timestamp"])
        )
        possessions.append(
            GoalPossession(
                goal_number=goal_numbers[goal["index"]],
                goal_count=len(selected_goals),
                goal=goal,
                events=buildup_events,
                elapsed_seconds=max(0.0, elapsed),
                score_after=score_after,
            )
        )
    return possessions


def orient_point(x: float, y: float, attack_toward_top: bool) -> tuple[float, float]:
    vertical = FIELD_LENGTH - x if attack_toward_top else x
    return y, vertical


def event_point(
    event: dict[str, str], attack_toward_top: bool
) -> tuple[float, float] | None:
    x = parse_number(event.get("location.x"))
    y = parse_number(event.get("location.y"))
    if x is None or y is None:
        return None
    return orient_point(
        min(max(x, 0.0), FIELD_LENGTH),
        min(max(y, 0.0), FIELD_WIDTH),
        attack_toward_top,
    )


def event_endpoint(
    event: dict[str, str], attack_toward_top: bool
) -> tuple[float, float] | None:
    event_type = event["type.name"]
    if event_type == "Pass":
        x = parse_number(event.get("pass.end_location.x"))
        y = parse_number(event.get("pass.end_location.y"))
    elif event_type == "Carry":
        x = parse_number(event.get("carry.end_location.x"))
        y = parse_number(event.get("carry.end_location.y"))
    elif event_type == "Shot":
        x = parse_number(event.get("shot.end_location.x"))
        y = parse_number(event.get("shot.end_location.y"))
    else:
        return None
    if x is None or y is None:
        return None
    return orient_point(
        min(max(x, 0.0), FIELD_LENGTH),
        min(max(y, 0.0), FIELD_WIDTH),
        attack_toward_top,
    )


def has_consistent_event_location(
    events: list[dict[str, str]], event_index: int, attack_toward_top: bool
) -> bool:
    event = events[event_index]
    if event["type.name"] in {"Pass", "Carry", "Shot"}:
        return True
    point = event_point(event, attack_toward_top)
    if point is None:
        return False
    nearby_events = (
        events[max(0, event_index - 2) : event_index]
        + events[event_index + 1 : event_index + 3]
    )
    for nearby_event in nearby_events:
        nearby_points = (
            event_point(nearby_event, attack_toward_top),
            event_endpoint(nearby_event, attack_toward_top),
        )
        if any(
            nearby_point is not None
            and np.hypot(
                point[0] - nearby_point[0], point[1] - nearby_point[1]
            )
            <= 14.0
            for nearby_point in nearby_points
        ):
            return True
    return False


def inset_point(point: tuple[float, float], margin: float = 3.0) -> tuple[float, float]:
    return (
        min(max(point[0], margin), FIELD_WIDTH - margin),
        min(max(point[1], margin), FIELD_LENGTH - margin),
    )


def draw_pitch(ax: Axes) -> None:
    ax.set_facecolor(FIELD_COLOR)
    line_width = 2.0
    ax.add_patch(
        Rectangle(
            (0, 0),
            FIELD_WIDTH,
            FIELD_LENGTH,
            fill=False,
            edgecolor=FIELD_LINE,
            linewidth=line_width,
            zorder=1,
        )
    )
    ax.plot(
        [0, FIELD_WIDTH],
        [FIELD_LENGTH / 2, FIELD_LENGTH / 2],
        color=FIELD_LINE,
        linewidth=line_width,
        zorder=1,
    )
    ax.add_patch(
        Circle(
            (FIELD_WIDTH / 2, FIELD_LENGTH / 2),
            9.15,
            fill=False,
            edgecolor=FIELD_LINE,
            linewidth=line_width,
            zorder=1,
        )
    )
    ax.add_patch(Circle((FIELD_WIDTH / 2, FIELD_LENGTH / 2), 0.4,
                        color=FIELD_LINE, zorder=1))

    penalty_width = 44.0
    goal_area_width = 20.0
    for y in (0, FIELD_LENGTH - 18):
        ax.add_patch(
            Rectangle(
                ((FIELD_WIDTH - penalty_width) / 2, y),
                penalty_width,
                18,
                fill=False,
                edgecolor=FIELD_LINE,
                linewidth=line_width,
                zorder=1,
            )
        )
    for y in (0, FIELD_LENGTH - 6):
        ax.add_patch(
            Rectangle(
                ((FIELD_WIDTH - goal_area_width) / 2, y),
                goal_area_width,
                6,
                fill=False,
                edgecolor=FIELD_LINE,
                linewidth=line_width,
                zorder=1,
            )
        )
    ax.set(xlim=(0, FIELD_WIDTH), ylim=(FIELD_LENGTH, 0), aspect="equal")
    ax.axis("off")


def short_player_name(value: str) -> str:
    name = "" if value.upper() in {"NA", "NAN"} else value
    return name if len(name) <= 35 else f"{name[:32].rstrip()}…"


def story_player_name(value: str) -> str:
    parts = short_player_name(value).split()
    return " ".join(parts[:2]) if len(parts) > 2 else " ".join(parts)


def describe_event(event: dict[str, str]) -> str:
    event_type = event["type.name"]
    if event_type == "Pass":
        qualifiers = [
            value
            for value in (event.get("pass.type.name"), event.get("pass.outcome.name"))
            if value and value.upper() not in {"NA", "NAN"}
        ]
        return f"Pass ({', '.join(qualifiers)})" if qualifiers else "Pass"
    if event_type == "Shot":
        outcome = event.get("shot.outcome.name", "")
        return f"Shot ({outcome})" if outcome and outcome.upper() not in {"NA", "NAN"} else "Shot"
    if event_type == "Interception":
        outcome = event.get("interception.outcome.name", "")
        return (
            f"Interception ({outcome})"
            if outcome and outcome.upper() not in {"NA", "NAN"}
            else "Interception"
        )
    if event_type == "Duel":
        duel_type = event.get("duel.type.name", "")
        outcome = event.get("duel.outcome.name", "")
        label = "Tackle" if duel_type == "Tackle" else f"{duel_type} duel".strip()
        if outcome and outcome.upper() not in {"NA", "NAN"}:
            outcome = outcome.replace("Success In Play", "won").replace("Lost", "lost")
            return f"{label} ({outcome})"
        return label
    return event_type


def describe_story(events: list[dict[str, str]], scoring_team: str) -> str:
    scorer = events[-1].get("player.name", "the scorer")
    corner_passes = [
        event
        for event in events
        if event["type.name"] == "Pass" and event.get("pass.type.name") == "Corner"
    ]
    blocked_shots = [
        event
        for event in events
        if event["type.name"] == "Shot" and event.get("shot.outcome.name") == "Blocked"
    ]
    if len(corner_passes) > 1 and blocked_shots:
        blocked_shooter = story_player_name(blocked_shots[-1].get("player.name", ""))
        corner_taker = story_player_name(corner_passes[-1].get("player.name", ""))
        body_part = blocked_shots[-1].get("shot.body_part.name", "")
        if body_part.lower() == "head":
            effort = "blocked header"
        elif body_part and body_part.upper() not in {"NA", "NAN"}:
            effort = f"blocked {body_part.lower()}"
        else:
            effort = "blocked effort"
        return (
            f"Second corner after {blocked_shooter}'s {effort}; "
            f"{corner_taker}'s delivery finds {story_player_name(scorer)}."
        )

    wayward_shots = [
        (index, event)
        for index, event in enumerate(events)
        if event["type.name"] == "Shot" and event.get("shot.outcome.name") == "Wayward"
    ]
    if wayward_shots:
        shot_index, shot = wayward_shots[-1]
        recovery = next(
            (
                event
                for event in events[shot_index + 1 :]
                if event["type.name"] == "Ball Recovery"
                and event["team.name"] == scoring_team
            ),
            None,
        )
        final_pass = next(
            (
                event
                for event in reversed(events[:-1])
                if event["type.name"] == "Pass"
                and event["team.name"] == scoring_team
            ),
            None,
        )
        if recovery and final_pass:
            shooter = story_player_name(shot.get("player.name", ""))
            passer = story_player_name(final_pass.get("player.name", ""))
            return (
                f"After {shooter}'s wayward shot, {scoring_team} recover; "
                f"{passer}'s pass finds {story_player_name(scorer)}."
            )

    successful_tackles = [
        (index, event)
        for index, event in enumerate(events)
        if event["type.name"] == "Duel"
        and event.get("duel.type.name") == "Tackle"
        and "Success" in event.get("duel.outcome.name", "")
    ]
    if successful_tackles:
        tackle_index, tackle = successful_tackles[-1]
        recovery = next(
            (
                event
                for event in events[tackle_index + 1 :]
                if event["type.name"] == "Ball Recovery"
                and event["team.name"] == scoring_team
            ),
            None,
        )
        final_pass = next(
            (
                event
                for event in reversed(events[:-1])
                if event["type.name"] == "Pass"
                and event["team.name"] == scoring_team
            ),
            None,
        )
        if recovery and final_pass:
            tackler = story_player_name(tackle.get("player.name", ""))
            recovery_player = story_player_name(recovery.get("player.name", ""))
            passer = story_player_name(final_pass.get("player.name", ""))
            scorer_name = story_player_name(scorer)
            incomplete_passes = [
                event
                for event in events[:tackle_index]
                if event["type.name"] == "Pass"
                and event["team.name"] == scoring_team
                and event.get("pass.outcome.name") == "Incomplete"
            ]
            opponent = next(
                (
                    event["team.name"]
                    for event in events[:tackle_index]
                    if event["team.name"] != scoring_team
                ),
                None,
            )
            transition = (
                f"Two incomplete passes and brief {opponent.split()[0]} control, then "
                if len(incomplete_passes) > 1 and opponent
                else ""
            )
            final_action = (
                f"{recovery_player.split()[0]} carries and feeds {scorer_name.split()[0]}"
                if recovery_player == passer
                else (
                    f"{recovery_player.split()[0]} carries; "
                    f"{passer.split()[0]} finds {scorer_name.split()[0]}"
                )
            )
            return (
                f"{transition}{tackler.split()[0]} wins it back; {final_action}."
            )

    final_pass = next(
        (
            event
            for event in reversed(events[:-1])
            if event["type.name"] == "Pass"
            and event["team.name"] == scoring_team
        ),
        None,
    )
    if final_pass:
        passer = story_player_name(final_pass.get("player.name", ""))
        return (
            f"{scoring_team} work the ball forward; {passer} "
            f"finds {story_player_name(scorer)}."
        )
    return f"{scoring_team} build to {story_player_name(scorer)}'s finish."


def draw_event_table(ax: Axes, possession: GoalPossession) -> None:
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.01, 0.975, "#", fontsize=11, color=TEXT_COLOR, va="top")
    ax.text(0.13, 0.975, "Event", fontsize=11, color=TEXT_COLOR, va="top")
    ax.text(0.46, 0.975, "Player", fontsize=11, color=TEXT_COLOR, va="top")
    ax.text(0.91, 0.975, "Team", fontsize=11, color=TEXT_COLOR,
            va="top", ha="center")
    ax.plot([0, 1], [0.94, 0.94], color="#B5B5B5", linewidth=1.1)

    available_height = 0.84
    row_step = min(available_height / max(len(possession.events), 1), 0.046)
    font_size = min(10.2, max(7.5, row_step * 82))
    for event_number, event in enumerate(possession.events, start=1):
        y = 0.91 - (event_number - 1) * row_step
        team = event["team.name"]
        team_color = TEAM_COLORS.get(team, "#666666")
        player = short_player_name(event.get("player.name", ""))
        team_code = TEAM_CODES.get(team, team[:3].upper())
        ax.text(0.01, y, str(event_number), fontsize=font_size, color="#555555", va="top")
        ax.text(0.13, y, describe_event(event),
                fontsize=font_size, color="#555555", va="top")
        ax.text(0.46, y, player, fontsize=font_size, color=TEXT_COLOR, va="top")
        ax.text(
            0.91,
            y - row_step * 0.08,
            team_code,
            fontsize=max(font_size - 1, 6.5),
            color="#FFFFFF",
            va="top",
            ha="center",
            bbox={
                "boxstyle": "round,pad=0.28",
                "facecolor": team_color,
                "edgecolor": "none",
            },
        )


def draw_possession(possession: GoalPossession, output: Path) -> None:
    goal = possession.goal
    goal_x = parse_number(goal.get("shot.end_location.x"))
    if goal_x is None:
        goal_start_x = parse_number(goal.get("location.x")) or FIELD_LENGTH / 2
        attack_toward_top = goal_start_x >= FIELD_LENGTH / 2
    else:
        attack_toward_top = goal_x >= FIELD_LENGTH / 2

    event_count = len(possession.events)
    figure_height = 18.39
    figure = plt.figure(
        figsize=(15.85, figure_height),
        dpi=200,
        facecolor="#EEF1E4",
    )
    field_ax = figure.add_axes((0.055, 0.13, 0.54, 0.78))
    draw_pitch(field_ax)
    table_ax = figure.add_axes((0.635, 0.12, 0.33, 0.80))
    draw_event_table(table_ax, possession)

    marker_size = max(250, min(440, 470 - event_count * 5))
    number_size = max(7.0, min(9.5, 10.0 - event_count * 0.055))
    previous_points: list[tuple[float, float]] = []
    for event_index, event in enumerate(possession.events):
        event_number = event_index + 1
        point = event_point(event, attack_toward_top)
        if point is None:
            continue
        action_start = inset_point(point)
        marker_point = action_start
        show_marker = has_consistent_event_location(
            possession.events, event_index, attack_toward_top
        )
        duplicate_number = 0
        if show_marker:
            duplicate_number = sum(
                1
                for previous in previous_points
                if np.hypot(
                    previous[0] - action_start[0],
                    previous[1] - action_start[1],
                )
                < 1.6
            )
            previous_points.append(action_start)
        if duplicate_number:
            angle = event_number * 2.399963
            marker_point = inset_point(
                (
                    action_start[0] + np.cos(angle) * duplicate_number * 1.7,
                    action_start[1] + np.sin(angle) * duplicate_number * 1.7,
                ),
                margin=2,
            )
        end_point = event_endpoint(event, attack_toward_top)
        if end_point is not None:
            end_point = inset_point(end_point)
        event_type = event["type.name"]
        color = TEAM_COLORS.get(event["team.name"], "#444444")

        if end_point is not None and event_type in {"Pass", "Carry", "Shot"}:
            if event_type == "Carry":
                field_ax.plot(
                    [action_start[0], end_point[0]],
                    [action_start[1], end_point[1]],
                    color="#202020",
                    linewidth=1.5,
                    linestyle=(0, (1, 1)),
                    zorder=2,
                )
            else:
                field_ax.annotate(
                    "",
                    xy=end_point,
                    xytext=action_start,
                    arrowprops={
                        "arrowstyle": "-|>",
                        "color": "#202020",
                        "linewidth": 1.3,
                        "linestyle": "-",
                        "shrinkA": 8,
                        "shrinkB": 4,
                    },
                    zorder=2,
                )
            if event_type == "Shot" and goal["index"] == event["index"]:
                goal_marker = inset_point(end_point)
                field_ax.scatter(
                    [goal_marker[0]],
                    [goal_marker[1]],
                    marker="*",
                    s=145,
                    color="#111111",
                    edgecolors="#FFFFFF",
                    linewidths=0.8,
                    zorder=5,
                )

        if show_marker:
            field_ax.scatter(
                [marker_point[0]],
                [marker_point[1]],
                s=marker_size,
                color=color,
                edgecolors="#FFFFFF",
                linewidths=1.1,
                zorder=4,
            )
            field_ax.text(
                marker_point[0],
                marker_point[1],
                str(event_number),
                color="#FFFFFF",
                fontsize=number_size,
                fontweight="bold",
                ha="center",
                va="center",
                zorder=5,
            )

    minute = goal.get("minute", "?")
    team = goal["team.name"]
    title = f"Goal {possession.goal_number} of {possession.goal_count}  |  {team}"
    subtitle = (
        f"{describe_story(possession.events, team)}\n"
        f"{minute}′  •  {possession.score_after}  •  "
        f"Sequence: {possession.elapsed_seconds:.1f} seconds"
    )
    figure.text(0.055, 0.965, title, fontsize=23, fontweight="bold",
                color=TEXT_COLOR, ha="left", va="top")
    figure.text(0.055, 0.94, subtitle, fontsize=11.5, linespacing=1.2,
                color="#555555", ha="left", va="top")
    figure.text(
        0.055,
        0.055,
        "Pass: solid arrow     Carry: dotted line     Turnover markers omitted where source locations conflict",
        fontsize=10,
        color="#444444",
        ha="left",
        va="center",
    )
    legend = [
        *[
            Line2D(
                [],
                [],
                marker="o",
                linestyle="None",
                markerfacecolor=TEAM_COLORS.get(team, "#666666"),
                markeredgecolor="#FFFFFF",
                markersize=8,
                label=team,
            )
            for team in dict.fromkeys(event["team.name"] for event in possession.events)
        ],
        Line2D([], [], marker="*", linestyle="None", markerfacecolor="#111111",
               markeredgecolor="#FFFFFF", markersize=9, label="Goal"),
    ]
    figure.legend(
        handles=legend,
        loc="lower right",
        bbox_to_anchor=(0.965, 0.035),
        frameon=False,
        ncol=3,
        fontsize=9.5,
    )

    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(
        output,
        format="webp",
        facecolor=figure.get_facecolor(),
        pil_kwargs={"lossless": True},
    )
    plt.close(figure)


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.lower())
    ascii_name = normalized.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", ascii_name).strip("_")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT,
                        help=f"StatsBomb event CSV (default: {DEFAULT_INPUT})")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR,
                        help=f"Directory for goal plots (default: {DEFAULT_OUTPUT_DIR})")
    parser.add_argument(
        "--team",
        help="Scoring team to plot; defaults to the match winner.",
    )
    args = parser.parse_args()

    possessions = find_goal_possessions(load_rows(args.input), args.team)
    for possession in possessions:
        goal = possession.goal
        filename = (
            f"goal_{possession.goal_number:02d}_"
            f"{slugify(goal['team.name'])}_"
            f"{slugify(goal.get('player.name', 'unknown_scorer'))}_"
            f"{goal.get('minute', 'unknown')}min.webp"
        )
        output = args.output_dir / filename
        draw_possession(possession, output)
        print(
            f"Saved {output}: {len(possession.events)} events, "
            f"{possession.elapsed_seconds:.1f}s buildup window, "
            f"{goal['team.name']} — {goal.get('player.name', 'Unknown scorer')} "
            f"({goal.get('minute', '?')}′)."
        )


if __name__ == "__main__":
    main()
