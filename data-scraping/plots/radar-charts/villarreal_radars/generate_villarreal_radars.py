#!/usr/bin/env python3
"""Generate Villarreal's win and season-average radar charts."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from playstyle_radar_engine import generate_team_radars


if __name__ == "__main__":
    generate_team_radars("villarreal", "Villarreal", Path(__file__).resolve().parent)
