#!/usr/bin/env python3
"""Generate Villarreal's 2015/16 Real Madrid win analysis."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analyze_real_madrid_win_engine import main


if __name__ == "__main__":
    main("villarreal", "Villarreal")
