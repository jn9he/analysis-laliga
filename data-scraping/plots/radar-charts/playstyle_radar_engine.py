#!/usr/bin/env python3
"""Shared renderer for team-specific 2015/16 playstyle radar charts."""

from __future__ import annotations

import csv
import html
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
PLOTS = ROOT / "data-scraping" / "plots"
PERCENTILE_THRESHOLD = 90.0
LABELS = {
    "actions_per_possession": "Actions per possession",
    "carries_per_possession": "Carries per possession",
    "clearances": "Clearances",
    "counter_attack_shots_against": "Counter-attack shots against",
    "dribbles": "Dribbles",
    "goal_assists": "Goal assists",
    "goalkeeper_actions": "Goalkeeper actions",
    "goalkeeper_long_pass_rate_pct": "Goalkeeper long-pass rate (%)",
    "goalkeeper_pass_length_avg": "Goalkeeper average pass length",
    "goalkeeper_passes": "Goalkeeper passes",
    "open_play_shots_against": "Open-play shots against",
    "pass_completion_pct": "Pass completion (%)",
    "passes_against": "Passes against",
    "pressures": "Pressures",
    "shots_against": "Shots against",
    "successful_dribbles": "Successful dribbles",
    "switches": "Pass switches",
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


def display_label(metric: str) -> str:
    return LABELS.get(metric, metric.replace("_", " ").capitalize())


def scale_to_season_range(value: float, minimum: float, maximum: float) -> float:
    if maximum == minimum:
        return 50.0
    return 100 * (value - minimum) / (maximum - minimum)


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def radar_svg(
    title: str,
    subtitle: str,
    rows: list[dict],
    value_key: str,
    output_path: Path,
    color: str,
) -> None:
    width, height = 1400, 1120
    center_x, center_y, radius = 700, 550, 300
    count = len(rows)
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
        grid_points = [point(index, level) for index in range(count)]
        polygon = " ".join(f"{x:.1f},{y:.1f}" for x, y in grid_points)
        svg.append(f'<polygon class="grid" points="{polygon}"/>')
        svg.append(
            f'<text x="{center_x+6}" y="{center_y-radius*level/100-4:.1f}" '
            f'font-size="10" class="muted">{level}</text>'
        )

    for index in range(count):
        x, y = point(index, 100)
        svg.append(
            f'<line class="axis" x1="{center_x}" y1="{center_y}" '
            f'x2="{x:.1f}" y2="{y:.1f}"/>'
        )

    values = [max(0.0, min(100.0, row[value_key])) for row in rows]
    plotted_points = [point(index, value) for index, value in enumerate(values)]
    polygon = " ".join(f"{x:.1f},{y:.1f}" for x, y in plotted_points)
    svg.append(
        f'<polygon points="{polygon}" fill="{color}" fill-opacity="0.22" '
        f'stroke="{color}" stroke-width="3"/>'
    )
    for x, y in plotted_points:
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{color}"/>')

    for index, row in enumerate(rows):
        angle = -math.pi / 2 + 2 * math.pi * index / count
        label_radius = radius + 80
        x = center_x + label_radius * math.cos(angle)
        y = center_y + label_radius * math.sin(angle)
        cosine = math.cos(angle)
        anchor = "middle" if abs(cosine) < 0.18 else ("start" if cosine > 0 else "end")
        label = html.escape(row["label"])
        svg.append(
            f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" '
            f'font-size="14" font-weight="bold">{label}</text>'
        )

    svg.extend([
        f'<text x="{center_x}" y="1080" text-anchor="middle" font-size="13" '
        'class="muted">Each axis is scaled 0-100 using that metric\'s available '
        "season min and max; raw values and per-metric sample sizes are in the CSV.</text>",
        "</svg>",
    ])
    output_path.write_text("\n".join(svg), encoding="utf-8")


def generate_team_radars(
    team_slug: str,
    team_name: str,
    output_dir: Path,
) -> None:
    season_id = f"{team_slug}_2015_16"
    analysis_csv = (
        PLOTS
        / "playstyle-analysis"
        / season_id
        / f"{season_id}_win_vs_real_madrid_metrics.csv"
    )
    match_csv = PLOTS / "playstyle-metrics" / f"{season_id}_metrics.csv"
    analysis_rows = read_csv(analysis_csv)
    match_rows = read_csv(match_csv)
    if len(match_rows) != 38:
        raise ValueError(f"Expected 38 matches for {team_name}; got {len(match_rows)}")

    wins = [
        row for row in match_rows
        if row.get("opponent") == "Real Madrid"
        and (goals_for := parse_number(row.get("goals_for"))) is not None
        and (goals_against := parse_number(row.get("goals_against"))) is not None
        and goals_for > goals_against
    ]
    if len(wins) != 1:
        raise ValueError(f"Expected one win against Real Madrid for {team_name}; got {len(wins)}")
    win = wins[0]

    selected = sorted(
        (
            row for row in analysis_rows
            if row.get("scope") == "overall"
            and row.get("level") == "match"
            and row.get("status") == "ok"
            and (percentile := parse_number(row.get("percentile_below"))) is not None
            and percentile >= PERCENTILE_THRESHOLD
        ),
        key=lambda row: row["metric"],
    )
    if not selected:
        raise ValueError(f"No qualifying match-level metrics found for {team_name}")

    chart_rows = []
    for summary in selected:
        metric = summary["metric"]
        win_value = parse_number(win.get(metric))
        observations = [
            value for row in match_rows
            if (value := parse_number(row.get(metric))) is not None
        ]
        if win_value is None or not observations:
            raise ValueError(
                f"Missing required win or season data for {metric} in {team_name}; "
                f"win value={win_value}, season n={len(observations)}"
            )
        season_mean = sum(observations) / len(observations)
        season_sd = math.sqrt(
            sum((value - season_mean) ** 2 for value in observations)
            / (len(observations) - 1)
        )
        season_min, season_max = min(observations), max(observations)
        chart_rows.append({
            "metric": metric,
            "label": display_label(metric),
            "group": summary["group"],
            "selection_percentile_below": parse_number(summary["percentile_below"]),
            "selection_z_score": parse_number(summary.get("z_score")),
            "win_value": win_value,
            "season_matches_n": len(observations),
            "season_mean": season_mean,
            "season_sd": season_sd,
            "season_min": season_min,
            "season_max": season_max,
            "win_radar_score_0_100": scale_to_season_range(
                win_value, season_min, season_max
            ),
            "season_mean_radar_score_0_100": scale_to_season_range(
                season_mean, season_min, season_max
            ),
        })

    if len(chart_rows) < 3:
        raise ValueError(f"Fewer than 3 selected metrics have data for {team_name}")
    output_dir.mkdir(parents=True, exist_ok=True)
    prefix = f"{season_id}_real_madrid"
    write_csv(
        output_dir / f"{prefix}_90th_percentile_radar_data.csv",
        chart_rows,
        [
            "metric", "label", "group", "selection_percentile_below",
            "selection_z_score", "win_value", "season_matches_n", "season_mean",
            "season_sd", "season_min", "season_max", "win_radar_score_0_100",
            "season_mean_radar_score_0_100",
        ],
    )

    if win["venue"] == "home":
        home_team, away_team = team_name, "Real Madrid"
    else:
        home_team, away_team = "Real Madrid", team_name
    score = f"{win['home_score']}–{win['away_score']}"
    radar_svg(
        f"{team_name} vs. Real Madrid: 90th-Percentile Metrics in the Win",
        f"{home_team} {score} {away_team} | {len(chart_rows)} match-level metrics "
        "at or above the 90th percentile",
        chart_rows,
        "win_radar_score_0_100",
        output_dir / f"{prefix}_win_radar.svg",
        "#c0392b",
    )
    radar_svg(
        f"{team_name}: Season Averages for the Same Metrics",
        "Mean across available 2015/16 match values, including the Real Madrid win; "
        "see CSV for per-metric n",
        chart_rows,
        "season_mean_radar_score_0_100",
        output_dir / f"{prefix}_season_average_radar.svg",
        "#2874a6",
    )
    print(
        f"{team_name}: generated 2 radar charts for {len(chart_rows)} metrics "
        f"from match {win['match_id']} in {output_dir}"
    )
