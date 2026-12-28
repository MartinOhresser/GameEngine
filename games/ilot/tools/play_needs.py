#!/usr/bin/env python3
"""Writes the scenarios of hunger and thirst (needs.py), playing them with play.py's player.

    python3 games/ilot/tools/play_needs.py path/to/gerun [part of a scenario's name]

A scenario does not wait twenty minutes: the action parch, bound to nothing, leaves the thirst at its last drop."""

import math
import sys

import needs
from play import (CABIN, SHELTER, SHORE, Player, boards, builds, burns, catches, comes_back, cuts, drinks, eats_shells, gathers,
                  gathers_wood,
                  houses, knaps, leaves, lights, makes_rod, mends, skips_to)

SACK = "sack.reserve.Stash.held"


def faints(p, said="woke_alone"):
    """Nothing left to drink: out, carried somewhere, awake. Returns where one fell and where one wakes.
    said: what is said then."""
    fell = p.body()
    p.press("parch", 2, 0).wait(12)
    if p.see("world.postfx.Effects.blur") < 0.7:
        p.fail(f"the view is not blurred: {p.see('world.postfx.Effects.blur')}")
    p.then("world.postfx.Effects.blur >= 0.7")
    hour = p.see("world.blend.Blend.now")
    p.until("may_faint.toggle.Toggle.on", lambda on: not on, 600)
    p.until("may_faint.toggle.Toggle.on", bool, 900).wait(60)
    if p.see("world.blend.Blend.now") < hour + needs.AWAY - 0.1:
        p.fail(f"no time has gone by: {hour} then {p.see('world.blend.Blend.now')}")
    told = f"starts_{said}.dialogue.Start.times"
    p.until(told, lambda times: times > 0, 300).then(f"{told} >= 1")
    return fell, p.body()


def near(p, at, name, within=2.5):
    spot = p.see(f"{name}.transform3d.Position.x", f"{name}.transform3d.Position.z")
    if None in spot:
        spot = p.places[name]["x"], p.places[name]["z"]
    if math.dist((at[0], at[2]), spot) > within:
        p.fail(f"woke at {at}, {name} is at {spot}")


def takes_back(p, fell, many, kind="wood"):
    """Back to where one fell: the sack is there, and gives back what was carried."""
    p.go(fell[0], fell[2], 1.6).look(fell[0], fell[1] - 0.9, fell[2]).press("use", 2, 30)
    amount = f"{kind}.reserve.Reserve.amount"
    if p.see(SACK) != 0 or p.see(amount) < many:
        p.fail(f"the sack still holds {p.see(SACK)}, {kind} {p.see(amount)}")
    return p.then(f"{SACK} == 0").then(f"{amount} >= {many}")


def the_sack_on_the_beach(gerun):
    """Before any shelter: the wood stays where one fell, one wakes where the first morning began, and takes it back.
    The play is saved with the sack on the ground, and taken up again."""
    p = gathers(Player(gerun, "the_sack_on_the_beach", "Fainting before any shelter, saved, and the sack taken back."))
    p.wait(60)
    wood = p.see("wood.reserve.Reserve.amount")
    fell, woke = faints(p)
    near(p, woke, "wake_on_the_beach")
    p.then("wood.reserve.Reserve.amount == 0").then(f"{SACK} >= {wood}").then("thirst.reserve.Reserve.amount >= 45")
    p.wait(300)
    comes_back(leaves(p)).then(f"{SACK} >= {wood}")
    return takes_back(p, fell, wood).written()


def the_sack_by_the_fire(gerun):
    """The fire lit and nothing built: one wakes by the fire."""
    p = eats_shells(lights(knaps(gathers(Player(gerun, "the_sack_by_the_fire", "Fainting once the fire burns.")))))
    p.on("step_water").wait(60).go(p.places["fire"]["x"] - 9, p.places["fire"]["z"] - 9, 2)
    fell, woke = faints(p)
    near(p, woke, "fire")
    return p.then("thirst.reserve.Reserve.amount >= 45").written()


def the_sack_and_the_shelter(gerun):
    """The palm shelter built: one wakes under its roof."""
    p = skips_to(Player(gerun, "the_sack_and_the_shelter", "Fainting once the shelter stands."), "shelter")
    gathers_wood(p, 4, 6)
    builds(p, *SHELTER, (1, 5), "has_shelter", "shelter").wait(120)
    fell, woke = faints(p)
    if math.dist((woke[0], woke[2]), SHELTER) > 2:
        p.fail(f"woke at {woke}, the shelter is at {SHELTER}")
    return p.then("carried_back.checkpoint.Return.rank == %d" % needs.SHELTER).written()


def the_water_kept(gerun):
    """Water boiled and kept goes in the sack with the rest; taken back, C drinks it."""
    p = drinks(eats_shells(lights(knaps(gathers(
        Player(gerun, "the_water_kept", "The water kept, lost, taken back and drunk."))))))
    water = "water.reserve.Reserve.amount"
    kept = p.wait(60).see(water)
    if kept < 1:
        p.fail(f"no water is kept: {kept}")
    fell, _ = faints(p)
    p.then(f"{water} == 0")
    takes_back(p, fell, kept, "water")
    thirst = p.see("thirst.reserve.Reserve.amount")
    p.press("consume", 2, 30)
    if p.see(water) != kept - 1 or p.see("thirst.reserve.Reserve.amount") < thirst + 30:
        p.fail(f"not drunk: water {p.see(water)}, thirst {p.see('thirst.reserve.Reserve.amount')}")
    return p.then(f"{water} == {int(kept) - 1}").then("thirst.reserve.Reserve.amount >= 80").written()


def the_sack_and_the_cabin(gerun):
    """The cabin built: one wakes inside it."""
    p = cuts(skips_to(Player(gerun, "the_sack_and_the_cabin", "Fainting once the cabin stands."), "cabin"))
    houses(p).wait(120)
    wood = p.see("wood.reserve.Reserve.amount")
    if wood == 0:
        p.go(p.places["driftwood_10"]["x"], p.places["driftwood_10"]["z"], 1.6)
        p.take("driftwood_10")
        wood = p.see("wood.reserve.Reserve.amount")
    fell, woke = faints(p)
    if math.dist((woke[0], woke[2]), CABIN) > 1.5:
        p.fail(f"woke at {woke}, the cabin is at {CABIN}")
    return p.then("carried_back.checkpoint.Return.rank == %d" % needs.CABIN).then(f"{SACK} > 0").written()


def the_thirst_waits_in_the_boat(gerun):
    """Nothing left to drink aboard: one stays up, faints once ashore, and can board again."""
    p = skips_to(Player(gerun, "the_thirst_waits_in_the_boat", "Nothing to drink at the oars: one faints once ashore."),
                 "boat")
    boards(mends(p))
    p.press("parch", 2, 0).wait(400)
    if p.see("walker.ride3d.Rider.stage") != 2 or not p.is_on("may_faint"):
        p.fail("fainted aboard")
    p.then("walker.ride3d.Rider.stage == 2").then("thirst.reserve.Reserve.amount == 0")
    p.press("home", 2, 0).until("may_faint.toggle.Toggle.on", lambda on: not on, 900)
    p.until("may_faint.toggle.Toggle.on", bool, 900).wait(60)
    p.then("thirst.reserve.Reserve.amount >= 45")
    return boards(p).written()


def the_end_is_not_cut_short(gerun):
    """Nearly nothing left to drink as the great fire is lit: the raft comes and is met, no one drops. Once it has
    landed the gauge empties again."""
    p = skips_to(Player(gerun, "the_end_is_not_cut_short", "Parched as the great fire is lit: no one faints."), "beacon")
    thirst = "thirst.reserve.Reserve"
    p.press("parch", 2, 0)
    burns(p)
    if p.see("starts_woke_alone.dialogue.Start.times") or p.see(f"{thirst}.amount") < needs.SPOKEN:
        p.fail(f"fainted or not brought back: {p.see(f'{thirst}.amount')}")
    p.then("starts_woke_alone.dialogue.Start.times == 0").then(f"{thirst}.amount >= {needs.SPOKEN}")
    before = p.see(f"{thirst}.amount")
    p.wait(1200)
    if not p.see(f"{thirst}.amount") < before:
        p.fail("the gauge no longer empties")
    return p.then(f"{thirst}.drain > 0").written()


def the_line_left_out(gerun):
    """Fainting with the line in the water: awake, one fishes again."""
    p = makes_rod(drinks(eats_shells(lights(knaps(gathers(
        Player(gerun, "the_line_left_out", "Fainting while fishing, then a catch.")))))))
    p.on("step_fish")
    p.go(SHORE[0] - 1, SHORE[1], 0.8).look(SHORE[0] + 12, 0, SHORE[1]).hold("act", 50).wait(90)
    faints(p)
    p.go(SHORE[0] - 1, SHORE[1], 0.8).look(SHORE[0] + 12, 0, SHORE[1])
    return catches(p, 1).then("fish.reserve.Reserve.amount >= 1").written()


def the_sack_and_she_finds_us(gerun):
    """Maelle ashore: she is the one who brought the castaway home."""
    p = skips_to(Player(gerun, "the_sack_and_she_finds_us", "Fainting once Maelle is ashore."), "settle")
    p.wait(120)
    faints(p, "woke_found")
    return p.then("starts_woke_alone.dialogue.Start.times == 0").then("thirst.reserve.Reserve.amount >= 45").written()


PLAYED = {name: made for name, made in list(globals().items()) if name.startswith("the_")}

if __name__ == "__main__":
    wanted = sys.argv[2] if len(sys.argv) > 2 else ""
    for name, made in PLAYED.items():
        if wanted in name:
            made(sys.argv[1])
            print(f"wrote {name}", flush=True)
