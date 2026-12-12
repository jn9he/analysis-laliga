#!/usr/bin/env python3
"""Create radar charts for Atlético's high-percentile Real Madrid win metrics."""

from __future__ import annotations

import csv
import html
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
PLOTS = ROOT / "data-scraping" / "plots"
OUTPUT = Path(__file__).resolve().parent
ANALYSIS_CSV = (
    PLOTS
    / "playstyle-analysis"
    / "atletico_madrid_2015_16"
    / "atletico_madrid_2015_16_win_vs_real_madrid_metrics.csv"
)
MATCH_CSV = (
    PLOTS / "playstyle-metrics" / "atletico_madrid_2015_16_metrics.csv"
)
WIN_MATCH_ID = "3825787"
PERCENTILE_THRESHOLD = 90.0
MATCH_METADATA = {
    "match_id", "season_id", "match_file", "team", "opponent", "venue",
    "home_score", "away_score", "goals_for", "goals_against",
    "through_ball_attempts_available",
}

LABELS = {
    "passes_against": "Passes against",
    "dribbles": "Dribbles",
    "shots_against": "Shots against",
    "shot_angle_avg_for": "Average shot angle (for)",
    "shots_under_pressure_pct": "Shots under pressure (%)",
    "open_play_shots_against": "Open-play shots against",
    "pressures": "Pressures",
    "goalkeeper_pass_length_avg": "Goalkeeper average pass length",
    "goalkeeper_long_pass_rate_pct": "Goalkeeper long-pass rate (%)",
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def parse_number(value: str | float | None) -> float | None:
    if value is None or value == "" or str(value).strip().casefold() in {
        "na", "nan", "none",
    }:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def selected_metrics(analysis_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    selected = [
        row for row in analysis_rows
        if row.get("scope") == "overall"
        and row.get("level") == "match"
        and row.get("status") == "ok"
        and parse_number(row.get("percentile_below")) is not None
        and float(row["percentile_below"]) >= PERCENTILE_THRESHOLD
    ]
    return sorted(selected, key=lambda row: row["metric"])


def scale_to_season_range(value: float, minimum: float, maximum: float) -> float:
    if maximum == minimum:
        return 50.0
    return 100 * (value - minimum) / (maximum - minimum)


def radar_svg(
    title: str,
    subtitle: str,
    metrics: list[dict],
    value_key: str,
    output_path: Path,
    color: str,
) -> None:
    width, height = 1400, 1120
    center_x, center_y, radius = 700, 550, 300
    count = len(metrics)
    if count < 3:
        raise ValueError(f"A radar chart requires at least 3 metrics; got {count}")

    def point(index: int, value: float) -> tuple[float, float]:
        angle = -math.pi / 2 + 2 * math.pi * index / count
        distance = radius * value / 100
        return center_x + distance * math.cos(angle), center_y + distance * math.sin(angle)

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        "<style>text{font-family:Arial,sans-serif;fill:#202124}"
        ".muted{fill:#62676d}.grid{fill:none;stroke:#c8cdd2;stroke-width:1}"
        ".axis{stroke:#aab0b6;stroke-width:1}</style>",
        f'<text x="{width/2}" y="42" text-anchor="middle" font-size="24" '
        f'font-weight="bold">{html.escape(title)}</text>',
        f'<text x="{width/2}" y="72" text-anchor="middle" font-size="14" '
        f'class="muted">{html.escape(subtitle)}</text>',
    ]

    for level in (20, 40, 60, 80, 100):
        points = [point(index, level) for index in range(count)]
        polygon = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        svg.append(f'<polygon class="grid" points="{polygon}"/>')
        svg.append(
            f'<text x="{center_x+6}" y="{center_y-radius*level/100-4:.1f}" '
            f'font-size="10" class="muted">{level}</text>'
        )

    for index, metric in enumerate(metrics):
        x, y = point(index, 100)
        svg.append(
            f'<line class="axis" x1="{center_x}" y1="{center_y}" '
            f'x2="{x:.1f}" y2="{y:.1f}"/>'
        )

    values = [max(0.0, min(100.0, metric[value_key])) for metric in metrics]
    points = [point(index, value) for index, value in enumerate(values)]
    polygon = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    svg.append(
        f'<polygon points="{polygon}" fill="{color}" fill-opacity="0.22" '
        f'stroke="{color}" stroke-width="3"/>'
    )
    for x, y in points:
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{color}"/>')

    for index, metric in enumerate(metrics):
        angle = -math.pi / 2 + 2 * math.pi * index / count
        label_radius = radius + 80
        x = center_x + label_radius * math.cos(angle)
        y = center_y + label_radius * math.sin(angle)
        cosine = math.cos(angle)
        anchor = "middle" if abs(cosine) < 0.18 else ("start" if cosine > 0 else "end")
        label = html.escape(LABELS.get(metric["metric"], metric["metric"]))
        svg.append(
            f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" '
            f'font-size="14" font-weight="bold">{label}</text>'
        )

    svg.extend([
        f'<text x="{center_x}" y="1080" text-anchor="middle" font-size="13" '
        'class="muted">Each axis is scaled 0-100 using that metric\'s min and max '
        "across all 38 season matches; raw values are in the companion CSV.</text>",
        "</svg>",
    ])
    output_path.write_text("\n".join(svg), encoding="utf-8")


def main() -> None:
    analysis_rows = read_csv(ANALYSIS_CSV)
    match_rows = read_csv(MATCH_CSV)
    win_rows = [row for row in match_rows if row["match_id"] == WIN_MATCH_ID]
    if len(win_rows) != 1:
        raise ValueError(f"Expected one win match with ID {WIN_MATCH_ID}; got {len(win_rows)}")
    win_row = win_rows[0]
    if win_row["opponent"] != "Real Madrid" or float(win_row["goals_for"]) <= float(win_row["goals_against"]):
        raise ValueError("The configured match is not an Atlético win against Real Madrid")

    selected = selected_metrics(analysis_rows)
    if not selected:
        raise ValueError("No match-level metrics met the 90th-percentile threshold")
    other_rows = [row for row in match_rows if row["match_id"] != WIN_MATCH_ID]
    if len(match_rows) != 38 or len(other_rows) != 37:
        raise ValueError(f"Expected 38 season matches and 37 other matches; got {len(match_rows)}")

    chart_data = []
    for summary in selected:
        metric = summary["metric"]
        win_value = parse_number(win_row.get(metric))
        observations = [parse_number(row.get(metric)) for row in other_rows]
        observations = [value for value in observations if value is not None]
        all_values = [
            value for row in match_rows
            if (value := parse_number(row.get(metric))) is not None
        ]
        if win_value is None or not observations or not all_values:
            continue
        season_min, season_max = min(all_values), max(all_values)
        other_mean = sum(observations) / len(observations)
        chart_data.append({
            "metric": metric,
            "label": LABELS.get(metric, metric),
            "group": summary["group"],
            "selection_percentile_below": float(summary["percentile_below"]),
            "selection_z_score": parse_number(summary.get("z_score")),
            "win_value": win_value,
            "other_matches_n": len(observations),
            "other_matches_mean": other_mean,
            "other_matches_sd": (
                math.sqrt(
                    sum((value - other_mean) ** 2 for value in observations)
                    / (len(observations) - 1)
                ) if len(observations) > 1 else 0.0
            ),
            "season_min": season_min,
            "season_max": season_max,
            "win_radar_score_0_100": scale_to_season_range(
                win_value, season_min, season_max
            ),
            "other_matches_mean_radar_score_0_100": scale_to_season_range(
                other_mean, season_min, season_max
            ),
        })

    if len(chart_data) < 3:
        raise ValueError(f"Fewer than 3 selected metrics have data; got {len(chart_data)}")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_csv(
        OUTPUT / "atletico_madrid_90th_percentile_radar_data.csv",
        chart_data,
        [
            "metric", "label", "group", "selection_percentile_below",
            "selection_z_score", "win_value", "other_matches_n",
            "other_matches_mean", "other_matches_sd", "season_min",
            "season_max", "win_radar_score_0_100",
            "other_matches_mean_radar_score_0_100",
        ],
    )
    result = f"{win_row['home_score']}–{win_row['away_score']}"
    radar_svg(
        "Atlético Madrid vs. Real Madrid: High-Percentile Match Metrics",
        f"Real Madrid {result} Atlético Madrid | {len(chart_data)} match-level metrics "
        f"at or above the {PERCENTILE_THRESHOLD:.0f}th percentile",
        chart_data,
        "win_radar_score_0_100",
        OUTPUT / "atletico_madrid_real_madrid_win_radar.svg",
        "#c0392b",
    )
    radar_svg(
        "Atlético Madrid: Other-Match Averages for the Same Metrics",
        "Mean across all other 2015/16 matches (n=37), including the other Real Madrid fixture",
        chart_data,
        "other_matches_mean_radar_score_0_100",
        OUTPUT / "atletico_madrid_other_matches_average_radar.svg",
        "#2874a6",
    )
    print(
        f"Created two radar charts for {len(chart_data)} metrics; "
        f"other-match means use {len(other_rows)} fixtures. Output: {OUTPUT}"
    )


if __name__ == "__main__":
    main()
