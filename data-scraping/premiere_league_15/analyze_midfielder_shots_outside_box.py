import argparse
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
REQUIRED_EVENT_COLUMNS = {
    "index",
    "period",
    "minute",
    "second",
    "type.name",
    "team.name",
    "player.id",
    "player.name",
    "position.name",
    "location.x",
    "location.y",
    "shot.outcome.name",
    "substitution.replacement.id",
}


def is_outside_penalty_area(x: float, y: float) -> bool:
    box_y_min = (PITCH_WIDTH - PENALTY_AREA_WIDTH) / 2
    box_y_max = PITCH_WIDTH - box_y_min
    in_box_width = box_y_min <= y <= box_y_max
    in_left_box = x <= PENALTY_AREA_DEPTH and in_box_width
    in_right_box = x >= PITCH_LENGTH - PENALTY_AREA_DEPTH and in_box_width
    return not (in_left_box or in_right_box)


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None:
            raise ValueError(f"CSV has no header: {path}")
        return reader.fieldnames, list(reader)


def is_midfielder_shot(event: dict[str, str]) -> bool:
    if event.get("type.name") != "Shot":
        return False
    if "midfield" not in (event.get("position.name") or "").casefold():
        return False
    try:
        x = float(event["location.x"])
        y = float(event["location.y"])
    except (TypeError, ValueError):
        raise ValueError(
            f"Shot event {event.get('id', '<unknown>')} has invalid location "
            f"({event.get('location.x')!r}, {event.get('location.y')!r})"
        ) from None
    return is_outside_penalty_area(x, y)


def timestamp(event: dict[str, str]) -> str:
    return f"{int(event['minute'])}:{int(event['second']):02d}"


def format_substitution_time(event: dict[str, str]) -> str:
    return timestamp(event)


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
    default_folder = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description=(
            "Extract all Premier League 2015/16 midfielder shots from outside "
            "the penalty areas and plot their locations."
        )
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=default_folder,
        help="Folder containing match_index.csv and match event CSVs.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Output folder (defaults to --input-dir).",
    )
    args = parser.parse_args()
    input_dir = args.input_dir.resolve()
    output_dir = args.output_dir.resolve() if args.output_dir else input_dir

    index_path = input_dir / "match_index.csv"
    _, match_rows = read_csv(index_path)
    if not match_rows:
        parser.error(f"No matches listed in {index_path}")
    required_index_columns = {
        "match_id",
        "match_date",
        "home_team",
        "home_score",
        "away_score",
        "away_team",
        "event_data_file",
    }
    missing_index = required_index_columns.difference(match_rows[0])
    if missing_index:
        parser.error(
            f"Match index is missing columns: {', '.join(sorted(missing_index))}"
        )

    match_ids = [row["match_id"] for row in match_rows]
    if len(set(match_ids)) != len(match_ids):
        parser.error("Match index contains duplicate match IDs.")
    event_files = sorted(input_dir.glob("match_*_event_data.csv"))
    if len(event_files) != len(match_rows):
        parser.error(
            f"Match index has {len(match_rows)} entries but the folder has "
            f"{len(event_files)} event files."
        )

    rows_by_match = {row["match_id"]: row for row in match_rows}
    shots: list[dict[str, str]] = []
    seen_match_ids: set[str] = set()

    for match in match_rows:
        match_id = match["match_id"]
        event_path = input_dir / match["event_data_file"]
        if not event_path.is_file():
            raise FileNotFoundError(f"Event data for match {match_id} not found: {event_path}")
        event_columns, events = read_csv(event_path)
        missing_event = REQUIRED_EVENT_COLUMNS.difference(event_columns)
        if missing_event:
            raise ValueError(
                f"{event_path} is missing columns: {', '.join(sorted(missing_event))}"
            )
        event_match_ids = {event.get("match_id", "") for event in events}
        if event_match_ids != {match_id}:
            raise ValueError(
                f"{event_path} should contain only match {match_id}; "
                f"found IDs {sorted(event_match_ids)}"
            )
        seen_match_ids.update(event_match_ids)

        incoming_substitutions: dict[str, list[dict[str, str]]] = {}
        for event in events:
            if (
                event.get("type.name") == "Substitution"
                and event.get("substitution.replacement.id")
                and event["substitution.replacement.id"] != "NA"
            ):
                incoming_substitutions.setdefault(
                    event["substitution.replacement.id"], []
                ).append(event)

        final_result = (
            f"{match['home_team']} {match['home_score']}-"
            f"{match['away_score']} {match['away_team']}"
        )
        for event in events:
            if not is_midfielder_shot(event):
                continue
            player_id = event.get("player.id", "")
            if not player_id or player_id == "NA":
                raise ValueError(
                    f"Shot event {event.get('id', '<unknown>')} in match "
                    f"{match_id} has no player ID."
                )
            previous_entries = [
                substitution
                for substitution in incoming_substitutions.get(player_id, [])
                if int(substitution["index"]) < int(event["index"])
            ]
            if previous_entries:
                entry = min(previous_entries, key=lambda row: int(row["index"]))
                appearance = f"Substitute (on {format_substitution_time(entry)})"
            else:
                appearance = "Starter"

            outcome = (event.get("shot.outcome.name") or "").strip()
            if not outcome or outcome == "NA":
                raise ValueError(
                    f"Shot event {event.get('id', '<unknown>')} in match "
                    f"{match_id} has no shot outcome."
                )
            shot_result = "Goal" if outcome.casefold() in {"goal", "own goal"} else "Miss"
            shots.append(
                {
                    "match_id": match_id,
                    "match_date": match["match_date"],
                    "timestamp": timestamp(event),
                    "period": event["period"],
                    "player": event["player.name"],
                    "player_id": player_id,
                    "coordinates_x": event["location.x"],
                    "coordinates_y": event["location.y"],
                    "team": event["team.name"],
                    "position": event["position.name"],
                    "starter_or_substitute": appearance,
                    "shot_result": shot_result,
                    "shot_outcome": outcome,
                    "match_final_result": final_result,
                }
            )

    if seen_match_ids != set(match_ids):
        raise ValueError("Not every match-index ID has corresponding event data.")
    if not shots:
        parser.error("No midfielder shots outside the penalty areas were found.")

    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "premier_league_2015_16_midfielder_shots_outside_box.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(destination, fieldnames=list(shots[0]))
        writer.writeheader()
        writer.writerows(shots)

    figure, ax = plt.subplots(figsize=(13, 8), constrained_layout=True)
    draw_pitch(ax)
    for result, color, label in (
        ("Miss", "#2b6cb0", "Miss"),
        ("Goal", "#d97706", "Goal"),
    ):
        result_shots = [shot for shot in shots if shot["shot_result"] == result]
        if result_shots:
            ax.scatter(
                [float(shot["coordinates_x"]) for shot in result_shots],
                [float(shot["coordinates_y"]) for shot in result_shots],
                s=17,
                alpha=0.62,
                color=color,
                edgecolors="none",
                label=f"{label} ({len(result_shots)})",
                zorder=3,
            )
    ax.legend(
        loc="lower right",
        bbox_to_anchor=(0.99, 0.07),
        ncol=1,
        frameon=True,
        framealpha=1,
        facecolor="white",
        edgecolor="#d1d5db",
    )
    plot_path = output_dir / "premier_league_2015_16_midfielder_shots_outside_box.png"
    figure.savefig(plot_path, dpi=180, bbox_inches="tight")
    plt.close(figure)

    goals = sum(shot["shot_result"] == "Goal" for shot in shots)
    print(f"Processed {len(match_rows)} matches and {len(shots)} shots.")
    print(f"Goals: {goals}; misses: {len(shots) - goals}.")
    print(f"CSV: {csv_path}")
    print(f"Plot: {plot_path}")


if __name__ == "__main__":
    main()
