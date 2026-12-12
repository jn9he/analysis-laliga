import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle

from extract_midfielder_shots_outside_box import is_outside_penalty_area


PITCH_LENGTH = 120
PITCH_WIDTH = 80
PENALTY_AREA_DEPTH = 18
PENALTY_AREA_WIDTH = 44
GOAL_AREA_DEPTH = 6
GOAL_AREA_WIDTH = 20
TEAM_COLORS = {
    "Tottenham Hotspur": "#2b6cb0",
    "Liverpool": "#c53030",
}


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None:
            raise ValueError(f"CSV has no header: {path}")
        return reader.fieldnames, list(reader)


def format_time(row: dict[str, str]) -> str:
    return f"{int(row['minute'])}:{int(row['second']):02d}"


def is_midfielder_shot(row: dict[str, str]) -> bool:
    if row.get("type.name") != "Shot":
        return False
    if "midfield" not in (row.get("position.name") or "").casefold():
        return False
    try:
        x = float(row["location.x"])
        y = float(row["location.y"])
    except (TypeError, ValueError):
        raise ValueError(
            f"Shot event {row.get('id', '<unknown>')} has invalid location "
            f"({row.get('location.x')!r}, {row.get('location.y')!r})"
        ) from None
    return is_outside_penalty_area(x, y)


def appearance_status(
    shot: dict[str, str],
    starters: set[tuple[str, str]],
    substitutions: list[dict[str, str]],
) -> str:
    team = shot["team.name"]
    player_id = shot.get("player.id", "")
    shot_index = int(shot["index"])
    is_starter = (team, player_id) in starters

    incoming = next(
        (
            sub
            for sub in substitutions
            if sub["team.name"] == team
            and sub.get("substitution.replacement.id") == player_id
            and int(sub["index"]) < shot_index
        ),
        None,
    )
    outgoing = next(
        (
            sub
            for sub in substitutions
            if sub["team.name"] == team
            and sub.get("player.id") == player_id
            and int(sub["index"]) > shot_index
        ),
        None,
    )

    if is_starter:
        status = "Started"
    elif incoming:
        status = f"On {format_time(incoming)}"
    else:
        status = "Substitute"

    if outgoing:
        status += f"; off {format_time(outgoing)}"
    return status


def draw_pitch(ax: plt.Axes) -> None:
    line_color = "#374151"
    ax.set_facecolor("#edf4e8")
    ax.add_patch(
        Rectangle((0, 0), PITCH_LENGTH, PITCH_WIDTH, fill=False, edgecolor=line_color, linewidth=1.5)
    )
    ax.plot([PITCH_LENGTH / 2] * 2, [0, PITCH_WIDTH], color=line_color, linewidth=1)
    ax.add_patch(
        Circle((PITCH_LENGTH / 2, PITCH_WIDTH / 2), 10, fill=False, edgecolor=line_color, linewidth=1)
    )
    ax.add_patch(
        Circle((PITCH_LENGTH / 2, PITCH_WIDTH / 2), 0.6, color=line_color)
    )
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
    ax.grid(False)


def main() -> None:
    folder = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Plot midfielder shots taken outside the penalty areas."
    )
    parser.add_argument(
        "event_csv",
        nargs="?",
        type=Path,
        help="Full match event CSV (defaults to the 2018/19 final).",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Output image path (defaults to midfielder_shots_outside_box.png beside the input).",
    )
    args = parser.parse_args()

    if args.event_csv is None:
        candidates = sorted(folder.glob("match_22912_*_event_data.csv"))
        if len(candidates) != 1:
            parser.error(
                f"Expected one match_22912_*_event_data.csv in {folder}, "
                f"found {len(candidates)}; pass an event CSV path."
            )
        event_csv = candidates[0]
    else:
        event_csv = args.event_csv.resolve()
    output_png = args.output.resolve() if args.output else (
        event_csv.parent / "midfielder_shots_outside_box.png"
    )

    _, events = read_csv(event_csv)
    required = {
        "index",
        "minute",
        "second",
        "period",
        "type.name",
        "team.name",
        "player.id",
        "player.name",
        "position.name",
        "location.x",
        "location.y",
        "substitution.replacement.id",
    }
    if events:
        missing = required.difference(events[0])
        if missing:
            parser.error(f"Event CSV is missing required columns: {', '.join(sorted(missing))}")

    shots = [event for event in events if is_midfielder_shot(event)]
    if not shots:
        parser.error("No midfielder shots outside the penalty areas were found.")

    _, lineup_rows = read_csv(folder / "starting_lineups_22912.csv")
    starters = {
        (row["team"], row["player_id"])
        for row in lineup_rows
        if row.get("player_id")
    }
    substitutions = [
        event for event in events if event.get("type.name") == "Substitution"
    ]

    fig, (pitch_ax, details_ax) = plt.subplots(
        1,
        2,
        figsize=(17, 10),
        gridspec_kw={"width_ratios": [1.35, 1]},
        constrained_layout=True,
    )
    draw_pitch(pitch_ax)

    for number, shot in enumerate(shots, start=1):
        x = float(shot["location.x"])
        y = float(shot["location.y"])
        color = TEAM_COLORS.get(shot["team.name"], "#6b46c1")
        pitch_ax.scatter(
            x,
            y,
            s=210,
            color=color,
            edgecolor="white",
            linewidth=1.5,
            zorder=3,
        )
        pitch_ax.annotate(
            str(number),
            (x, y),
            color="white",
            ha="center",
            va="center",
            fontsize=9,
            fontweight="bold",
            zorder=4,
        )

    team_handles = [
        plt.Line2D(
            [0],
            [0],
            marker="o",
            color="none",
            markerfacecolor=color,
            markeredgecolor="white",
            markersize=10,
            label=team,
        )
        for team, color in TEAM_COLORS.items()
        if any(shot["team.name"] == team for shot in shots)
    ]
    pitch_ax.legend(handles=team_handles, loc="upper center", ncol=len(team_handles), frameon=False)
    pitch_ax.set_title("Shot locations")

    details_ax.axis("off")
    details_ax.set_title("Shot details", loc="left", fontsize=15, fontweight="bold", pad=12)
    row_height = 1 / (len(shots) + 1.5)
    for number, shot in enumerate(shots, start=1):
        y = 1 - number * row_height
        color = TEAM_COLORS.get(shot["team.name"], "#6b46c1")
        period_label = "1H" if shot["period"] == "1" else "2H"
        status = appearance_status(shot, starters, substitutions)
        label = (
            f"{format_time(shot)} {period_label}  |  {shot['team.name']}\n"
            f"{shot['player.name']} - {shot['position.name']}\n"
            f"{status}"
        )
        details_ax.scatter(
            [0.035],
            [y + row_height * 0.35],
            s=160,
            color=color,
            edgecolor="white",
            linewidth=1,
            transform=details_ax.transAxes,
            clip_on=False,
        )
        details_ax.text(
            0.035,
            y + row_height * 0.35,
            str(number),
            color="white",
            ha="center",
            va="center",
            fontsize=8,
            fontweight="bold",
            transform=details_ax.transAxes,
        )
        details_ax.text(
            0.09,
            y + row_height * 0.35,
            label,
            va="center",
            fontsize=10,
            linespacing=1.35,
            transform=details_ax.transAxes,
        )

    fig.suptitle(
        "Champions League Final: Tottenham Hotspur 0-2 Liverpool\n"
        "Midfielder shots from outside the penalty areas",
        fontsize=17,
        fontweight="bold",
    )
    output_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_png, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"Plotted {len(shots)} shots to {output_png}")


if __name__ == "__main__":
    main()
