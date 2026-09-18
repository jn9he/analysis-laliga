import dash
from dash import Input, Output, ctx, dash_table, html, dcc
import dash_bootstrap_components as dbc
import plotly.graph_objects as go

app = dash.Dash(__name__, external_stylesheets=[dbc.themes.DARKLY], assets_folder="assets")
app.title = "PitchPulse | Football Intelligence"

NAV_ITEMS = [
    ("01", "Match Center"),
    ("02", "Team Analytics"),
    ("03", "Player Spotlight"),
    ("04", "League Intelligence"),
    ("05", "Advanced Pitch Lab"),
    ("06", "Data Explorer"),
]
TAB_TITLES = [label for _, label in NAV_ITEMS]
COLORS = {
    "ink": "#081018",
    "panel": "#101d27",
    "line": "#2b424b",
    "muted": "#8ca3a6",
    "lime": "#d4f26a",
    "coral": "#f27e62",
    "paper": "#f0f3e7",
    "cyan": "#70c4c0",
}
EVENT_COLUMNS = [
    "id", "period", "timestamp", "minute", "type.name", "team.name", "player.name",
    "location.x", "location.y", "under_pressure", "pass.length", "pass.outcome.name",
    "shot.statsbomb_xg", "DistToGoal", "density",
]
EVENT_ROWS = [
    {"id": "evt-0001", "period": 1, "timestamp": "00:04:12.120", "minute": 4, "type.name": "Pass", "team.name": "Arsenal", "player.name": "Declan Rice", "location.x": 42.0, "location.y": 38.0, "under_pressure": False, "pass.length": 18.4, "pass.outcome.name": "Complete", "shot.statsbomb_xg": None, "DistToGoal": None, "density": 2},
    {"id": "evt-0028", "period": 1, "timestamp": "00:17:44.801", "minute": 17, "type.name": "Pressure", "team.name": "Arsenal", "player.name": "Martin Odegaard", "location.x": 71.0, "location.y": 29.0, "under_pressure": True, "pass.length": None, "pass.outcome.name": None, "shot.statsbomb_xg": None, "DistToGoal": None, "density": 4},
    {"id": "evt-0064", "period": 1, "timestamp": "00:31:09.332", "minute": 31, "type.name": "Shot", "team.name": "Arsenal", "player.name": "Kai Havertz", "location.x": 94.0, "location.y": 39.0, "under_pressure": False, "pass.length": None, "pass.outcome.name": None, "shot.statsbomb_xg": 0.21, "DistToGoal": 10.8, "density": 3},
    {"id": "evt-0091", "period": 2, "timestamp": "00:55:28.442", "minute": 55, "type.name": "Pass", "team.name": "Manchester City", "player.name": "Rodri", "location.x": 38.0, "location.y": 51.0, "under_pressure": True, "pass.length": 31.6, "pass.outcome.name": "Complete", "shot.statsbomb_xg": None, "DistToGoal": None, "density": 5},
    {"id": "evt-0132", "period": 2, "timestamp": "01:18:03.004", "minute": 78, "type.name": "Shot", "team.name": "Manchester City", "player.name": "Erling Haaland", "location.x": 88.0, "location.y": 49.0, "under_pressure": True, "pass.length": None, "pass.outcome.name": None, "shot.statsbomb_xg": 0.34, "DistToGoal": 12.1, "density": 4},
]

def section_heading(kicker, title, detail=None):
    content = [html.Div(kicker, className="section-kicker"), html.H2(title, className="section-title")]
    if detail:
        content.append(html.P(detail, className="section-detail"))
    return html.Div(content, className="section-heading")

def filter_bar(*controls):
    return html.Div(list(controls), className="filter-bar")


def select_control(label, options, value=None):
    return html.Div([
        html.Label(label, className="control-label"),
        dcc.Dropdown(options=options, value=value or options[0], clearable=False, className="dark-dropdown"),
    ], className="filter-control")


def placeholder_card(title, label="Visualization placeholder", size="regular"):
    return html.Div([
        html.Div([
            html.H3(title, className="card-title"),
            html.Span("SCaffold", className="status-chip"),
        ], className="card-heading"),
        html.Div([
            html.Div(className="placeholder-lines"),
            html.Div(label, className="placeholder-label"),
        ], className=f"visual-placeholder {size}"),
    ], className="dashboard-card")


def figure_layout(height=220, margin=None):
    return {
        "height": height,
        "margin": margin or {"l": 8, "r": 8, "t": 12, "b": 8},
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"family": "Premier Sans, Trebuchet MS, sans-serif", "color": COLORS["paper"], "size": 10},
        "showlegend": False,
        "hoverlabel": {"bgcolor": COLORS["panel"], "font": {"color": COLORS["paper"]}},
    }


def axis_style(show_grid=True):
    return {
        "showgrid": show_grid,
        "gridcolor": "rgba(140,163,166,.16)",
        "zeroline": False,
        "showline": False,
        "tickfont": {"color": COLORS["muted"], "size": 9},
    }


def graph_card(title, figure, size="regular"):
    height = {"regular": 215, "compact": 175, "large": 300, "table": 350}.get(size, 215)
    figure.update_layout(**figure_layout(height))
    return html.Div([
        html.Div([html.H3(title, className="card-title"), html.Span("Dummy data", className="status-chip")], className="card-heading"),
        dcc.Graph(figure=figure, config={"displayModeBar": False, "responsive": True}, className="plotly-graph", style={"height": f"{height}px"}),
    ], className="dashboard-card")


def gauge_figure():
    return go.Figure(go.Indicator(mode="gauge+number", value=42, number={"suffix": "%", "font": {"color": COLORS["paper"], "size": 30}}, gauge={"axis": {"range": [0, 100], "tickcolor": COLORS["muted"]}, "bar": {"color": COLORS["lime"]}, "bgcolor": COLORS["line"], "borderwidth": 0, "steps": [{"range": [0, 50], "color": "#1c3039"}, {"range": [50, 100], "color": "#29414a"}]}))


def xg_timeline_figure():
    minutes = [0, 12, 24, 31, 45, 55, 68, 78, 90]
    return go.Figure([
        go.Scatter(x=minutes, y=[0, .18, .42, .42, .76, 1.06, 1.31, 1.64, 1.82], mode="lines", line={"shape": "hv", "color": COLORS["lime"], "width": 3}, name="Arsenal"),
        go.Scatter(x=minutes, y=[0, .05, .22, .39, .51, .63, .72, .84, .98], mode="lines", line={"shape": "hv", "color": COLORS["coral"], "width": 2}, name="Manchester City"),
    ]).update_layout(xaxis={**axis_style(), "title": "MIN"}, yaxis={**axis_style(), "title": "CUMULATIVE XG"}, showlegend=True, legend={"orientation": "h", "y": 1.08, "font": {"size": 9}})


def momentum_figure():
    minutes = list(range(5, 91, 5))
    values = [48, 52, 45, 61, 58, 64, 55, 70, 67, 73, 62, 60, 68, 76, 71, 79, 74, 82]
    return go.Figure(go.Scatter(x=minutes, y=values, mode="lines", fill="tozeroy", line={"color": COLORS["cyan"], "width": 2}, fillcolor="rgba(112,196,192,.16)")).update_layout(xaxis={**axis_style(), "title": "MIN"}, yaxis={**axis_style(), "range": [0, 100], "title": "THREAT INDEX"})


def pitch_figure():
    home = {"x": [50, 32, 68, 20, 50, 80, 28, 50, 72, 38, 62], "y": [8, 25, 25, 44, 44, 44, 67, 67, 67, 88, 88], "text": ["Raya", "White", "Saliba", "Timber", "Rice", "Partey", "Saka", "Odegaard", "Martinelli", "Havertz", "Jesus"]}
    away = {"x": [50, 29, 71, 20, 50, 80, 34, 66, 25, 50, 75], "y": [92, 76, 76, 57, 57, 57, 34, 34, 17, 17, 17], "text": ["Ederson", "Walker", "Dias", "Ake", "Rodri", "Gvardiol", "Doku", "Foden", "Grealish", "Haaland", "Savinho"]}
    fig = go.Figure([
        go.Scatter(x=home["x"], y=home["y"], mode="markers+text", text=home["text"], textposition="bottom center", marker={"size": 13, "color": COLORS["lime"], "line": {"color": COLORS["paper"], "width": 1}}, textfont={"size": 8, "color": COLORS["paper"]}),
        go.Scatter(x=away["x"], y=away["y"], mode="markers+text", text=away["text"], textposition="top center", marker={"size": 13, "color": COLORS["coral"], "line": {"color": COLORS["paper"], "width": 1}}, textfont={"size": 8, "color": COLORS["paper"]}),
    ])
    fig.update_layout(xaxis={"range": [0, 100], "visible": False}, yaxis={"range": [0, 100], "visible": False}, shapes=[{"type": "rect", "x0": 0, "x1": 100, "y0": 0, "y1": 100, "line": {"color": COLORS["muted"], "width": 1}, "fillcolor": "rgba(112,196,192,.05)"}, {"type": "line", "x0": 0, "x1": 100, "y0": 50, "y1": 50, "line": {"color": COLORS["line"]}}])
    return fig


def comparison_figure():
    labels = ["Possession", "Shots on target", "Field tilt", "PPDA"]
    return go.Figure([
        go.Bar(y=labels, x=[57, 6, 61, 8.7], name="ARS", orientation="h", marker_color=COLORS["lime"]),
        go.Bar(y=labels, x=[43, 4, 39, 11.4], name="MCI", orientation="h", marker_color=COLORS["coral"]),
    ]).update_layout(barmode="group", xaxis=axis_style(), yaxis={**axis_style(False), "autorange": "reversed"}, showlegend=True, legend={"orientation": "h", "y": 1.08, "font": {"size": 9}})


def pass_network_figure():
    nodes = {"x": [28, 50, 72, 38, 62, 50], "y": [18, 32, 18, 55, 55, 78], "text": ["Saliba", "Rice", "White", "Odegaard", "Martinelli", "Havertz"]}
    edges = [(0, 1), (1, 2), (1, 3), (1, 4), (3, 5), (4, 5)]
    traces = [go.Scatter(x=[nodes["x"][a], nodes["x"][b]], y=[nodes["y"][a], nodes["y"][b]], mode="lines", line={"color": "rgba(112,196,192,.42)", "width": 3}, hoverinfo="skip") for a, b in edges]
    traces.append(go.Scatter(x=nodes["x"], y=nodes["y"], mode="markers+text", text=nodes["text"], textposition="top center", marker={"size": [13, 19, 12, 16, 14, 15], "color": COLORS["lime"]}, textfont={"size": 8}))
    return go.Figure(traces).update_layout(xaxis={"visible": False}, yaxis={"visible": False}, showlegend=False)


def radar_figure():
    categories = ["Pressing", "Possession", "Directness", "Box entries", "Progression"]
    values = [82, 88, 55, 76, 81]
    return go.Figure(go.Scatterpolar(r=values + [values[0]], theta=categories + [categories[0]], fill="toself", line={"color": COLORS["lime"], "width": 2}, fillcolor="rgba(212,242,106,.18)"))


def scatter_figure():
    teams = ["Arsenal", "Chelsea", "MCI", "Liverpool", "Villa", "Spurs", "Newcastle", "Brighton"]
    return go.Figure(go.Scatter(x=[1.84, 1.62, 2.12, 1.91, 1.51, 1.46, 1.32, 1.38], y=[.92, 1.08, .81, .98, 1.16, 1.42, 1.21, 1.32], mode="markers+text", text=teams, textposition="top center", textfont={"size": 8}, marker={"size": [16, 12, 17, 14, 11, 10, 10, 10], "color": [COLORS["lime"], COLORS["cyan"], COLORS["coral"], COLORS["paper"], COLORS["muted"], COLORS["muted"], COLORS["muted"], COLORS["muted"]]})).update_layout(xaxis={**axis_style(), "title": "XG FOR / 90"}, yaxis={**axis_style(), "title": "XGA / 90"})


def phase_figure():
    return go.Figure(go.Bar(x=["Open play", "Set piece", "Counter", "Transition"], y=[1.45, .24, .38, .19], marker_color=[COLORS["lime"], COLORS["cyan"], COLORS["coral"], COLORS["paper"]])).update_layout(xaxis=axis_style(False), yaxis={**axis_style(), "title": "XG CREATED"})


def player_radar_figure():
    categories = ["Ball retention", "Progressive passing", "Press resistance", "Chance creation", "Defensive work"]
    values = [91, 86, 88, 79, 74]
    return go.Figure(go.Scatterpolar(r=values + [values[0]], theta=categories + [categories[0]], fill="toself", line={"color": COLORS["coral"], "width": 2}, fillcolor="rgba(242,126,98,.18)"))


def form_figure():
    matches = ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"]
    return go.Figure([go.Scatter(x=matches, y=[6.8, 7.1, 7.5, 6.9, 7.8, 7.6, 8.1, 8.3], mode="lines+markers", line={"color": COLORS["lime"], "width": 2}, marker={"color": COLORS["lime"]}), go.Scatter(x=matches, y=[.12, .18, .21, .1, .3, .24, .32, .36], mode="lines", yaxis="y2", line={"color": COLORS["coral"], "dash": "dot"})]).update_layout(xaxis=axis_style(False), yaxis={**axis_style(), "title": "RATING", "range": [5.5, 9]}, yaxis2={"overlaying": "y", "side": "right", "showgrid": False, "tickfont": {"color": COLORS["coral"]}, "title": "XG + XA"}, showlegend=False)


def heatmap_figure():
    return go.Figure(go.Heatmap(z=[[0, 1, 2, 2, 1, 0], [1, 3, 5, 6, 3, 1], [2, 5, 8, 7, 4, 1], [1, 4, 7, 9, 5, 2], [0, 2, 4, 6, 4, 1]], colorscale=[[0, COLORS["panel"]], [.5, COLORS["cyan"]], [1, COLORS["lime"]]], showscale=False)).update_layout(xaxis={"visible": False}, yaxis={"visible": False})


def sonar_figure():
    return go.Figure(go.Scatterpolar(r=[18, 24, 16, 29, 21, 14, 18], theta=[0, 45, 90, 135, 180, 225, 270], mode="lines+markers", line={"color": COLORS["cyan"]}, marker={"color": COLORS["lime"], "size": 7})).update_layout(polar={"radialaxis": {"visible": False}, "angularaxis": {"tickfont": {"color": COLORS["muted"]}}})


def shot_figure():
    return go.Figure(go.Scatter(x=[17, 24, 31, 42, 50, 58, 69, 76, 83], y=[22, 31, 35, 28, 42, 30, 37, 24, 44], mode="markers", marker={"size": [8, 10, 12, 7, 17, 10, 8, 6, 11], "color": [COLORS["coral"], COLORS["lime"]] * 4, "line": {"color": COLORS["paper"], "width": 1}})).update_layout(xaxis={"range": [0, 100], "visible": False}, yaxis={"range": [0, 60], "visible": False}, shapes=[{"type": "rect", "x0": 0, "x1": 100, "y0": 0, "y1": 60, "line": {"color": COLORS["muted"]}}])


def league_table():
    rows = [{"Rank": i, "Team": team, "MP": 8, "W": w, "D": d, "L": 8 - w - d, "PTS": pts, "xPTS": xpts, "Delta": delta} for i, (team, w, d, pts, xpts, delta) in enumerate([( "Arsenal", 6, 2, 20, 21.8, "+1.8"), ("MCI", 6, 1, 19, 18.4, "-0.6"), ("Liverpool", 5, 2, 17, 16.1, "-0.9"), ("Chelsea", 4, 2, 14, 15.2, "+1.2"), ("Villa", 4, 1, 13, 12.4, "-0.6"), ("Spurs", 3, 2, 11, 10.7, "-0.3")], start=1)]
    return dash_table.DataTable(data=rows, columns=[{"name": key, "id": key} for key in rows[0]], page_size=6, sort_action="native", style_table={"overflowX": "auto"}, style_header={"backgroundColor": COLORS["ink"], "color": COLORS["lime"], "border": f"1px solid {COLORS['line']}", "fontSize": "10px"}, style_cell={"backgroundColor": COLORS["panel"], "color": COLORS["paper"], "border": f"1px solid {COLORS['line']}", "fontSize": "10px", "padding": "9px", "textAlign": "left"}, style_data_conditional=[{"if": {"row_index": "odd"}, "backgroundColor": "#142630"}])


def event_table():
    return dash_table.DataTable(data=EVENT_ROWS, columns=[{"name": column, "id": column} for column in EVENT_COLUMNS], page_size=5, sort_action="native", filter_action="native", style_table={"overflowX": "auto"}, style_header={"backgroundColor": COLORS["ink"], "color": COLORS["lime"], "border": f"1px solid {COLORS['line']}", "fontSize": "9px"}, style_cell={"backgroundColor": COLORS["panel"], "color": COLORS["paper"], "border": f"1px solid {COLORS['line']}", "fontSize": "9px", "padding": "8px", "textAlign": "left", "maxWidth": "145px", "overflow": "hidden", "textOverflow": "ellipsis"}, style_data_conditional=[{"if": {"row_index": "odd"}, "backgroundColor": "#142630"}, {"if": {"filter_query": "{type.name} = Shot"}, "color": COLORS["coral"]}])


def leaderboard_table(title, rows, value_label):
    return html.Div([
        html.Div([html.H3(title, className="card-title"), html.Span(value_label, className="status-chip")], className="card-heading"),
        dash_table.DataTable(data=rows, columns=[{"name": key, "id": key} for key in rows[0]], page_size=4, style_table={"overflowX": "auto"}, style_header={"backgroundColor": COLORS["ink"], "color": COLORS["lime"], "border": f"1px solid {COLORS['line']}", "fontSize": "9px"}, style_cell={"backgroundColor": COLORS["panel"], "color": COLORS["paper"], "border": f"1px solid {COLORS['line']}", "fontSize": "10px", "padding": "8px", "textAlign": "left"}),
    ], className="dashboard-card")


def zone_figure():
    return go.Figure(go.Heatmap(z=[[.15, .22, .3, .27, .21, .12], [.2, .42, .68, .74, .5, .19], [.16, .56, .92, 1, .71, .24]], x=["L1", "L2", "L3", "R3", "R2", "R1"], y=["Build", "Middle", "Final third"], colorscale=[[0, COLORS["panel"]], [.55, COLORS["coral"]], [1, COLORS["lime"]]], showscale=False)).update_layout(xaxis=axis_style(False), yaxis=axis_style(False))


def tracker_figure():
    return go.Figure(go.Scatter(x=[15, 30, 45, 60, 72, 84], y=[30, 41, 35, 48, 40, 52], mode="lines+markers", line={"color": COLORS["lime"], "width": 2}, marker={"size": 10, "color": COLORS["coral"]})).update_layout(xaxis={"range": [0, 100], "visible": False}, yaxis={"range": [0, 70], "visible": False})


def lane_figure():
    traces = [go.Scatter(x=[50, 75], y=[50, 65], mode="lines", line={"color": COLORS["lime"], "width": 3}), go.Scatter(x=[50, 30], y=[50, 66], mode="lines", line={"color": COLORS["cyan"], "width": 2}), go.Scatter(x=[50, 50], y=[50, 85], mode="lines", line={"color": COLORS["coral"], "width": 2}), go.Scatter(x=[50], y=[50], mode="markers", marker={"size": 17, "color": COLORS["paper"]})]
    return go.Figure(traces).update_layout(xaxis={"range": [0, 100], "visible": False}, yaxis={"range": [0, 100], "visible": False})


def metric_card(label, value, note):
    return html.Div([
        html.Div(label, className="metric-label"),
        html.Div(value, className="metric-value"),
        html.Div(note, className="metric-note"),
    ], className="metric-card")


def match_header():
    return html.Div([
        html.Div([html.Span("PREMIER LEAGUE", className="eyebrow"), html.Span("MATCHDAY 08", className="muted-label")], className="match-meta"),
        html.Div([
            html.Div([html.Span("ARS", className="team-monogram"), html.Span("Arsenal", className="team-name")], className="team-block"),
            html.Div([html.Div("15:00", className="match-time"), html.Div("19 OCT 2026", className="muted-label")], className="match-center"),
            html.Div([html.Span("MCI", className="team-monogram away"), html.Span("Manchester City", className="team-name")], className="team-block away-team"),
        ], className="match-teams"),
        html.Div("Emirates Stadium  |  London", className="match-venue"),
    ], className="match-header")


def match_center():
    return html.Div([
        section_heading("01 / MATCH CENTER", "Matchday command view", "A structured home for fixture context, live match state, and tactical shape."),
        filter_bar(select_control("Competition", ["Premier League", "Champions League"]), select_control("Season", ["2026 / 27", "2025 / 26"]), select_control("Matchday", ["Matchday 08", "Matchday 09"])),
        html.Div([match_header()], className="full-width-row"),
        html.Div([metric_card("Home win probability", "42%", "Pre-match model"), metric_card("Expected goals", "2.8", "Combined xG"), metric_card("Match momentum", "+18", "Arsenal advantage")], className="metric-grid"),
        html.Div([graph_card("Win probability gauge", gauge_figure()), graph_card("Cumulative xG timeline", xg_timeline_figure()), graph_card("Match momentum", momentum_figure(), "compact")], className="card-grid three-up"),
        html.Div([graph_card("Tactical lineups pitch", pitch_figure(), "large"), graph_card("Stat comparison bars", comparison_figure(), "large")], className="card-grid two-up"),
        html.Div([graph_card("Pass network graph", pass_network_figure(), "large"), graph_card("Substitution timeline", momentum_figure(), "large")], className="card-grid two-up"),
    ])


def team_analytics():
    return html.Div([
        section_heading("02 / TEAM ANALYTICS", "Team style, measured", "Compare the signals that shape a full season rather than a single result."),
        filter_bar(select_control("Team", ["Arsenal", "Chelsea", "Real Madrid"]), select_control("Timeframe", ["Full season", "Last 5 matches", "Custom date"])),
        html.Div([metric_card("Expected points", "24.6", "Actual: 22 pts"), metric_card("xG for / against", "1.84 / 0.92", "+0.92 differential"), metric_card("Pressing intensity", "8.7 PPDA", "High-turnovers: 11.2"), metric_card("Build-up efficiency", "14.8", "Passes per possession")], className="metric-grid four-up"),
        html.Div([graph_card("Tactical radar profile", radar_figure(), "large"), graph_card("Season shot map", scatter_figure(), "large")], className="card-grid two-up"),
        html.Div([graph_card("Build-up vs counter", phase_figure()), graph_card("Defensive territory", heatmap_figure())], className="card-grid two-up"),
    ])


def player_spotlight():
    return html.Div([
        section_heading("03 / PLAYER SPOTLIGHT", "One player, full context", "A focused surface for profile, percentile, form, and spatial action views."),
        filter_bar(select_control("Player", ["Enzo Fernandez", "Bukayo Saka", "William Saliba"]), select_control("Position group", ["All", "Attackers", "Midfielders", "Defenders", "Goalkeepers"])),
        html.Div([html.Div([html.Div("27", className="player-number"), html.Div("Enzo", className="player-first"), html.Div("Fernandez", className="player-last"), html.Div("CENTRAL MIDFIELDER  |  CHELSEA", className="eyebrow")], className="player-copy"), html.Div("PLAYER HERO", className="hero-asset-placeholder")], className="player-hero"),
        html.Div([metric_card("Non-penalty xG / 90", "0.18", "79th percentile"), metric_card("xA / 90", "0.31", "86th percentile"), metric_card("Progressive carries / 90", "4.8", "72nd percentile")], className="metric-grid three-up"),
        html.Div([graph_card("Percentile radar", player_radar_figure(), "large"), graph_card("Form trend", form_figure(), "large")], className="card-grid two-up"),
        html.Div([graph_card("Touch heatmap", heatmap_figure()), graph_card("Pass sonar", sonar_figure()), graph_card("Shot execution map", shot_figure())], className="card-grid three-up"),
    ])


def league_intelligence():
    return html.Div([
        section_heading("04 / LEAGUE INTELLIGENCE", "The table behind the table", "Expected standings, efficiency benchmarks, and leaderboard scaffolding."),
        filter_bar(select_control("League", ["Premier League", "La Liga", "Serie A", "Champions League"]), select_control("Season", ["2026 / 27", "2025 / 26"])),
        html.Div([html.Div([html.Div([html.H3("Expected standings table", className="card-title"), html.Span("Dummy data", className="status-chip")], className="card-heading"), league_table()], className="dashboard-card")], className="full-width-row"),
        html.Div([graph_card("League benchmark matrix", scatter_figure(), "large"), graph_card("Efficiency curve", phase_figure(), "large")], className="card-grid two-up"),
        html.Div([leaderboard_table("Golden Boot xG", [{"Rank": 1, "Player": "Haaland", "xG": 8.4, "Goals": 7}, {"Rank": 2, "Player": "Saka", "xG": 6.8, "Goals": 6}, {"Rank": 3, "Player": "Havertz", "xG": 5.9, "Goals": 5}], "TOP SCORERS"), leaderboard_table("Playmaker rankings", [{"Rank": 1, "Player": "Odegaard", "xA": 4.8, "Assists": 5}, {"Rank": 2, "Player": "Palmer", "xA": 4.4, "Assists": 4}, {"Rank": 3, "Player": "De Bruyne", "xA": 4.1, "Assists": 4}], "EXPECTED ASSISTS")], className="card-grid two-up"),
    ])


def pitch_lab():
    return html.Div([
        section_heading("05 / ADVANCED PITCH LAB", "See the space between actions", "A prepared workspace for overlays, frames, passing lanes, and set pieces."),
        filter_bar(select_control("Metric overlay", ["Expected threat xT", "Defensive pressure", "Line breaking"]), select_control("Pitch zone", ["18-zone matrix", "Half-space", "Zone 14"])),
        html.Div([graph_card("Pitch zone grid", zone_figure(), "large"), graph_card("Frame-by-frame tracker", tracker_figure(), "large")], className="card-grid two-up"),
        html.Div([graph_card("Passing lane visualizer", lane_figure()), graph_card("Corner delivery heatmap", zone_figure()), graph_card("Free kick threat map", shot_figure())], className="card-grid three-up"),
    ])


def data_explorer():
    return html.Div([
        section_heading("06 / DATA EXPLORER", "The raw signal layer", "Filter, inspect, and prepare event-level data for export."),
        html.Div([
            html.Div([html.Div("EVENT FILTER BUILDER", className="section-kicker"), html.Div("5 rows / 15 fields", className="filter-count")], className="builder-heading"),
            html.Div([
                select_control("Season", ["2026 / 27", "2025 / 26"]),
                select_control("Team", ["All teams", "Arsenal", "Manchester City"]),
                select_control("Event type", ["All events", "Pass", "Shot", "Pressure"]),
                html.Div([html.Label("Min minutes played", className="control-label"), dcc.Input(type="number", value=0, min=0, max=90, step=1, className="number-input")], className="filter-control compact-control"),
            ], className="builder-controls"),
            html.Div([
                html.Label("Column visibility", className="control-label"),
                dcc.Checklist(options=[{"label": "Core event", "value": "core"}, {"label": "Action metrics", "value": "metrics"}], value=["core", "metrics"], inline=True, className="column-checklist"),
            ], className="column-toggle"),
        ], className="explorer-builder"),
        html.Div([
            html.Div([html.Div("SOURCE", className="schema-label"), html.Div("events_cleaned", className="schema-value")], className="schema-stat"),
            html.Div([html.Div("PRIMARY KEY", className="schema-label"), html.Div("id", className="schema-value")], className="schema-stat"),
            html.Div([html.Div("EVENTS LOADED", className="schema-label"), html.Div("5 dummy rows", className="schema-value")], className="schema-stat"),
            html.Div([html.Div("SCHEMA STATUS", className="schema-label"), html.Div("MATCHED", className="schema-value schema-ok")], className="schema-stat"),
        ], className="explorer-summary"),
        html.Div([html.Div([html.H3("Master event data", className="card-title"), html.Span("StatsBomb schema", className="status-chip")], className="card-heading"), html.Div(event_table(), className="table-shell")], className="dashboard-card"),
        html.Div([html.Div("5 rows ready for export", className="export-note"), html.Div([dbc.Button("Export CSV", className="action-button"), dbc.Button("Export Excel", className="action-button"), dbc.Button("Export plot PNG", className="action-button")], className="export-actions")], className="export-bar"),
    ])


tab_content = [match_center, team_analytics, player_spotlight, league_intelligence, pitch_lab, data_explorer]

app.layout = html.Div([
    html.Aside([
        html.Div("PP", className="brand-mark"),
        html.Div("PITCHPULSE", className="brand-name"),
        html.Nav([
            html.Button([
                html.Span(number, className="nav-number"),
                html.Span(label),
            ], id=f"nav-tab-{index}", className="nav-item active" if index == 1 else "nav-item", n_clicks=0)
            for index, (number, label) in enumerate(NAV_ITEMS, start=1)
        ]),
        html.Div([html.Div("SYSTEM STATUS", className="eyebrow"), html.Div("MODEL READY", className="status-online")], className="sidebar-footer"),
    ], className="app-sidebar"),
    html.Main([
        html.Header([html.Div([html.Div("FOOTBALL INTELLIGENCE PLATFORM", className="eyebrow"), html.H1("Match Center", id="page-title", className="page-title")]), html.Div([html.Span("LIVE WORKSPACE", className="live-pill"), html.Button("Export view", className="header-button")], className="header-actions")], className="topbar"),
        dcc.Tabs(id="main-tabs", value="tab-1", children=[dcc.Tab(label=f"{number}  {label}", value=f"tab-{index}", className="dashboard-tab", selected_className="dashboard-tab selected") for index, (number, label) in enumerate(NAV_ITEMS, start=1)], className="dashboard-tabs"),
        html.Div(match_center(), id="tab-content", className="tab-panel workspace-shell"),
    ], className="main-content"),
], className="app-container")


@app.callback(Output("tab-content", "children"), Input("main-tabs", "value"))
def render_tab(tab_value):
    tab_index = int(tab_value.split("-")[1]) - 1
    return tab_content[tab_index]()


@app.callback(
    Output("main-tabs", "value"),
    [Input(f"nav-tab-{index}", "n_clicks") for index in range(1, len(NAV_ITEMS) + 1)],
)
def navigate_from_sidebar(*clicks):
    if ctx.triggered_id is None:
        return "tab-1"
    return ctx.triggered_id.replace("nav-", "")


@app.callback(
    [
        Output("page-title", "children"),
        *[Output(f"nav-tab-{index}", "className") for index in range(1, len(NAV_ITEMS) + 1)],
    ],
    Input("main-tabs", "value"),
)
def sync_navigation(tab_value):
    tab_index = int(tab_value.split("-")[1])
    nav_classes = tuple("nav-item active" if index == tab_index else "nav-item" for index in range(1, len(NAV_ITEMS) + 1))
    return (TAB_TITLES[tab_index - 1], *nav_classes)

if __name__ == "__main__":
    app.run(debug=True)