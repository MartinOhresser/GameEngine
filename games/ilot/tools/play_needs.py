#!/usr/bin/env python3
"""Writes the scenarios of hunger and thirst (needs.py), as play_cases.py does, each from the play that the whole age left before one
of its parts.

    python3 games/ilot/tools/play_needs.py path/to/gerun [part of a scenario's name] [--keep]

A scenario does not wait twenty minutes: the action parch, bound to nothing, leaves the thirst at its last drop."""

import math

import needs
from gamekit.deeds import amount, boards
from gamekit.robot import all_of
from play import FOOT, SHORE, burns, fishes, picks
from play_cases import AMOUNT, ON, comes_back, faints, starts

THIRST, SACK = f"thirst.{AMOUNT}", "sack.reserve.Stash.held"
WAY = ((4.0, 23.0), (-5.0, 29.0))      # where the way to the spring turns


def wakes(p, near, within, said="woke_alone"):
    """One faints here, is told so (said), and comes to near a place. Returns where one fell."""
    hour = p.see("world.blend.Blend.now")
    fell, woke = faints(p, clouds=True), p.body()
    if p.see("world.blend.Blend.now") < hour + needs.AWAY - 0.1:
        p.fail(f"no time has gone by: {hour} then {p.see('world.blend.Blend.now')}")
    told = f"starts_{said}.dialogue.Start.times"
    p.until(told, bool, 300).then(f"{told} >= 1").then(f"{THIRST} >= 45")
    if math.dist((woke[0], woke[2]), near) > within:
        p.fail(f"woke at {woke}, not near {near}")
    return fell


def takes_back(p, fell, kind, many):
    """Back to where one fell: the sack is there, and gives back what was carried."""
    p.go(fell[0], fell[2], 1.6).look(fell[0], fell[1] - 0.9, fell[2]).press("use", 2, 30)
    if p.see(SACK) != 0 or amount(p, kind) < many:
        p.fail(f"the sack still holds {p.see(SACK)}, {kind} {amount(p, kind)}")
    return p.then(f"{SACK} == 0").then(f"carried_{kind}.{AMOUNT} >= {many:g}")


def the_sack_on_the_beach(gerun):
    p = starts(gerun, "the_sack_on_the_beach", "Fainting before any fire, the play left with the sack on the ground, and the sack taken back.", "lights")
    picks(p, "driftwood_", "stick", 3)
    p.go(p.places["driftwood_1"]["x"], p.places["driftwood_1"]["z"] - 12)
    many = amount(p, "stick")
    at = p.see("wake_on_the_beach.transform3d.Position.x", "wake_on_the_beach.transform3d.Position.z")
    fell = wakes(p, at, 2.5)
    p.then(f"carried_stick.{AMOUNT} == 0").then(f"{SACK} >= {many:g}").wait(300)
    comes_back(p).then(f"{SACK} >= {many:g}")
    return takes_back(p, fell, "stick", many).written()


def the_sack_by_the_fire(gerun):
    p = starts(gerun, "the_sack_by_the_fire", "Fainting once the fire burns: one wakes by it.", "quenches")
    p.go(p.places["fire"]["x"] + 4, p.places["fire"]["z"] - 9, 2)
    wakes(p, p.stands["fire"], 2.5)
    return p.written()


def the_sack_and_the_shelter(gerun):
    p = starts(gerun, "the_sack_and_the_shelter", "Fainting once the shelter stands: one wakes under its roof.", "works_wood")
    p.go(p.places["fire"]["x"] + 4, p.places["fire"]["z"] - 9, 2)
    wakes(p, p.stands["shelter"], 2)
    return p.then(f"carried_back.checkpoint.Return.rank == {needs.SHELTER}").written()


def the_sack_and_the_cabin(gerun):
    p = starts(gerun, "the_sack_and_the_cabin", "Fainting once the cabin stands: one wakes inside it.", "sleeps")
    p.go(p.places["fire"]["x"] + 4, p.places["fire"]["z"] - 9, 2)
    wakes(p, p.stands["cabin"], 1.5)
    return p.then(f"carried_back.checkpoint.Return.rank == {needs.CABIN}").written()


def the_sack_and_she_finds_us(gerun):
    p = starts(gerun, "the_sack_and_she_finds_us", "Fainting once Maelle is ashore: she is the one who says so.", "hangs_up")
    p.go(p.places["fire"]["x"] + 4, p.places["fire"]["z"] - 9, 2)
    faints(p)
    p.until("starts_woke_found.dialogue.Start.times", bool, 300)
    return p.then("starts_woke_found.dialogue.Start.times >= 1").then("starts_woke_alone.dialogue.Start.times == 0").written()


def the_thirst_waits_in_the_boat(gerun):
    p = starts(gerun, "the_thirst_waits_in_the_boat", "Nothing to drink at the oars: one stays up, faints once ashore, and can board again.", "rescues")
    boards(p)
    p.press("parch", 2, 0).wait(400)
    if p.see("walker.ride3d.Rider.stage") != 2 or not p.is_on("may_faint"):
        p.fail("fainted aboard")
    p.then("walker.ride3d.Rider.stage == 2").then(f"{THIRST} == 0")
    p.press("cancel", 2, 0).until(f"may_faint.{ON}", lambda on: not on, 900)
    p.until(f"may_faint.{ON}", bool, 900).wait(60).then(f"{THIRST} >= 45")
    return boards(p).written()


def the_end_is_not_cut_short(gerun):
    p = starts(gerun, "the_end_is_not_cut_short", "Parched as the great fire is lit: no one faints, and the gauge empties again once the raft has landed.", "burns")
    p.go(*p.stands["beacon"], 3.4)
    while not p.is_on("night_falls"):
        p.wait(60)
    p.press("parch", 2, 0)
    burns(p)
    if p.see("starts_woke_alone.dialogue.Start.times", "starts_woke_found.dialogue.Start.times") != [0, 0] or p.see(THIRST) < needs.SPOKEN:
        p.fail(f"fainted or not brought back: {p.see(THIRST)}")
    p.then(f"{THIRST} >= {needs.SPOKEN}")
    before = p.see(THIRST)
    p.wait(1200)
    return p.then("thirst.reserve.Reserve.drain > 0").written() if p.see(THIRST) < before else p.fail("the gauge no longer empties")


def the_line_left_out(gerun):
    p = starts(gerun, "the_line_left_out", "Fainting with the line in the water, then a catch.", "shelters")
    p.press("take_rod", 2, 24).go(SHORE[0] - 1, SHORE[1], 0.8).look(SHORE[0] + 12, 0, SHORE[1]).hold("act", 50).wait(90)
    faints(p)
    return fishes(p, 1).then(f"carried_fish.{AMOUNT} >= 1").written()


def the_raw_water(gerun):
    p = starts(gerun, "the_raw_water", "Up to the spring by the way, a drink there, and the stomach that pays for it.", "shelters")
    p.go(*FOOT, 1.2)
    for x, z in WAY:
        p.climb(x, z, 1.5)
    at, before = p.places["spring"], p.see(THIRST)
    p.climb(at["x"] + 1.4, at["z"], 1.9).look(at["x"] + 0.8, at["y"] - 0.2, at["z"]).press("use", 2, 30)
    if p.see(THIRST) <= before:
        p.fail("nothing was drunk")
    p.on("belly_hurts").then(f"belly_hurts.{ON} == true").then(f"{THIRST} >= {before:.0f}")
    p.wait(int(needs.ACHES * 60) + 60)
    return p.then(f"belly_hurts.{ON} == false").written()


PLAYED = {name: made for name, made in list(globals().items()) if name.startswith("the_")}

if __name__ == "__main__":
    all_of(PLAYED, __file__)
