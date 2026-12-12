#!/usr/bin/env python3
"""Calculate match-level network metrics from Villarreal's graph CSV.

Uses only the Python standard library. Betweenness and global efficiency use
directed edge distance 1 / pass_count. Clustering and modularity use the
undirected projection, with reciprocal pass weights summed. Communities use
deterministic greedy weighted-modularity merges. Degree centralization is
normalized against a bidirectional-star graph.
"""

from __future__ import annotations

import argparse
import csv
import heapq
import math
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = SCRIPT_DIR / "villarreal_2015_16_passing_network_graph.csv"
DEFAULT_OUTPUT = SCRIPT_DIR / "villarreal_2015_16_network_metrics.csv"
TEAM_NAME = "Villarreal"
EXPECTED_MATCHES = 38
MISSING = {"", "na", "nan", "none"}
MATCH_FILENAME = re.compile(
    r"^match_(?P<match_id>\d+)_(?P<home>.+?)_"
    r"(?P<home_score>\d+)-(?P<away_score>\d+)_(?P<away>.+)_event_data\.csv$"
)

REQUIRED_COLUMNS = {
    "record_type",
    "match_id",
    "match_file",
    "team",
    "opponent",
    "cutoff_index",
    "cutoff_minute",
    "cutoff_period",
    "successful_passes",
    "node_id",
    "node_name",
    "passes_sent",
    "passes_received",
    "involvement",
    "source_id",
    "source_name",
    "target_id",
    "target_name",
    "pass_count",
}

OUTPUT_COLUMNS = [
    "match_id",
    "match_file",
    "team",
    "opponent",
    "team_goals",
    "opponent_goals",
    "result",
    "cutoff_index",
    "cutoff_minute",
    "cutoff_period",
    "successful_passes",
    "players",
    "unique_directed_links",
    "passes_per_cutoff_minute",
    "directed_density",
    "top_in_strength_player",
    "top_in_strength",
    "top_out_strength_player",
    "top_out_strength",
    "top_betweenness_player",
    "top_betweenness",
    "directed_degree_centralization",
    "average_undirected_clustering",
    "community_count",
    "weighted_modularity",
    "directed_global_efficiency",
]


def is_missing(value: str | None) -> bool:
    return value is None or value.strip().casefold() in MISSING


def required_int(row: dict[str, str], column: str) -> int:
    value = row.get(column)
    if is_missing(value):
        raise ValueError(f"Missing required integer {column!r} in graph CSV")
    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"Invalid integer for {column}: {value!r}") from error


def normalized_team_name(value: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return "".join(character for character in ascii_name.casefold() if character.isalnum())


def load_graphs(
    path: Path, team_name: str = TEAM_NAME
) -> dict[tuple[str, str], dict[str, Any]]:
    graphs: dict[tuple[str, str], dict[str, Any]] = {}
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None:
            raise ValueError(f"Graph CSV has no header: {path}")
        missing = REQUIRED_COLUMNS.difference(reader.fieldnames)
        if missing:
            raise ValueError(
                f"Graph CSV is missing required columns: {', '.join(sorted(missing))}"
            )

        for row in reader:
            if row["team"] != team_name:
                continue
            key = (row["match_id"], row["team"])
            graph = graphs.setdefault(
                key,
                {
                    "metadata": {
                        column: row[column]
                        for column in (
                            "match_id",
                            "match_file",
                            "team",
                            "opponent",
                            "cutoff_index",
                            "cutoff_minute",
                            "cutoff_period",
                            "successful_passes",
                        )
                    },
                    "nodes": {},
                    "edges": {},
                },
            )
            for column, value in graph["metadata"].items():
                if row[column] != value:
                    raise ValueError(
                        f"Inconsistent {column} metadata in graph {key}: "
                        f"{value!r} vs {row[column]!r}"
                    )

            if row["record_type"] == "node":
                node_id = row["node_id"]
                if is_missing(node_id):
                    raise ValueError(f"Node row missing node_id in graph {key}")
                if node_id in graph["nodes"]:
                    raise ValueError(f"Duplicate node {node_id} in graph {key}")
                graph["nodes"][node_id] = {
                    "name": row["node_name"],
                    "passes_sent": required_int(row, "passes_sent"),
                    "passes_received": required_int(row, "passes_received"),
                    "involvement": required_int(row, "involvement"),
                }
            elif row["record_type"] == "edge":
                source_id = row["source_id"]
                target_id = row["target_id"]
                if is_missing(source_id) or is_missing(target_id):
                    raise ValueError(f"Edge row missing endpoint in graph {key}")
                edge = (source_id, target_id)
                if edge in graph["edges"]:
                    raise ValueError(f"Duplicate edge {edge} in graph {key}")
                pass_count = required_int(row, "pass_count")
                if pass_count <= 0:
                    raise ValueError(f"Non-positive pass_count for {edge} in {key}")
                graph["edges"][edge] = pass_count
            else:
                raise ValueError(
                    f"Unexpected record_type {row['record_type']!r} in graph {key}"
                )

    return graphs


def validate_graph(graph: dict[str, Any], key: tuple[str, str]) -> None:
    nodes: dict[str, dict[str, Any]] = graph["nodes"]
    edges: dict[tuple[str, str], int] = graph["edges"]
    declared_passes = required_int(graph["metadata"], "successful_passes")
    if sum(edges.values()) != declared_passes:
        raise ValueError(
            f"Edge weights sum to {sum(edges.values())}, but successful_passes "
            f"is {declared_passes} in graph {key}"
        )

    sent: defaultdict[str, int] = defaultdict(int)
    received: defaultdict[str, int] = defaultdict(int)
    for (source, target), weight in edges.items():
        if source not in nodes or target not in nodes:
            raise ValueError(f"Edge endpoint missing from node records in graph {key}")
        if source == target:
            raise ValueError(f"Self-link found in graph {key}")
        sent[source] += weight
        received[target] += weight

    for node_id, node in nodes.items():
        if (
            node["passes_sent"] != sent[node_id]
            or node["passes_received"] != received[node_id]
            or node["involvement"] != sent[node_id] + received[node_id]
        ):
            raise ValueError(f"Node pass totals disagree with edges for {node_id} in {key}")


def weighted_betweenness(
    nodes: list[str], edges: dict[tuple[str, str], int]
) -> dict[str, float]:
    """Brandes betweenness on a directed graph using 1 / pass_count distances."""
    adjacency: dict[str, list[tuple[str, float]]] = {node: [] for node in nodes}
    for (source, target), count in edges.items():
        adjacency[source].append((target, 1.0 / count))

    centrality = {node: 0.0 for node in nodes}
    for source in nodes:
        predecessors: dict[str, list[str]] = {node: [] for node in nodes}
        path_count = {node: 0.0 for node in nodes}
        distance = {node: math.inf for node in nodes}
        path_count[source] = 1.0
        distance[source] = 0.0
        queue: list[tuple[float, str]] = [(0.0, source)]
        stack: list[str] = []

        while queue:
            current_distance, current = heapq.heappop(queue)
            if current_distance > distance[current] + 1e-12:
                continue
            stack.append(current)
            for neighbor, edge_distance in adjacency[current]:
                candidate = current_distance + edge_distance
                if candidate < distance[neighbor] - 1e-12:
                    distance[neighbor] = candidate
                    heapq.heappush(queue, (candidate, neighbor))
                    path_count[neighbor] = path_count[current]
                    predecessors[neighbor] = [current]
                elif math.isclose(
                    candidate, distance[neighbor], rel_tol=1e-12, abs_tol=1e-12
                ):
                    path_count[neighbor] += path_count[current]
                    predecessors[neighbor].append(current)

        dependency = {node: 0.0 for node in nodes}
        while stack:
            target = stack.pop()
            if path_count[target]:
                for predecessor in predecessors[target]:
                    dependency[predecessor] += (
                        path_count[predecessor]
                        / path_count[target]
                        * (1.0 + dependency[target])
                    )
            if target != source:
                centrality[target] += dependency[target]

    if len(nodes) > 2:
        normalization = (len(nodes) - 1) * (len(nodes) - 2)
        centrality = {
            node: value / normalization for node, value in centrality.items()
        }
    return centrality


def shortest_distances(
    source: str,
    nodes: list[str],
    edges: dict[tuple[str, str], int],
) -> dict[str, float]:
    adjacency: dict[str, list[tuple[str, float]]] = {node: [] for node in nodes}
    for (start, end), count in edges.items():
        adjacency[start].append((end, 1.0 / count))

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


def directed_global_efficiency(
    nodes: list[str], edges: dict[tuple[str, str], int]
) -> float | None:
    if len(nodes) < 2:
        return None
    efficiency_sum = 0.0
    for source in nodes:
        for target, distance in shortest_distances(source, nodes, edges).items():
            if target != source and math.isfinite(distance) and distance > 0:
                efficiency_sum += 1.0 / distance
    return efficiency_sum / (len(nodes) * (len(nodes) - 1))


def undirected_projection(
    nodes: list[str], edges: dict[tuple[str, str], int]
) -> dict[tuple[str, str], int]:
    projection: defaultdict[tuple[str, str], int] = defaultdict(int)
    for (source, target), weight in edges.items():
        pair = tuple(sorted((source, target)))
        projection[pair] += weight
    return dict(projection)


def average_clustering(
    nodes: list[str], projection: dict[tuple[str, str], int]
) -> float | None:
    if not nodes:
        return None
    neighbors: dict[str, set[str]] = {node: set() for node in nodes}
    for left, right in projection:
        neighbors[left].add(right)
        neighbors[right].add(left)

    coefficients: list[float] = []
    for node in nodes:
        adjacent = sorted(neighbors[node])
        degree = len(adjacent)
        possible_triangles = degree * (degree - 1) / 2
        if possible_triangles == 0:
            coefficients.append(0.0)
            continue
        triangles = sum(
            tuple(sorted((left, right))) in projection
            for index, left in enumerate(adjacent)
            for right in adjacent[index + 1 :]
        )
        coefficients.append(triangles / possible_triangles)
    return sum(coefficients) / len(coefficients)


def modularity_partition(
    nodes: list[str], projection: dict[tuple[str, str], int]
) -> tuple[int, float | None]:
    """Greedy weighted modularity merge; ties are broken by node ID."""
    total_weight = sum(projection.values())
    if not nodes or total_weight == 0:
        return len(nodes), None

    degree = {node: 0 for node in nodes}
    for (left, right), weight in projection.items():
        degree[left] += weight
        degree[right] += weight

    communities = [{node} for node in sorted(nodes)]
    while len(communities) > 1:
        best_gain = 0.0
        best_pair: tuple[int, int] | None = None
        for left_index, left_community in enumerate(communities):
            left_degree = sum(degree[node] for node in left_community)
            for right_index in range(left_index + 1, len(communities)):
                right_community = communities[right_index]
                between_weight = sum(
                    weight
                    for (left, right), weight in projection.items()
                    if (left in left_community and right in right_community)
                    or (right in left_community and left in right_community)
                )
                right_degree = sum(degree[node] for node in right_community)
                gain = (
                    between_weight / total_weight
                    - left_degree * right_degree / (2 * total_weight**2)
                )
                if gain > best_gain + 1e-12:
                    best_gain = gain
                    best_pair = (left_index, right_index)
        if best_pair is None:
            break
        left_index, right_index = best_pair
        merged = communities[left_index] | communities[right_index]
        communities = [
            community
            for index, community in enumerate(communities)
            if index not in best_pair
        ]
        communities.append(merged)
        communities.sort(key=lambda community: tuple(sorted(community)))

    modularity = 0.0
    for community in communities:
        internal_weight = sum(
            weight
            for (left, right), weight in projection.items()
            if left in community and right in community
        )
        community_degree = sum(degree[node] for node in community)
        modularity += (
            internal_weight / total_weight
            - (community_degree / (2 * total_weight)) ** 2
        )
    return len(communities), modularity


def directed_degree_centralization(
    nodes: list[str], edges: dict[tuple[str, str], int]
) -> float | None:
    if len(nodes) < 3:
        return None
    total_degree = {node: 0 for node in nodes}
    for source, target in edges:
        total_degree[source] += 1
        total_degree[target] += 1
    maximum = max(total_degree.values(), default=0)
    maximum_star_sum = 2 * (len(nodes) - 1) * (len(nodes) - 2)
    if maximum_star_sum == 0:
        return None
    return sum(maximum - value for value in total_degree.values()) / maximum_star_sum


def top_node(
    nodes: dict[str, dict[str, Any]], values: dict[str, float | int]
) -> tuple[str | None, float | None]:
    if not values:
        return None, None
    node_id = min(values, key=lambda candidate: (-values[candidate], candidate))
    return nodes[node_id]["name"], values[node_id]


def match_result(
    metadata: dict[str, str], team_name: str = TEAM_NAME
) -> dict[str, Any]:
    match = MATCH_FILENAME.match(metadata["match_file"])
    if match is None or match.group("match_id") != metadata["match_id"]:
        raise ValueError(f"Cannot parse match score from {metadata['match_file']!r}")
    home_score = int(match.group("home_score"))
    away_score = int(match.group("away_score"))
    home = match.group("home")
    away = match.group("away")
    normalized_team = normalized_team_name(team_name)
    if normalized_team in normalized_team_name(home):
        team_goals, opponent_goals = home_score, away_score
    elif normalized_team in normalized_team_name(away):
        team_goals, opponent_goals = away_score, home_score
    else:
        raise ValueError(f"{team_name} is not in filename {metadata['match_file']!r}")
    result = (
        "W"
        if team_goals > opponent_goals
        else "L"
        if team_goals < opponent_goals
        else "D"
    )
    return {
        "team_goals": team_goals,
        "opponent_goals": opponent_goals,
        "result": result,
    }


def analyze_graph(
    key: tuple[str, str],
    graph: dict[str, Any],
    team_name: str = TEAM_NAME,
) -> dict[str, Any]:
    validate_graph(graph, key)
    metadata = graph["metadata"]
    nodes: dict[str, dict[str, Any]] = graph["nodes"]
    edges: dict[tuple[str, str], int] = graph["edges"]
    node_ids = sorted(nodes)
    number_of_nodes = len(node_ids)
    number_of_edges = len(edges)
    successful_passes = sum(edges.values())

    in_strength = {
        node_id: nodes[node_id]["passes_received"] for node_id in node_ids
    }
    out_strength = {node_id: nodes[node_id]["passes_sent"] for node_id in node_ids}
    betweenness = weighted_betweenness(node_ids, edges)
    top_in_name, top_in_value = top_node(nodes, in_strength)
    top_out_name, top_out_value = top_node(nodes, out_strength)
    top_betweenness_name, top_betweenness_value = top_node(nodes, betweenness)

    projection = undirected_projection(node_ids, edges)
    community_count, modularity = modularity_partition(node_ids, projection)
    cutoff_minute = (
        int(metadata["cutoff_minute"])
        if not is_missing(metadata["cutoff_minute"])
        else None
    )
    result = match_result(metadata, team_name=team_name)
    return {
        "match_id": metadata["match_id"],
        "match_file": metadata["match_file"],
        "team": metadata["team"],
        "opponent": metadata["opponent"],
        **result,
        "cutoff_index": metadata["cutoff_index"],
        "cutoff_minute": cutoff_minute,
        "cutoff_period": metadata["cutoff_period"],
        "successful_passes": successful_passes,
        "players": number_of_nodes,
        "unique_directed_links": number_of_edges,
        "passes_per_cutoff_minute": (
            round(successful_passes / cutoff_minute, 4)
            if cutoff_minute is not None and cutoff_minute > 0
            else None
        ),
        "directed_density": (
            round(number_of_edges / (number_of_nodes * (number_of_nodes - 1)), 6)
            if number_of_nodes > 1
            else None
        ),
        "top_in_strength_player": top_in_name,
        "top_in_strength": top_in_value,
        "top_out_strength_player": top_out_name,
        "top_out_strength": top_out_value,
        "top_betweenness_player": top_betweenness_name,
        "top_betweenness": (
            round(top_betweenness_value, 6)
            if top_betweenness_value is not None
            else None
        ),
        "directed_degree_centralization": (
            round(value, 6)
            if (value := directed_degree_centralization(node_ids, edges)) is not None
            else None
        ),
        "average_undirected_clustering": (
            round(value, 6)
            if (value := average_clustering(node_ids, projection)) is not None
            else None
        ),
        "community_count": community_count,
        "weighted_modularity": (
            round(modularity, 6) if modularity is not None else None
        ),
        "directed_global_efficiency": (
            round(value, 6)
            if (value := directed_global_efficiency(node_ids, edges)) is not None
            else None
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help=f"Combined graph CSV (default: {DEFAULT_INPUT})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Metrics CSV path (default: {DEFAULT_OUTPUT})",
    )
    args = parser.parse_args()

    try:
        graphs = load_graphs(args.input)
        if len(graphs) != EXPECTED_MATCHES:
            raise ValueError(
                f"Expected {EXPECTED_MATCHES} {TEAM_NAME} match graphs in "
                f"{args.input}, found {len(graphs)}"
            )
        metrics = [
            analyze_graph(key, graph)
            for key, graph in sorted(graphs.items(), key=lambda item: item[0][0])
        ]
    except (OSError, ValueError) as error:
        parser.error(str(error))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(destination, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(metrics)
    print(f"Wrote {len(metrics)} match metric rows to {args.output}")
    print(
        "Pass length, forward distance, and channel shares are omitted because "
        "they require individual pass events, not the aggregated graph CSV."
    )


if __name__ == "__main__":
    main()
