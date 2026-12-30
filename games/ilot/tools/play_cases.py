#!/usr/bin/env python3
"""Writes the scenarios of what may go wrong in games/ilot: two things at once, a thing taken apart while it serves, hands that are
full. Each is played by play.py's player, from the play that the whole age left before one of its parts (play.py says how).

    python3 games/ilot/tools/play_cases.py path/to/gerun [part of a scenario's name] [--keep]

They need those plays beside gerun: play the_whole_age first. What several begin with is played once as well (BEGINNINGS), and left
there in the same way."""

import sys

from play import (FOOT, HULL, Player, fetches, ground, lays_log, makes, meets, picks, rows_home, saws_log, stores_are)
from gamekit.deeds import amount, boards, clicks, crafts, in_hand, off_the_page, rows, stored, strikes, there, tool, turns_to
from gamekit.robot import all_of

HOUR, ON, AMOUNT = "turn.rules.Number.value", "toggle.Toggle.on", "reserve.Reserve.amount"
CARRY, STATE = "maelle_way.jobs.Worker.carry", "maelle_way.jobs.Worker.state"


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
    return slowly(p.wait(60), HOUR, lambda now: 19 < now < 19.2, 40000)


def starts(gerun, name, comment, since):
    left = Player.left.__get__(type("", (), {"gerun": gerun})())
    if since in BEGINNINGS and not left(since, "save").exists():
        BEGINNINGS[since](gerun)
    return Player(gerun, name, comment, since)


def takes_apart(p, name, done, near=1.7, up=0.5):
    """Blows of the hatchet on something that stands, until it is no more."""
    at = p.places[name]
    tool(p, "axe").go(at["x"], at["z"], near)
    for _ in range(24):
        p.look(at["x"], ground(at["x"], at["z"]) + up, at["z"])
        strikes(p, 1)
        if done():
            return p
    return p.fail(f"{name} still stands")


def the_storm_without_a_fire(gerun):
    p = starts(gerun, "the_storm_without_a_fire", "The fire is taken apart while the storm puts it out: the storm goes by all the same.", "dusk")
    slowly(p, f"fire_low_1.{ON}", bool, 6000)
    takes_apart(p, "fire", lambda: not p.is_on("fire_there_1"))
    p.until("storm_rages.toggle.Toggle.on", lambda on: not on, 1200)
    return p.on("may_rest", 600).then("storm_rages.toggle.Toggle.on == false").then("may_rest.toggle.Toggle.on == true").written()


def slowly(p, field, good, horizon, step=20):
    """Waits for something far off: looked at from time to time."""
    for _ in range(0, horizon, step):
        value = p.see(field)
        if value is not None and good(value):
            return p
        p.wait(step)
    return p.fail(f"{field} is never good (it is {p.see(field)})")


def the_night_without_a_great_fire(gerun):
    p = starts(gerun, "the_night_without_a_great_fire", "The great fire is taken apart in the night that waits for it: the night goes on, and one may sleep.", "puts_by")
    slowly(p, f"night_falls.{ON}", bool, 6000)
    p.wait(120)
    takes_apart(p, "beacon", lambda: not p.is_on("has_beacon"), 3.2, 1.2)
    p.wait(60)
    was = p.see(HOUR)
    p.wait(600)
    if p.see(HOUR) < was + 0.3:
        p.fail(f"the night stands still at {was}")
    p.on("may_rest")
    return p.then(f"{HOUR} >= {was + 0.3:.2f}").then(f"may_rest.{ON} == true").written()


def breaks_the_axe(p):
    """Blows on the trunk by the camp, that nothing fells, until the hatchet is worn out."""
    at = p.places["her_trunk"]
    tool(p, "axe").go(at["x"], at["z"], 1.5)
    for _ in range(90):
        if not p.is_on("has_axe"):
            return p.wait(60)
        p.look(at["x"], ground(at["x"], at["z"]) + 0.2, at["z"])
        strikes(p, 1)
    return p.fail("the hatchet never breaks")


def no_ghost(p):
    if p.is_on("holds_axe") or p.see("hands.phase.Phase.current") == 1:
        p.fail("a hatchet that is broken is in the hand")
    return p


def the_broken_hatchet(gerun):
    p = starts(gerun, "the_broken_hatchet", "The hatchet broken, a mallet is made: no hatchet comes back after it.", "sees")
    makes(no_ghost(breaks_the_axe(p)), "mallet").wait(400)
    return no_ghost(p).then("hands.phase.Phase.current != 1").written()


def asks(p, task):
    """Maelle is found where she is, and told what to do."""
    rows_of = lambda: p.see("talk.dialogue.Conversation.choices")
    for _ in range(60):
        if not p.is_on("held_still"):      # (she had something else to say first: she is spoken to again)
            meets(p, "held_still")
        elif p.see("talk.dialogue.Conversation.state") == 3:
            break
        else:
            p.press("talk_on", 2, 60)
    for row in (int(rows_of()) - 2, ("wood", "pick", "fish", "rest").index(task)):      # (her help comes before the last answer)
        while p.see("talk.dialogue.Conversation.state") != 3:
            p.press("talk_on", 2, 60)
        for _ in range(row):
            p.press("menu_down", 2, 20)
        p.press("accept", 2, 60)
    for _ in range(12):
        if not p.is_on("held_still"):
            return p if task == "rest" or p.is_on("tasked") else p.fail("she was not told")
        p.press("talk_on", 2, 60)
    return p.fail("she still talks")


def the_rack_undone(gerun):
    p = starts(gerun, "the_rack_undone", "The drying rack is taken apart as Maelle brings it a fish: she goes home, then does something else.", "piles_up")
    asks(p, "fish")
    slowly(p, CARRY, lambda some: some > 0, 9000)
    takes_apart(p, "dryer", lambda: not p.is_on("has_dryer"), 2, 1)
    slowly(p, "her_place.jobs.Workplace.working", bool, 4000)
    p.then(f"{CARRY} == 0")
    had = stored(p, "wood")
    asks(p, "wood")
    slowly(p, "stores_stores_wood.reserve.Reserve.amount", lambda wood: wood > had, 9000)
    return p.then(f"stores_stores_wood.reserve.Reserve.amount >= {had + 1}").written()


def the_bench_given_back(gerun):
    p = starts(gerun, "the_bench_given_back", "The workbench is taken apart with planks by it and a log on it: planks and log come back, and a part of what it took.", "houses")
    fetches(p, "wood", 2)
    saws_log(lays_log(p))
    lays_log(p)
    p.then(f"carried_plank.{AMOUNT} == 0").then(f"log_on_1.{ON} == true").then(f"bench_left_plank_1.{AMOUNT} == 3")
    had = amount(p, "wood")
    x, z = p.stands["bench"]        # (by its end: the log on it takes the blows from the front)
    p.places["bench_end"] = {"x": x - 0.95, "z": z}
    tool(p, "axe").go(x - 2.6, z, 0.3)
    takes_apart(p, "bench_end", lambda: not p.is_on("has_bench"), 1.7, 0.4)
    p.wait(10).then(f"carried_plank.{AMOUNT} == 3").then(f"carried_wood.{AMOUNT} >= {had + 1:g}")
    return p.then(f"bench_left_wood_1.{AMOUNT} == 0").written()


def the_rack_given_back(gerun):
    p = starts(gerun, "the_rack_given_back", "The drying rack is taken apart with fish on it: they come back as they are, raw or dried.", "piles_up")
    asks(p, "fish")
    slowly(p, "on_rack_1.rules.Number.value", lambda many: many >= 3, 30000)
    fish, dried = amount(p, "fish"), amount(p, "dried")
    p.places["dryer"] = dict(zip("xz", p.stands["dryer"]))
    takes_apart(p, "dryer", lambda: not p.is_on("has_dryer"), 2, 1)
    p.wait(10)
    if amount(p, "fish") + amount(p, "dried") < fish + dried + 3:
        p.fail("fish were lost")
    return p.then(f"carried_dried.{AMOUNT} == {amount(p, 'dried'):g}").then(f"carried_fish.{AMOUNT} == {amount(p, 'fish'):g}").then("on_rack_1.rules.Number.value == 0").written()


def the_stores_undone(gerun):
    p = starts(gerun, "the_stores_undone", "The cabin with the stores in it is taken apart as Maelle brings wood: nothing is lost.", "piles_up")
    had = stored(p, "wood")
    asks(p, "wood")
    slowly(p, CARRY, lambda some: some > 0, 9000)
    name, x, z = stores_are(p)
    p.places["home"] = {"x": x, "z": z}
    takes_apart(p, "home", lambda: stores_are(p) is None or stores_are(p)[1:] != (x, z), 3.6, 1)
    had += stored(p, "wood") - had
    slowly(p, "stores_stores_wood.reserve.Reserve.amount", lambda wood: wood > had, 6000)
    return p.then(f"stores_stores_wood.reserve.Reserve.amount >= {had + 1:g}").written()


def comes_back(p):
    """To the title by the pause, which saves, then Continue."""
    p.press("pause", 2, 20).press("menu_down").press("menu_down").press("accept").on("has_save")
    p.press("accept", 2, 60).until("walker.transform3d.Position.y", lambda y: True)
    return p.wait(60) if not p.is_on("pause") else p.fail("the pause is still there")


def begins(p, what):
    """Its recipe is chosen: the hands are at it."""
    clicks(turns_to(p, what), 236, 206)
    return off_the_page(p).wait(60)


def the_making_left(gerun):
    p = starts(gerun, "the_making_left", "The play is left while a mallet is being made, and taken up: it is made once, and paid for once.", "shelters")
    for kind, many in (("stick", 2), ("wood", 1), ("rope", 1)):
        fetches(p, kind, many)
    had = amount(p, "stick")
    begins(p, "mallet")
    if p.is_on("has_mallet") or p.see("hands.phase.Phase.current") < 20:
        p.fail("it is not being made")
    comes_back(p).on("has_mallet", 1200).wait(30)
    if amount(p, "stick") != had - 1:
        p.fail(f"{had} sticks, then {amount(p, 'stick')}")
    return p.then(f"has_mallet.{ON} == true").then(f"carried_stick.reserve.Reserve.amount == {had - 1:g}").written()


def the_making_and_the_faint(gerun):
    p = starts(gerun, "the_making_and_the_faint", "One faints while a tool is being made: nothing is spent, all is in the sack.", "shelters")
    for kind, many in (("stick", 2), ("wood", 1), ("rope", 1)):
        fetches(p, kind, many)
    had = {kind: amount(p, kind) for kind in ("stick", "wood", "rope")}
    begins(p, "mallet").press("parch", 2, 0)
    p.until(f"may_faint.{ON}", lambda on: not on, 600).until(f"may_faint.{ON}", bool, 900).wait(60)
    kept = p.see("sack.reserve.Stash.held")
    if p.is_on("has_mallet") or kept < sum(had.values()) or p.see("hands.phase.Phase.current") not in (0, 1):
        p.fail(f"the sack holds {kept} of {had}, the hands are at {p.see('hands.phase.Phase.current')}")
    p.on("book_at_hand", 900)
    return p.then(f"sack.reserve.Stash.held >= {sum(had.values()):g}").then(f"has_mallet.{ON} == false").written()


def the_landing_without_a_hatchet(gerun):
    p = starts(gerun, "the_landing_without_a_hatchet", "The hatchet broken, one goes aboard and gets off: the hands are empty.", "rescues")
    boards(no_ghost(breaks_the_axe(p))).press("cancel", 2, 0)
    p.until("walker.ride3d.Rider.stage", lambda stage: stage == 0, 900).wait(60)
    return no_ghost(p).then("hands.phase.Phase.current != 1").written()


def faints(p, clouds=False):
    """Nothing left to drink: out, then awake. Returns where one fell. clouds: the view is seen to blur first."""
    fell = p.body()
    p.press("parch", 2, 0)
    if clouds and p.wait(12).see("world.postfx.Effects.blur") < 0.7:
        p.fail(f"the view is not blurred: {p.see('world.postfx.Effects.blur')}")
    p.until(f"may_faint.{ON}", lambda on: not on, 600).until(f"may_faint.{ON}", bool, 900).wait(60)
    return fell


def the_second_faint(gerun):
    p = starts(gerun, "the_second_faint", "One faints again before the sack was taken back: it holds both, and gives all of it.", "shelters")
    held = lambda: p.see("sack.reserve.Stash.held")
    had = sum(amount(p, kind) for kind in ("stick", "stone", "leaf", "wood"))
    if not had:
        picks(p, "driftwood_", "stick", 3)
    faints(p)
    first = held()
    picks(p, "driftwood_", "stick", 3)
    fell = faints(p)
    if held() < first + 3:
        p.fail(f"the sack holds {held()}, not {first + 3}")
    p.go(fell[0], fell[2], 1.6).look(fell[0], fell[1] - 0.9, fell[2]).press("use", 2, 30)
    if held():
        p.fail(f"the sack still holds {held()}")
    return p.then("sack.reserve.Stash.held == 0").then("carried_stick.reserve.Reserve.amount >= 3").written()


def the_plan_and_the_faint(gerun):
    p = starts(gerun, "the_plan_and_the_faint", "One faints as the place of a shelter is being chosen: awake, the plan is put away or laid as ever.", "shelters")
    crafts(p, "shelter").wait(30)
    faints(p)
    p.press("cancel", 2, 30)
    if p.see("hands.phase.Phase.current") == 4:
        p.fail("the plan does not go")
    picks(p, "driftwood_", "stick", amount(p, "stick") + 1)
    return p.then("hands.phase.Phase.current != 4").written()


def the_hands_full(gerun):
    p = starts(gerun, "the_hands_full", "Too much is carried: what is too heavy stays where it is, and is taken once there is room.", "works_wood")
    while p.see("carried.reserve.Load.free") >= 2:
        picks(p, "stone_", "stone", amount(p, "stone") + 1)
    had, here = amount(p, "stone"), p.body()
    name = there(p, "stone_")
    p.to(name).press("use", 2, 20)
    if amount(p, "stone") != had or p.see(f"{name}.renew.Spot.state") != 2:
        p.fail(f"{had} stones, then {amount(p, 'stone')}")
    in_hand(p, "stone").look(here[0], here[1] - 1, here[2]).press("drop_item", 2, 60)
    p.to(name).press("use", 2, 20)
    if amount(p, "stone") != had or p.see(f"{name}.renew.Spot.state") == 2:
        p.fail(f"one thrown, {amount(p, 'stone')} stones of {had}")
    return p.then(f"carried_stone.reserve.Reserve.amount == {had:g}").written()


def the_home_of_maelle_undone(gerun):
    p = starts(gerun, "the_home_of_maelle_undone", "Maelle's cabin is taken apart while she sleeps in it: in the morning she is there, and seen.", "hangs_up")
    slowly(p, f"she_is_in.{ON}", bool, 45000)
    x, z = p.see("her_cabin.transform3d.Position.x", "her_cabin.transform3d.Position.z")
    p.places["hers"] = {"x": x, "z": z}
    takes_apart(p, "hers", lambda: not p.is_on("has_cabin_two"), 3.6, 1)
    slowly(p, f"is_night.{ON}", lambda night: not night, 14000)
    p.wait(200)
    return p.then("maelle_model.model3d.Model.opacity == 1").then(f"she_is_in.{ON} == false").written()


def the_rack_full(gerun):
    p = starts(gerun, "the_rack_full", "Maelle stops fishing once the rack is full, and goes on when there is room again.", "piles_up")
    asks(p, "fish")
    slowly(p, f"fish_waits.{ON}", bool, 30000, 60)
    p.wait(600).then(f"{CARRY} == 0").then("on_rack_1.rules.Number.value == 5")
    slowly(p, f"rack_dried_1.{ON}", bool, 3000)
    x, z = p.stands["dryer"]
    p.wait(1300).go(x, z, 1.9).look(x, ground(x, z) + 1.1, z).wait(4).press("use", 2, 30)
    slowly(p, "on_rack_1.rules.Number.value", lambda many: many == 0, 60)
    slowly(p, "on_rack_1.rules.Number.value", lambda many: many > 0, 9000)
    return p.then("on_rack_1.rules.Number.value >= 1").then(f"fish_waits.{ON} == false").written()


def the_task_left(gerun):
    p = starts(gerun, "the_task_left", "Maelle picks, the play is left and taken up as she works: a coconut and leaves are brought.", "piles_up")
    nuts, leaves = stored(p, "coconut"), stored(p, "leaf")
    asks(p, "pick")
    slowly(p, "her_pick.jobs.Workplace.working", bool, 4000)
    comes_back(p)
    slowly(p, f"stores_stores_coconut.{AMOUNT}", lambda many: many > nuts, 9000)
    return p.wait(10).then(f"stores_stores_leaf.{AMOUNT} == {leaves + 2:g}").then(f"task_back.{ON} == true").written()


def the_task_at_dusk(gerun):
    p = starts(gerun, "the_task_at_dusk", "Wood is asked for as the night comes: she goes in, and the morning finds her at it without a word more.", "dusk")
    asks(p, "wood")
    slowly(p, f"she_is_in.{ON}", bool, 6000)
    p.wait(60).then("maelle_model.model3d.Model.opacity <= 0.05")
    slowly(p, "her_wood.jobs.Workplace.working", bool, 20000, 60)
    return p.then(f"she_is_in.{ON} == false").then("maelle_model.model3d.Model.opacity == 1").written()


def the_play_goes_on_at_sea(gerun):
    p = starts(gerun, "the_play_goes_on_at_sea", "Left half way home with Maelle aboard, taken up at the oars, and brought in.", "rows_home")
    p.wait(200)
    rows(p, 66, 32, 4).until("boat.boat3d.Hull.speed", lambda speed: abs(speed) < 0.15)      # (it glides on for a while)
    before = p.see(*HULL)
    after = comes_back(p).see(*HULL)
    if max(abs(one - other) for one, other in zip(before[:2], after[:2])) > 0.5:
        p.fail(f"left at {before}, back at {after}")
    p.then("walker.ride3d.Rider.stage == 2").then("maelle.ride3d.Rider.stage == 2").then("boat.boat3d.Oars.manned == true")
    return rows_home(p).written()


def the_line_on_the_sand(gerun):
    p = starts(gerun, "the_line_on_the_sand", "A line thrown on dry land catches nothing, and comes back.", "shelters")
    at = p.places["fire"]
    p.press("take_rod", 2, 24).go(at["x"] + 1, at["z"] - 5, 1).look(at["x"] - 5, ground(at["x"] - 5, at["z"] - 5), at["z"] - 5)
    had = amount(p, "fish")
    p.hold("act", 30).wait(200)
    return p.then(f"carried_fish.{AMOUNT} == {had:g}").then("hands.phase.Phase.current == 2").written()


def the_hilltop(gerun):
    p = starts(gerun, "the_hilltop", "By the spring and the trail to the top of the hill, the title and back, and there once more: it is thought once.", "shelters")
    ways = [(p.places[name]["x"], p.places[name]["z"]) for name in p.places if name.startswith("trail_")]
    p.go(*FOOT, 1.2)
    for x, z in ((4.0, 23.0), (-5.0, 29.0), *ways):
        p.climb(x, z, 1.5)
    at = p.places["smoke_north"]
    p.on("summit_seen").wait(120).look(at["x"], 40, at["z"]).until("think_summit_2.dialogue.Line.times", lambda times: times == 1).wait(200)
    comes_back(p).then(f"summit_seen.{ON} == true")
    for x, z in (ways[-3], ways[-1]):
        p.climb(x, z, 1.5)
    p.look(at["x"], 40, at["z"]).wait(200)
    return p.then("think_summit_1.dialogue.Line.times == 1").then("think_summit_2.dialogue.Line.times == 1").written()


def the_things_too_big(gerun):
    p = starts(gerun, "the_things_too_big", "A tall palm struck, a big rock struck and lifted: they say why not, and give nothing.", "works_wood")
    had = amount(p, "wood"), amount(p, "stone")
    tool(p, "axe")
    for name, near, up in (("boulder_2", 2.2, 0.5), ("palm_near", 1.5, 0.9)):
        at, before = p.places[name], p.see("arm.strike3d.Swing.hits")
        p.go(at["x"], at["z"], near).look(at["x"], p.height(name) + up, at["z"])
        if name == "boulder_2":
            p.press("use", 2, 30).then("boulder_2.interact3d.Usable.uses == 1")
        strikes(p, 1)
        if p.see("arm.strike3d.Swing.hits") != before + 1:
            p.fail(f"{name} was not struck")
        p.then(f"arm.strike3d.Swing.hits == {before + 1:g}")
    if (amount(p, "wood"), amount(p, "stone")) != had:
        p.fail("something was given")
    return p.then(f"carried_wood.{AMOUNT} == {had[0]:g}").then(f"carried_stone.{AMOUNT} == {had[1]:g}").written()


def the_task_of_resting(gerun):
    p = starts(gerun, "the_task_of_resting", "Maelle cuts wood, then is told to rest: she goes home and does nothing more.", "piles_up")
    asks(p, "wood")
    slowly(p, "her_wood.jobs.Workplace.working", bool, 4000)
    asks(p, "rest")
    p.then(f"tasked.{ON} == false").wait(3000)
    return p.then("her_wood.jobs.Workplace.working == 0").then(f"tasked.{ON} == false").written()


PLAYED = {name: made for name, made in list(globals().items()) if name.startswith("the_")}

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[2] in BEGINNINGS:
        BEGINNINGS[sys.argv[2]](sys.argv[1])
    else:
        all_of(PLAYED, __file__)
