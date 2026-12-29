"""The small words the scripts of games/ilot are written with: those of tools/gamekit/entities.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
from gamekit.entities import *  # noqa: E402, F401, F403
