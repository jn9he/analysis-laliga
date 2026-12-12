#!/usr/bin/env python3
"""Generate Villarreal's pressure and ball-winning map vs Real Madrid."""

from pathlib import Path

from pressure_map_sevilla_real_madrid import main


ROOT = Path(__file__).resolve().parents[1]
INPUT = (
    ROOT
    / "laliga_2015_16_games"
    / "match_3825695_Villarreal_1-0_Real_Madrid_event_data.csv"
)
OUTPUT = Path(__file__).with_name("pressure_map_villarreal_real_madrid.webp")

VILLARREAL_PALETTE = {
    "primary": "#005187",
    "recovery": "#FFE667",
    "tackle": "#E70005",
    "background": "#d6e4c3",
    "marker_edge": "#FFFFFF",
    "text": "#000000",
    "contour": "#005187",
    "heat_low": "#FFFFFF",
    "heat_mid": "#FFE667",
    "heat_high": "#005187",
    "heat_peak": "#E70005",
}


if __name__ == "__main__":
    main(
        default_input=INPUT,
        default_output=OUTPUT,
        default_team="Villarreal",
        match_description="Villarreal 1–0 Real Madrid",
        palette=VILLARREAL_PALETTE,
    )
