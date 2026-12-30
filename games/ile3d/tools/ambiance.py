"""What makes the island of games/ile3d alive, next to its nature (make_island.py): the hours of
its day, the wind, the fire, the fireflies, and what is heard from where. Entities only, placed
from the points make_island.py gives. The light and the fire are those of tools/gamekit/skies.py.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

GAME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GAME.parents[1] / "tools"))
from gamekit import skies  # noqa: E402
from gamekit.entities import entity  # noqa: E402

# Taken from the island's own (games/ilot/tools/make_sounds.py), whose levels are already right
# together at volume 1.
SOUNDS = ["surf", "leaves", "crickets", "fire"]

DAY = 14400  # ticks in a day: four minutes
START = 6.3  # the hour the player wakes up at


def ambiance(at_fire, shore, jungle):
    """Everything but the sky: at_fire is the hearth, shore a point of the water's edge before the
    camp, jungle one well inside the trees behind it."""
    return [
        # The breeze comes from the sea.
        entity("wind", {"wind3d.Wind": {"yaw": 80, "speed": 0.6, "gust": 1.4, "gust_period": 8}}),
        skies.passing(DAY, START), *skies.fire(at_fire), *skies.fireflies((jungle[0] + 44, jungle[1])),
        *skies.heard(at_fire, (shore[0] + 12, shore[1]), jungle),
        entity("limit", {"particles3d.Budget": {"max": 400}}),
    ]


def make_sounds():
    for name in SOUNDS:
        shutil.copyfile(GAME.parent / "ilot" / "sounds" / f"{name}.wav",
                        GAME / "sounds" / f"{name}.wav")


def strays(path):
    """What in the light of a scene is not that of sky(): one line for each component that differs."""
    lines = Path(path).read_text(encoding="utf-8").split("\n")
    scene = json.loads("\n".join(line for line in lines if not line.lstrip().startswith("//")))
    found = {one.get("name"): one["components"] for one in scene["entities"] if "components" in one}
    light = ("light3d.Sky", "light3d.Sun", "light3d.Fog", "postfx.Effects", "blend.Key")
    ours = {one["name"]: one["components"] for one in skies.sky(START)}
    lines = [f"{name}: {part}" for name, parts in ours.items() for part in light
             if parts.get(part) != found.get(name, {}).get(part)]
    more = [name for name, parts in found.items() if name not in ours
            and (set(light[:4]) & set(parts) or parts.get("blend.Key", {}).get("of") == "day")]
    return lines + [f"{name}: not one of sky()" for name in more]


if __name__ == "__main__":
    # With scenes: says what in their light is not ours. Without: writes the sounds.
    for scene_path in sys.argv[1:]:
        print(scene_path, *(strays(scene_path) or ["the light of sky(), to the number"]), sep="\n  ")
    if len(sys.argv) == 1:
        make_sounds()
    sys.exit(any(strays(scene_path) for scene_path in sys.argv[1:]))
