import argparse
import csv
from pathlib import Path


REQUIRED_COLUMNS = {
    "type.name",
    "position.name",
    "location.x",
    "location.y",
}
PITCH_LENGTH = 120
PITCH_WIDTH = 80
PENALTY_AREA_DEPTH = 18
PENALTY_AREA_WIDTH = 44


def is_outside_penalty_area(x: float, y: float) -> bool:
    box_y_min = (PITCH_WIDTH - PENALTY_AREA_WIDTH) / 2
    box_y_max = PITCH_WIDTH - box_y_min
    in_box_width = box_y_min <= y <= box_y_max
    in_left_box = x <= PENALTY_AREA_DEPTH and in_box_width
    in_right_box = x >= PITCH_LENGTH - PENALTY_AREA_DEPTH and in_box_width
    return not (in_left_box or in_right_box)


def main() -> None:
    folder = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Extract midfielder shots taken outside either penalty area."
    )
    parser.add_argument(
        "event_csv",
        nargs="?",
        type=Path,
        help="Match event CSV (defaults to the 2018/19 final event file).",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Output CSV path (defaults to midfielder_shots_outside_box.csv beside the input).",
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
    output_csv = args.output.resolve() if args.output else (
        event_csv.parent / "midfielder_shots_outside_box.csv"
    )

    with event_csv.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None:
            parser.error(f"Event CSV has no header: {event_csv}")
        missing = REQUIRED_COLUMNS.difference(reader.fieldnames)
        if missing:
            parser.error(f"Event CSV is missing required columns: {', '.join(sorted(missing))}")

        shots = []
        for row in reader:
            if row["type.name"] != "Shot":
                continue
            if "midfield" not in (row["position.name"] or "").casefold():
                continue
            try:
                x = float(row["location.x"])
                y = float(row["location.y"])
            except (TypeError, ValueError):
                raise ValueError(
                    f"Shot event {row.get('id', '<unknown>')} has invalid location "
                    f"({row['location.x']!r}, {row['location.y']!r})"
                ) from None
            if is_outside_penalty_area(x, y):
                shots.append(row)

        output_csv.parent.mkdir(parents=True, exist_ok=True)
        with output_csv.open("w", newline="", encoding="utf-8") as destination:
            writer = csv.DictWriter(destination, fieldnames=reader.fieldnames)
            writer.writeheader()
            writer.writerows(shots)

    print(f"Found {len(shots)} midfielder shots outside the penalty area.")
    print(f"Wrote {output_csv}")


if __name__ == "__main__":
    main()
