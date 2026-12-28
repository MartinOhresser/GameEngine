#!/usr/bin/env python3
"""Plays games/ilot with gerun --play, as a player who sees where they are, and writes its scenarios.

    python3 games/ilot/tools/play.py path/to/gerun [part of a scenario's name]

Where a walk ends, when a fish bites and how it pulls depend on the relief and on the seed: this player looks at
the game as it goes, decides, and what it did is kept as a scenario. Run it again after a change of the rules or of the places, then run
make_game.py, which lists the scenarios in the manifest. No library needed.
"""

import json
import math
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import needs

GAME = Path(__file__).resolve().parent.parent
SCENARIOS = GAME / "scenarios"
RELIEF, STEP = GAME / "grids" / "heights.json", 3.0  # metres between two of its numbers
SPEED = 4.2 / 60  # metres a tick
EYE = 0.8


def uncommented(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    return json.loads("\n".join(line for line in lines if not line.startswith("//")))


def ground(x, z, rows=[], middle=[]):
    """How high the island is there. Its table lies around the place of the entity "island"."""
    if not rows:
        rows += uncommented(RELIEF)["rows"]
        island = next(one for one in uncommented(GAME / "scenes" / "age_0.json")["entities"] if one.get("name") == "island")
        middle += [island["components"]["transform3d.Position"].get(axis, 0) for axis in "xz"]
    across, down = (x - middle[0]) / STEP + (len(rows[0]) - 1) / 2, (z - middle[1]) / STEP + (len(rows) - 1) / 2
    i, j = int(across), int(down)
    u, v = across - i, down - j
    return ((rows[j][i] * (1 - u) + rows[j][i + 1] * u) * (1 - v) +
            (rows[j + 1][i] * (1 - u) + rows[j + 1][i + 1] * u) * v)


# The CI replays on five machines the scenarios that are not `long`, most of them in a debug build, where
# this island takes about a fifteenth of a second a tick. Longer than this, one is for this computer alone.
SHORT = 1500  # ticks


class Player:
    """The game, played live by gerun --play: what is done is kept for the scenario. now is the tick reached."""

    def __init__(self, gerun, name, comment):
        self.gerun, self.name, self.comment = str(Path(gerun).resolve()), name, comment
        self.now, self.inputs, self.expect = 0, [], []
        self.stands = {}    # where what was built stands, by the flag that says it is
        self.places = {one["name"]: one["components"]["transform3d.Position"]
                       for one in uncommented(GAME / "scenes" / "age_0.json")["entities"]
                       if "name" in one and "transform3d.Position" in one.get("components", {})}
        self.live = subprocess.Popen([self.gerun, str(GAME / "game.json"), "--play"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, encoding="utf-8")
        # The title first, then a new game.
        self.wait(60).press("accept").until("walker.transform3d.Position.y", lambda y: True)

    def ask(self, order):
        self.live.stdin.write(order + "\n")
        self.live.stdin.flush()
        said = self.live.stdout.readline().split()
        if not said or said[0] == "error":
            sys.exit(f"{self.name}, tick {self.now}: {order}: {' '.join(said)}")
        return said

    def fail(self, why):
        sys.exit(f"{self.name}, tick {self.now}: {why}")

    # ------------------------------------------------------------------ what the hands do
    def set(self, action, value=1):
        self.inputs.append({"tick": self.now, "action": action, "value": value})
        self.ask(f"set {action} {value}")

    def wait(self, ticks):
        self.ask(f"run {ticks}")
        self.now += ticks
        return self

    def hold(self, action, ticks, value=1):
        self.set(action, value)
        self.wait(ticks)
        self.set(action, 0)
        return self

    def press(self, action, ticks=2, then=6):
        return self.hold(action, ticks).wait(then)

    # ------------------------------------------------------------------ what the eyes see
    def see(self, *fields):
        """What these fields are now; None when their entity is gone."""
        said = self.ask("see " + " ".join(fields))[1:]
        values = [None if one == "none" else float(one) for one in said]
        return values[0] if len(values) == 1 else values

    def until(self, field, good, horizon=600, spare=2):
        """Waits until the field is good."""
        for _ in range(horizon):
            value = self.see(field)
            if value is not None and good(value):
                return self.wait(spare)
            self.wait(1)
        return self.fail(f"{field} is never good (it is {self.see(field)})")

    def on(self, toggle, horizon=600):
        return self.until(f"{toggle}.toggle.Toggle.on", lambda value: value > 0, horizon)

    def is_on(self, toggle):
        return (self.see(f"{toggle}.toggle.Toggle.on") or 0) > 0

    # ------------------------------------------------------------------ walking and looking
    BODY = tuple(f"walker.transform3d.Position.{axis}" for axis in "xyz") + ("walker.fps3d.Look.yaw",
                                                                            "walker.fps3d.Look.pitch")

    def body(self):
        return tuple(self.see(*self.BODY))

    def look(self, x, y, z, body=None):
        """Turns the eyes to a point of the world."""
        px, py, pz, yaw, pitch = body or self.body()
        dx, dy, dz = x - px, y - (py + EYE), z - pz
        turn = (math.degrees(math.atan2(-dx, -dz)) - yaw + 180) % 360 - 180
        lift = math.degrees(math.atan2(dy, math.hypot(dx, dz))) - pitch
        self.set("look_x", round(-turn / 0.12, 3))
        self.set("look_y", round(-lift / 0.12, 3))
        self.wait(1)
        self.set("look_x", 0)
        self.set("look_y", 0)
        return self.wait(2)

    def climb(self, x, z, near):
        """Up a steep slope, or down: slower, and a little across, so the eyes are set right at every step."""
        for _ in range(60):
            body = self.body()
            if math.hypot(x - body[0], z - body[2]) < near:
                return self
            self.look(x, body[1] + EYE, z, body).hold("move_y", 24, -1).wait(2)
        return self.fail(f"cannot climb to {x:.1f}, {z:.1f} (at {body[0]:.1f}, {body[2]:.1f})")

    def height(self, name):
        """How high it is; what was put there by the hand has no name of its own, and lies on the ground."""
        seen = self.see(f"{name}.transform3d.Position.y")
        return ground(self.places[name]["x"], self.places[name]["z"]) if seen is None else seen

    def go(self, x, z, near=1.4, tries=40):
        """Walks until near a point, around what stands in the way."""
        aside, before = 0, None
        for _ in range(tries):
            body = self.body()
            far = math.hypot(x - body[0], z - body[2])
            if far <= near + 0.15:
                return self
            stuck = before is not None and before - far < 0.6 * min(before - near, 1.5)
            before = far
            if stuck:
                aside += 1
                turn = (aside - 1) % 8
                side = math.radians((80, -80, 80, -80, 125, -125, 160, -160)[turn])
                dx, dz = x - body[0], z - body[2]
                tx = body[0] + dx * math.cos(side) - dz * math.sin(side)
                tz = body[2] + dx * math.sin(side) + dz * math.cos(side)
                self.look(tx, body[1] + EYE, tz, body).hold("move_y", (24, 48, 60, 80, 60, 90, 60, 90)[turn], -1).wait(4)
                before = None
                continue
            self.look(x, body[1] + EYE, z, body)
            self.hold("move_y", max(3, int((far - near) / SPEED)), -1).wait(6)
        return self.fail(f"cannot reach {x:.1f}, {z:.1f} (at {body[0]:.1f}, {body[2]:.1f})")

    def to(self, name, near=1.4, over=0.1):
        """Walks to a thing of the scene, and looks at it."""
        at = self.places[name]
        self.go(at["x"], at["z"], near)
        return self.look(at["x"], self.height(name) + over, at["z"])

    def take(self, *names):
        for name in names:
            self.to(name).press("use")
        return self

    # ------------------------------------------------------------------ the end
    def then(self, check, at=None):
        self.expect.append({"at": self.now if at is None else at, "check": check})
        return self

    def written(self):
        made = {"schema_version": 1, "name": self.name, "ticks": self.now + 1}
        if self.now + 1 > SHORT:
            made["long"] = True
        made.update(inputs=self.inputs, expect=self.expect)
        self.live.stdin.close()
        (SCENARIOS / f"{self.name}.json").write_text(
            f"// {self.comment}\n// Written by tools/play.py, which played it.\n" + laid(made), encoding="utf-8",
            newline="\n")
        print(f"{self.name}: {self.now} ticks ({self.now / 3600:.1f} min)", flush=True)
        return True


def laid(scenario):
    """One input, one check a line."""
    rows = {key: value for key, value in scenario.items() if key not in ("inputs", "expect")}
    text = "{\n" + "".join(f"  {json.dumps(key)}: {json.dumps(value)},\n" for key, value in rows.items())
    for key, end in (("inputs", ","), ("expect", "")):
        text += f'  "{key}": [\n' + ",\n".join("    " + json.dumps(one) for one in scenario[key]) + f"\n  ]{end}\n"
    return text + "}\n"


# ------------------------------------------------------------------------------ the notebook
MIDDLE = (640, 360)     # of the screen, in pixels
PAGE = {name: (tab, place) for tab, names in enumerate((        # where each recipe is: its category, its place there
    ("axe", "mallet", "rod"), ("shelter", "cabin", "cabin_two", "house"), ("fire", "spit", "boat", "dryer", "rainwater", "beacon")))
        for place, name in enumerate(names)}


def clicks(p, right, down):
    """A click on the page, so far from the middle of the screen (gamekit.recipes lays it out)."""
    p.set("pointer_x", MIDDLE[0] + right)
    p.set("pointer_y", MIDDLE[1] + down)
    return p.wait(3).press("menu_click", 2, 6)


def turns_to(p, recipe):
    """Opens the notebook, and chooses a recipe that is known."""
    tab, place = PAGE[recipe]
    p.on("book_at_hand").press("open_book").on("craft_book")
    clicks(p, tab * 144 - 384, -257)
    clicks(p, -236, place * 60 - 142)
    return p if p.see(f"make_{recipe}.recipes.Recipe.state") else p.fail(f"{recipe} is not known yet")


def off_the_page(p):
    """The mouse is put away: left where it was, it would choose what comes under it, in a talk for one."""
    p.set("pointer_x", 0)
    p.set("pointer_y", 0)
    return p


def closes(p):
    off_the_page(p).press("book_close")
    return p.wait(6) if not p.is_on("craft_book") else p.fail("the notebook does not close")


def crafts(p, recipe):
    """Makes it, there and then; a building closes the notebook, and its place is to be chosen."""
    turns_to(p, recipe)
    if not p.see(f"make_{recipe}.recipes.Recipe.craftable"):
        p.fail(f"{recipe} cannot be made: " + ", ".join(f"{kind} {amount(p, kind)}" for kind in ("wood", "stone", "leaf", "rope", "plank", "canvas")))
    clicks(p, 236, 206)
    return closes(p) if recipe in ("axe", "mallet", "rod", "spit") else off_the_page(p).wait(12)


# ------------------------------------------------------------------------------- the first age
def finds_book(p):
    return p.wait(240).take("notebook_ashore").on("has_book")


def gathers(p):
    if not p.is_on("has_book"):
        finds_book(p)
    return p.take("driftwood_2", "stone_1", "driftwood_1", "stone_2", "driftwood_3")


def knaps(p):
    return crafts(p, "axe").on("has_axe").then("make_axe.recipes.Recipe.times == 1")


def lights(p):
    """The fire of the notebook, laid at the edge of the sand, then two sticks rubbed until it burns."""
    crafts(before_hearth(p), "fire")
    return rubs(lays_fire(p))


def rubs(p):
    """Two sticks, until it burns."""
    p.to("fire", 1.7, 0.4)
    for _ in range(6):
        p.press("use", 2, 10)
    return p.on("fire_lit")


def before_hearth(p):
    x, z = HEARTH
    return p.go(x + 1, z + 2, 0.8).look(x, ground(x, z), z)


def lays_fire(p):
    p.wait(20).press("act", 2, 30)
    if not p.see("planner.build3d.Builder.placed"):
        p.fail(f"not placed, why {p.see('planner.build3d.Builder.why')}")
    x, z = p.see("planner.build3d.Builder.x", "planner.build3d.Builder.z")
    p.places["fire"] = {"x": x, "z": z}
    return p


def eats_shells(p):
    """Three from the sand nearby, opened and eaten by the fire."""
    p.on("step_shells", 400)
    while amount(p, "shell") < 3:
        left = [name for name in p.places if name.startswith("shell_") and "ashore" not in name and p.see(f"{name}.renew.Spot.state") == 2]
        x, _, z, *_ = p.body()
        before = amount(p, "shell")
        p.to(min(left, key=lambda name: math.dist((x, z), (p.places[name]["x"], p.places[name]["z"])))).press("use")
        if amount(p, "shell") != before + 1:
            p.fail("this shell is not to be taken")
    p.to("fire", 1.7, 0.4)
    for _ in range(3):
        p.press("use", 2, 30)
    return p.then("eaten_shells.rules.Number.value == 3").then("shell.reserve.Reserve.amount == 0")


def drinks(p):
    """The pot by the wreck, the spring up the hill, a piece of wood under the pot, and a drink."""
    p.on("step_water").take("pot").on("has_pot")
    fills(p).on("spring_found")
    boils(p)
    return p.on("to_drink", 400).look(*fire_over(p)).press("use").on("has_drunk")


def fills(p):
    """Up to the spring by the way, and the pot is full."""
    if not p.is_on("has_pot"):      # (whoever skipped the first morning)
        p.take("pot").on("has_pot")
    p.go(FOOT[0], FOOT[1], 1.2)
    for x, z in WAY:
        p.climb(x, z, 1.5)
    at = p.places["spring"]
    p.climb(at["x"], at["z"], 2.8).look(at["x"], p.height("spring") + 0.5, at["z"])
    return p.press("use").on("pot_full")


def boils(p):
    """Down again, the pot over the fire."""
    for x, z in reversed(WAY):
        p.climb(x, z, 1.5)
    if p.is_on("fire_low"):
        saves_fire(p)
    if not p.is_on("fire_lit"):     # the storm put it out while one was away
        rubs(p)
    if amount(p, "wood") < 1:
        finds_wood(p)
    return p.to("fire", 1.7, 0.5).press("use").on("pot_there")


def finds_wood(p, wood=1):
    """One more piece of wood: what the sea left, or a palm until there are so many."""
    for name in ("driftwood_4", "driftwood_5"):
        if p.see(f"{name}.transform3d.Position.x") is not None:
            return p.take(name)
    return gathers_wood(p, wood)


def nearest(p, start):
    """The nearest thing of this name that still lies there."""
    x, _, z, *_ = p.body()
    left = [name for name in p.places if name.startswith(start) and p.see(f"{name}.transform3d.Position.x") is not None]
    return min(left, key=lambda name: math.dist((x, z), (p.places[name]["x"], p.places[name]["z"])))


def makes_mallet(p):
    """Two pieces of wood and a stone."""
    while amount(p, "wood") < 2:
        finds_wood(p, 2)
    if amount(p, "stone") < 1:
        p.take(nearest(p, "stone_"))
    return crafts(p, "mallet").on("has_mallet")


def makes_rod(p):
    if not p.is_on("has_mallet"):
        makes_mallet(p)
    if amount(p, "wood") < 1:
        finds_wood(p)
    return crafts(p.take("rope_ashore"), "rod").on("has_rod")


def makes_spit(p):
    while amount(p, "wood") < 2:
        finds_wood(p, 2)
    return crafts(p, "spit").on("has_spit")


def catches(p, fish):
    """Casts, waits for the bite, answers it, and keeps the tension where it must be."""
    amount = "fish.reserve.Reserve.amount"
    for _ in range(12):
        p.hold("act", 50).wait(90)
        p.until("catcher.reaction.Cue.state", lambda state: state == 2, 2400, 8)
        p.press("act", 2, 1)
        for _ in range(400):
            if not p.is_on("fight"):
                break
            tension, center = p.see("catcher.tug.Tug.tension", "catcher.tug.Tug.center")
            if tension < center:
                p.hold("act", 6)
            else:
                p.wait(6)
        p.wait(30)
        if p.see(amount) >= fish:
            return p
        p.press("home", 2, 60)
    return p.fail("no fish")


def eats(p):
    p.on("step_fish")
    p.go(SHORE[0] - 1, SHORE[1], 0.8).look(SHORE[0] + 12, 0, SHORE[1])
    catches(p, 2)
    makes_spit(p)
    p.to("fire", 1.7, 0.4).press("use", 2, 30).press("use", 2, 30)
    x, y, z = fire_over(p)
    for one, aside in ((1, -0.27), (2, 0.27)):      # each browns for a while, then is taken, for later
        p.on(f"done_{one}", 1700).look(x + 0.97 * aside, y + 0.4, z + 0.24 * aside)
        p.press("use", 2, 30)
    return p.until("cooked_fish.reserve.Reserve.amount", lambda cooked: cooked == 2)


def eats_from_the_bag(p):
    """One of the cooked fish. What a slot holds is only known by using it: a tool on the way there is taken in hand."""
    held = amount(p, "cooked_fish")
    for slot in range(24):
        if not p.is_on("bag"):
            p.press("bag", 2, 20).on("bag")
        p.set("pointer_x", MIDDLE[0] + (slot % 6 - 2.5) * 86)
        p.set("pointer_y", MIDDLE[1] - 27 + (slot // 6 - 1.5) * 86)
        if p.wait(4).see("bag_hand.inventory.Hand.can_use"):
            p.press("bag_use", 2, 20)
        if amount(p, "cooked_fish") < held:
            return off_the_page(p).wait(60)
    return p.fail("no cooked fish in the bag")


def fire_over(p):
    at = p.places["fire"]
    return at["x"], p.height("fire") + 0.5, at["z"]


def strikes(p, blows, rest=42):
    for _ in range(blows):
        p.press("act", 2, rest - 2)
    return p


MALLET = 6             # the phase of the hands that build
LOGS = (1.36, 2.56, 3.76)  # how far from the foot of a palm its logs lie


def fells(p, *palms):
    """Strikes each palm until it falls, then walks over its logs, which lie away from who struck. A palm has no name of
    its own: what is known of it is what the place it grows on says (renew.Spot), gone once it lies on the ground."""
    p.press("take_axe")
    for name in palms:
        at = p.places[name]
        p.go(at["x"], at["z"], 1.5)
        p.look(at["x"], p.height(name) + 0.9, at["z"])
        body = p.body()
        strikes(p, 4).until(f"{name}.renew.Spot.state", lambda state: state == 3, 300, 20)
        away = math.atan2(body[0] - at["x"], body[2] - at["z"])
        before = p.see("wood.reserve.Reserve.amount")
        for log in LOGS:
            p.go(at["x"] - math.sin(away) * log, at["z"] - math.cos(away) * log, 0.3)
        if p.see("wood.reserve.Reserve.amount") < before + 6:
            p.fail(f"the logs of {name} give only {p.see('wood.reserve.Reserve.amount') - before}")
    return p


def builds(p, x, z, away, built, page):
    """Chooses it in the notebook at `away` from x, z, places it there, then strikes until it stands."""
    crafts(p.press("take_axe").go(x + away[0], z + away[1], 0.8).look(x, ground(x, z), z), page).wait(20)
    before = p.see("planner.build3d.Builder.placed")
    p.press("act", 2, 30)
    p.stands[built] = p.see("planner.build3d.Builder.x", "planner.build3d.Builder.z")
    if p.see("planner.build3d.Builder.placed") == before:
        p.fail(f"not placed, why {p.see('planner.build3d.Builder.why')}")
    return raises(p, *p.stands[built], built)


def raises(p, x, z, built, blows=80):
    """Strikes a site, which brings what it needs, until built is on."""
    for _ in range(blows):
        body = p.body()
        far = math.hypot(x - body[0], z - body[2])
        if far > 3.4:
            p.go(x, z, 3.2)
        p.look(x, ground(x, z) + 1, z)
        strikes(p, 4)
        if p.see("hands.phase.Phase.current") != MALLET and not p.is_on(built):
            p.fail(f"the mallet does not come before {built}")
        if p.is_on(built):
            return p
    return p.fail(f"{built} never comes")


def shelters(p):
    """Palms, and a roof of their leaves."""
    gathers_wood(p, 4, 6)
    return builds(p, *SHELTER, (1, 5), "has_shelter", "shelter")


def cuts(p):
    """The wood and the leaves of the cabin."""
    return gathers_wood(p, 10, 4)


def houses(p):
    return builds(p, *CABIN, (0.5, 5.5), "has_cabin", "cabin")


def goes_to_bed(p):
    """Under the shelter, or in the cabin once there is one; one gets up in the morning."""
    for _ in range(900):        # (the day may be young)
        if p.is_on("may_rest"):
            break
        p.wait(60)
    p.on("may_rest")
    if p.is_on("has_cabin"):
        x, z = CABIN
        p.go(x + 5, z + 4, 1).go(x, z + 4, 0.6).look(x, ground(x, z) + 1.6, z)
    else:
        x, z = p.stands["has_shelter"]
        p.go(x + 0.5, z + 3, 0.8).look(x, ground(x, z) + 0.8, z)
    return p.press("use", 2, 120).until("held_still.toggle.Toggle.on", lambda held: not held)


def sleeps(p):
    """The first night under a roof: in the morning someone waits out at sea."""
    return goes_to_bed(p).on("raft_there")


def sees(p):
    """Goes out of the cabin to the shore, and looks at the yellow dot."""
    x, z = CABIN
    p.go(x, z + 5, 1).go(x + 5, z + 4, 1).go(*LOOKOUT, 1)
    return p.look(*RAFT_AT).on("sign_seen").on("step_boat")


def talks(p, until, answers=()):
    """Listens, and gives these answers when asked, until this toggle is on."""
    answers = iter(answers)
    for _ in range(40):
        if p.is_on(until):
            break
        if p.see("talk.dialogue.Conversation.state") == 3:
            for _ in range(next(answers)):
                p.press("menu_down", 2, 20)
            p.press("accept", 2, 60)
        else:  # the rest of the line, then the next one
            p.press("talk_on", 2, 90)
    return p.on(until)


def mends(p):
    """The boards of the wreck and a rope, its page of the notebook, then the hull in three times, which is seen to change each time."""
    at = p.places["wreck_boat"]
    frees_boards(p)
    crafts(p.on("has_planks").take("rope_wreck").press("take_axe"), "boat").on("boat_sited")
    stage = lambda: p.see("wreck_boat.build3d.Site.stage")
    for third in (1, 2, 3):
        for _ in range(30):
            p.go(at["x"], at["z"], 2.6)
            p.look(at["x"], ground(at["x"], at["z"]) + 0.4, at["z"])
            strikes(p, 2)
            if stage() >= third or p.is_on("boat_ready"):
                break
        else:
            p.fail(f"the hull stays at {stage()}")
        if third < 3:
            p.wait(10).then(f"wreck_boat.build3d.Site.stage == {third}")
    return p.on("step_sail")


def frees_boards(p):
    """The six boards beside the wreck, the nearest first."""
    p.press("take_axe")
    for _ in range(12):
        if p.see("boat_planks.rules.Number.value") >= 12:
            break
        x, _, z, *_ = p.body()
        left = [name for name in p.places if name.startswith("board_") and p.see(f"{name}.transform3d.Position.x") is not None]
        name = min(left, key=lambda name: math.dist((x, z), (p.places[name]["x"], p.places[name]["z"])))
        for _ in range(6):
            if p.see(f"{name}.transform3d.Position.x") is None:
                break
            p.to(name, 1.6, 0.1)
            strikes(p, 1)
    return p


# ---------------------------------------------------------------------------------------- at sea
HULL = ("boat.transform3d.Position.x", "boat.transform3d.Position.z", "boat.transform3d.Rotation.yaw")


def boards(p):
    x, z, _ = p.see(*HULL)
    p.go(x, z, 3).look(x, p.height("boat") + 0.6, z).press("use")
    return p.until("walker.ride3d.Rider.stage", lambda stage: stage == 2).on("rows").wait(20)


def rows(p, x, z, near, done=None, step=48):
    """Rows to a point, a look at the heading every now and then, in rhythm where the way is straight."""
    p.set("move_y", -1)
    turned, ahead = 0, -1
    for _ in range(400):
        px, pz, yaw = p.see(*HULL)
        if math.hypot(x - px, z - pz) < near or (done and p.see(done)):
            break
        aside = (math.degrees(math.atan2(px - x, pz - z)) - yaw + 180) % 360 - 180
        turn = round(max(-1.0, min(1.0, -aside / 25)), 2) if abs(aside) > 4 else 0
        go = 0 if abs(aside) > 60 else -1  # a sharp turn is made on the spot
        if turn != turned:
            p.set("move_x", turn)
        if go != ahead:
            p.set("move_y", go)
        turned, ahead = turn, go
        left = 96 - p.see("boat.boat3d.Oars.time") * 60
        if 0 < left < step and abs(aside) < 20:  # the next stroke starts: a press in time
            p.wait(max(1, int(left)))
            p.press("act", 2, max(1, step - int(left)))
        else:
            p.wait(step)
    else:
        p.fail(f"never within {near} of {x}, {z} (at {p.see(*HULL)})")
    p.set("move_x", 0)
    p.set("move_y", 0)
    return p


def rescues(p):
    """Out to the raft, a talk, and she comes aboard."""
    boards(p).on("step_raft")
    rows(p, RAFT_AT[0], RAFT_AT[2], 5.4).on("raft_reached").wait(60)
    p.look(RAFT_AT[0] + 0.2, 1.15, RAFT_AT[2] + 0.1).press("use").wait(60)
    return talks(p, "step_home", (0, 1)).on("maelle_aboard").then("her_raft.ride3d.Seat.taken == false")


def rows_home(p):
    """Back to the beach by the camp: the player gets off, she follows, and they say what comes next."""
    p.wait(200)
    rows(p, 20, 27, 1, "boat.boat3d.Hull.aground").wait(120).press("home")
    p.until("walker.ride3d.Rider.stage", lambda stage: stage == 0).on("landed").wait(200)
    for _ in range(4):  # the eyes follow her up the beach
        p.look(*p.see(*(f"maelle.transform3d.Position.{axis}" for axis in "xyz"))).wait(60)
    talks(p.on("held_still"), "she_is_home", (3,)).on("step_settle")     # how her cabin is made is asked later
    return p.then("maelle.ride3d.Rider.stage == 0").then("walker.ride3d.Rider.stage == 0")


def meets(p, told, answers=()):
    """Goes to Maelle, wherever she is, and talks with her until told is on."""
    for _ in range(8):
        x, _, z = p.see(*(f"maelle.transform3d.Position.{axis}" for axis in "xyz"))
        p.go(x, z, 2.2)
        at = p.see(*(f"maelle.transform3d.Position.{axis}" for axis in "xyz"))  # where she is now: she may have walked on
        p.look(at[0], at[1] + 0.25, at[2])
        if p.see("maelle.fps3d.WalkTo.arrived"):  # she does not go anywhere any more
            break
        p.wait(60)
    p.look(at[0], at[1] + 0.25, at[2]).press("use", 2, 60)
    return talks(p, told, answers)


def gathers_wood(p, wood, leaves=0):
    """Fells palms until there is enough."""
    while p.see("wood.reserve.Reserve.amount") < wood or p.see("leaf.reserve.Reserve.amount") < leaves:
        left = [name for name in p.places if name.startswith("palm_to_fell_") and p.see(f"{name}.renew.Spot.state") == 2]
        x, _, z, *_ = p.body()
        fells(p, min(left, key=lambda name: math.dist((x, z), (p.places[name]["x"], p.places[name]["z"]))))
    return p


def too_soon(p):
    """A blow on her ship before she agrees: it lands, says whose it is, and takes nothing."""
    p.on("step_settle").press("take_axe")
    x, z = BY_THE_WRECK
    middle = p.places["wreck"]
    p.go(x, z, 1.6).look(middle["x"] - 4, p.height("wreck") + 1.5, middle["z"] + 2)
    before = p.see("arm.strike3d.Swing.hits")
    strikes(p, 1)
    if p.see("arm.strike3d.Swing.hits") != before + 1 or p.see("wreck.strike3d.Sturdy.taken") != 0:
        return p.fail("a blow on the wreck, before Maelle agrees, should be told apart and take nothing")
    return p.then(f"arm.strike3d.Swing.hits == {before + 1:g}").then("wreck.strike3d.Sturdy.taken == 0")


def salvages(p):
    """The wreck, load after load: she gave it as she landed."""
    p.on("wreck_told").then("wreck_down.toggle.Toggle.on == false")
    return strikes_wreck(p.press("take_axe"), lambda: p.is_on("wreck_down"))


def strikes_wreck(p, enough):
    x, z = BY_THE_WRECK
    p.go(x, z, 1.6)
    middle = p.places["wreck"]
    p.look(middle["x"] - 4, p.height("wreck") + 1.5, middle["z"] + 2)
    for _ in range(30):
        if enough():
            return p
        strikes(p, 4)
    return p.fail(f"the wreck still stands ({p.see('wreck.strike3d.Sturdy.share')})")


def houses_her(p):
    x, z = HERS
    gathers_wood(p, 8, 6)
    builds(p, x, z, (5.5, 0), "has_cabin_two", "cabin_two")
    return meets(p.wait(120), "cabin_two_told")


def amount(p, kind):
    return p.see(f"{kind}.reserve.Reserve.amount") or 0


def catches_rain(p):
    """A canvas on four poles, for the rain to come."""
    return builds(p, *RAIN_AT, (0, 4), "has_rainwater", "rainwater")


def hangs_up(p):
    gathers_wood(p, 6)
    return builds(p, *DRYER_AT, (0, 4), "has_dryer", "dryer")


def fishes(p, many):
    p.press("take_rod", 2, 20)
    p.go(SHORE[0] - 1, SHORE[1], 0.8).look(SHORE[0] + 12, 0, SHORE[1])
    return catches(p, many).press("take_axe", 2, 20)


def dries(p, many):
    """Hangs what was caught, waits, and takes down what is dry, until there are so many."""
    x, z = p.stands["has_dryer"]
    p.go(x, z, 2.6)
    aim = lambda: p.look(x, ground(x, z) + 1.1, z)
    for _ in range(40):
        if amount(p, "dried") >= many:
            return p
        aim()
        while amount(p, "fish") and p.is_on("rack_free") and not p.is_on("some_dried"):
            p.press("use", 2, 12)
        left = p.see("on_rack.rules.Number.value")
        p.until("dry.reserve.Reserve.amount", lambda dry: dry >= left, 7000)
        aim().press("use", 2, 20)
    return p.fail("the fish never dries")


def saves_fire(p):
    """The first rain: the fire sinks, and two pieces of wood save it, unless they come too late: it is lit again."""
    gathers_wood(p, 2)
    if p.is_on("storm_rages") and not p.is_on("fire_lit"):
        return rubs(p)
    p.on("fire_low", 3000).to("fire", 1.7, 0.4).press("use", 2, 30).press("use", 2, 30)
    return p.until("fire_low.toggle.Toggle.on", lambda on: on == 0)


def draws(p):
    x, z = p.stands["has_rainwater"]
    before = amount(p, "water")
    p.go(x, z, 2.6).look(x, ground(x, z) + 0.9, z).press("use", 2, 20)
    return p if amount(p, "water") == before + 7 else p.fail("no rainwater")


def brings(p):
    """Everything carried goes on the pile."""
    at = dict(zip("xz", p.see("week_pile.transform3d.Position.x", "week_pile.transform3d.Position.z")))
    before = p.see("week_pile.reserve.Stash.held")
    p.go(at["x"] + 1.5, at["z"], 0.6).look(at["x"], ground(at["x"], at["z"]) + 0.4, at["z"]).press("use", 2, 20)
    return p if p.see("week_pile.reserve.Stash.held") > before else p.fail("nothing was put on the pile")


def lacks(p, kind):
    most = {"dried": 10, "coconut": 8, "water": 14, "wood": 14}[kind]
    return most - (p.see(f"week_{kind}.reserve.Reserve.amount") or 0) - amount(p, kind)


def finds_coconuts(p):
    for _ in range(60):
        left = [n for n in p.places if n.startswith("coconut_") and p.see(f"{n}.renew.Spot.state") == 2]
        if lacks(p, "coconut") <= 0:
            return p
        if not left:
            p.wait(1200)
            continue
        x, _, z, *_ = p.body()
        name = min(left, key=lambda n: math.dist((x, z), (p.places[n]["x"], p.places[n]["z"])))
        past_the_cabins(p, p.places[name]["z"]).to(name).press("use")
    return p.fail("not enough coconuts")


def fills_the_pile(p):
    """A week of stores: fish, coconuts, water and wood, brought in as many times as it takes."""
    for _ in range(3):  # (what was eaten or drunk on the way is fetched again; the longest comes last, with something to drink)
        finds_coconuts(p)
        while lacks(p, "water") > 0:
            draws(p) if p.is_on("barrel_full") else boils(fills(p)).wait(320)
        while (more := lacks(p, "dried") - amount(p, "fish")) > 0:
            fishes(p, amount(p, "fish") + min(5, more))
            dries(p, amount(p, "dried") + amount(p, "fish"))
        gathers_wood(p, amount(p, "wood") + max(0, lacks(p, "wood")))
        brings(p)
        if p.is_on("has_week"):
            return p
    return brings(p.wait(60)).on("has_week")


def settles(p):
    """All there is to do, in the order that suits whoever is in a hurry."""
    salvages(p.on("step_settle"))
    houses_her(p)
    catches_rain(p)
    hangs_up(p)
    fills_the_pile(p)
    return p.on("step_beacon", 1200).then("settled.rules.Number.value == 5")


def past_the_cabins(p, z):
    """By the edge of the sea, when both cabins and the rack stand between here and there: not in by a door."""
    for one in (43, 31, 17)[::1 if p.body()[2] > z else -1]:
        if min(p.body()[2], z) < one < max(p.body()[2], z):
            p.go(24.5, one, 1)
    return p


def burns(p):
    x, z = BEACON
    gathers_wood(p, 20)
    past_the_cabins(p, z)
    builds(p, x, z, (-4, 3), "has_beacon", "beacon")
    x, z = p.see("planner.build3d.Builder.x", "planner.build3d.Builder.z")
    p.look(x, ground(x, z) + 1.2, z).on("night_falls", 1600).press("use")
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


def around_the_wreck(p, z):
    """On the side of the hill, when what is wanted is beyond it."""
    here = p.body()[2]
    if (here + 16) * (z + 16) < 0:
        for one in ((-10, -22) if here > -16 else (-22, -10)):
            p.go(14.5, one, 2)
    return p


def quarries(p, stones):
    """Splits rocks, the nearest first, then picks up what lies about, until there are so many stones."""
    p.press("take_axe")
    while amount(p, "stone") < stones:
        left = [n for n in p.places if n.startswith("rock_") and p.see(f"{n}.renew.Spot.state") == 2]
        if not left:
            return p.fail(f"no rock left, {amount(p, 'stone')} stones")
        x, _, z, *_ = p.body()
        name = min(left, key=lambda n: math.dist((x, z), (p.places[n]["x"], p.places[n]["z"])))
        at, before = p.places[name], amount(p, "stone")
        around_the_wreck(p, at["z"])
        p.go(at["x"], at["z"], 1.9).look(at["x"], ground(at["x"], at["z"]) + 0.45, at["z"])
        for _ in range(4):
            strikes(p, 5)
            if amount(p, "stone") > before:
                break
        else:
            p.fail(f"{name} does not split")
    return p


def builds_in_stone(p):
    """Sixty stones, the planks that are left, and the house in its four stages."""
    quarries(p.on("basile_home").wait(90), 60)
    if amount(p, "plank") < 20:
        strikes_wreck(around_the_wreck(p, 0), lambda: amount(p, "plank") >= 20)
    gathers_wood(around_the_wreck(p, 0), 12, 8)
    return builds(p, *STONE_HOUSE, (0, 7), "has_house", "house")


def ends(p):
    """All three before the house, the days that fly, the title that is given, and the first screen again."""
    p.on("held_still").wait(420).then("maelle_model.model3d.Model.opacity == 1")    # whatever she was doing, she came
    she_is_near(p, *p.stands["has_house"], 5)
    talks(p, "time_flies")
    p.on("ended", 1600).wait(400).then("ended.toggle.Toggle.on == true").press("accept", 2, 120)
    return p.then("scene is title")


def is_helped(p):
    """Maelle is asked for wood, and goes on with it until the house stands. At night she sleeps: so does the player."""
    if p.see("turn.rules.Number.value") > 18:     # (days.NIGHT is 19.2)
        goes_to_bed(p).wait(200)
    return works_at(asks(meets(p, "held_still"), "wood"), "wood")


HEARTH, SHELTER = (17.2, 16.0), (13.0, 15.5)
CABIN, HERS, BEACON = (17.0, 27.5), (17.0, 38.0), (21.0, 8.0)
STONE_HOUSE = (15.0, 50.0)
FOOT, WAY = (9.0, 20.5), ((4.0, 23.0), (-5.0, 29.0))      # of the way to the spring, and where it turns
SHORE, LOOKOUT = (26.55, 13.0), (25.8, 27.0)  # where one fishes, and where one sees the raft from
BY_THE_WRECK = (20.8, -11.7)
RAIN_AT, DRYER_AT = (11.5, 23.0), (20.5, 21.0)
RAFT_AT = (104.0, 1.5, 37.0)  # sea.RAFT
WHOLE = [finds_book, gathers, knaps, lights, eats_shells, drinks, makes_mallet, makes_rod, eats, shelters, cuts, houses, sleeps, sees, mends, rescues, rows_home, settles, is_helped, burns,
         welcomes, builds_in_stone, ends]


def the_first_morning(gerun):
    p = Player(gerun, "the_first_morning", "The notebook, wood and stones, a hatchet, a fire: the first minutes, from the title.")
    lights(knaps(gathers(p)))
    return p.on("step_shells", 400).then("has_axe.toggle.Toggle.on == true").then("fire_lit.toggle.Toggle.on == true").written()


def the_notebook(gerun):
    """The mallet, that there is not enough for, is followed until it is made; a shelter is begun, given up, then placed."""
    p = knaps(gathers(Player(gerun, "the_notebook", "The notebook: a recipe followed, made, and a place given up then chosen.")))
    clicks(turns_to(p, "mallet"), 236, 206)
    closes(p).then("make_mallet.recipes.Recipe.followed == true").then("craft_book_rules.recipes.Book.ready == false").wait(40)
    p.press("bag", 2, 30).on("bag").press("open_book", 2, 30).on("craft_book").then("bag.toggle.Toggle.on == false")
    closes(p).wait(20).then("hands.phase.Phase.current == 1")       # from the bag to the notebook: the hatchet is back in hand
    makes_mallet(p).then("make_mallet.recipes.Recipe.times == 1").then("craft_book_rules.recipes.Book.followed == 0").wait(30)
    p.then("hands.phase.Phase.current == 6").wait(180).then("hands.phase.Phase.current == 1")   # seen, then put away
    gathers_wood(p, 4, 6)
    clicks(turns_to(p, "shelter"), 236, 206).wait(40).then("hands.phase.Phase.current == 4").press("home", 2, 30)
    p.then("hands.phase.Phase.current == 1").then("wood.reserve.Reserve.amount >= 4").then("make_shelter.recipes.Recipe.times == 0")
    builds(p, *SHELTER, (1, 5), "has_shelter", "shelter").wait(30)
    return p.then("make_shelter.recipes.Recipe.times == 1").then("make_cabin.recipes.Recipe.state == 1").written()


def leaves(p):
    """Goes back to the title by the pause, which saves the play first."""
    p.press("pause", 2, 20).press("menu_down").press("menu_down").press("accept")
    return p.on("has_save")


def comes_back(p):
    """Continue, the first button of the title."""
    p.press("accept", 2, 60).until("walker.transform3d.Position.y", lambda y: True)
    return p.wait(60) if not p.is_on("pause") else p.fail("the pause is still there")


def the_play_goes_on(gerun):
    """The hatchet made, the title and back: the walker is where they were, and lights their fire."""
    p = knaps(gathers(Player(gerun, "the_play_goes_on", "Back to the title by the pause, then Continue.")))
    p.on("step_fire").wait(60)
    before = p.body()
    after = comes_back(leaves(p)).body()
    if math.dist(before, after) > 0.05:
        p.fail(f"left at {before}, back at {after}")
    return lights(p).then("has_axe.toggle.Toggle.on == true").then("fire_lit.toggle.Toggle.on == true").written()


# What each part of the age comes to, as if it had been played: the facts, not that it was asked. Those of story.STEPS wait until
# they are asked. (Who has slept under a roof sees the
# raft; the way there and back, where she is not carried along, is only taken as done.)
AS_IF = {"book": ["got_book"], "axe": ["axe_made"], "fire": ["lights"], "shells": ["done_shells"], "water": ["done_water"],
         "mallet": ["mallet_made"], "rod": ["rod_made"], "fish": ["done_fish"], "shelter": ["shelter_built"], "cabin": ["cabin_built", "rested"],
         "boat": ["boat_built"], "sail": ["done_sail"], "raft": ["done_raft"], "home": ["home_told"], "settle": ["all_settled"],
         "beacon": ["last_view"], "basile": ["welcomed"]}
MADE = ("book", "axe", "mallet", "rod", "shelter", "cabin", "house")        # of those, what is never asked


def skips_to(p, step):
    """Everything before this step is so, as if it had been played. The hatchet is made, for what comes next."""
    p.wait(240)
    names = list(AS_IF)
    skips(p, names[:names.index(step)] if step in names else names)
    return p.wait(10) if step in MADE else p.on(f"step_{step}")


def skips(p, names):
    for name in names:
        if name not in MADE:
            p.on(f"step_{name}", 1500)
        if name == "fire":      # it has a place: the player's
            lays_fire(before_hearth(p).press("plans_fire"))
        for fact in AS_IF[name]:
            p.press(fact)
    return p.on("step_basile", 1500) if names[-1:] == ["beacon"] else p     # (the raft comes, and ends it as it lands)


def skips_water(p):
    """Someone who was neither hungry nor thirsty."""
    return skips(p, ["shells", "water"])


def the_first_shells(gerun):
    """The beach: three shellfish, eaten by the fire."""
    p = skips_to(Player(gerun, "the_first_shells", "Three shellfish of the beach, eaten by the fire."), "shells")
    return eats_shells(p).on("step_water").then("eaten_shells.rules.Number.value == 3").then("shell.reserve.Reserve.amount == 0").written()


def the_first_water(gerun):
    """The pot by the wreck, the spring on the hill, and what is drunk by the fire."""
    p = skips_to(Player(gerun, "the_first_water", "The pot, the spring up the hill, and a drink by the fire."), "fire")
    p.take("driftwood_1", "driftwood_2", "driftwood_3")
    return drinks(skips(lights(p), ["shells"])).then("water.reserve.Reserve.amount == 2").written()


def the_wrong_sips(gerun):
    """A blow on the wreck, a taste of the sea, water that has not boiled: each says why not, and nothing is taken."""
    p = skips_to(Player(gerun, "the_wrong_sips", "The wreck struck too early, the sea tasted, and water that has not boiled."), "fire")
    p.take("driftwood_1", "driftwood_2", "driftwood_3")
    skips(lights(p), ["shells"]).on("step_water").take("pot").on("has_pot").press("take_axe")
    wreck, before = p.places["wreck"], p.see("arm.strike3d.Swing.hits")
    p.go(*BY_THE_WRECK, 1.6)
    strikes(p.look(wreck["x"] - 4, p.height("wreck") + 1.5, wreck["z"] + 2), 1)
    p.then(f"arm.strike3d.Swing.hits == {before + 1:g}").then("plank.reserve.Reserve.amount == 0").then("wreck.strike3d.Sturdy.share == 1")
    _, _, z, *_ = p.body()
    edge = min((name for name in p.places if name.startswith("sea_edge_") and p.places[name]["z"] > z + 10), key=lambda name: p.places[name]["z"])
    at = p.places[edge]
    p.go(at["x"] - 2.6, at["z"], 0.5).look(at["x"] - 1.2, at["y"], at["z"])
    p.until(f"{edge}.interact3d.Usable.aimed", bool, 10).press("use").then(f"{edge}.interact3d.Usable.uses == 1")
    fills(p).wait(20).press("use").then("raw_spring.interact3d.Usable.uses == 1")
    boils(p).wait(30).look(*fire_over(p)).press("use")
    p.then("camera.interact3d.Aim.has_target == true").then("water.reserve.Reserve.amount == 0")
    return p.on("to_drink", 400).look(*fire_over(p)).press("use").on("has_drunk").written()


def the_storm(gerun):
    """The night after Maelle has her cabin: it rains in the barrel, and on the fire."""
    p = skips_to(Player(gerun, "the_storm", "A canvas from the wreck, the first rain in it, and a fire to save."), "fire")
    p.take("driftwood_1", "driftwood_2", "driftwood_3")
    lights(p)
    names = list(AS_IF)
    skips(p, names[names.index("shells"):names.index("settle")]).on("step_settle").press("wreck_is_told").press("take_axe")
    strikes_wreck(p, lambda: amount(p, "canvas") > 0)
    catches_rain(p).wait(60).press("cabin_two_built").press("night_comes")      # as if she had her cabin, and the day had gone by
    p.on("step_storm", 3000)
    return draws(saves_fire(p).on("barrel_full", 3000)).then("fire_low.toggle.Toggle.on == false").then("water.reserve.Reserve.amount == 7").written()


def the_fish_rack(gerun):
    """A rack, two fish hung there, and the pile that takes them."""
    p = skips_to(Player(gerun, "the_fish_rack", "The drying rack, two fish dried, and the first stores of the week."), "settle")
    p.press("wreck_is_told").press("take_axe")
    strikes_wreck(p, lambda: amount(p, "rope") >= 2)
    dries(fishes(hangs_up(p), 2), 2)
    brings(p)
    return p.then("week_pile.reserve.Stash.held > 1").then("dried.reserve.Reserve.amount == 0").written()


def the_rescue(gerun):
    """The second morning: the yellow dot, the boat mended and pushed out, the raft, and Maelle brought home."""
    p = skips_to(Player(gerun, "the_rescue", "The yellow dot, the boat pushed out, the raft, and Maelle brought home."),
                 "boat")
    p.wait(120).go(*LOOKOUT, 1).look(*RAFT_AT).on("sign_seen").on("step_boat")
    return rows_home(rescues(mends(p))).written()


def settling_in(p):
    """From the boat to the great fire: she has to be home first, so they row."""
    return settles(rows_home(rescues(p)))


def may_ask(p):
    """Maelle home and something built for her: she says that she can help."""
    rows_home(rescues(skips_to(p, "sail")))
    p.press("wreck_is_told").wait(60).press("dryer_built").on("may_task").wait(60)
    return meets(p, "held_still")


def asks(p, task):
    """A hand, among all she can be asked, then what she is to do next; she sets off once they have talked."""
    for row in (1 if p.is_on("has_cabin_two") else 2, ("wood", "pick", "fish", "rest").index(task)):
        while p.see("talk.dialogue.Conversation.state") != 3:  # up to the question
            p.press("talk_on", 2, 60)
        for _ in range(row):
            p.press("menu_down", 2, 20)
        p.press("accept", 2, 60)
    for _ in range(12):
        if not p.is_on("held_still"):
            return p
        p.press("talk_on", 2, 60)
    return p.fail("she still talks")


def meets_again(p):
    """Another task: she is found where she is, and asked."""
    return meets(p, "held_still")


def she_is_near(p, x, z, far):
    at = p.see("maelle.transform3d.Position.x", "maelle.transform3d.Position.z")
    return p if math.dist(at, (x, z)) < far else p.fail(f"Maelle is at {at}, not at {(x, z)}")


def works_at(p, trade):
    """She walks to her place, and works there."""
    working = f"her_{trade}.jobs.Workplace.working"
    p.until(working, lambda there: there == 1, 3000).wait(240)
    if p.see(working) != 1:     # that was the end of a round: the next one
        p.until(working, lambda there: there == 1, 3000).wait(240)
    return she_is_near(p, *p.see(f"her_{trade}.transform2d.Position.x", f"her_{trade}.transform2d.Position.y"), 1.2)


def the_task_of_wood(gerun):
    """Asked for wood, she goes to the trunk, cuts it up and brings two pieces into the store, again and again."""
    p = Player(gerun, "the_task_of_wood", "Maelle asked for wood: the trunk, the way back, and two pieces in the store.")
    works_at(asks(may_ask(p), "wood"), "wood")
    p.until("wood.reserve.Reserve.amount", lambda wood: wood == 2, 4000).on("task_back")
    works_at(p, "wood")
    return p.then("wood.reserve.Reserve.amount == 2").written()


def the_task_of_picking(gerun):
    """Asked to pick, she comes back with a coconut and palm leaves; the play is left while she is at it."""
    p = Player(gerun, "the_task_of_picking", "Maelle asked to pick, the play left and taken up as she works, a coconut and leaves.")
    works_at(asks(may_ask(p), "pick"), "pick")
    comes_back(leaves(p))
    works_at(p, "pick").until("coconut.reserve.Reserve.amount", lambda nuts: nuts == 1, 5000).wait(10)
    return p.then("leaf.reserve.Reserve.amount == 2").then("task_back.toggle.Toggle.on == true").written()


def the_task_of_fishing(gerun):
    """Asked for fish, she fishes from the shore; at night she goes home, and she is back at it in the morning."""
    p = Player(gerun, "the_task_of_fishing", "Maelle asked for fish, home for the night, and one fish in the morning.")
    works_at(asks(may_ask(p), "fish"), "fish").press("night_comes")
    p.until("her_place.jobs.Workplace.working", lambda working: working == 1, 3000).wait(120)
    she_is_near(p, *p.see("her_place.transform2d.Position.x", "her_place.transform2d.Position.y"), 1.2)
    p.then("fish.reserve.Reserve.amount == 0").press("morning_comes")
    works_at(p, "fish").until("fish.reserve.Reserve.amount", lambda fish: fish == 1, 5000).wait(10)
    return p.then("task_back.toggle.Toggle.on == true").written()


def the_task_of_resting(gerun):
    """Told to rest while she brings wood, she puts it down first, then goes back to her place and stays there."""
    p = Player(gerun, "the_task_of_resting", "Maelle asked for wood, then told to rest: home, and nothing more is brought.")
    works_at(asks(may_ask(p), "wood"), "wood")
    asks(meets_again(p), "rest")
    p.until("her_place.jobs.Workplace.working", lambda working: working == 1, 4000).wait(120)
    she_is_near(p, *p.see("her_place.transform2d.Position.x", "her_place.transform2d.Position.y"), 1.2)
    return p.wait(600).then("wood.reserve.Reserve.amount == 0").then("maelle_way.jobs.Worker.carry == 0").written()


def the_night_of_maelle(gerun):
    """Her cabin built, she is asked to pick; at night she goes in, and the morning finds her at work again."""
    p = Player(gerun, "the_night_of_maelle", "Maelle's cabin, a task, the night she spends inside, and the morning.")
    houses_her(salvages(rows_home(rescues(skips_to(p, "sail"))))).on("may_task")
    asks(meets(p, "held_still"), "pick")
    works_at(p, "pick").press("night_comes").on("she_is_in", 4000)
    for _ in range(2):      # the second night as the first
        she_is_near(p, *p.stands["has_cabin_two"], 1.5)  # inside, not on the steps nor beside them
        p.wait(120).then("maelle_model.model3d.Model.opacity <= 0.05").press("morning_comes").wait(60)
        p.then("she_is_in.toggle.Toggle.on == false").then("maelle_model.model3d.Model.opacity == 1")
        works_at(p, "pick").press("night_comes").on("she_is_in", 4000)
    p.press("morning_comes")
    for early in (100, 215, 395):   # the morning comes as she is at her steps, as she climbs, then as she fades: she is not left inside for the day
        works_at(p, "pick").press("night_comes").on("she_enters", 4000).wait(early).press("morning_comes").wait(300)
        p.then("she_is_in.toggle.Toggle.on == false").then("maelle_model.model3d.Model.opacity == 1")
    return works_at(p, "pick").written()


def the_task_at_dusk(gerun):
    """Asked for wood as the night comes, she goes in; the morning finds her at it, without a word more."""
    p = Player(gerun, "the_task_at_dusk", "Wood asked for just before the night, as it comes, and in the night: at it each morning.")
    houses_her(salvages(rows_home(rescues(skips_to(p, "sail"))))).on("may_task")

    def by_morning():
        had = amount(p, "wood")
        p.on("she_is_in", 4000).wait(120).then(f"wood.reserve.Reserve.amount == {had:g}").press("morning_comes")
        works_at(p, "wood").then("her_wood.jobs.Workplace.working == 1").then("she_is_in.toggle.Toggle.on == false")
        return asks(meets_again(p), "rest").until("her_place.jobs.Workplace.working", lambda working: working == 1, 4000).wait(60)

    asks(meets(p, "held_still"), "wood").wait(30).press("night_comes")      # she has just set off
    by_morning()
    meets_again(p).press("night_comes", 2, 20)                              # while they talk
    asks(p, "wood")
    by_morning()
    x, y, z = p.see(*(f"maelle.transform3d.Position.{axis}" for axis in "xyz"))
    p.go(x, z, 2.2).press("night_comes", 2, 10)                             # before she is at her door, a step away
    asks(talks(p.look(x, y + 0.25, z).press("use", 2, 60), "held_still"), "wood")
    by_morning()
    return p.written()


def the_settling_in(gerun):
    """Maelle lets the player take her ship apart, and gets a cabin of its planks."""
    p = needs.kept_full(Player(gerun, "the_settling_in",  # long enough to get thirsty
                               "The wreck taken apart with Maelle's leave, and her cabin built."))
    return settles(too_soon(rows_home(rescues(skips_to(p, "sail"))))).written()


def the_first_night(gerun):
    """Palms, a roof where the player wants it, a night under it, and the raft in the morning."""
    p = Player(gerun, "the_first_night", "Two palms, a roof of their leaves, a night under it, and the raft in the morning.")
    shelters(skips_to(p, "shelter")).then("raft_there.toggle.Toggle.on == false").press("night_comes")      # as if the day had gone by
    return sleeps(p).then("is_night.toggle.Toggle.on == false").written()


def the_first_cabin(gerun):
    """A cabin where the player wants it, and a night in it."""
    p = Player(gerun, "the_first_cabin", "Two palms, a cabin, and a night in it.")
    houses(cuts(skips_to(p, "cabin"))).press("night_comes")
    return sleeps(p).then("has_cabin.toggle.Toggle.on == true").written()


def the_tall_palm(gerun):
    """A blow on a tall palm, a hand and a blow on a big rock: they say why nothing comes, and nothing is taken."""
    p = knaps(gathers(Player(gerun, "the_tall_palm", "A tall palm and a big rock, that say they are too big.")))
    rock = p.places["boulder_2"]
    p.press("take_axe").go(rock["x"], rock["z"], 2.2).look(rock["x"], p.height("boulder_2") + 0.5, rock["z"]).press("use")
    p.then("boulder_2.interact3d.Usable.uses == 1")
    before = p.see("arm.strike3d.Swing.hits")
    strikes(p, 1)
    p.then(f"arm.strike3d.Swing.hits == {before + 1:g}").then("stone.reserve.Reserve.amount == 0")
    at = p.places["palm_near"]
    p.go(at["x"], at["z"], 1.5).look(at["x"], p.height("palm_near") + 0.9, at["z"])
    before = p.see("arm.strike3d.Swing.hits")
    strikes(p, 1)
    return p.then(f"arm.strike3d.Swing.hits == {before + 1:g}").then("wood.reserve.Reserve.amount == 2").written()


def the_great_fire(gerun):
    """Twenty pieces of wood, the great fire, the raft that answers, and Basile who is welcomed."""
    p = skips_to(Player(gerun, "the_great_fire", "The great fire, the raft that answers, and Basile."), "beacon")
    return welcomes(burns(p)).written()


def the_stone_house(gerun):
    """Rocks split, the last planks of the wreck, a house in four stages, and the age that changes."""
    p = skips_to(Player(gerun, "the_stone_house", "Sixty stones, a house in four stages, and the end of the age."), "house")
    return ends(builds_in_stone(p.press("wreck_is_told"))).written()


def the_play_goes_on_at_sea(gerun):
    """Back to the title from the middle of the lagoon with Maelle aboard, then Continue: they row home."""
    p = skips_to(Player(gerun, "the_play_goes_on_at_sea", "Saved half way home, taken up aboard, and brought in."),
                 "boat")
    rescues(mends(p)).wait(200)
    rows(p, 66, 32, 4)
    p.until("boat.boat3d.Hull.speed", lambda speed: abs(speed) < 0.15)  # it glides on for a while
    before = p.see(*HULL)
    after = comes_back(leaves(p)).see(*HULL)
    if math.dist(before, after) > 0.5:
        p.fail(f"left at {before}, back at {after}")
    p.then("walker.ride3d.Rider.stage == 2").then("maelle.ride3d.Rider.stage == 2").then("boat.boat3d.Oars.manned == true")
    return rows_home(p).written()


def walks_up(p):
    """From the beach to the spring, then by the trail to the top of the hill, never straying from it."""
    p.go(FOOT[0], FOOT[1], 1.2)
    ways = [name for name in p.places if name.startswith("trail_")]
    for x, z in (*WAY, *((p.places[name]["x"], p.places[name]["z"]) for name in ways)):
        p.climb(x, z, 1.5)
    return p.on("summit_seen")


def the_hilltop(gerun):
    """Someone who climbs the hill before anything else: the whole island, a smoke in the north, once and for good."""
    p = Player(gerun, "the_hilltop", "Up the trail to the top of the hill, the title and back, and down again.")
    walks_up(p.wait(240)).then("has_book.toggle.Toggle.on == false").wait(120)
    at = p.places["smoke_north"]
    p.look(at["x"], 40, at["z"]).until("think_summit_2.dialogue.Line.times", lambda times: times == 1).wait(200)
    comes_back(leaves(p))
    p.then("summit_seen.toggle.Toggle.on == true")
    ways = [name for name in p.places if name.startswith("trail_")]
    for name in (ways[-3], ways[-1], *reversed(ways)):      # there once more: nothing new is thought
        p.climb(p.places[name]["x"], p.places[name]["z"], 1.5)
    p.then("think_summit_1.dialogue.Line.times == 1").then("think_summit_2.dialogue.Line.times == 1")
    return p.then("has_book.toggle.Toggle.on == false").written()


def the_first_palm(gerun):
    """The hatchet as soon as it is made: a young palm falls, which gives its wood and its leaves."""
    p = fells(knaps(gathers(Player(gerun, "the_first_palm", "A young palm, felled with the hatchet."))), "palm_to_fell_1")
    return p.then("wood.reserve.Reserve.amount >= 4").then("leaf.reserve.Reserve.amount >= 2").written()


def the_line_on_the_sand(gerun):
    """A line thrown on the beach catches nothing and comes back."""
    p = Player(gerun, "the_line_on_the_sand", "A line thrown on dry land comes back.")
    makes_rod(skips_water(lights(knaps(gathers(p)))))
    at = p.places["fire"]
    p.look(at["x"] - 6, ground(at["x"] - 6, at["z"]), at["z"]).hold("act", 30).wait(200)
    return p.then("fish.reserve.Reserve.amount == 0").then("hands.phase.Phase.current == 2").written()


def the_first_noon(gerun):
    p = Player(gerun, "the_first_noon", "A rod, and two fish browned on the spit, one eaten from the bag.")
    for part in WHOLE[:WHOLE.index(eats) + 1]:
        part(p)
    p.then("fire_busy.toggle.Toggle.on == false")
    return eats_from_the_bag(p).then("eaten.rules.Number.value == 1").then("bag.toggle.Toggle.on == false").written()


def the_whole_age(gerun):
    p = needs.kept_fed(Player(gerun, "the_whole_age",
                              "The first age, from the wreck to the end, by one who eats and drinks on the way."))
    for part in WHOLE:
        if part is ends:  # no one has dropped on the way
            for said in ("woke_alone", "woke_found"):
                if p.see(f"starts_{said}.dialogue.Start.times"):
                    p.fail("fainted on the way")
                p.then(f"starts_{said}.dialogue.Start.times == 0")
        part(p)
        print(f"  {p.now} ticks, {p.now / 3600:.1f} min", flush=True)
    return p.written()


PLAYED = {name: made for name, made in list(globals().items()) if name.startswith("the_")}

if __name__ == "__main__":
    wanted = sys.argv[2] if len(sys.argv) > 2 else ""
    chosen = [wanted] if wanted in PLAYED else [name for name in PLAYED if wanted in name]
    began = time.time()
    if len(chosen) > 1:  # each its own program, a few at once
        play = lambda name: subprocess.run([sys.executable, __file__, sys.argv[1], name]).returncode == 0
        with ThreadPoolExecutor(3) as several:
            good = list(several.map(play, chosen))
    else:
        good = [PLAYED[name](sys.argv[1]) for name in chosen]
    print(f"{sum(good)} of {len(good)} played, {time.time() - began:.0f} s")
    sys.exit(0 if all(good) else 1)
