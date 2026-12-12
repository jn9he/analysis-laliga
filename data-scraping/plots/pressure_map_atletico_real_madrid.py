#!/usr/bin/env python3
"""Generate Atlético Madrid's pressure and ball-winning map vs Real Madrid."""

from pathlib import Path

from pressure_map_sevilla_real_madrid import main


ROOT = Path(__file__).resolve().parents[1]
INPUT = (
    ROOT
    / "laliga_2015_16_games"
    / "match_3825787_Real_Madrid_0-1_Atl_etico_Madrid_event_data.csv"
)
OUTPUT = Path(__file__).with_name("pressure_map_atletico_real_madrid.webp")

ATLETICO_PALETTE = {
    "primary": "#262F61",
    "recovery": "#FFFFFF",
    "tackle": "#CE3524",
    "background": "#d6e4c3",
    "marker_edge": "#262F61",
    "text": "#000000",
    "contour": "#262F61",
    "heat_low": "#FFFFFF",
    "heat_mid": "#262F61",
    "heat_high": "#CE3524",
    "heat_peak": "#CE3524",
}


if __name__ == "__main__":
    main(
        default_input=INPUT,
        default_output=OUTPUT,
        default_team="Atlético Madrid",
        match_description="Atlético Madrid 1–0 Real Madrid",
        palette=ATLETICO_PALETTE,
    )
