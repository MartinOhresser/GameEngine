#!/usr/bin/env python3
"""Writes the scenarios of what may go wrong in games/ilot: two things at once, a thing taken apart while it serves, hands that are
full. Each is played by play.py's player, from the play that the whole age left before one of its parts (play.py says how).

    python3 games/ilot/tools/play_cases.py path/to/gerun [part of a scenario's name] [--keep]

They need those plays beside gerun: play the_whole_age first. What several begin with is played once as well (BEGINNINGS), and left
there in the same way."""

import sys

from play import Player, all_of, ground, strikes, tool

HOUR = "turn.rules.Number.value"


def beginning(name, since):
    """A play that others go on with, made of one that is there."""
    def kept(play):
        BEGINNINGS[name] = lambda gerun: play(Player(gerun, name, play.__doc__, since)).leaves(name)
        return play
    return kept


BEGINNINGS = {}


@beginning("dusk", "thanks")
def dusk(p):
    """Maelle has her cabin; the first night is about to come, that of the storm."""
    return p.wait(60).until(HOUR, lambda now: 19 < now < 19.2, 40000)


def starts(gerun, name, comment, since):
    left = Player.left.__get__(type("", (), {"gerun": gerun})())
    if since in BEGINNINGS and not left(since, "save").exists():
        BEGINNINGS[since](gerun)
    return Player(gerun, name, comment, since)


def takes_apart(p, name, done, near=1.7, up=0.5):
    """Blows of the hatchet on something that stands, until it is no more."""
    at = p.places[name]
    tool(p, "axe").go(at["x"], at["z"], near)
    for _ in range(12):
        p.look(at["x"], ground(at["x"], at["z"]) + up, at["z"])
        strikes(p, 1)
        if done():
            return p
    return p.fail(f"{name} still stands")


def the_storm_without_a_fire(gerun):
    p = starts(gerun, "the_storm_without_a_fire", "The fire is taken apart while the storm puts it out: the storm goes by all the same.", "dusk")
    p.on("fire_low_1", 6000)
    takes_apart(p, "fire", lambda: not p.is_on("fire_there_1"))
    p.until("storm_rages.toggle.Toggle.on", lambda on: not on, 1200)
    return p.on("may_rest", 600).then("storm_rages.toggle.Toggle.on == false").then("may_rest.toggle.Toggle.on == true").written()


PLAYED = {name: made for name, made in list(globals().items()) if name.startswith("the_")}

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[2] in BEGINNINGS:
        BEGINNINGS[sys.argv[2]](sys.argv[1])
    else:
        all_of(PLAYED, __file__)
