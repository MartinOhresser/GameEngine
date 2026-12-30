#!/usr/bin/env python3
"""Plays the yards of gestes3d (bakery.py, camp.py) as someone who sees what they do, and writes the scenarios.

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


# ------------------------------------------------------------------------------------------ the camp
HUNGER, THIRST, SIPS, BASIN = (f"{one}.reserve.Reserve.amount" for one in ("hunger", "thirst", "flask_water", "basin_water"))


class Camper(Doer):
    CARRIED, LOAD, KILOS = "bag_{}", "bag", {"bread": 1}
    WRITER = "tools/play_yards.py"


def at_pond(p):
    return p.go(-1.2, 1, 0.3).look(-2.4, 0.1, 1)


def at_basin(p):
    return p.go(1.6, 1, 0.3).look(3, 0.8, 1)


def drinks_the_pond(gerun):
    p = Camper(gerun, GAME, "camp_drinks_the_pond", "The pond fills the flask, and its water upsets the stomach: hunger goes three times as fast for a while. Bread is eaten, and refused once one is full.", "camp")
    p.take("bread_1", "bread_2", "flask_lies")
    calm = p.see("hunger.reserve.Reserve.drain")
    in_hand(at_pond(p), "flask").press("use", 2, 12).then(f"{SIPS} == 3").then("flask_raw.toggle.Toggle.on == true")
    before = p.see(THIRST)
    p.press("act", 2, 45).then(f"{SIPS} == 2").then(f"{THIRST} > {before + 20:.0f}").then(f"hunger.reserve.Reserve.drain > {2.9 * calm:.2f}")
    p.until("belly.reserve.Reserve.amount", lambda left: left == 0).then(f"hunger.reserve.Reserve.drain < {1.1 * calm:.2f}")
    in_hand(p, "bread").press("act", 2, 12).press("act", 2, 12)
    return p.then(f"{HUNGER} > 80").then(f"{HUNGER} <= 100").written()


def sleeps_dry(gerun):
    p = Camper(gerun, GAME, "camp_sleeps", "One may lie down from the evening on, and wakes up in the morning; the damp of the night is in the basin, and that water is good.", "camp")
    p.take("bread_1", "flask_lies").then("may_rest.toggle.Toggle.on == false")
    in_hand(p, "bread").press("act", 2, 12)
    at_pond(p).press("use", 2, 12)
    p.go(0, -2.6, 0.3).on("may_rest").look(0, 0.4, -4.6).press("use", 2, 60).then("held_still.toggle.Toggle.on == true")
    p.until("turn.rules.Number.value", lambda hour: hour < 7).until("held_still.toggle.Toggle.on", lambda still: not still)
    p.then("is_night.toggle.Toggle.on == false").then(f"{BASIN} == 2").then("world.blend.Blend.now > 29.5")
    in_hand(at_basin(p), "flask").press("use", 2, 12)
    return p.then(f"{SIPS} == 2").then(f"{BASIN} == 0").then("flask_raw.toggle.Toggle.on == false").written()


def rained_on(gerun):
    p = Camper(gerun, GAME, "camp_is_rained_on", "Awake at night: the sky closes in before the rain, the rain fills the basin, and stops by itself.", "camp")
    p.take("bread_1")
    at_pond(p).press("use", 2, 12)
    in_hand(p, "bread").press("act", 2, 12)
    p.on("rain_due", 900).until("front.rules.Number.value", lambda dark: dark > 0.2, 900).then("weather.rules.Number.value == 0")
    p.on("raining", 900).until(BASIN, lambda water: water == 6, 300)
    p.then("is_night.toggle.Toggle.on == true").then("weather.rules.Number.value > 0.5")
    at_basin(p).press("use", 2, 12).then(f"{BASIN} == 5")
    return p.until("raining.toggle.Toggle.on", lambda rains: not rains, 900).then("raining.toggle.Toggle.on == false").written()


def faints(gerun):
    p = Camper(gerun, GAME, "camp_faints", "Nothing is drunk: one faints, wakes up in the tent half fed, and what was carried waits where one fell.", "camp")
    p.take("bread_1", "bread_2").then("bag_bread.reserve.Reserve.amount == 2")
    p.until(THIRST, lambda left: left == 0, 1200).until("carried_back.checkpoint.Return.rank", lambda rank: rank == 1).wait(170)
    p.then("bag_bread.reserve.Reserve.amount == 0").then("sack_waits.toggle.Toggle.on == true").then(f"{THIRST} > 40").then("player.transform3d.Position.z < -2")
    at = p.see("sack.transform3d.Position.x", "sack.transform3d.Position.z")
    p.go(*at, 1.4).look(at[0], 0.2, at[1]).press("use", 2, 12)
    return p.then("bag_bread.reserve.Reserve.amount == 2").then("sack_waits.toggle.Toggle.on == false").written()


PLAYED = {"bakery_bakes_and_hangs": bakes_and_hangs, "camp_drinks_the_pond": drinks_the_pond, "camp_sleeps": sleeps_dry, "camp_is_rained_on": rained_on,
          "camp_faints": faints}

if __name__ == "__main__":
    all_of(PLAYED, __file__)
