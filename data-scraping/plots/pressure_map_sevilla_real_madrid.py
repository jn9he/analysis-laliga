#!/usr/bin/env python3
"""Plot Sevilla's pressure and ball-winning actions against Real Madrid.

Requires NumPy and Matplotlib.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import TypeAlias

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, to_rgb
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Rectangle


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = (
    ROOT
    / "laliga_2015_16_games"
    / "match_3825661_Sevilla_3-2_Real_Madrid_event_data.csv"
)
DEFAULT_OUTPUT = Path(__file__).with_suffix(".webp")

SEVILLA_RED = "#D70F21"
WHITE = "#FFFFFF"
SEVILLA_GOLD = "#C79100"
BLACK = "#000000"
SEVILLA_BROWN = "#6A3C00"
PITCH_GREEN = "#d6e4c3"
SEVILLA_PALETTE = {
    "primary": SEVILLA_BROWN,
    "recovery": SEVILLA_GOLD,
    "tackle": SEVILLA_RED,
    "background": PITCH_GREEN,
    "marker_edge": WHITE,
    "text": BLACK,
    "contour": SEVILLA_BROWN,
    "heat_low": WHITE,
    "heat_mid": SEVILLA_GOLD,
    "heat_high": SEVILLA_RED,
    "heat_peak": SEVILLA_BROWN,
}
PITCH_LENGTH = 120.0
PITCH_WIDTH = 80.0

Point: TypeAlias = tuple[float, float]


def parse_coordinate(value: str | None) -> float | None:
    if not value or value.strip().upper() in {"NA", "NAN"}:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def load_actions(source: Path, team_name: str) -> dict[str, list[Point]]:
    actions: dict[str, list[Point]] = {
        "Pressure": [],
        "Ball Recovery": [],
        "Tackle": [],
    }

    with source.open(newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        required_columns = {
            "team.name",
            "type.name",
            "duel.type.name",
            "location.x",
            "location.y",
        }
        missing_columns = required_columns.difference(reader.fieldnames or [])
        if missing_columns:
            missing = ", ".join(sorted(missing_columns))
            raise ValueError(f"{source} is missing required columns: {missing}")

        for row in reader:
            if row["team.name"] != team_name:
                continue

            event_type = row["type.name"]
            if event_type in actions:
                category = event_type
            elif event_type == "Duel" and row["duel.type.name"] == "Tackle":
                category = "Tackle"
            else:
                continue

            lengthwise = parse_coordinate(row["location.x"])
            lateral = parse_coordinate(row["location.y"])
            if (
                lengthwise is None
                or lateral is None
                or not 0 <= lengthwise <= PITCH_LENGTH
                or not 0 <= lateral <= PITCH_WIDTH
            ):
                continue
            actions[category].append((lateral, lengthwise))

    if not any(actions.values()):
        raise ValueError(f"No pressure or ball-winning actions found for {team_name}")
    return actions


def make_density(actions: dict[str, list[Point]]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    points = [point for category in actions.values() for point in category]
    lateral = np.asarray([point[0] for point in points])
    lengthwise = np.asarray([point[1] for point in points])
    grid_lateral = np.linspace(0, PITCH_WIDTH, 181)
    grid_lengthwise = np.linspace(0, PITCH_LENGTH, 271)
    x_grid, y_grid = np.meshgrid(grid_lateral, grid_lengthwise)

    bandwidth = 6.5
    density = np.zeros_like(x_grid)
    for action_x, action_y in zip(lateral, lengthwise):
        distance_squared = (x_grid - action_x) ** 2 + (y_grid - action_y) ** 2
        density += np.exp(-distance_squared / (2 * bandwidth**2))
    return x_grid, y_grid, density


def draw_pitch(ax: plt.Axes, background: str) -> None:
    ax.set_facecolor(background)
    line_width = 2.2
    line_color = WHITE

    ax.add_patch(
        Rectangle(
            (0, 0),
            PITCH_WIDTH,
            PITCH_LENGTH,
            facecolor=background,
            edgecolor="none",
            zorder=0,
        )
    )
    ax.add_patch(
        Rectangle(
            (0, 0),
            PITCH_WIDTH,
            PITCH_LENGTH,
            fill=False,
            edgecolor=line_color,
            linewidth=line_width,
            zorder=3,
        )
    )
    ax.plot([0, PITCH_WIDTH], [PITCH_LENGTH / 2, PITCH_LENGTH / 2],
            color=line_color, linewidth=line_width, zorder=3)
    ax.add_patch(
        Circle(
            (PITCH_WIDTH / 2, PITCH_LENGTH / 2),
            9.15,
            fill=False,
            edgecolor=line_color,
            linewidth=line_width,
            zorder=3,
        )
    )
    ax.add_patch(Circle((PITCH_WIDTH / 2, PITCH_LENGTH / 2), 0.45,
                        color=line_color, zorder=3))

    penalty_width = 44.0
    goal_area_width = 20.0
    ax.add_patch(Rectangle(
        ((PITCH_WIDTH - penalty_width) / 2, 0),
        penalty_width,
        18,
        fill=False,
        edgecolor=line_color,
        linewidth=line_width,
        zorder=3,
    ))
    ax.add_patch(Rectangle(
        ((PITCH_WIDTH - penalty_width) / 2, PITCH_LENGTH - 18),
        penalty_width,
        18,
        fill=False,
        edgecolor=line_color,
        linewidth=line_width,
        zorder=3,
    ))
    ax.add_patch(Rectangle(
        ((PITCH_WIDTH - goal_area_width) / 2, 0),
        goal_area_width,
        6,
        fill=False,
        edgecolor=line_color,
        linewidth=line_width,
        zorder=3,
    ))
    ax.add_patch(Rectangle(
        ((PITCH_WIDTH - goal_area_width) / 2, PITCH_LENGTH - 6),
        goal_area_width,
        6,
        fill=False,
        edgecolor=line_color,
        linewidth=line_width,
        zorder=3,
    ))

    ax.set_xlim(0, PITCH_WIDTH)
    ax.set_ylim(PITCH_LENGTH, 0)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")


def plot_map(
    actions: dict[str, list[Point]],
    output: Path,
    team: str = "Sevilla",
    match_description: str = "Sevilla 3–2 Real Madrid",
    palette: dict[str, str] = SEVILLA_PALETTE,
) -> None:
    figure = plt.figure(figsize=(5.995, 10.59), dpi=200, facecolor="#F9F9F9")
    ax = figure.add_axes((0.075, 0.185, 0.85, 0.725))
    draw_pitch(ax, palette["background"])

    x_grid, y_grid, density = make_density(actions)
    levels = np.linspace(density.max() * 0.055, density.max() * 0.96, 13)
    contour_map = LinearSegmentedColormap.from_list(
        "team_topographic",
        [
            (0.0, (*to_rgb(palette["heat_low"]), 0.18)),
            (0.34, (*to_rgb(palette["heat_mid"]), 0.31)),
            (0.68, (*to_rgb(palette["heat_high"]), 0.47)),
            (1.0, (*to_rgb(palette["heat_peak"]), 0.62)),
        ],
    )
    ax.contourf(x_grid, y_grid, density, levels=levels, cmap=contour_map,
                extend="max", zorder=1, antialiased=True)
    ax.contour(x_grid, y_grid, density,
               levels=np.linspace(density.max() * 0.22, density.max() * 0.84, 5),
               colors=[palette["contour"]], alpha=0.2, linewidths=0.55, zorder=2)

    marker_styles = {
        "Pressure": ("v", palette["primary"], 21),
        "Ball Recovery": ("o", palette["recovery"], 31),
        "Tackle": ("s", palette["tackle"], 31),
    }
    for category, (marker, color, size) in marker_styles.items():
        points = actions[category]
        if points:
            x_values, y_values = zip(*points)
            ax.scatter(
                x_values,
                y_values,
                marker=marker,
                s=size,
                c=color,
                edgecolors=palette["marker_edge"],
                linewidths=0.55,
                zorder=4,
            )

    figure.text(0.075, 0.957, team, fontsize=22, fontweight="bold",
                color=palette["text"], ha="left", va="top")
    figure.text(
        0.075,
        0.924,
        f"Pressing / ball-winning  •  {match_description}  •  La Liga 2015/16",
        fontsize=10.5,
        color=palette["primary"],
        ha="left",
        va="top",
    )

    total = sum(len(points) for points in actions.values())
    figure.text(0.075, 0.135, f"{total} pressing & ball-winning actions",
                fontsize=13, fontweight="bold", color=palette["text"], ha="left")

    legend_items = [
        Line2D([], [], marker="v", linestyle="None", markerfacecolor=palette["primary"],
               markeredgecolor=palette["marker_edge"], markersize=6.5,
               label=f"Pressure ({len(actions['Pressure'])})"),
        Line2D([], [], marker="o", linestyle="None", markerfacecolor=palette["recovery"],
               markeredgecolor=palette["marker_edge"], markersize=6.5,
               label=f"Ball recovery ({len(actions['Ball Recovery'])})"),
        Line2D([], [], marker="s", linestyle="None", markerfacecolor=palette["tackle"],
               markeredgecolor=palette["marker_edge"], markersize=6.5,
               label=f"Tackle ({len(actions['Tackle'])})"),
    ]
    figure.legend(
        handles=legend_items,
        loc="lower left",
        bbox_to_anchor=(0.075, 0.088),
        ncol=3,
        frameon=False,
        fontsize=9.5,
        handletextpad=0.35,
        columnspacing=1.0,
    )
    figure.text(0.5, 0.035, f"Data: StatsBomb  •  {team} actions only",
                fontsize=9.5, color="#555555", ha="center", va="center")

    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(
        output,
        format="webp",
        facecolor=figure.get_facecolor(),
        pil_kwargs={"lossless": True},
    )
    plt.close(figure)


def main(
    default_input: Path = DEFAULT_INPUT,
    default_output: Path = DEFAULT_OUTPUT,
    default_team: str = "Sevilla",
    match_description: str = "Sevilla 3–2 Real Madrid",
    palette: dict[str, str] = SEVILLA_PALETTE,
) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=default_input,
                        help=f"StatsBomb event CSV (default: {default_input})")
    parser.add_argument("--output", type=Path, default=default_output,
                        help=f"Output WebP path (default: {default_output})")
    parser.add_argument("--team", default=default_team,
                        help=f"Team whose actions to show (default: {default_team})")
    args = parser.parse_args()

    actions = load_actions(args.input, args.team)
    description = match_description.replace(default_team, args.team, 1)
    plot_map(actions, args.output, args.team, description, palette)
    total = sum(len(points) for points in actions.values())
    print(
        f"Saved {args.output}: {total} {args.team} actions "
        f"(pressure {len(actions['Pressure'])}, "
        f"ball recovery {len(actions['Ball Recovery'])}, "
        f"tackle {len(actions['Tackle'])})."
    )


if __name__ == "__main__":
    main()