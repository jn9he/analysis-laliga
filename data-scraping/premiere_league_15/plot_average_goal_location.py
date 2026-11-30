import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle


PITCH_LENGTH = 120
PITCH_WIDTH = 80
PENALTY_AREA_DEPTH = 18
PENALTY_AREA_WIDTH = 44
GOAL_AREA_DEPTH = 6
GOAL_AREA_WIDTH = 20


def draw_pitch(ax: plt.Axes) -> None:
    line_color = "#374151"
    ax.set_facecolor("#edf4e8")
    ax.add_patch(
        Rectangle(
            (0, 0),
            PITCH_LENGTH,
            PITCH_WIDTH,
            fill=False,
            edgecolor=line_color,
            linewidth=1.5,
        )
    )
    ax.plot([PITCH_LENGTH / 2] * 2, [0, PITCH_WIDTH], color=line_color, linewidth=1)
    ax.add_patch(
        Circle(
            (PITCH_LENGTH / 2, PITCH_WIDTH / 2),
            10,
            fill=False,
            edgecolor=line_color,
            linewidth=1,
        )
    )
    ax.add_patch(Circle((PITCH_LENGTH / 2, PITCH_WIDTH / 2), 0.6, color=line_color))

    for x in (0, PITCH_LENGTH - PENALTY_AREA_DEPTH):
        ax.add_patch(
            Rectangle(
                (x, (PITCH_WIDTH - PENALTY_AREA_WIDTH) / 2),
                PENALTY_AREA_DEPTH,
                PENALTY_AREA_WIDTH,
                fill=False,
                edgecolor=line_color,
                linewidth=1,
            )
        )
    for x in (0, PITCH_LENGTH - GOAL_AREA_DEPTH):
        ax.add_patch(
            Rectangle(
                (x, (PITCH_WIDTH - GOAL_AREA_WIDTH) / 2),
                GOAL_AREA_DEPTH,
                GOAL_AREA_WIDTH,
                fill=False,
                edgecolor=line_color,
                linewidth=1,
            )
        )

    ax.set_xlim(-2, PITCH_LENGTH + 2)
    ax.set_ylim(-2, PITCH_WIDTH + 2)
    ax.set_aspect("equal")
    ax.set_xlabel("StatsBomb pitch x")
    ax.set_ylabel("StatsBomb pitch y")
    ax.set_xticks([0, 20, 40, 60, 80, 100, 120])
    ax.set_yticks([0, 20, 40, 60, 80])


def main() -> None:
    folder = Path(__file__).resolve().parent
    csv_path = folder / "premier_league_2015_16_midfielder_shots_outside_box.csv"
    plot_path = folder / "premier_league_2015_16_average_goal_location.png"

    with csv_path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        required = {"shot_result", "coordinates_x", "coordinates_y"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError(f"{csv_path} must contain {', '.join(sorted(required))}")
        goals = [
            row
            for row in reader
            if row["shot_result"].strip().casefold() == "goal"
        ]

    if not goals:
        raise ValueError(f"No goals found in {csv_path}")

    x_values = [float(goal["coordinates_x"]) for goal in goals]
    y_values = [float(goal["coordinates_y"]) for goal in goals]
    mean_x = sum(x_values) / len(x_values)
    mean_y = sum(y_values) / len(y_values)

    figure, ax = plt.subplots(figsize=(12, 8), constrained_layout=True)
    draw_pitch(ax)
    ax.scatter(
        x_values,
        y_values,
        s=42,
        alpha=0.55,
        color="#d97706",
        edgecolors="white",
        linewidths=0.4,
        label=f"Goals ({len(goals)})",
        zorder=3,
    )
    ax.scatter(
        [mean_x],
        [mean_y],
        s=240,
        marker="X",
        color="#111827",
        edgecolors="white",
        linewidths=1,
        label=f"Average goal location ({mean_x:.1f}, {mean_y:.1f})",
        zorder=4,
    )
    ax.legend(loc="lower right", frameon=True, framealpha=1, facecolor="white")
    figure.savefig(plot_path, dpi=180, bbox_inches="tight")
    plt.close(figure)
    print(f"Plotted {len(goals)} goals.")
    print(f"Average goal location: x={mean_x:.2f}, y={mean_y:.2f}")
    print(f"Saved plot to {plot_path}")


if __name__ == "__main__":
    main()
