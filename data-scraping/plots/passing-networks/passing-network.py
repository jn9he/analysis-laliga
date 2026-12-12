"""Plot a StatsBomb-style passing network from a flattened event CSV."""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Circle, FancyArrowPatch, Rectangle


PITCH_LENGTH = 120
PITCH_WIDTH = 80
TEAM_COLORS = ("#c62828", "#1769aa")


def load_events(csv_path):
	events = pd.read_csv(csv_path, low_memory=False)
	coordinate_columns = (
		"location.x",
		"location.y",
		"pass.end_location.x",
		"pass.end_location.y",
	)
	for column in coordinate_columns:
		events[column] = pd.to_numeric(events[column], errors="coerce")
	return events


def successful_passes(events, team_name):
	passes = events.loc[
		events["type.name"].eq("Pass") & events["team.name"].eq(team_name)
	].copy()
	passes["pass.outcome.name"] = passes["pass.outcome.name"].fillna("").str.strip()
	passes = passes.loc[
		passes["pass.outcome.name"].eq("")
		& passes["player.id"].notna()
		& passes["pass.recipient.id"].notna()
		& passes["location.x"].notna()
		& passes["location.y"].notna()
		& passes["pass.end_location.x"].notna()
		& passes["pass.end_location.y"].notna()
	].copy()

	# Rotate periods in which the team attacks toward decreasing x, keeping
	# the team's average shape consistent across the half-time change of ends.
	for _, period_passes in passes.groupby("period"):
		if (period_passes["pass.end_location.x"] - period_passes["location.x"]).mean() < 0:
			period_index = period_passes.index
			passes.loc[period_index, ["location.x", "pass.end_location.x"]] = (
				PITCH_LENGTH
				- passes.loc[period_index, ["location.x", "pass.end_location.x"]]
			)
			passes.loc[period_index, ["location.y", "pass.end_location.y"]] = (
				PITCH_WIDTH
				- passes.loc[period_index, ["location.y", "pass.end_location.y"]]
			)

	return passes.loc[passes["player.id"].ne(passes["pass.recipient.id"])]


def network_data(passes: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
	edges = (
		passes.groupby(["player.id", "player.name", "pass.recipient.id", "pass.recipient.name"])
		.size()
		.rename("count")
		.reset_index()
	)

	origins = passes[["player.id", "player.name", "location.x", "location.y"]].rename(
		columns={"player.id": "id", "player.name": "name", "location.x": "x", "location.y": "y"}
	)
	receptions = passes[
		["pass.recipient.id", "pass.recipient.name", "pass.end_location.x", "pass.end_location.y"]
	].rename(
		columns={
			"pass.recipient.id": "id",
			"pass.recipient.name": "name",
			"pass.end_location.x": "x",
			"pass.end_location.y": "y",
		}
	)
	locations = pd.concat([origins, receptions], ignore_index=True)
	nodes = locations.groupby("id").agg(x=("x", "mean"), y=("y", "mean"), name=("name", "first"))
	involvement = pd.concat([passes["player.id"], passes["pass.recipient.id"]]).value_counts()
	nodes["involvement"] = involvement
	return edges, nodes


def draw_pitch(ax):
	line_color = "#52675b"
	ax.set_facecolor("#e8efe8")
	ax.add_patch(Rectangle((0, 0), PITCH_LENGTH, PITCH_WIDTH, fill=False, edgecolor=line_color, linewidth=1.2))
	ax.plot([PITCH_LENGTH / 2] * 2, [0, PITCH_WIDTH], color=line_color, linewidth=1)
	ax.add_patch(Circle((PITCH_LENGTH / 2, PITCH_WIDTH / 2), 9.15, fill=False, color=line_color, linewidth=1))
	ax.scatter([PITCH_LENGTH / 2], [PITCH_WIDTH / 2], color=line_color, s=7, zorder=1)
	for x in (0, PITCH_LENGTH - 16.5):
		ax.add_patch(Rectangle((x, 18), 16.5, 44, fill=False, edgecolor=line_color, linewidth=1))
	for x in (0, PITCH_LENGTH - 5.5):
		ax.add_patch(Rectangle((x, 30), 5.5, 20, fill=False, edgecolor=line_color, linewidth=1))
	ax.set_xlim(-2, PITCH_LENGTH + 2)
	ax.set_ylim(-2, PITCH_WIDTH + 2)
	ax.set_aspect("equal")
	ax.axis("off")


def draw_network(ax, events, team_name, color):
	passes = successful_passes(events, team_name)
	if passes.empty:
		ax.set_title(f"{team_name} | no successful passes", loc="left", weight="bold")
		draw_pitch(ax)
		return

	edges, nodes = network_data(passes)
	maximum_edge = edges["count"].max()
	for edge in edges.to_dict("records"):
		start = nodes.loc[edge["player.id"]]
		end = nodes.loc[edge["pass.recipient.id"]]
		width = 0.7 + 2.6 * edge["count"] / maximum_edge
		arrow = FancyArrowPatch(
			(start.x, start.y),
			(end.x, end.y),
			arrowstyle="-|>",
			mutation_scale=8,
			linewidth=width,
			color=color,
			alpha=0.22 + 0.58 * edge["count"] / maximum_edge,
			connectionstyle="arc3,rad=0.06",
			shrinkA=8,
			shrinkB=8,
			zorder=2,
		)
		ax.add_patch(arrow)

	node_sizes = 90 + nodes["involvement"].to_numpy() * 2.4
	ax.scatter(
		nodes["x"], nodes["y"], s=node_sizes, color=color, edgecolor="white", linewidth=1.3, zorder=3
	)
	for _, node in nodes.iterrows():
		short_name = " ".join(str(node["name"]).split()[-1:])
		ax.annotate(
			short_name,
			(node["x"], node["y"]),
			xytext=(0, 9),
			textcoords="offset points",
			ha="center",
			va="bottom",
			fontsize=7,
			color="#17251d",
			zorder=4,
		)

	draw_pitch(ax)
	ax.set_title(
		f"{team_name}  |  {len(passes)} successful passes",
		loc="left",
		pad=12,
		fontsize=12,
		weight="bold",
		color="#17251d",
	)


def main():
	project_root = Path(__file__).resolve().parents[2]
	default_csv = project_root / "data-scraping" / "laliga_2020_21_games" / "match_3764440_event_data.csv"
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--input", type=Path, default=default_csv, help="Match event CSV")
	parser.add_argument("--team", help="Plot one team; defaults to both teams")
	parser.add_argument("--output", type=Path, help="Output image path (defaults beside this script)")
	args = parser.parse_args()

	events = load_events(args.input)
	teams = events.loc[events["type.name"].eq("Starting XI"), "team.name"].dropna().drop_duplicates().tolist()
	if args.team:
		matching_teams = [team for team in teams if team.casefold() == args.team.casefold()]
		if not matching_teams:
			parser.error(f"Unknown team {args.team!r}. Available teams: {', '.join(teams)}")
		teams = matching_teams
	if not teams:
		parser.error("No teams found in Starting XI events")

	colors = {team: TEAM_COLORS[index % len(TEAM_COLORS)] for index, team in enumerate(teams)}
	figure, axes = plt.subplots(1, len(teams), figsize=(8 * len(teams), 6), squeeze=False)
	for ax, team in zip(axes[0], teams):
		draw_network(ax, events, team, colors[team])
	figure.suptitle("PASS NETWORK  /  LA LIGA 2020-21", x=0.08, ha="left", fontsize=10, weight="bold")
	figure.text(0.92, 0.025, "Attack  →", ha="right", fontsize=9, color="#52675b")
	figure.tight_layout(rect=(0.02, 0.05, 0.98, 0.93))

	output_path = args.output or Path(__file__).with_name(f"passing-network-{args.input.stem.removeprefix('match_')}.png")
	output_path.parent.mkdir(parents=True, exist_ok=True)
	figure.savefig(output_path, dpi=220, facecolor="#f7f8f4", bbox_inches="tight")
	print(f"Saved passing network to {output_path} ({', '.join(teams)})")


if __name__ == "__main__":
	main()
