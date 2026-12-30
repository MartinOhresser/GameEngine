#!/usr/bin/env python3
"""Plays the yards of gestes3d (bakery.py, quarry.py) as someone who sees what they do, and writes the scenarios.

    python3 games/gestes3d/tools/play_yards.py path/to/gerun [part of a scenario's name] [--keep]

It is the shortest example of tools/gamekit/robot.py and deeds.py, and the proof that they play another game than the one they were
first written for: nothing here is timed by hand. Then run make_assets.py, which lists the scenarios in the manifest."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
from gamekit.deeds import Doer, amount, in_hand, there  # noqa: E402
from gamekit.robot import all_of  # noqa: E402

GAME = Path(__file__).resolve().parent.parent
NUMBER, ON = "rules.Number.value", "toggle.Toggle.on"


class Baker(Doer):
    CARRIED, LOAD, KILOS = "tray_{}", "tray", {"dough": 1, "bread": 1, "wet_cloth": 1, "dry_cloth": 1}
    WRITER = "tools/play_yards.py"
    BESIDE = 1.5        # metres from the oven and from the line, to use them


def picks_all(p, start):
    """All there is of a name, the nearest first."""
    while name := there(p, start):
        p.take(name)
    return p


def before(p, name):
    """Before the oven or the line, looking at it."""
    at = p.places[name]
    return p.go(at["x"], at["z"] + p.BESIDE, 0.2).look(at["x"], 0.9, at["z"])


def bakes_and_hangs(gerun):
    p = Baker(gerun, GAME, "bakery_bakes_and_hangs", "All the dough is baked, in two batches, while the cloth dries on the line.", "bakery")
    picks_all(p, "dough_")
    picks_all(p, "cloth_")
    many = int(amount(p, "dough"))
    p.then(f"tray_dough.reserve.Reserve.amount == {many}")
    while amount(p, "bread") < many:
        while amount(p, "dough") and p.is_on("dough_room"):
            in_hand(before(p, "oven"), "dough").press("use", 2, 12)
        while amount(p, "wet_cloth"):       # (meanwhile)
            in_hand(before(p, "line"), "wet_cloth").press("use", 2, 12)
        before(p, "oven").until(f"all_done.{NUMBER}", lambda done: done == p.see(f"dough_laid.{NUMBER}"))
        while p.is_on("some_done"):
            p.press("use", 2, 12)
    before(p, "line").until("line_done.reserve.Reserve.amount", lambda dry: dry == 2).press("use", 2, 12)
    p.then(f"tray_bread.reserve.Reserve.amount == {many}").then("tray_dry_cloth.reserve.Reserve.amount == 2")
    return p.then(f"dough_laid.{NUMBER} == 0").then(f"on_line.{NUMBER} == 0").written()


PLAYED = {"bakery_bakes_and_hangs": bakes_and_hangs}

if __name__ == "__main__":
    all_of(PLAYED, __file__)
