#!/usr/bin/env python3
"""Compare network metrics in each 2015/16 Real Madrid win with season means."""

from __future__ import annotations

import csv
import heapq
import math
from collections import defaultdict, deque
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
PASSING_NETWORKS = ROOT / "data-scraping" / "plots" / "passing-networks"
OUTPUT = Path(__file__).resolve().parent
TEAMS = (
    ("villarreal", "Villarreal"),
    ("atletico_madrid", "Atlético Madrid"),
    ("sevilla", "Sevilla"),
)
METRIC_NOTES = {
    "mean_passes_sent_per_player": "Mean player passes_sent (weighted out-degree).",
    "mean_eigenvector_centrality": (
        "Mean L2-normalized directed weighted eigenvector centrality; incoming "
        "pass weights define importance."
    ),
    "mean_directed_closeness": (
        "Mean directed WF closeness using unweighted pass links and shortest "
        "path hops."
    ),
    "mean_weighted_betweenness": (
        "Mean normalized directed Brandes betweenness; edge distance is "
        "1 / successful pass count."
    ),
    "mean_undirected_clustering": (
        "Mean local clustering coefficient on the simple undirected projection."
    ),
    "undirected_triangle_count": (
        "Count of unique triangles in the simple undirected projection."
    ),
    "wiener_index": (
        "Sum of unweighted shortest-path hop distances over unordered pairs "
        "in the undirected projection."
    ),
    "fiedler_value": (
        "Second-smallest eigenvalue of the simple unweighted graph Laplacian; "
        "algebraic-connectivity/resilience proxy."
    ),
    "directed_global_efficiency": (
        "Mean inverse weighted shortest-path distance over ordered node pairs; "
        "edge distance is 1 / pass count."
    ),
}
METRIC_ORDER = tuple(METRIC_NOTES)
METRIC_LABELS = {
    "mean_passes_sent_per_player": "Mean passes sent per player",
    "mean_eigenvector_centrality": "Mean eigenvector centrality",
    "mean_directed_closeness": "Mean directed closeness",
    "mean_weighted_betweenness": "Mean weighted betweenness centrality",
    "mean_undirected_clustering": "Mean undirected clustering coefficient",
    "undirected_triangle_count": "Undirected triangle count",
    "wiener_index": "Wiener index",
    "fiedler_value": "Fiedler value (algebraic connectivity)",
    "directed_global_efficiency": "Directed global efficiency",
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def number(value: str | int | float | None) -> float | None:
    if value is None or value == "" or str(value).strip().casefold() in {
        "na", "nan", "none",
    }:
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def required_int(row: dict[str, str], column: str) -> int:
    value = number(row.get(column))
    if value is None or not value.is_integer():
        raise ValueError(f"Missing or invalid integer {column!r}: {row.get(column)!r}")
    return int(value)


def load_team_graphs(path: Path, team_name: str) -> dict[str, dict]:
    graphs: dict[str, dict] = {}
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None:
            raise ValueError(f"Graph CSV has no header: {path}")
        required = {
            "record_type", "match_id", "team", "opponent", "cutoff_minute",
            "successful_passes", "node_id", "node_name", "passes_sent", "passes_received",
            "source_id", "target_id", "pass_count",
        }
        missing = required.difference(reader.fieldnames)
        if missing:
            raise ValueError(f"Graph CSV missing columns: {', '.join(sorted(missing))}")

        for row in reader:
            if row["team"] != team_name:
                continue
            match_id = row["match_id"]
            graph = graphs.setdefault(
                match_id,
                {
                    "metadata": {
                        "opponent": row["opponent"],
                        "cutoff_minute": required_int(row, "cutoff_minute"),
                        "successful_passes": required_int(row, "successful_passes"),
                    },
                    "nodes": {},
                    "edges": {},
                },
            )
            for key, value in graph["metadata"].items():
                actual = required_int(row, key) if key != "opponent" else row[key]
                if actual != value:
                    raise ValueError(f"Inconsistent {key} metadata in match {match_id}")

            if row["record_type"] == "node":
                node = row["node_id"]
                if not node or node in graph["nodes"]:
                    raise ValueError(f"Missing or duplicate node {node!r} in match {match_id}")
                graph["nodes"][node] = {
                    "name": row["node_name"],
                    "passes_sent": required_int(row, "passes_sent"),
                    "passes_received": required_int(row, "passes_received"),
                }
            elif row["record_type"] == "edge":
                edge = (row["source_id"], row["target_id"])
                if not all(edge) or edge in graph["edges"]:
                    raise ValueError(f"Missing or duplicate edge {edge!r} in match {match_id}")
                weight = required_int(row, "pass_count")
                if weight <= 0:
                    raise ValueError(f"Non-positive edge weight in match {match_id}")
                graph["edges"][edge] = weight
            else:
                raise ValueError(f"Unexpected record type {row['record_type']!r}")

    for match_id, graph in graphs.items():
        nodes = graph["nodes"]
        edges = graph["edges"]
        if not nodes:
            raise ValueError(f"No team nodes in match {match_id}")
        if sum(edges.values()) != graph["metadata"]["successful_passes"]:
            raise ValueError(f"Edge weights do not match successful passes in {match_id}")
        sent: defaultdict[str, int] = defaultdict(int)
        received: defaultdict[str, int] = defaultdict(int)
        for (source, target), weight in edges.items():
            if source not in nodes or target not in nodes or source == target:
                raise ValueError(f"Invalid edge endpoint in match {match_id}: {(source, target)}")
            sent[source] += weight
            received[target] += weight
        for node, attributes in nodes.items():
            if (sent[node] != attributes["passes_sent"]
                    or received[node] != attributes["passes_received"]):
                raise ValueError(f"Node pass totals disagree with edges in match {match_id}")
    return graphs


def directed_distances(
    source: str, nodes: list[str], edges: dict[tuple[str, str], int],
    weighted: bool,
) -> dict[str, float]:
    adjacency: dict[str, list[tuple[str, float]]] = {node: [] for node in nodes}
    for (start, end), weight in edges.items():
        adjacency[start].append((end, 1.0 / weight if weighted else 1.0))
    distances = {node: math.inf for node in nodes}
    distances[source] = 0.0
    queue = [(0.0, source)]
    while queue:
        distance, node = heapq.heappop(queue)
        if distance > distances[node] + 1e-12:
            continue
        for neighbor, length in adjacency[node]:
            candidate = distance + length
            if candidate < distances[neighbor] - 1e-12:
                distances[neighbor] = candidate
                heapq.heappush(queue, (candidate, neighbor))
    return distances


def mean_closeness(nodes: list[str], edges: dict[tuple[str, str], int]) -> float:
    size = len(nodes)
    values = []
    for source in nodes:
        reached = [
            distance for node, distance in directed_distances(source, nodes, edges, False).items()
            if node != source and math.isfinite(distance)
        ]
        if not reached:
            values.append(0.0)
        else:
            reachable = len(reached)
            values.append(
                (reachable / (size - 1)) * (reachable / sum(reached))
                if size > 1 else 0.0
            )
    return sum(values) / size if size else 0.0


def mean_weighted_betweenness(
    nodes: list[str], edges: dict[tuple[str, str], int]
) -> float:
    adjacency: dict[str, list[tuple[str, float]]] = {node: [] for node in nodes}
    for (source, target), count in edges.items():
        adjacency[source].append((target, 1.0 / count))
    centrality = {node: 0.0 for node in nodes}

    for source in nodes:
        predecessors: dict[str, list[str]] = {node: [] for node in nodes}
        paths = {node: 0.0 for node in nodes}
        distances = {node: math.inf for node in nodes}
        paths[source] = 1.0
        distances[source] = 0.0
        queue = [(0.0, source)]
        stack = []
        while queue:
            distance, current = heapq.heappop(queue)
            if distance > distances[current] + 1e-12:
                continue
            stack.append(current)
            for neighbor, length in adjacency[current]:
                candidate = distance + length
                if candidate < distances[neighbor] - 1e-12:
                    distances[neighbor] = candidate
                    heapq.heappush(queue, (candidate, neighbor))
                    paths[neighbor] = paths[current]
                    predecessors[neighbor] = [current]
                elif math.isclose(candidate, distances[neighbor], rel_tol=1e-12, abs_tol=1e-12):
                    paths[neighbor] += paths[current]
                    predecessors[neighbor].append(current)

        dependency = {node: 0.0 for node in nodes}
        while stack:
            target = stack.pop()
            if paths[target]:
                for predecessor in predecessors[target]:
                    dependency[predecessor] += (
                        paths[predecessor] / paths[target] * (1 + dependency[target])
                    )
            if target != source:
                centrality[target] += dependency[target]

    size = len(nodes)
    if size > 2:
        normalization = (size - 1) * (size - 2)
        centrality = {node: value / normalization for node, value in centrality.items()}
    return sum(centrality.values()) / size if size else 0.0


def mean_eigenvector_centrality(
    nodes: list[str], edges: dict[tuple[str, str], int]
) -> float:
    if not nodes:
        return 0.0
    vector = {node: 1 / math.sqrt(len(nodes)) for node in nodes}
    for _ in range(10_000):
        updated = {
            node: vector[node] + sum(
                weight * vector[source]
                for (source, target), weight in edges.items()
                if target == node
            )
            for node in nodes
        }
        norm = math.sqrt(sum(value * value for value in updated.values()))
        if norm == 0:
            return 0.0
        updated = {node: value / norm for node, value in updated.items()}
        delta = max(abs(updated[node] - vector[node]) for node in nodes)
        vector = updated
        if delta < 1e-12:
            return sum(vector.values()) / len(nodes)
    raise ArithmeticError("Eigenvector centrality iteration did not converge")


def undirected_projection(
    nodes: list[str], edges: dict[tuple[str, str], int]
) -> dict[str, set[str]]:
    adjacency = {node: set() for node in nodes}
    for left, right in edges:
        adjacency[left].add(right)
        adjacency[right].add(left)
    return adjacency


def clustering_and_triangles(adjacency: dict[str, set[str]]) -> tuple[float, int]:
    coefficients = []
    triangle_count = 0
    for node, neighbors in adjacency.items():
        ordered = sorted(neighbors)
        degree = len(ordered)
        triangles = sum(
            right in adjacency[left]
            for index, left in enumerate(ordered)
            for right in ordered[index + 1:]
        )
        triangle_count += triangles
        possible = degree * (degree - 1) / 2
        coefficients.append(triangles / possible if possible else 0.0)
    return (
        sum(coefficients) / len(coefficients) if coefficients else 0.0,
        triangle_count // 3,
    )


def undirected_distances(
    start: str, adjacency: dict[str, set[str]]
) -> dict[str, int]:
    distances = {start: 0}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        for neighbor in adjacency[node]:
            if neighbor not in distances:
                distances[neighbor] = distances[node] + 1
                queue.append(neighbor)
    return distances


def wiener_index(adjacency: dict[str, set[str]]) -> int | None:
    nodes = sorted(adjacency)
    total = 0
    for index, node in enumerate(nodes):
        distances = undirected_distances(node, adjacency)
        later = nodes[index + 1:]
        if any(other not in distances for other in later):
            return None
        total += sum(distances[other] for other in later)
    return total


def fiedler_value(adjacency: dict[str, set[str]]) -> float:
    nodes = sorted(adjacency)
    size = len(nodes)
    if size < 2:
        return 0.0
    matrix = [[0.0] * size for _ in range(size)]
    index = {node: i for i, node in enumerate(nodes)}
    for node, neighbors in adjacency.items():
        i = index[node]
        matrix[i][i] = float(len(neighbors))
        for neighbor in neighbors:
            matrix[i][index[neighbor]] = -1.0

    for _ in range(100 * size * size):
        p, q = max(
            ((i, j) for i in range(size) for j in range(i + 1, size)),
            key=lambda pair: abs(matrix[pair[0]][pair[1]]),
        )
        off_diagonal = matrix[p][q]
        if abs(off_diagonal) < 1e-12:
            break
        tau = (matrix[q][q] - matrix[p][p]) / (2 * off_diagonal)
        sign = 1.0 if tau >= 0 else -1.0
        tangent = sign / (abs(tau) + math.sqrt(1 + tau * tau))
        cosine = 1 / math.sqrt(1 + tangent * tangent)
        sine = tangent * cosine
        app, aqq = matrix[p][p], matrix[q][q]
        matrix[p][p] = app - tangent * off_diagonal
        matrix[q][q] = aqq + tangent * off_diagonal
        matrix[p][q] = matrix[q][p] = 0.0
        for row in range(size):
            if row in (p, q):
                continue
            arp, arq = matrix[row][p], matrix[row][q]
            matrix[row][p] = matrix[p][row] = cosine * arp - sine * arq
            matrix[row][q] = matrix[q][row] = sine * arp + cosine * arq

    eigenvalues = sorted(matrix[i][i] for i in range(size))
    return max(0.0, eigenvalues[1])


def directed_global_efficiency(
    nodes: list[str], edges: dict[tuple[str, str], int]
) -> float:
    if len(nodes) < 2:
        return 0.0
    total = 0.0
    for source in nodes:
        for target, distance in directed_distances(source, nodes, edges, True).items():
            if target != source and math.isfinite(distance) and distance > 0:
                total += 1 / distance
    return total / (len(nodes) * (len(nodes) - 1))


def calculate_metrics(graph: dict) -> dict[str, float | int | None]:
    nodes = sorted(graph["nodes"])
    edges = graph["edges"]
    projection = undirected_projection(nodes, edges)
    clustering, triangles = clustering_and_triangles(projection)
    return {
        "mean_passes_sent_per_player": (
            sum(graph["nodes"][node]["passes_sent"] for node in nodes) / len(nodes)
        ),
        "mean_eigenvector_centrality": mean_eigenvector_centrality(nodes, edges),
        "mean_directed_closeness": mean_closeness(nodes, edges),
        "mean_weighted_betweenness": mean_weighted_betweenness(nodes, edges),
        "mean_undirected_clustering": clustering,
        "undirected_triangle_count": triangles,
        "wiener_index": wiener_index(projection),
        "fiedler_value": fiedler_value(projection),
        "directed_global_efficiency": directed_global_efficiency(nodes, edges),
    }


def format_match_result(team_name: str, game: dict[str, str]) -> str:
    return f"{team_name} {game['team_goals']}-{game['opponent_goals']} vs Real Madrid"


def clean_number(value: float | int | None) -> float | int | None:
    if isinstance(value, float):
        return round(value, 6)
    return value


def main() -> None:
    summaries = []
    season_detail = []
    for slug, team_name in TEAMS:
        team_folder = PASSING_NETWORKS / f"{slug}_2015_16"
        graph_path = team_folder / f"{slug}_2015_16_passing_network_graph.csv"
        network_metrics_path = team_folder / f"{slug}_2015_16_network_metrics.csv"
        graphs = load_team_graphs(graph_path, team_name)
        metadata_rows = read_csv(network_metrics_path)
        if len(graphs) != 38 or len(metadata_rows) != 38:
            raise ValueError(
                f"Expected 38 graph and summary matches for {team_name}; "
                f"got {len(graphs)} and {len(metadata_rows)}"
            )
        metadata = {row["match_id"]: row for row in metadata_rows}
        if set(graphs) != set(metadata):
            raise ValueError(f"Graph and network metrics match IDs differ for {team_name}")
        if any(row["team"] != team_name for row in metadata_rows):
            raise ValueError(f"Unexpected team name in network metrics for {team_name}")

        by_match = {}
        for match_id, graph in graphs.items():
            match_metadata = metadata[match_id]
            metric_values = calculate_metrics(graph)
            by_match[match_id] = {
                **metric_values,
                "cutoff_minute": graph["metadata"]["cutoff_minute"],
                "successful_passes": graph["metadata"]["successful_passes"],
                "players": len(graph["nodes"]),
            }

        winners = [
            row for row in metadata_rows
            if row["opponent"] == "Real Madrid" and row["result"] == "W"
        ]
        if len(winners) != 1:
            raise ValueError(f"Expected one Real Madrid win for {team_name}; got {len(winners)}")
        win = winners[0]
        win_match = by_match[win["match_id"]]

        for metric in METRIC_ORDER:
            values = [by_match[match_id][metric] for match_id in sorted(by_match)]
            available = [value for value in values if value is not None]
            if len(available) != 38:
                raise ValueError(
                    f"Expected 38 valid season values for {metric} in {team_name}; "
                    f"got {len(available)}"
                )
            summaries.append({
                "team": team_name,
                "metric": metric,
                "metric_definition": METRIC_NOTES[metric],
                "win_match_id": win["match_id"],
                "win_result": format_match_result(team_name, win),
                "win_cutoff_minute": win_match["cutoff_minute"],
                "season_matches": len(available),
                "season_avg_cutoff_minute": clean_number(sum(
                    by_match[match_id]["cutoff_minute"] for match_id in by_match
                ) / len(by_match)),
                "win_value": clean_number(win_match[metric]),
                "season_average": clean_number(sum(available) / len(available)),
            })

        for match_id, metrics in by_match.items():
            season_detail.append({
                "team": team_name,
                "match_id": match_id,
                "opponent": metadata[match_id]["opponent"],
                "result": metadata[match_id]["result"],
                "cutoff_minute": metrics["cutoff_minute"],
                "players": metrics["players"],
                **{
                    metric: clean_number(metrics[metric])
                    for metric in METRIC_ORDER
                },
            })

    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / "real_madrid_win_vs_season_network_metrics.csv").open(
        "w", newline="", encoding="utf-8"
    ) as target:
        writer = csv.DictWriter(target, fieldnames=list(summaries[0]))
        writer.writeheader()
        writer.writerows(summaries)
    with (OUTPUT / "team_match_network_metrics.csv").open(
        "w", newline="", encoding="utf-8"
    ) as target:
        writer = csv.DictWriter(target, fieldnames=list(season_detail[0]))
        writer.writeheader()
        writer.writerows(season_detail)
    for slug, team_name in TEAMS:
        team_summary = [row for row in summaries if row["team"] == team_name]
        table_rows = [
            {
                "network_metric": METRIC_LABELS[row["metric"]],
                "winning_match_metric": row["win_value"],
                "season_average": row["season_average"],
            }
            for row in team_summary
        ]
        with (OUTPUT / f"{slug}_network_metric_table.csv").open(
            "w", newline="", encoding="utf-8"
        ) as target:
            writer = csv.DictWriter(
                target,
                fieldnames=[
                    "network_metric", "winning_match_metric", "season_average",
                ],
            )
            writer.writeheader()
            writer.writerows(table_rows)
    definitions = [
        "Network metrics: Real Madrid wins vs. season averages (2015/16)",
        "",
        "Each season average is the arithmetic mean of the per-match team-level "
        "metric across all 38 matches, including the Real Madrid win.",
        "Passing networks are limited to each match's first substitution; cutoff "
        "minutes vary by fixture. The comparison therefore summarizes the existing "
        "pre-first-substitution network data, not full-match passing.",
        "",
        "Metric definitions and mapping to network-metrics2.txt:",
        "- Cohesion: directed global efficiency and mean directed closeness.",
        "- Triangulation: undirected triangle count and mean local clustering coefficient.",
        "- Resistance: Fiedler algebraic connectivity as a topology-based resilience "
        "proxy; this is not electrical resistance.",
        "- Degree: mean successful passes sent per player (weighted out-degree), "
        "matching the file's 'number of passes made' description.",
        "- Eigenvector centrality: directed, pass-weighted, incoming centrality; "
        "node values are L2-normalized before taking the team mean.",
        "- Closeness: directed, unweighted shortest-path hops, with the "
        "Wasserman-Faust disconnected-graph correction.",
        "- Betweenness: normalized directed Brandes centrality using edge distance "
        "1 / pass_count.",
        "- Clustering coefficient: local coefficient on a simple undirected "
        "projection; reciprocal passes form one neighbor link.",
        "- Wiener index: sum of unweighted shortest-path hop distances over "
        "unordered pairs in the undirected projection.",
        "- Fiedler value: second-smallest eigenvalue of the unweighted "
        "combinatorial Laplacian of the undirected projection.",
        "",
        "See team_match_network_metrics.csv for the per-match metric values used "
        "to compute the season means. Summary values are not causal estimates.",
    ]
    (OUTPUT / "network_metric_definitions.txt").write_text(
        "\n".join(definitions) + "\n", encoding="utf-8"
    )
    print(
        f"Wrote {len(summaries)} summary rows and {len(season_detail)} "
        f"per-match rows to {OUTPUT}"
    )


if __name__ == "__main__":
    main()
