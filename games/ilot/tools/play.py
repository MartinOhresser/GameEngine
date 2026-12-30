#!/usr/bin/env python3
"""Plays games/ilot with gerun --play, as a player who sees where they are, and writes its scenarios.

    python3 games/ilot/tools/play.py path/to/gerun [part of a scenario's name] [--keep] [--from part] [--trips]

What any player does, whatever the game, is in tools/gamekit/robot.py and deeds.py; here is what one does on this island, and in which
order. Run it again after a change of the rules or of the places, then run make_game.py, which lists the scenarios in the manifest.
Without --keep nothing is written: it only plays, and says how long each part takes. Each part leaves its play beside gerun
(plays/): with --from piles_up, the great fire is played from there, without the hour that comes before it. With --trips, each trip
to a site is told. No library needed.
"""

import math
import sys
from pathlib import Path

import kit  # noqa: F401  (it says where gamekit is)
from gamekit import deeds
from gamekit.deeds import (Doer, Notebook, amount, assembles, boards, carries, crafts, hull, in_hand, lacks, places_it, room,
                           rows, strikes, takes_leave, talks, there, tool)
from gamekit.robot import FROM, Relief, Unreachable, all_of

GAME = Path(__file__).resolve().parent.parent
TELLS = "--trips" in sys.argv
ground = Relief(GAME / "grids" / "heights.json", 3.0, GAME / "scenes" / "age_0.json", "island")

WRECK = -16.0             # its z: it lies across the beach
HEARTH, SHELTER, BENCH = (17.2, 16.0), (18.7, 22.0), (23.0, 14.0)
CABIN, HERS, BEACON = (18.2, 29.0), (15.2, 40.0), (18.2, 5.0)
STONE_HOUSE, RAIN_AT, DRYER_AT = (15.0, 50.0), (11.5, 24.0), (23.0, 19.0)
FOOT, WAY = (9.0, 20.5), ((4.0, 23.0), (-5.0, 29.0))      # of the way to the spring, and where it turns
SHORE, LOOKOUT = (26.55, 13.0), (25.8, 27.0)  # where one fishes, and where one sees the raft from
RAFT_AT = (104.0, 1.5, 37.0)  # sea.RAFT


class Player(Doer):
    """Who lives on the island. since: the part of the age (WHOLE) that the play goes on with, from the play that was left before it."""
    WALKER = "walker"
    KILOS = {"wood": 4, "plank": 2, "stone": 2, "big_stone": 6, "coconut": 1, "fish": 0.5, "dried": 0.5, "stick": 0.5, "rope": 0.5, "leaf": 0.25, "shell": 0.1,
             "coconut_open": 1, "cooked": 0.5, "shell_cooked": 0.1}
    LYING = ("renew.Spot.state", 2)
    BOOK = Notebook(GAME, ["tools", "buildings", "useful", "age"], apart=True)     # (the great work of the age has a page of its own)
    SEEN = ("hands.phase.Phase.current", "camera.interact3d.Aim.has_target", "aims.toggle.Toggle.on", "held_still.toggle.Toggle.on",
            "carrier.build3d.Bringer.site", "carrier.build3d.Bringer.missing", "scout.build3d.Bringer.site", "scout.build3d.Bringer.share")
    KNOWN = (*Doer.KNOWN, "lying", "halves", "sawn", "houses", "waited", "trips", "felled", "lost", "broken", "nights", "lowest", "unreached", "fainted", "stormed")

    def __init__(self, gerun, name, comment, since=FROM):
        super().__init__(gerun, GAME, name, comment, "age_0", since)

    def remembers(self):
        super().remembers()
        self.lying, self.halves, self.sawn = [], [], 0      # what felled palms and split rocks left there, the planks on the bench
        self.houses = []                                    # those one walks around: where they stand, and how wide they are
        # What the age asks of whoever plays it.
        self.waited = self.trips = self.felled = self.lost = self.broken = self.nights = 0
        self.lowest, self.unreached, self.fainted, self.stormed = 100, [], 0, False

    def opens(self):
        return []

    def begins(self):
        """The title first, then a new game, or the one that was left."""
        self.wait(60).press("accept").until("walker.transform3d.Position.y", lambda y: True)

    def ground(self, x, z):
        return ground(x, z)

    def told(self):
        return f"{super().told()}, {self.stands}"

    def held_up(self):
        """Maelle stood there, and was spoken to."""
        return self.is_on("held_still") and bool(takes_leave(self))

    def lacks_tool(self, name):
        self.broken += 1
        makes(self, name)

    def around(self, x, z, near):
        """Goes past the cabins that stand between here and there; out by the door first, if one is inside."""
        for _ in range(8):
            px, _, pz, *_ = self.body()
            far = math.hypot(x - px, z - pz)
            if far < 0.1:
                return
            ux, uz, way = (x - px) / far, (z - pz) / far, []
            within = lambda one, x, z: abs(x - one[0]) < 2.1 and -1.75 < z - one[1] < 2.6
            home = next((one for one in self.houses if within(one, px, pz) and not within(one, x, z)), None)
            if home:
                hx, hz, wide, door = home
                hx += door
                self.walks(hx, hz + (1.1 if pz - hz < 1.7 else 2.1), 0.4)       # (before the door, then straight out)
                self.walks(hx, hz + wide + 1, 0.9)
                continue
            for hx, hz, wide, _ in self.houses:
                along, aside = (hx - px) * ux + (hz - pz) * uz, (hx - px) * uz - (hz - pz) * ux
                if 0 < along < far - 0.5 and abs(aside) < wide and math.dist((x, z), (hx, hz)) > wide - 0.3:
                    side = (1 if aside > 0 else -1) * (wide + 1)       # (on the side it is not)
                    way.append((along, hx - uz * side, hz + ux * side))
            if not way:
                return
            self.walks(*min(way)[1:], 0.9)

    def go(self, x, z, near=1.4, tries=40):
        if self.houses:
            self.around(x, z, near)
        here = self.body()[2]
        if (here - WRECK) * (z - WRECK) < 0 and min(here, z) < WRECK - 1:
            for one in ((WRECK + 6, WRECK - 6) if here > WRECK else (WRECK - 6, WRECK + 6)):
                self.around(11.5, one, 1.5)
                self.walks(11.5, one, 1.5)
            self.around(x, z, near)
        return self.walks(x, z, near, tries)


HULL = hull()
BOOK = Player.BOOK


def picks(p, start, kind, many, far=1e9):
    """Picks up things of this name, the nearest first, until there are so many, or no more can be carried."""
    while amount(p, kind) < many and room(p, kind) > 0:
        name, had = there(p, start, far), amount(p, kind)
        if name is None:
            if far < 1e9:
                return p
            p.waited += 300
            p.wait(300)     # (they come back)
            continue
        try:
            p.to(name, tries=12).press("use")
        except Unreachable:
            p.unreached.append(name)
        if amount(p, kind) <= had:      # something stands before it
            p.refused.add(name)
    return p


# ------------------------------------------------------------------------------------- what is gathered
def fells(p):
    """Strikes the nearest palm until it falls. What it gives lies away from who struck: its three logs, and its leaves."""
    name = there(p, "palm_to_fell_")
    while name is None:     # (they grow again, when nobody is near)
        p.waited += 600
        p.go(*SHORE, 1.5).wait(600)
        name = there(p, "palm_to_fell_")
    at = p.places[name]
    def ready(): return tool(p, "axe").go(at["x"], at["z"], 1.5).look(at["x"], p.height(name) + 0.9, at["z"]).body()
    body = ready()
    for _ in range(12):
        if not p.is_on("has_axe"):      # (it broke halfway through)
            body = ready()
        strikes(p, 1)
        if p.see(f"{name}.renew.Spot.state") == 3:
            break
    else:
        return p.fail(f"{name} does not fall")
    p.wait(130)
    away = math.atan2(body[0] - at["x"], body[2] - at["z"])
    p.felled += 1
    for kind, along in (("leaf", 4.2), ("wood", 2.95), ("wood", 1.8), ("wood", 0.65)):
        p.lying.append((kind, at["x"] - math.sin(away) * along, at["z"] - math.cos(away) * along, away))
    return p


def of_a_palm(p, kind, many):
    """Wood or leaves: what lies there already, then another palm."""
    whole = {"wood": 2, "leaf": 8}[kind]
    if kind == "leaf" and (not p.is_on("has_axe") or many - amount(p, kind) <= 4):      # (some lie on the sand; without a hatchet there are no others)
        picks(p, "leaf_", kind, many, 10 if p.is_on("has_axe") else 1e9)
    while amount(p, kind) < many and room(p, kind) >= whole:
        x, _, z, *_ = p.body()
        lies = [one for one in p.lying if one[0] == kind]
        if not lies:
            fells(p)
            continue
        one = min(lies, key=lambda one: math.dist((x, z), one[1:3]))
        p.lying.remove(one)
        _, x, z, away = one
        had = amount(p, kind)
        for side in (1.3, -1.3):
            try:
                p.go(x + math.cos(away) * side, z - math.sin(away) * side, 0.5, 14)
            except Unreachable:
                pass            # (from where one is, then)
            p.look(x, ground(x, z) + 0.15, z).wait(4).press("use", 2, 8)
            if amount(p, kind) > had:
                break
        else:
            p.lost += 1
    return p


def quarries(p, many):
    """Splits rocks with the pick, and picks up the two halves."""
    while amount(p, "stone") < many and room(p, "stone") >= 4:
        if not p.halves:
            name = there(p, "rock_")
            if name is None:
                p.waited += 600
                p.go(*SHORE, 1.5).wait(600)
                continue
            at = p.places[name]
            def ready(): tool(p, "pick").go(at["x"], at["z"], 2.2).look(at["x"], ground(at["x"], at["z"]) + 0.5, at["z"])
            ready()
            for _ in range(12):
                if not p.is_on("has_pick"):
                    ready()
                strikes(p, 1)
                if p.see(f"{name}.renew.Spot.state") == 3:
                    break
            else:
                p.refused.add(name)
                continue
            p.wait(50)
            p.halves = [(at["x"], at["z"], side) for side in (-0.5, 0.5, -0.9, 0.9)]
        x, z, aside = p.halves.pop(0)
        body = p.body()
        dx, dz = x - body[0], z - body[2]
        far = math.hypot(dx, dz)
        if far > 2.6:
            p.go(x, z, 2.2)
            body = p.body()
            dx, dz = x - body[0], z - body[2]
            far = math.hypot(dx, dz)
        p.look(x - dz / far * aside, ground(x, z) + 0.25, z + dx / far * aside).wait(4).press("use", 2, 12)
    return p


def lays_log(p):
    """A log on the workbench, the saw in hand."""
    x, z = p.stands["bench"]
    tool(p, "saw").go(x, z + 1.4, 0.3).look(x, ground(x, z) + 0.75, z).wait(4)     # (a new one may have to be made)
    had = amount(p, "wood")
    p.press("use", 2, 24)
    return p if amount(p, "wood") < had else p.fail("the log is not laid on the bench")


def saws_log(p):
    """Stroke after stroke, while the button is held."""
    cut = lambda: sum(p.see(f"log_cut_{one}.rules.Number.value") or 0 for one in (1, 2))
    p.set("act", 1)
    for _ in range(80):
        before = cut()
        p.wait(8)
        if cut() < before:
            break
    else:
        p.fail("the log is not sawn")
    p.set("act", 0)
    return p.wait(20)


def saws(p, many):
    """Logs into planks, at the workbench: three out of each, that is laid there and sawn."""
    x, z = p.stands["bench"]
    while amount(p, "plank") < many and room(p, "plank") > 0:
        if not p.sawn:
            of_a_palm(p, "wood", max(1, min(room(p, "wood") + amount(p, "wood"), math.ceil((many - amount(p, "plank")) / 3))))
            if not amount(p, "wood"):       # no room for a log more
                break
        while amount(p, "wood") and p.sawn < many:
            lays_log(p)
            saws_log(p)
            p.sawn += 3
        had = amount(p, "plank")
        p.go(x + 0.7, z + 1.5, 0.3).look(x + 0.85, ground(x, z) + 0.15, z).wait(12)
        for _ in range(3):
            p.press("use", 2, 16)
        p.sawn -= amount(p, "plank") - had
        if amount(p, "plank") == had:
            p.fail(f"no plank is taken from the bench ({p.sawn} there)")
    return p


def ropes(p, many):
    while amount(p, "rope") < many:
        of_a_palm(p, "leaf", 4)
        crafts(p, "rope")
    return p


def fetches(p, kind, many):
    """So many of it in all on oneself, or as many as can be carried."""
    if kind == "stick":
        return picks(p, "driftwood_", kind, many)
    if kind == "coconut":
        return picks(p, "coconut_", kind, many)
    if kind == "big_stone":
        return picks(p, "big_stone_", kind, many)
    if kind == "stone":
        picks(p, "stone_", kind, many, 8 if p.is_on("has_pick") else 1e9)
        return quarries(p, many)
    if kind == "plank":
        return saws(p, many)
    return ropes(p, many) if kind == "rope" else of_a_palm(p, kind, many)


def makes(p, name):
    """One of what is made at once, of what is found for it."""
    for kind, many in BOOK.takes(name).items():
        if amount(p, kind) < many and room(p, kind) < many - amount(p, kind):
            puts_down(p)
        fetches(p, kind, many)
    return crafts(p, name)


# ------------------------------------------------------------------------------------ the stores
DOORS = {"cabin": (0, 0.7), "house": (-0.65, 0.1)}       # how far aside the door is, and how high the floor
MOST = {"shelter": 2, "cabin": 6}
BEFORE = {"shelter": (0, 3.4), "cabin": (0, 4.6), "house": (-0.6, 4.4)}      # stores.BEFORE


def stores_are(p):
    """The building that has the stores in it, and where it stands: (its name, x, z), or None. (Maelle brings to its door.)"""
    for name in ("house", "cabin", "shelter"):
        for own in [f"_{number + 1}" for number in range(MOST.get(name, 0))] or [""]:
            if p.is_on(f"{name}_keeps{own}"):
                x, z = p.see("stores_stores_wood.transform2d.Position.x", "stores_stores_wood.transform2d.Position.y")
                return name, x - BEFORE[name][0], z - BEFORE[name][1]
    return None


def goes_in(p):
    """To where the stores are: before the shelter, or through the door."""
    name, x, z = stores_are(p)
    if name == "shelter":
        return p.go(x, z + 2.2, 0.4)
    door, _ = DOORS[name]
    if math.dist(p.body()[0:3:2], (x, z)) > 2:
        p.go(x + door, z + WIDE[name] + 1, 0.5).walks(x + door, z + 2.4, 0.3)
    return p.walks(x + door * 0.5, z + 0.4, 0.3)


def puts_down(p):
    """All that keeps goes to the stores."""
    name, x, z = stores_are(p)
    goes_in(p).look(x + DOORS.get(name, (0, 0))[0] * 0.5, ground(x, z) + DOORS.get(name, (0, 0))[1], z + (0.3 if name == "shelter" else -0.6))
    return p.wait(5).press("use", 2, 20)


# ------------------------------------------------------------------------------------- what is built
def brings(p, x, z, near):
    p.trips += 1
    return deeds.brings(p, x, z, near)


def empties(p, keeps, least=10):
    """What this work does not ask for is put down in the stores, once it weighs."""
    more = sum(amount(p, kind) * p.KILOS[kind] for kind in p.KILOS if kind not in keeps)
    return puts_down(p) if more > least and stores_are(p) else p


def supplies(p, x, z, takes, near):
    """As many trips as it takes; what weighs most fills the arms, the rest comes with it."""
    left = {kind: many for kind, many in takes.items() if kind in p.KILOS}       # (food waits in the stores)
    while any(many > 0 for many in left.values()):
        began, felled = p.now, p.felled
        cares(p)
        cared = p.now - began
        empties(p, left)
        heavy = False       # one of what weighs a lot at a time
        for kind in sorted(left, key=lambda kind: (kind == "rope", p.KILOS[kind]), reverse=True):
            if left[kind] <= 0 or (heavy and p.KILOS[kind] > 1):
                continue
            fetches(p, kind, left[kind])
            heavy = heavy or p.KILOS[kind] > 1
        if TELLS:
            print(f"    {(p.now - began) / 60:4.0f} s ({cared / 60:.0f} s to eat and drink, {p.felled - felled} palms) for {carries(p)}", flush=True)
        brings(p, x, z, near)
        # (what the site says: something may have been put down there on the way)
        asked, left = left, lacks(p, left)
        if left == asked:
            p.fail(f"nothing is put down there, {left} is asked for, {carries(p)} is carried")
    return p


WIDE = {"cabin": 3.8, "house": 5}


def builds(p, name, x, z, away=5, near=3.0, flag=None):
    """From the notebook to the last blow of the mallet."""
    before = p.see(f"count_{name}.rules.Number.value") or 0
    places_it(p, name, x, z, away)
    x, z = p.stands[name]
    supplies(p, x, z, BOOK.takes(name), near)
    stands = (lambda: p.is_on(flag)) if flag else (lambda: (p.see(f"count_{name}.rules.Number.value") or 0) > before)
    assembles(p, name, x, z, near, stands)
    if name in WIDE:
        p.houses.append((x, z, WIDE[name], DOORS[name][0]))
    return p


# ----------------------------------------------------------------------------- hunger and thirst
def cares(p):
    """Drinks and eats before it is urgent."""
    hunger, thirst = p.see("hunger.reserve.Reserve.amount", "thirst.reserve.Reserve.amount")
    p.fainted = sum(p.see(f"starts_{said}.dialogue.Start.times") or 0 for said in ("woke_alone", "woke_found"))
    if "fire" not in p.stands or p.see("walker.ride3d.Rider.stage"):       # (nor at the oars)
        return p
    if p.is_on("storm_rages"):
        p.stormed = True
    if not p.is_on("fire_lit_1"):   # the storm put it out
        rubs(p)
    p.lowest = min(p.lowest, hunger, thirst)
    if thirst < 45:
        drinks(p)
    if hunger < 45:
        eats(p)
    if "shelter" in p.stands and p.is_on("may_rest"):
        goes_to_bed(p)
    return p


def opens_nut(p):
    """A coconut that fell, opened where it lies with the hatchet, and picked up."""
    for _ in range(6):
        name = there(p, "coconut_")
        if name is None:
            return False
        at = p.places[name]
        tool(p.go(at["x"], at["z"], 1.5), "axe").look(at["x"], p.height(name) + 0.1, at["z"])
        for _ in range(3):
            strikes(p, 1)
            p.look(at["x"], p.height(name) + 0.1, at["z"]).press("use", 2, 20)
            if amount(p, "coconut_open"):
                return True
            if amount(p, "coconut"):        # (it was not struck: one more to carry)
                break
    return False


def drinks(p):
    """Only what is good to drink: the rain, there or from the gourd that is filled of it, or else coconuts."""
    thirst = lambda: p.see("thirst.reserve.Reserve.amount")
    if "rainwater" in p.stands and p.is_on("barrel_full_1"):
        x, z = p.stands["rainwater"]
        p.go(x, z, 2.2).look(x, ground(x, z) + 0.9, z).wait(4)
        tool(p, "axe") if p.is_on("has_axe") else p
        for _ in range(3):      # (with the gourd in the hand, it is the gourd that drinks)
            if thirst() < 66:
                p.press("use", 2, 30)
        if p.is_on("has_gourd") and p.is_on("barrel_full_1"):
            in_hand(p, "gourd").press("use", 2, 30)
    while thirst() < 66:
        if p.is_on("has_gourd") and p.see("gourd_water.reserve.Reserve.amount") >= 1 and not p.is_on("gourd_raw"):
            in_hand(p, "gourd").press("act", 2, 40)
        elif amount(p, "coconut_open") or opens_nut(p):
            in_hand(p, "coconut_open").press("act", 2, 40)
        else:
            p.fail("nothing good to drink")
    return p


def eats(p):
    """What is on oneself and ready, else shellfish, laid by the fire."""
    hunger = lambda: p.see("hunger.reserve.Reserve.amount")
    while hunger() < 66:
        ready = next((kind for kind in ("cooked", "shell_cooked", "coconut_open", "dried") if amount(p, kind)), None)
        if ready:
            in_hand(p, ready).press("act", 2, 40)
        elif picks(p, "shell_", "shell", 3) and amount(p, "shell"):
            browns(p, "shell", min(3, amount(p, "shell")))
        elif not opens_nut(p):
            p.fail(f"nothing to eat, {carries(p)} is carried")
    return p


# cook.FOODS: what it becomes, the seconds it takes, and its places by the fire: how far, which way (degrees), how high
BROWNS = {"fish": ("cooked", 25, ((0.25, 76, 0.915), (0.25, 256, 0.915))), "shell": ("shell_cooked", 12, ((0.62, 25, 0.19), (0.62, 150, 0.19), (0.62, 270, 0.19)))}


def browns(p, kind, many):
    """So many of what one has, put on the fire from the hand, and taken back once they are done."""
    done, seconds, places = BROWNS[kind]
    if not p.is_on("fire_lit_1"):
        rubs(p)
    x, y, z = fire_over(p)
    p.go(x, z, 1.7)
    for _ in range(int(many)):
        in_hand(p, kind).look(x, y - 0.2, z).wait(4).press("use", 2, 24)
    if p.see(f"{kind}_laid_1.rules.Number.value") < many:
        p.fail(f"{kind} is not laid on the fire, {carries(p)} is carried")
    p.wait(seconds * 60)
    for i in range(1, int(many) + 1):
        p.on(f"done_{kind}_{i}_1", 900)
    for turned in (180, 0, 180, 0):     # (which way the fire was laid is not known)
        for far, way, high in places:
            if not any(p.is_on(f"done_{kind}_{one}_1") for one in range(1, len(places) + 1)):
                return p
            turn = math.radians(way + turned)
            if kind == "shell":         # (the fire hides what lies behind it)
                p.go(x + 1.7 * math.sin(turn), z + 1.7 * math.cos(turn), 0.4)
            p.look(x + far * math.sin(turn), y - 0.5 + high, z + far * math.cos(turn)).wait(4).press("use", 2, 24)
    return p.fail(f"{kind} is not taken off the fire")


# ------------------------------------------------------------------------------- the first age
def finds_book(p):
    return p.wait(240).take("notebook_ashore").on("has_book")


def knaps(p):
    """Sticks and stones of the beach, and a hatchet of them."""
    if not p.is_on("has_book"):
        finds_book(p)
    p.take("driftwood_2", "stone_1", "driftwood_1", "stone_2", "driftwood_3")
    return makes(p, "axe").on("has_axe")


FIRES = {"fire": 1}         # what the game numbers it


def lights(p, name="fire", at=None):
    """The fire, laid at the edge of the sand, its sticks brought, then two of them rubbed until it burns."""
    picks(p, "driftwood_", "stick", 5)
    places_it(p, "fire", *(at or HEARTH), 2.4, name)
    supplies(p, *p.stands[name], BOOK.takes("fire"), 1.6)
    return rubs(p, name)


def rubs(p, name="fire"):
    p.to(name, 1.7, 0.3)
    for _ in range(8):
        if p.is_on(f"fire_lit_{FIRES[name]}"):
            break
        p.press("use", 2, 10)
    return p.on(f"fire_lit_{FIRES[name]}")


def fire_over(p, name="fire"):
    at = p.places[name]
    return at["x"], p.height(name) + 0.5, at["z"]


def quenches(p):
    """A coconut, opened and drunk; another makes the gourd, for the day it rains."""
    drinks(p)
    return makes(p, "gourd").on("has_gourd")


def fishes(p, many):
    tool(p, "rod")
    p.go(SHORE[0] - 1, SHORE[1], 0.8).look(SHORE[0] + 12, 0, SHORE[1])
    return deeds.catches(p, "fish", many)


def cooks(p):
    """Two fish over the fire, eaten hot."""
    browns(p, "fish", 2)
    for _ in range(2):
        in_hand(p, "cooked").press("act", 2, 40)
    return p


def spits(p):
    """The spit, chosen in the notebook and built onto the fire that is there."""
    fetches(p, "stick", BOOK.takes("spit")["stick"])
    at = p.places["fire"]
    crafts(p.go(at["x"], at["z"], 2.6).look(at["x"], p.height("fire"), at["z"]), "spit")
    if p.wait(20).see("planner.build3d.Builder.why"):
        p.fail(f"the spit does not go on the fire, why {p.see('planner.build3d.Builder.why')}")
    p.press("act", 2, 30)
    return brings(p, at["x"], at["z"], 2.2).on("has_spit_1")


def dines(p):
    """A rod, a spit, and the first meal that is cooked."""
    if not p.is_on("has_rod"):
        makes(p, "rod")
    fishes(p, 2)
    spits(p)
    return cooks(p)


def shelters(p):
    makes(p, "mallet")
    return builds(p, "shelter", *SHELTER, 4, 2.4, "has_shelter")


def works_wood(p):
    """The workbench, that makes planks of logs, and its saw."""
    makes(p, "saw")
    return builds(p, "bench", *BENCH, 3, 2.2, "has_bench")


def houses(p):
    return builds(p, "cabin", *CABIN, 6, 3.4, "cabin_up_1")


def goes_to_bed(p):
    """Under the shelter, once the evening has come; one gets up in the morning."""
    for _ in range(900):        # (the day may be young)
        if p.is_on("may_rest"):
            break
        p.wait(60)
    p.on("may_rest")
    x, z = p.stands["shelter"]
    p.go(x + 0.2, z + 1.5, 0.6).look(x, ground(x, z) + 0.4, z - 0.3).wait(4).press("use", 2, 60)
    p.nights += 1
    return p.until("held_still.toggle.Toggle.on", lambda held: not held, 1200).wait(30)


def sleeps(p):
    """The first night under a roof: in the morning someone waits out at sea."""
    return p if p.nights else goes_to_bed(p)


def sees(p):
    """Goes to the shore in the morning, and looks at the yellow dot."""
    p.on("raft_there").go(24.5, 26, 1).go(*LOOKOUT, 1)
    return p.look(*RAFT_AT).on("sign_seen")


def mends(p):
    """The boards of the wreck and a rope, its page of the notebook, then the hull, which is seen to change each time."""
    empties(p, BOOK.takes("boat"), 3)     # (all of it in one load)
    if amount(p, "rope") < 1:
        p.take("rope_wreck")
    while amount(p, "plank") < 12:
        x, _, z, *_ = p.body()
        left = [name for name in p.places if name.startswith("board_") and p.see(f"{name}.transform3d.Position.x") is not None]
        if not left:
            saws(p, 12)
            break
        had = amount(p, "plank")
        p.to(min(left, key=lambda name: math.dist((x, z), (p.places[name]["x"], p.places[name]["z"]))), 1.6, 0.1).press("use", 2, 10)
        if amount(p, "plank") == had:
            p.fail("this board is not to be taken")
    at = p.places["wreck_boat"]
    crafts(p, "boat").on("boat_sited")
    supplies(p, at["x"], at["z"], BOOK.takes("boat"), 2.6)
    tool(p, "mallet")
    for turn in range(12):
        side = turn * math.pi / 4 - 1.6     # (from the sand, not from the sea)
        p.go(at["x"] + 3 * math.sin(side), at["z"] + 3 * math.cos(side), 1)
        for _ in range(6):
            p.look(at["x"], ground(at["x"], at["z"]) + 0.4, at["z"])
            strikes(p, 1)
            if p.is_on("boat_ready"):
                return p.on("step_sail")
    return p.fail("the hull is never whole")


# ---------------------------------------------------------------------------------------- at sea
def rescues(p):
    """Out to the raft, a talk, and she comes aboard."""
    boards(p).on("step_raft")
    rows(p, RAFT_AT[0], RAFT_AT[2], 5.4).on("raft_reached").wait(60)
    p.look(RAFT_AT[0] + 0.2, 1.15, RAFT_AT[2] + 0.1).press("use").wait(60)
    return talks(p, "step_home", (0, 1)).on("maelle_aboard").then("her_raft.ride3d.Seat.taken == false")


def rows_home(p):
    """Back to the beach by the camp: the player gets off, she follows, and they say what comes next."""
    p.wait(200)
    rows(p, 20, 27, 1, "boat.boat3d.Hull.aground").wait(120).press("cancel")
    p.until("walker.ride3d.Rider.stage", lambda stage: stage == 0).on("landed").wait(200)
    for _ in range(4):  # the eyes follow her up the beach
        p.look(*p.see(*(f"maelle.transform3d.Position.{axis}" for axis in "xyz"))).wait(60)
    talks(p.on("held_still"), "she_is_home", (3,)).wait(120)     # how her cabin is made is asked later
    p.on("step_beacon" if p.is_on("has_cabin_two") else "step_settle")     # (one that waited for her is hers already)
    return p.then("maelle.ride3d.Rider.stage == 0").then("walker.ride3d.Rider.stage == 0")


# --------------------------------------------------------------------------------- with Maelle
def meets(p, told, answers=()):
    """Goes to Maelle, wherever she is, and talks with her until told is on."""
    return deeds.meets(p, "maelle", told, answers)


def spares(p):
    """A second cabin before anybody needs one: one walks in, and out again."""
    builds(p, "cabin", *HERS, 6, 3.4, "cabin_spare_2")
    x, z = p.stands["cabin"]
    p.go(x, z + WIDE["cabin"] + 1, 0.5).walks(x, z + 2.4, 0.3).walks(x, z + 0.4, 0.3).wait(60)
    return p.walks(x, z + 2.4, 0.3).walks(x, z + WIDE["cabin"] + 1, 0.5).wait(60)


def thanks(p):
    """Maelle has the cabin that was to spare, and says so; the rain is caught already, so she may be asked to help."""
    return meets(p.on("has_cabin_two").wait(120), "cabin_two_told").on("may_task")


def catches_rain(p):
    """Leaves on four poles, for the rain to come: no more climbing to the spring."""
    return builds(p, "rainwater", *RAIN_AT, 4, 2.4, "has_rainwater")


def hangs_up(p):
    """The rack, and what is fished dries on it."""
    builds(p, "dryer", *DRYER_AT, 4, 2.2, "has_dryer")
    x, z = p.stands["dryer"]
    for _ in range(2):
        fishes(p, 3)
        p.go(x, z, 1.9)
        aim = lambda: p.look(x, ground(x, z) + 1.1, z).wait(4)
        while p.see("on_rack_1.rules.Number.value") and not p.is_on("rack_dried_1"):
            p.waited += 60
            p.wait(60)
        for _ in range(6):      # takes down what is dry, hangs up what is not
            aim().press("use", 2, 16)
    return p


def puts_by(p):
    """Meals for those who will come: coconuts, and what fish has dried."""
    while p.see("food_stored.rules.Number.value") < 14:
        cares(p)
        x, z = p.stands["dryer"]
        if p.is_on("rack_dried_1"):
            p.go(x, z, 1.9).look(x, ground(x, z) + 1.1, z).wait(4)
            for _ in range(5):
                p.press("use", 2, 16)
        more = 14 - p.see("food_stored.rules.Number.value") - amount(p, "dried")
        while amount(p, "coconut") < more and there(p, "coconut_"):
            picks(p, "coconut_", "coconut", amount(p, "coconut") + 1)
        if amount(p, "coconut") + amount(p, "dried") == 0:
            p.waited += 600
            p.wait(600)
            continue
        puts_down(p)
    return p


def gleans(p):
    """The coconuts that have fallen by now, for the stores."""
    while there(p, "coconut_", 45) and room(p, "coconut"):
        had = amount(p, "coconut")
        picks(p, "coconut_", "coconut", had + 1, 45)
        if amount(p, "coconut") == had and not there(p, "coconut_", 45):
            break
    return puts_down(p)


def piles_up(p):
    """The great fire: its wood, its stones and its ropes, in many trips."""
    gleans(p)
    if not p.is_on("has_pick"):
        makes(p, "pick")
    builds(p, "beacon", *BEACON, 5, 2.8, "has_beacon")


def burns(p):
    """The evening, the light, and a raft that answers."""
    x, z = p.stands["beacon"]
    p.go(x, z, 2.8)
    while not p.is_on("night_falls"):
        p.waited += 60
        p.wait(60)
    p.go(x, z, 2.8).look(x, ground(x, z) + 1.2, z).wait(6).press("use")
    return p.on("beacon_lit").on("raft_comes", 900).on("step_basile", 2400)


def welcomes(p):
    """Basile lands and walks up the beach: he is talked to, and all is asked before he is told to come."""
    p.on("basile_waits")
    for _ in range(12):
        x, _, z = at = p.see(*(f"basile.transform3d.Position.{axis}" for axis in "xyz"))
        p.go(x, z, 2.4).look(at[0], at[1] + 0.25, at[2])
        if p.see("basile.fps3d.WalkTo.arrived"):
            break
        p.wait(60)
    for _ in range(4):      # (the way there may be longer than was thought)
        p.look(at[0], at[1] + 0.25, at[2]).press("use", 2, 60)
        if p.is_on("held_still"):
            break
        x, _, z = at = p.see(*(f"basile.transform3d.Position.{axis}" for axis in "xyz"))
        p.wait(120).go(x, z, 1.8)
    return talks(p, "basile_home", (0, 0, 0, 0)).then("basile.ride3d.Rider.stage == 0")


def builds_in_stone(p):
    """The house in its four stages."""
    p.on("basile_home").wait(90)
    return builds(p, "house", *STONE_HOUSE, 7, 3.6, "has_house")


def ends(p):
    """All three before the house, the days that fly, the title that is given, and the first screen again."""
    p.on("held_still").wait(420)
    talks(p, "time_flies")
    p.on("ended", 1600).wait(400).press("accept", 2, 120)
    return p.then("scene is title")


WHOLE = [finds_book, knaps, lights, quenches, dines, shelters, works_wood, houses, sleeps, catches_rain, spares, sees, mends, rescues, rows_home,
         thanks, hangs_up, piles_up, puts_by, burns, welcomes, builds_in_stone, ends]


def plays(p, upto=None):
    """The age, in the order that suits whoever is in no hurry, and what each part of it asks for."""
    for part in WHOLE[[part.__name__ for part in WHOLE].index(FROM) if FROM else 0:]:
        if part is not WHOLE[0]:
            p.leaves(part.__name__)
        began, trips, felled, waited = p.now, p.trips, p.felled, p.waited
        part(p)
        if part is not ends:
            cares(p)
        print(f"  {part.__name__:<14}{(p.now - began) / 3600:5.1f} min, {p.trips - trips:3} trips, {p.felled - felled:2} palms, "
              f"{(p.waited - waited) / 3600:.1f} min waited; at {p.now / 3600:.1f} min, {p.nights} nights, {p.broken} tools broken, "
              f"lowest gauge {p.lowest:.0f}, fainted {p.fainted:.0f} times{', a storm' if p.stormed else ''}" + (f", not reached: {', '.join(p.unreached)}" if p.unreached else ""), flush=True)
        if part is upto:
            break
    return p


def the_first_morning(gerun):
    p = plays(Player(gerun, "the_first_morning", "The notebook, wood and stones, a hatchet, a fire: the first minutes, from the title."), lights)
    return p.then("has_axe.toggle.Toggle.on == true").then("fire_lit.toggle.Toggle.on == true").written()


def the_first_noon(gerun):
    p = plays(Player(gerun, "the_first_noon", "A coconut opened, a gourd, a rod, and two fish browned on the spit: one is eaten, the other kept by whoever is no longer hungry."), dines)
    return p.then("eaten.rules.Number.value == 1").then("has_gourd.toggle.Toggle.on == true").written()


def the_first_days(gerun):
    p = plays(Player(gerun, "the_first_days", "A shelter, a workbench, planks, and a cabin."), sleeps)
    return p.then("cabin_up_1.toggle.Toggle.on == true").written()


def the_whole_age(gerun):
    return plays(Player(gerun, "the_whole_age", "The first age, from the wreck to the end.")).written()


PLAYED = {name: made for name, made in list(globals().items()) if name.startswith("the_")}


if __name__ == "__main__":
    all_of(PLAYED, __file__)
