import os
import dash
from dash import html, dcc
import dash_bootstrap_components as dbc

app = dash.Dash(__name__, external_stylesheets=[dbc.themes.DARKLY])
app.title = "Player Analytics Spotlight"

# Asset Paths
HERO_IMG = "/assets/images/hero_cutouts/chalobah_27.png"
CREST_CHELSEA = "/assets/images/team_badges/chelsea.png"

# 1. Left Icon Navigation Sidebar
sidebar = html.Div([
    html.Button("⚽", className="nav-icon-btn active"),
    html.Button("🏟️", className="nav-icon-btn"),
    html.Button("👥", className="nav-icon-btn"),
    html.Button("📅", className="nav-icon-btn"),
    html.Button("🔔", className="nav-icon-btn"),
], className="icon-sidebar")

# 2. Match Feed Component (Right Floating Glass Overlay)
def create_match_row(home_code, home_score, away_score, away_code, rating):
    return html.Div([
        html.Div([
            html.Span(home_code, className="team-code"),
            html.Span(f"{home_score} : {away_score}", className="match-score"),
            html.Span(away_code, className="team-code"),
        ], className="d-flex justify-content-between align-items-center"),
        html.Div(f"{rating} ★", className="rating-pill")
    ], className="match-card-row mb-2")

match_feed = html.Div([
    html.Div([
        html.H6("Premier League", className="m-0 text-white fw-bold"),
        html.Span("📊", className="text-muted")
    ], className="d-flex justify-content-between align-items-center mb-3"),
    create_match_row("CRY", 0, 2, "FUL", "7.3"),
    create_match_row("AVL", 2, 2, "CRY", "6.7"),
    create_match_row("CRY", 1, 1, "NEW", "7.2"),
    create_match_row("IPS", 0, 1, "CRY", "6.4"),
    create_match_row("CRY", 2, 2, "NEW", "7.0"),
], className="glass-panel-right")

# 3. Bottom-Left Floating KPI Card
accuracy_kpi = html.Div([
    html.Div([
        html.Img(src=CREST_CHELSEA, className="mini-badge"),
        html.Span("📈", className="sparkline-placeholder")
    ], className="kpi-header-pill mb-2"),
    html.H1("68%", className="kpi-value text-white m-0"),
    html.P("Transmission accuracy indicator", className="kpi-label text-muted m-0")
], className="glass-panel-kpi")

# Main Page Layout Assembly
app.layout = html.Div([
    sidebar,
    html.Div([
        # Top Header Bar
        html.Div([
            html.A("< All Players", href="#", className="top-nav-link"),
            html.A("Next Player >", href="#", className="top-nav-link"),
        ], className="d-flex justify-content-between p-4"),
        
        # Player Hero Typography
        html.Div([
            html.P("Number 27", className="text-muted mb-1 fs-5"),
            html.H1(["Trevoh ", html.Img(src=CREST_CHELSEA, className="inline-crest")], className="hero-title"),
            html.H1("Chalobah", className="hero-title"),
        ], className="hero-text-container"),
        
        # Transparent Cutout Player Graphic
        html.Img(src=HERO_IMG, className="hero-player-image"),
        
        # Floating Overlays
        accuracy_kpi,
        match_feed
    ], className="main-content-canvas")
], className="app-container", style={"fontFamily": "'Premier Sans', sans-serif"})

if __name__ == "__main__":
    app.run(debug=True)