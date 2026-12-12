#!/usr/bin/env python3
"""Shared workflow for a team's 2015/16 win at Real Madrid."""

from __future__ import annotations

import csv
import html
import math
import re
import statistics
import unicodedata
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
PLOTS = ROOT / "data-scraping" / "plots"
EVENTS = ROOT / "data-scraping" / "laliga_2015_16_games"
TEAM_SLUG = "atletico_madrid"
TEAM = "Atlético Madrid"
OUTPUT_PREFIX = f"{TEAM_SLUG}_2015_16"
MATCH_CSV = PLOTS / "playstyle-metrics" / f"{OUTPUT_PREFIX}_metrics.csv"
NETWORK_CSV = (
    PLOTS
    / "passing-networks"
    / OUTPUT_PREFIX
    / f"{OUTPUT_PREFIX}_network_metrics.csv"
)
OUT = Path(__file__).resolve().parent / OUTPUT_PREFIX
WIN_MATCH_ID = ""
OTHER_REAL_MATCH_ID = ""
MIN_BASELINE_N = 15
FIXTURE_RE = re.compile(
    r"^match_(\d+)_(.+?)_(\d+)-(\d+)_(.+)_event_data\.csv$"
)

MATCH_METADATA = {
    "match_id", "season_id", "match_file", "team", "opponent", "venue",
    "home_score", "away_score", "through_ball_attempts_available",
}
NETWORK_METADATA = {
    "match_id", "match_file", "team", "opponent", "result", "cutoff_index",
    "cutoff_minute", "cutoff_period", "team_goals", "opponent_goals",
    "top_in_strength_player", "top_out_strength_player", "top_betweenness_player",
}


def configure(team_slug: str, team_name: str) -> None:
    global TEAM_SLUG, TEAM, OUTPUT_PREFIX, MATCH_CSV, NETWORK_CSV, OUT

    TEAM_SLUG = team_slug
    TEAM = team_name
    OUTPUT_PREFIX = f"{team_slug}_2015_16"
    MATCH_CSV = PLOTS / "playstyle-metrics" / f"{OUTPUT_PREFIX}_metrics.csv"
    NETWORK_CSV = (
        PLOTS
        / "passing-networks"
        / OUTPUT_PREFIX
        / f"{OUTPUT_PREFIX}_network_metrics.csv"
    )
    OUT = Path(__file__).resolve().parent / OUTPUT_PREFIX


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def write_csv(path: Path, rows: list[dict], columns: list[str] | None = None) -> None:
    if columns is None:
        columns = list(rows[0]) if rows else []
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def number(value: str | float | int | None) -> float | None:
    if value is None or value == "" or str(value).strip().casefold() in {
        "na", "nan", "none",
    }:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(char for char in decomposed.encode("ascii", "ignore").decode().casefold()
                   if char.isalnum())


def derive_standings(match_rows: list[dict[str, str]]) -> tuple[dict[str, int], list[dict]]:
    names = {TEAM} | {row["opponent"] for row in match_rows}
    aliases = {normalize(name): name for name in names}
    table: dict[str, dict[str, int]] = defaultdict(
        lambda: {"played": 0, "points": 0, "wins": 0, "draws": 0,
                 "losses": 0, "gf": 0, "ga": 0}
    )
    fixtures = sorted(EVENTS.glob("*_event_data.csv"))
    mapped = 0
    for path in fixtures:
        match = FIXTURE_RE.match(path.name)
        if not match:
            continue
        _, home_slug, home_goals, away_goals, away_slug = match.groups()
        home, away = aliases.get(normalize(home_slug)), aliases.get(normalize(away_slug))
        if home is None or away is None:
            raise ValueError(f"Unable to map fixture team names from {path.name}")
        home_goals, away_goals = int(home_goals), int(away_goals)
        mapped += 1
        for name, scored, conceded in (
            (home, home_goals, away_goals),
            (away, away_goals, home_goals),
        ):
            stats = table[name]
            stats["played"] += 1
            stats["gf"] += scored
            stats["ga"] += conceded
            if scored > conceded:
                stats["points"] += 3
                stats["wins"] += 1
            elif scored == conceded:
                stats["points"] += 1
                stats["draws"] += 1
            else:
                stats["losses"] += 1

    if mapped != 380 or len(table) != 20:
        raise ValueError(f"Expected 380 mapped fixtures and 20 teams; got {mapped} and {len(table)}")
    ordered = sorted(
        table.items(),
        key=lambda item: (
            -item[1]["points"],
            -(item[1]["gf"] - item[1]["ga"]),
            -item[1]["gf"],
            item[0],
        ),
    )
    ranks = {team: index for index, (team, _) in enumerate(ordered, start=1)}
    rows = [
        {"rank": index, "team": name, **stats,
         "goal_difference": stats["gf"] - stats["ga"]}
        for index, (name, stats) in enumerate(ordered, start=1)
    ]
    return ranks, rows


def metric_group(metric: str, level: str) -> str:
    if level == "network":
        return "network"
    name = metric.casefold()
    if "goalkeeper" in name:
        return "goalkeeper"
    if any(token in name for token in (
        "counter", "set_piece", "corner", "free_kick", "throw_in",
    )):
        return "transitions and set pieces"
    if any(token in name for token in (
        "pressure", "recovery", "high_regain", "interception", "tackle",
        "clearance", "defensive", "against",
    )) or name in {"goals_against"}:
        return "pressing and defending"
    if any(token in name for token in (
        "shot", "xg", "key_pass", "shot_assist", "goal_assist", "cross",
        "cutback", "through_ball", "into_box", "final_third", "goal_difference",
        "goals_for",
    )):
        return "chance creation"
    return "build-up"


def merge_matches(
    match_rows: list[dict[str, str]], network_rows: list[dict[str, str]], ranks: dict[str, int]
) -> tuple[list[dict], dict[str, tuple[str, str]]]:
    match_by_id = {row["match_id"]: row for row in match_rows}
    network_by_id = {row["match_id"]: row for row in network_rows}
    if len(match_by_id) != 38 or len(network_by_id) != 38:
        raise ValueError(f"Expected 38 match/network rows; got {len(match_by_id)} and {len(network_by_id)}")
    if set(match_by_id) != set(network_by_id):
        raise ValueError("Match and network CSVs do not contain the same match IDs")

    metrics: dict[str, tuple[str, str]] = {}
    merged = []
    for match_id, match_row in match_by_id.items():
        network_row = network_by_id[match_id]
        row = {
            "match_id": match_id,
            "opponent": match_row["opponent"],
            "venue": match_row["venue"],
            "goals_for": number(match_row.get("goals_for")),
            "goals_against": number(match_row.get("goals_against")),
            "opponent_rank": ranks[match_row["opponent"]],
        }
        for key, value in match_row.items():
            if key in MATCH_METADATA:
                continue
            parsed = number(value)
            if parsed is not None:
                metrics[key] = ("match", metric_group(key, "match"))
                row[key] = parsed
        for key, value in network_row.items():
            if key in NETWORK_METADATA:
                continue
            parsed = number(value)
            if parsed is not None:
                metric_name = f"network_{key}"
                metrics[metric_name] = ("network", "network")
                row[metric_name] = parsed
        merged.append(row)
    return merged, metrics


def median_absolute_deviation(values: list[float], center: float) -> float:
    return statistics.median(abs(value - center) for value in values)


def benjamini_hochberg(rows: list[dict], p_field: str, q_field: str) -> None:
    valid = [(index, row[p_field]) for index, row in enumerate(rows)
             if row.get(p_field) is not None]
    valid.sort(key=lambda item: item[1])
    total = len(valid)
    next_q = 1.0
    for rank in range(total, 0, -1):
        index, p_value = valid[rank - 1]
        next_q = min(next_q, p_value * total / rank)
        rows[index][q_field] = min(1.0, next_q)


def summarize(
    sample: list[dict], win: dict, metrics: dict[str, tuple[str, str]], scope: str
) -> list[dict]:
    output = []
    for metric, (level, group) in metrics.items():
        values = [row[metric] for row in sample if row.get(metric) is not None]
        target = win.get(metric)
        item = {
            "scope": scope, "metric": metric, "level": level, "group": group,
            "baseline_matches": len(sample), "baseline_n": len(values), "status": "ok",
        }
        if target is None:
            item["status"] = "missing_win_value"
        elif len(values) < MIN_BASELINE_N:
            item["status"] = "insufficient_baseline_n"
        if item["status"] != "ok":
            output.append(item)
            continue

        mean = statistics.mean(values)
        median = statistics.median(values)
        sd = statistics.stdev(values) if len(values) > 1 else 0.0
        mad = median_absolute_deviation(values, median)
        lower = sum(value <= target for value in values)
        upper = sum(value >= target for value in values)
        item.update({
            "win_value": target,
            "baseline_mean": mean,
            "baseline_median": median,
            "baseline_sd": sd,
            "baseline_mad": mad,
            "z_score": (target - mean) / sd if sd else None,
            "robust_z": ((target - median) / (1.4826 * mad)
                         if mad else (0.0 if target == median else None)),
            "percentile_below": 100.0 * sum(value < target for value in values) / len(values),
            "baseline_p10": percentile(values, 0.10),
            "baseline_p90": percentile(values, 0.90),
            "empirical_p": min(1.0, 2.0 * (min(lower, upper) + 1) / (len(values) + 1)),
        })
        output.append(item)

    eligible = [row for row in output if row["status"] == "ok"]
    benjamini_hochberg(eligible, "empirical_p", "q_bh_all")
    for level in ("match", "network"):
        benjamini_hochberg(
            [row for row in eligible if row["level"] == level],
            "empirical_p", "q_bh_level",
        )
    for group in {row["group"] for row in eligible}:
        benjamini_hochberg(
            [row for row in eligible if row["group"] == group],
            "empirical_p", "q_bh_group",
        )
    return output


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def solve_linear(matrix: list[list[float]], vector: list[float]) -> list[float] | None:
    augmented = [row[:] + [value] for row, value in zip(matrix, vector)]
    size = len(vector)
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(augmented[row][column]))
        if abs(augmented[pivot][column]) < 1e-12:
            return None
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        divisor = augmented[column][column]
        augmented[column] = [value / divisor for value in augmented[column]]
        for row in range(size):
            if row == column:
                continue
            factor = augmented[row][column]
            augmented[row] = [
                value - factor * pivot_value
                for value, pivot_value in zip(augmented[row], augmented[column])
            ]
    return [augmented[row][-1] for row in range(size)]


def residualized_summaries(
    baseline: list[dict], win: dict, metrics: dict[str, tuple[str, str]]
) -> list[dict]:
    output = []
    for metric, (level, group) in metrics.items():
        pairs = [
            (row, row[metric]) for row in baseline
            if row.get(metric) is not None
        ]
        target = win.get(metric)
        item = {
            "scope": "residualized", "metric": metric, "level": level,
            "group": group, "baseline_matches": len(baseline),
            "baseline_n": len(pairs), "status": "ok",
        }
        if target is None:
            item["status"] = "missing_win_value"
        elif len(pairs) < MIN_BASELINE_N:
            item["status"] = "insufficient_baseline_n"
        if item["status"] != "ok":
            output.append(item)
            continue

        features = [
            [1.0, row["opponent_rank"], 1.0 if row["venue"] == "home" else 0.0]
            for row, _ in pairs
        ]
        xtx = [[sum(x[i] * x[j] for x in features) for j in range(3)] for i in range(3)]
        xty = [sum(x[i] * y for x, (_, y) in zip(features, pairs)) for i in range(3)]
        coefficients = solve_linear(xtx, xty)
        if coefficients is None:
            item["status"] = "singular_model"
            output.append(item)
            continue
        residuals = [
            observed - sum(coef * feature for coef, feature in zip(coefficients, x))
            for x, (_, observed) in zip(features, pairs)
        ]
        win_features = [
            1.0, win["opponent_rank"], 1.0 if win["venue"] == "home" else 0.0,
        ]
        win_residual = target - sum(
            coef * feature for coef, feature in zip(coefficients, win_features)
        )
        item["_win_residual"] = win_residual
        item["_baseline_residuals"] = residuals
        output.append(item)

    for item in output:
        if item.get("status") != "ok":
            continue
        residual_rows = [
            {"value": value} for value in item.pop("_baseline_residuals")
        ]
        metrics_for_one = {"value": (item["level"], item["group"])}
        pseudo_win = {"value": item.pop("_win_residual")}
        details = summarize(residual_rows, pseudo_win, metrics_for_one, "residualized")[0]
        for key in (
            "win_value", "baseline_mean", "baseline_median", "baseline_sd",
            "baseline_mad", "z_score", "robust_z", "percentile_below",
            "baseline_p10", "baseline_p90", "empirical_p",
        ):
            item[key] = details.get(key)

    eligible = [row for row in output if row.get("status") == "ok"]
    benjamini_hochberg(eligible, "empirical_p", "q_bh_all")
    for level in ("match", "network"):
        benjamini_hochberg(
            [row for row in eligible if row["level"] == level],
            "empirical_p", "q_bh_level",
        )
    for group in {row["group"] for row in eligible}:
        benjamini_hochberg(
            [row for row in eligible if row["group"] == group],
            "empirical_p", "q_bh_group",
        )
    return output


def inspect_events(path: Path) -> dict:
    events = read_csv(path)
    goals, cards, substitutions = [], [], []
    for event in events:
        event_type = event.get("type.name", "")
        minute = number(event.get("minute"))
        team = event.get("team.name", "")
        player = event.get("player.name", "")
        if event_type == "Shot" and event.get("shot.outcome.name") == "Goal":
            goals.append({"minute": minute, "team": team, "player": player})
        card = event.get("foul_committed.card.name") or event.get("bad_behaviour.card.name")
        if card and card.strip().casefold() not in {"na", "nan", "none"}:
            cards.append({"minute": minute, "team": team, "player": player, "card": card})
        if event_type == "Substitution":
            substitutions.append({
                "minute": minute, "team": team, "player": player,
                "replacement": event.get("substitution.replacement.name", ""),
                "index": number(event.get("index")),
            })
    return {
        "goals": sorted(goals, key=lambda row: row["minute"] or 0),
        "cards": sorted(cards, key=lambda row: row["minute"] or 0),
        "substitutions": sorted(
            substitutions, key=lambda row: (row["minute"] or 0, row["index"] or 0)
        ),
    }


def fmt(value, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def svg_header(width: int, height: int, title: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        "<style>text{font-family:Arial,sans-serif;fill:#222}.muted{fill:#666}"
        ".axis{stroke:#888;stroke-width:1}.grid{stroke:#ddd;stroke-width:1}"
        ".baseline{fill:#729fcf}.kde{fill:none;stroke:#3465a4;stroke-width:2}"
        ".win{stroke:#cc0000;stroke-width:2}</style>",
        f'<text x="24" y="30" font-size="20" font-weight="bold">{html.escape(title)}</text>',
    ]


def percentile_plot(rows: list[dict], path: Path, title: str) -> None:
    rows = [row for row in rows if row.get("status") == "ok"]
    group_order = [
        "build-up", "chance creation", "pressing and defending",
        "transitions and set pieces", "goalkeeper", "network",
    ]
    grouped = {group: [] for group in group_order}
    for row in rows:
        grouped.setdefault(row["group"], []).append(row)
    for values in grouped.values():
        values.sort(key=lambda row: row["metric"])
    row_height, label_x, chart_x, chart_w = 22, 24, 360, 600
    height = 76 + sum(24 + row_height * len(values) for values in grouped.values() if values)
    svg = svg_header(1060, height, title)
    y = 60
    for group in group_order:
        values = grouped.get(group, [])
        if not values:
            continue
        svg.append(f'<text x="{label_x}" y="{y}" font-size="14" font-weight="bold">{html.escape(group)}</text>')
        y += 24
        band_x, band_w = chart_x + chart_w * 0.10, chart_w * 0.80
        for tick in range(0, 101, 10):
            x = chart_x + chart_w * tick / 100
            svg.append(f'<line class="grid" x1="{x:.1f}" y1="{y-4}" x2="{x:.1f}" y2="{y+row_height*len(values)-4}"/>')
            svg.append(f'<text class="muted" x="{x:.1f}" y="{y-8}" font-size="10" text-anchor="middle">{tick}</text>')
        for row in values:
            center = y + row_height / 2
            svg.append(f'<rect x="{band_x:.1f}" y="{center-5:.1f}" width="{band_w:.1f}" height="10" fill="#ececec"/>')
            svg.append(f'<text x="{label_x}" y="{center+4:.1f}" font-size="11">{html.escape(row["metric"])}</text>')
            x = chart_x + chart_w * row["percentile_below"] / 100
            svg.append(f'<circle cx="{x:.1f}" cy="{center:.1f}" r="4" fill="#3465a4"/>')
            svg.append(f'<text x="{chart_x+chart_w+12}" y="{center+4:.1f}" font-size="11">{row["percentile_below"]:.1f}</text>')
            y += row_height
    svg.append(f'<text x="{chart_x+chart_w/2}" y="{height-12}" font-size="11" text-anchor="middle">Percent of baseline matches below win value</text>')
    svg.append("</svg>")
    path.write_text("\n".join(svg), encoding="utf-8")


def normal_quantile(probability: float) -> float:
    # Acklam's rational approximation to the inverse standard-normal CDF.
    a = [-39.6968302866538, 220.946098424521, -275.928510447189,
         138.357751867269, -30.6647980661472, 2.50662827745924]
    b = [-54.4760987982241, 161.585836858041, -155.698979859887,
         66.8013118877197, -13.2806815528857]
    c = [-0.00778489400243029, -0.322396458041136, -2.40075827716184,
         -2.54973253934373, 4.37466414146497, 2.93816398269878]
    d = [0.00778469570904146, 0.32246712907004, 2.445134137143,
         3.75440866190742]
    low, high = 0.02425, 1 - 0.02425
    if probability < low:
        q = math.sqrt(-2 * math.log(probability))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / (
            ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q)+1
        )
    if probability > high:
        q = math.sqrt(-2 * math.log(1 - probability))
        return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / (
            ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q)+1
        )
    q = probability - 0.5
    r = q * q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (
        (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r)+1
    )


def top_metric_plots(
    rows: list[dict], baseline: list[dict], win: dict, output_dir: Path,
    prefix: str = "top_metric",
) -> None:
    ranked = sorted(
        (row for row in rows if row.get("status") == "ok" and row.get("z_score") is not None),
        key=lambda row: abs(row["z_score"]), reverse=True,
    )[:4]
    if not ranked:
        return
    width, panel_w, panel_h = 980, 470, 340
    height = 56 + math.ceil(len(ranked) / 2) * panel_h
    hist_svg = svg_header(width, height, "Most unusual metrics: baseline distributions")
    qq_svg = svg_header(width, height, "Normal Q-Q plots of baseline values")
    for index, result in enumerate(ranked):
        col, row_index = index % 2, index // 2
        x0, y0 = 20 + col * panel_w, 52 + row_index * panel_h
        values = sorted(
            row[result["metric"]] for row in baseline
            if row.get(result["metric"]) is not None
        )
        left, top, plot_w, plot_h = x0 + 54, y0 + 50, 365, 215
        low, high = min(values), max(values)
        span = high - low or max(abs(low), 1.0) * 0.1
        low, high = low - span * 0.12, high + span * 0.12
        bins = max(4, min(12, round(math.sqrt(len(values)))))
        bin_width = (high - low) / bins
        counts = [0] * bins
        for value in values:
            counts[min(bins - 1, max(0, int((value - low) / bin_width)))] += 1
        max_count = max(counts) or 1
        hist_svg.append(f'<text x="{x0+8}" y="{y0+20}" font-size="13" font-weight="bold">{html.escape(result["metric"])}</text>')
        hist_svg.append(f'<text x="{x0+8}" y="{y0+38}" font-size="10" class="muted">n={len(values)}; win={result["win_value"]:.3f}</text>')
        hist_svg.append(f'<line class="axis" x1="{left}" y1="{top+plot_h}" x2="{left+plot_w}" y2="{top+plot_h}"/>')
        hist_svg.append(f'<line class="axis" x1="{left}" y1="{top}" x2="{left}" y2="{top+plot_h}"/>')
        for bin_index, count in enumerate(counts):
            bar_h = plot_h * count / max_count
            bar_x = left + plot_w * bin_index / bins
            hist_svg.append(f'<rect class="baseline" x="{bar_x:.1f}" y="{top+plot_h-bar_h:.1f}" width="{plot_w/bins-2:.1f}" height="{bar_h:.1f}"/>')
        sd = statistics.stdev(values) if len(values) > 1 else 0.0
        bandwidth = 1.06 * sd * len(values) ** (-0.2) if sd else span / 10
        kde_points = []
        for step in range(81):
            value = low + (high - low) * step / 80
            density = sum(
                math.exp(-0.5 * ((value - observation) / bandwidth) ** 2)
                for observation in values
            ) / (len(values) * bandwidth * math.sqrt(2 * math.pi))
            estimated_count = density * len(values) * bin_width
            py = top + plot_h - plot_h * estimated_count / max_count
            px = left + plot_w * step / 80
            kde_points.append(f"{px:.1f},{py:.1f}")
        hist_svg.append(f'<polyline class="kde" points="{" ".join(kde_points)}"/>')
        win_x = left + plot_w * (result["win_value"] - low) / (high - low)
        hist_svg.append(f'<line class="win" x1="{win_x:.1f}" y1="{top}" x2="{win_x:.1f}" y2="{top+plot_h}"/>')
        hist_svg.append(f'<text x="{left}" y="{top+plot_h+18}" font-size="10">{low:.2f}</text>')
        hist_svg.append(f'<text x="{left+plot_w}" y="{top+plot_h+18}" font-size="10" text-anchor="end">{high:.2f}</text>')
        hist_svg.append(f'<text x="{left+plot_w-3}" y="{top+13}" font-size="10" fill="#a00" text-anchor="end">red = win</text>')

        qq_svg.append(f'<text x="{x0+8}" y="{y0+20}" font-size="13" font-weight="bold">{html.escape(result["metric"])}</text>')
        qq_svg.append(f'<text x="{x0+8}" y="{y0+38}" font-size="10" class="muted">baseline n={len(values)}</text>')
        qleft, qtop, qw, qh = x0 + 54, y0 + 50, 365, 215
        if sd == 0:
            sd_for_qq = 1e-12
        else:
            sd_for_qq = sd
        theoretical = [
            statistics.mean(values) + sd_for_qq * normal_quantile((i + 0.5) / len(values))
            for i in range(len(values))
        ]
        qmin, qmax = min(theoretical[0], values[0]), max(theoretical[-1], values[-1])
        qspan = qmax - qmin or 1.0
        qq_svg.append(f'<line class="axis" x1="{qleft}" y1="{qtop+qh}" x2="{qleft+qw}" y2="{qtop+qh}"/>')
        qq_svg.append(f'<line class="axis" x1="{qleft}" y1="{qtop}" x2="{qleft}" y2="{qtop+qh}"/>')
        qq_svg.append(f'<line x1="{qleft}" y1="{qtop+qh}" x2="{qleft+qw}" y2="{qtop}" stroke="#777" stroke-dasharray="4 4"/>')
        for expected, observed in zip(theoretical, values):
            px = qleft + qw * (expected - qmin) / qspan
            py = qtop + qh - qh * (observed - qmin) / qspan
            qq_svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.5" fill="#3465a4"/>')
    hist_svg.append("</svg>")
    qq_svg.append("</svg>")
    (output_dir / f"{prefix}_distributions.svg").write_text("\n".join(hist_svg), encoding="utf-8")
    (output_dir / f"{prefix}_qq.svg").write_text("\n".join(qq_svg), encoding="utf-8")


def format_event_list(rows: list[dict], kind: str) -> str:
    if not rows:
        return "none recorded"
    if kind == "goals":
        return "; ".join(
            f"{row['minute']:g}' {row['player']} ({row['team']})"
            for row in rows if row["minute"] is not None
        )
    if kind == "cards":
        return "; ".join(
            f"{row['minute']:g}' {row['team']}: {row['player']} — {row['card']}"
            for row in rows if row["minute"] is not None
        )
    return "; ".join(
        f"{row['minute']:g}' {row['team']}: {row['player']} off, "
        f"{row['replacement']} on"
        for row in rows if row["minute"] is not None
    )


def write_report(
    rows: list[dict], robustness: list[dict], match_row: dict[str, str],
    network_row: dict[str, str], event_context: dict, standings: list[dict],
    baseline_matches: int, out_path: Path,
) -> None:
    rank_lookup = {row["team"]: row["rank"] for row in standings}
    valid = [row for row in rows if row.get("status") == "ok"]
    by_group = defaultdict(list)
    for row in valid:
        by_group[row["group"]].append(row)
    extreme = [
        row for row in valid
        if row["win_value"] < row["baseline_p10"]
        or row["win_value"] > row["baseline_p90"]
    ]
    if match_row["venue"] == "home":
        home_team, away_team = TEAM, "Real Madrid"
    else:
        home_team, away_team = "Real Madrid", TEAM
    own_goal_events = [
        row for row in event_context["goals"]
        if row["team"] == TEAM and row["minute"] is not None
    ]
    goal_after_cutoff = any(
        row["minute"] > float(network_row["cutoff_minute"])
        for row in own_goal_events
    )
    goal_window_note = (
        "The team's goal occurred after this cutoff; "
        if goal_after_cutoff
        else "The team's goal did not occur after this cutoff; "
    )
    lines = [
        f"{TEAM} 2015/16: win vs. Real Madrid compared with season baseline",
        "=" * 70,
        "",
        "MATCH CONTEXT",
        f"Result: {home_team} {match_row['home_score']}–"
        f"{match_row['away_score']} {away_team} ({match_row['venue']})",
        f"Match ID: {match_row['match_id']}",
        f"Opponent final league position: {rank_lookup['Real Madrid']} of 20",
        f"Non-penalty xG: {TEAM} {match_row.get('npxg_for', '')}; "
        f"Real Madrid {match_row.get('npxg_against', '')}",
        f"Shots: {TEAM} {match_row.get('shots_for', '')}; "
        f"Real Madrid {match_row.get('shots_against', '')}",
        f"Goals: {format_event_list(event_context['goals'], 'goals')}",
        f"Cards: {format_event_list(event_context['cards'], 'cards')}",
        f"Substitutions: {format_event_list(event_context['substitutions'], 'subs')}",
        "",
        "NETWORK OBSERVATION WINDOW",
        f"The passing-network row ends immediately before the first substitution "
        f"(event index {network_row['cutoff_index']}, minute {network_row['cutoff_minute']}).",
        "This is a pre-substitution snapshot, not a full-match network. "
        f"{goal_window_note}full-match playstyle statistics and network "
        "statistics therefore have different observation windows.",
        "",
        "METHOD",
        f"The {baseline_matches}-match baseline excludes both Real Madrid fixtures: "
        "the target win and the other meeting. Metrics are joined on match_id; blank/non-numeric "
        "values remain missing. Metrics require at least 15 valid baseline values.",
        "Percentile is the share of baseline matches strictly below the win value. "
        "Empirical two-sided p uses the workflow's finite-sample formula; ties are "
        "included in both tails. BH q-values are provided across all metrics, "
        "within match/network levels, and within metric groups.",
        "Season opponent ranks were reconstructed from all 380 fixture filenames "
        "using points, goal difference, and goals scored as the ranking tiebreakers.",
        "",
        f"Eligible metrics: {len(valid)}; beyond the 10th/90th percentile: "
        f"{len(extreme)} ({100*len(extreme)/len(valid):.1f}%). "
        f"Metrics with all-metric BH q < 0.10: "
        f"{sum(row.get('q_bh_all', 1) < 0.10 for row in valid)}.",
        f"The empirical p-values have limited resolution with {baseline_matches} "
        "baseline matches; "
        "FDR results are exploratory, and correlated metrics should be interpreted "
        "as grouped evidence rather than independent findings.",
        "",
        "GROUP SUMMARY",
    ]
    for group in (
        "build-up", "chance creation", "pressing and defending",
        "transitions and set pieces", "goalkeeper", "network",
    ):
        group_rows = by_group.get(group, [])
        if not group_rows:
            continue
        outliers = sum(
            row["win_value"] < row["baseline_p10"]
            or row["win_value"] > row["baseline_p90"]
            for row in group_rows
        )
        lines.append(
            f"- {group}: {outliers}/{len(group_rows)} metrics outside the "
            "10th–90th percentile band."
        )
    lines.extend(["", "LARGEST STANDARDIZED DIFFERENCES (|z|)", ""])
    for item in sorted(
        (row for row in valid if row.get("z_score") is not None),
        key=lambda row: abs(row["z_score"]), reverse=True,
    )[:12]:
        direction = "above" if item["z_score"] > 0 else "below"
        lines.append(
            f"- {item['metric']} ({item['group']}): win {item['win_value']:.4g}; "
            f"baseline mean {item['baseline_mean']:.4g}, median "
            f"{item['baseline_median']:.4g}; z={item['z_score']:.2f}, "
            f"robust z={fmt(item.get('robust_z'), 2)}, percentile "
            f"{item['percentile_below']:.1f}, p={item['empirical_p']:.3f}, "
            f"q(all)={fmt(item.get('q_bh_all'), 3)} ({direction})."
        )
    lines.extend(["", "ROBUSTNESS CHECKS"])
    for scope in (
        "same_venue", "top_half_opponents", "top_four_opponents", "residualized",
    ):
        subset = [row for row in robustness if row["scope"] == scope]
        scope_n = subset[0]["baseline_matches"] if subset else 0
        evaluated = sum(row.get("status") == "ok" for row in subset)
        if scope == "top_four_opponents":
            lines.append(
                f"- {scope}: {scope_n} baseline matches; "
                f"{evaluated} metrics meet n≥{MIN_BASELINE_N}. The top-four "
                "comparison is too small for the workflow's inferential threshold."
            )
        else:
            lines.append(
                f"- {scope}: {scope_n} baseline matches; "
                f"{evaluated}/{len(subset)} metrics evaluable."
            )
    lines.extend([
        "- Same-venue and top-half results are in the robustness CSV. "
        "Residual checks fit metric ~ opponent final rank + home on the baseline, "
        "then compare the win residual with baseline residuals.",
        "- Pre-first-goal playstyle metrics were not available in the existing "
        "match-level table; this analysis did not recompute the full metric set "
        "from event data.",
        "",
        "LIMITATIONS",
        "This is a descriptive comparison of one match, not a causal explanation "
        "of the win. Full-match metrics may reflect game state after the goal; "
        "network metrics stop before the first substitution. "
        "Opponent rank uses final-season standing, not pre-match strength.",
    ])
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(team_slug: str = "atletico_madrid", team_name: str = "Atlético Madrid") -> None:
    global WIN_MATCH_ID, OTHER_REAL_MATCH_ID

    configure(team_slug, team_name)
    match_rows = read_csv(MATCH_CSV)
    network_rows = read_csv(NETWORK_CSV)
    ranks, standings = derive_standings(match_rows)
    merged, metrics = merge_matches(match_rows, network_rows, ranks)
    win_matches = [
        row for row in match_rows
        if row["opponent"] == "Real Madrid"
        and number(row["goals_for"]) is not None
        and number(row["goals_for"]) > number(row["goals_against"])
    ]
    if len(win_matches) != 1:
        raise ValueError(f"Expected one Real Madrid win; got {win_matches}")
    WIN_MATCH_ID = win_matches[0]["match_id"]
    other_real_matches = [
        row for row in match_rows
        if row["opponent"] == "Real Madrid" and row["match_id"] != WIN_MATCH_ID
    ]
    if len(other_real_matches) != 1:
        raise ValueError(f"Expected one other Real Madrid fixture; got {other_real_matches}")
    OTHER_REAL_MATCH_ID = other_real_matches[0]["match_id"]
    win = next(row for row in merged if row["match_id"] == WIN_MATCH_ID)
    baseline = [
        row for row in merged
        if row["match_id"] not in {WIN_MATCH_ID, OTHER_REAL_MATCH_ID}
    ]
    if len(baseline) != 36:
        raise ValueError(f"Expected 36 baseline matches, got {len(baseline)}")

    overall = summarize(baseline, win, metrics, "overall")
    same_venue = [
        row for row in baseline if row["venue"] == win["venue"]
    ]
    top_half = [
        row for row in baseline if row["opponent_rank"] <= 10
    ]
    top_four = [
        row for row in baseline if row["opponent_rank"] <= 4
    ]
    residuals = residualized_summaries(baseline, win, metrics)
    robustness = (
        summarize(same_venue, win, metrics, "same_venue")
        + summarize(top_half, win, metrics, "top_half_opponents")
        + summarize(top_four, win, metrics, "top_four_opponents")
        + residuals
    )

    OUT.mkdir(parents=True, exist_ok=True)
    metric_columns = [
        "scope", "metric", "level", "group", "status", "baseline_n",
        "baseline_matches",
        "win_value", "baseline_mean", "baseline_median", "baseline_sd",
        "baseline_mad", "baseline_p10", "baseline_p90", "z_score", "robust_z",
        "percentile_below", "empirical_p", "q_bh_all", "q_bh_level", "q_bh_group",
    ]
    write_csv(OUT / f"{OUTPUT_PREFIX}_win_vs_real_madrid_metrics.csv",
              overall, metric_columns)
    write_csv(OUT / f"{OUTPUT_PREFIX}_win_vs_real_madrid_robustness.csv",
              robustness, metric_columns)
    write_csv(OUT / f"{OUTPUT_PREFIX}_opponent_standings.csv", standings)

    match_row = next(row for row in match_rows if row["match_id"] == WIN_MATCH_ID)
    network_row = next(row for row in network_rows if row["match_id"] == WIN_MATCH_ID)
    event_context = inspect_events(EVENTS / match_row["match_file"])
    write_report(
        overall, robustness, match_row, network_row, event_context, standings,
        len(baseline), OUT / f"{OUTPUT_PREFIX}_win_vs_real_madrid_report.txt",
    )
    percentile_plot(
        overall, OUT / f"{OUTPUT_PREFIX}_metric_percentiles.svg",
        f"{TEAM} vs. Real Madrid: win percentiles (all metrics)",
    )
    percentile_plot(
        [row for row in overall if row["level"] == "network"],
        OUT / f"{OUTPUT_PREFIX}_network_percentiles.svg",
        f"{TEAM} vs. Real Madrid: passing-network percentiles",
    )
    top_metric_plots(overall, baseline, win, OUT)
    top_metric_plots(
        [row for row in overall if row["level"] == "network"],
        baseline, win, OUT, prefix="network_metric",
    )
    print(
        f"Analyzed {len(overall)} metric candidates; "
        f"{sum(row['status'] == 'ok' for row in overall)} eligible. "
        f"Baseline n={len(baseline)}; outputs: {OUT}"
    )


if __name__ == "__main__":
    main()
