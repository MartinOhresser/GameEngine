#!/usr/bin/env python3
"""Plays games/ilot with gerun --play, as a player who sees where they are, and writes its scenarios.

    python3 games/ilot/tools/play.py path/to/gerun [part of a scenario's name] [--keep] [--from part] [--trips]

Where a walk ends, when a fish bites and how it pulls depend on the relief and on the seed: this player looks at
the game as it goes, decides, and what it did is kept as a scenario. Run it again after a change of the rules or of the places, then run
make_game.py, which lists the scenarios in the manifest. Without --keep nothing is written: it only plays, and says how long each part
takes. Each part leaves its play beside gerun (plays/): with --from piles_up, the great fire is played from there, without the hour
that comes before it. With --trips, each trip to a site is told. No library needed.
"""

import json
import math
import shutil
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
KEEPS, TELLS = "--keep" in sys.argv, "--trips" in sys.argv
FROM = sys.argv.pop(sys.argv.index("--from") + 1) if "--from" in sys.argv else ""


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


class Unreachable(SystemExit):
    """No way was found there."""


class Player:
    """The game, played live by gerun --play: what is done is kept for the scenario. now is the tick reached."""

    def __init__(self, gerun, name, comment, since=FROM):
        """since: the part of the age (WHOLE) that the play goes on with, from the play that was left before it."""
        self.since = since
        self.gerun, self.name, self.comment = str(Path(gerun).resolve()), name, comment
        self.now, self.inputs, self.expect = 0, [], []
        self.stands = {}    # where what was built stands, by its name in the notebook
        self.lying, self.halves, self.sawn = [], [], 0      # what felled palms and split rocks left there, the planks on the bench
        self.houses = []                                    # those one walks around: where they stand, and how wide they are
        self.refused = set()                                # what could not be taken: something stands before it
        # What the age asks of whoever plays it.
        self.waited = self.trips = self.felled = self.lost = self.broken = self.nights = 0
        self.lowest, self.unreached, self.fainted, self.stormed = 100, [], 0, False
        self.places = {one["name"]: one["components"]["transform3d.Position"]
                       for one in uncommented(GAME / "scenes" / "age_0.json")["entities"]
                       if "name" in one and "transform3d.Position" in one.get("components", {})}
        self.live = subprocess.Popen([self.gerun, str(GAME / "game.json"), "--play"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, encoding="utf-8")
        # The title first, then a new game, or the one that was left.
        if since:
            self.ask(f"take {self.left(since, 'save')}")
        self.wait(60).press("accept").until("walker.transform3d.Position.y", lambda y: True)
        if since:
            known = json.loads(self.left(since, "json").read_text(encoding="utf-8"))
            del known["now"]        # (a scenario of its own counts its ticks from the title)
            self.__dict__ |= known
            self.refused = set()
            self.wait(60)

    # What a play that is taken up has to know, besides what the game does.
    KNOWN = ("now", "stands", "places", "lying", "halves", "sawn", "houses", "waited", "trips", "felled", "lost", "broken", "nights", "lowest", "unreached", "fainted", "stormed")

    def left(self, part, kind):
        return Path(self.gerun).parent / "plays" / f"{part}.{kind}"

    def leaves(self, part):
        """The play as it is before this part, for --from."""
        self.press("save_game", 2, 40)
        self.left(part, "json").parent.mkdir(exist_ok=True)
        self.ask(f"keep {self.left(part, 'save')}")
        self.left(part, "json").write_text(json.dumps({one: getattr(self, one) for one in self.KNOWN}), encoding="utf-8")

    def ask(self, order):
        self.live.stdin.write(order + "\n")
        self.live.stdin.flush()
        said = self.live.stdout.readline().split()
        if not said or said[0] == "error":
            sys.exit(f"{self.name}, tick {self.now}: {order}: {' '.join(said)}")
        return said

    def fail(self, why):
        seen = ("hands.phase.Phase.current", "camera.interact3d.Aim.has_target", "aims.toggle.Toggle.on", "held_still.toggle.Toggle.on",
                "carrier.build3d.Bringer.site", "carrier.build3d.Bringer.missing", "scout.build3d.Bringer.site", "scout.build3d.Bringer.share")
        said = ", ".join(f"{one.split('.')[0]} {one.split('.')[-1]} {value}" for one, value in zip(seen, self.see(*seen)))
        raise (Unreachable if why.startswith("cannot reach") else SystemExit)(f"{self.name}, tick {self.now}: {why}\n  at {self.body()}, {said}, {self.stands}")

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

    def walks(self, x, z, near=1.4, tries=40):
        """Walks until near a point, around what stands in the way."""
        aside, before = 0, None
        for _ in range(tries):
            body = self.body()
            far = math.hypot(x - body[0], z - body[2])
            if far <= near + 0.15:
                return self
            stuck = before is not None and before - far < 0.6 * min(before - near, 1.5)
            before = far
            if stuck and self.is_on("held_still"):     # (Maelle stood there, and was spoken to)
                takes_leave(self)
                before = None
                continue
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

    def to(self, name, near=1.4, over=0.1, tries=40):
        """Walks to a thing of the scene, and looks at it."""
        at = self.places[name]
        self.go(at["x"], at["z"], near, tries)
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
        if self.since:
            made["saved_game"] = f"saves/{self.since}.save"
        made.update(inputs=self.inputs, expect=self.expect)
        self.live.stdin.close()
        if KEEPS and self.since:
            kept = GAME / made["saved_game"]
            kept.parent.mkdir(exist_ok=True)
            shutil.copyfile(self.left(self.since, "save"), kept)
        if KEEPS:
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


def recipes():
    """What the notebook holds, as the game is given it: the page of each recipe, its place there, and what it takes."""
    pages, order = {}, ["tools", "buildings", "useful", "age"]
    for path in (GAME / "prefabs").glob("make_*.json"):
        one = uncommented(path)
        its = one["components"]["recipes.Recipe"]
        takes = {part["components"]["recipes.Ingredient"]["kind"]: part["components"]["recipes.Ingredient"]["amount"]
                 for part in one["parts"] if "recipes.Ingredient" in part["components"]}
        pages[one["name"][5:]] = (order.index(its["category"]), its.get("order", 0), takes, bool(its.get("closes")))
    return {name: (tab, sorted(other[1] for other in pages.values() if other[0] == tab).index(at), takes, closes)
            for name, (tab, at, takes, closes) in pages.items()}


BOOK = recipes()


def clicks(p, right, down):
    """A click on the page, so far from the middle of the screen (gamekit.recipes lays it out)."""
    p.set("pointer_x", MIDDLE[0] + right)
    p.set("pointer_y", MIDDLE[1] + down)
    return p.wait(3).press("menu_click", 2, 6)


def turns_to(p, recipe):
    """Opens the notebook, and chooses a recipe that is known."""
    tab, place, *_ = BOOK[recipe]
    p.on("book_at_hand").press("open_book").on("craft_book").wait(30)      # (it takes a moment to open)
    clicks(p, 384 if tab == 3 else tab * 144 - 384, -257)
    if tab < 3:     # (the great work of the age has a page of its own)
        if sum(its[0] == tab for its in BOOK.values()) > 6:
            clicks(p, -292, 232)        # (it opens where it was left)
        for _ in range(place // 6):     # (six to a page, then an arrow)
            clicks(p, -180, 232)
        clicks(p, -236, place % 6 * 60 - 142)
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
    """Makes it, there and then; what is built closes the notebook, and its place is to be chosen."""
    turns_to(p, recipe)
    if not p.see(f"make_{recipe}.recipes.Recipe.craftable"):
        p.fail(f"{recipe} cannot be made with {carries(p)}")
    had = amount(p, recipe) if recipe == "rope" else 0
    clicks(p, 236, 206)
    if recipe == "rope" and p.wait(6) and amount(p, recipe) <= had:
        p.fail("no rope is made")
    lasts = int(p.see(f"make_{recipe}.recipes.Recipe.ticks") or 0)
    if lasts:       # a tool is made before one's eyes, and the notebook closes by itself (crafts.py)
        return off_the_page(p).wait(lasts + 12)
    return off_the_page(p).wait(12) if BOOK[recipe][3] else closes(p)


# ------------------------------------------------------------------------------- what is carried
KILOS = {"wood": 4, "plank": 2, "stone": 2, "big_stone": 6, "coconut": 1, "fish": 0.5, "dried": 0.5, "stick": 0.5, "rope": 0.5, "leaf": 0.25, "shell": 0.1,
         "coconut_open": 1, "cooked": 0.5, "shell_cooked": 0.1}


def amount(p, kind):
    return p.see(f"carried_{kind}.reserve.Reserve.amount") or 0


def carries(p):
    held = {kind: amount(p, kind) for kind in KILOS}
    return ", ".join(f"{many:g} {kind}" for kind, many in held.items() if many) or "nothing"


def stored(p, kind):
    return p.see(f"stores_stores_{kind}.reserve.Reserve.amount") or 0


def room(p, kind):
    """How many more of it can be carried."""
    return int((p.see("carried.reserve.Load.free") + 0.01) / KILOS[kind])


def there(p, start, far=1e9):
    """The nearest thing of this name that is there to be taken, or None."""
    x, _, z, *_ = p.body()
    left = [(math.dist((x, z), (at["x"], at["z"])), name) for name, at in p.places.items()
            if name.startswith(start) and name[len(start):].isdigit() and name not in p.refused]
    for away, name in sorted(left):
        if away > far:
            return None
        if p.see(f"{name}.renew.Spot.state") == 2:
            return name
    return None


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


def tool(p, name):
    """In the hand, made again if the last one broke."""
    if not p.is_on(f"has_{name}"):
        p.broken += 1
        makes(p, name)
    return p.press(f"take_{name}", 2, 24)


def in_hand(p, name):
    """Anything one has, by the wheel."""
    for _ in range(24):
        if p.is_on(f"holds_{name}"):
            return p
        p.press("next_tool", 2, 6)
    return p.fail(f"{name} does not come in the hand")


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
    for kind, many in BOOK[name][2].items():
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
def places_it(p, name, x, z, away, known=None):
    """Chooses it in the notebook, seen from away metres, and lays its plan at x, z, or as near as it goes."""
    before = p.see("planner.build3d.Builder.placed")
    spot = lambda dx, dz: p.go(x + dx + away * 0.6, z + dz + away * 0.8, 0.6).look(x + dx, ground(x + dx, z + dz), z + dz)
    crafts(spot(0, 0), name)
    for dx, dz in ((0, 0), (0, 2), (1.5, 0), (0, -2), (-1.5, 1), (0, 4), (2, 4), (0, -4), (0, 6)):
        spot(dx, dz).wait(20)
        if p.see("planner.build3d.Builder.why") == 0:
            p.press("act", 2, 30)
            if p.see("planner.build3d.Builder.placed") > before:
                p.stands[known or name] = p.see("planner.build3d.Builder.x", "planner.build3d.Builder.z")
                p.places[known or name] = dict(zip("xz", p.stands[known or name]))
                return p
    return p.fail(f"{name} is not placed, why {p.see('planner.build3d.Builder.why')}")


def brings(p, x, z, near):
    """Puts down on the site all that it takes of what is carried."""
    for closer in (0, 0.5, 1, 0):
        p.go(x, z, near - closer).look(x, ground(x, z) + 0.2, z).wait(6)
        if p.see("bears.build3d.Shortage.held"):
            break
        p.hold("move_x", 40, 1).wait(4)      # (from another side)
    for _ in range(40):
        if not p.see("bears.build3d.Shortage.held"):    # (from then on the key is for what lies there)
            break
        p.press("use", 2, 14)
    p.trips += 1
    return p


def empties(p, keeps, least=10):
    """What this work does not ask for is put down in the stores, once it weighs."""
    more = sum(amount(p, kind) * KILOS[kind] for kind in KILOS if kind not in keeps)
    return puts_down(p) if more > least and stores_are(p) else p


def supplies(p, x, z, takes, near):
    """As many trips as it takes; what weighs most fills the arms, the rest comes with it."""
    left = {kind: many for kind, many in takes.items() if kind in KILOS}       # (food waits in the stores)
    while any(many > 0 for many in left.values()):
        began, felled = p.now, p.felled
        cares(p)
        cared = p.now - began
        empties(p, left)
        heavy = False       # one of what weighs a lot at a time
        for kind in sorted(left, key=lambda kind: (kind == "rope", KILOS[kind]), reverse=True):
            if left[kind] <= 0 or (heavy and KILOS[kind] > 1):
                continue
            fetches(p, kind, left[kind])
            heavy = heavy or KILOS[kind] > 1
        if TELLS:
            print(f"    {(p.now - began) / 60:4.0f} s ({cared / 60:.0f} s to eat and drink, {p.felled - felled} palms) for {carries(p)}", flush=True)
        brings(p, x, z, near)
        # (what the site says: something may have been put down there on the way)
        asked, left = left, {kind: p.see(f"lack_{kind}.build3d.Shortage.needed") for kind in left}
        if left == asked:
            p.fail(f"nothing is put down there, {left} is asked for, {carries(p)} is carried")
    return p


def assembles(p, name, x, z, near, done):
    """Strikes with the mallet, all around, until it stands."""
    tool(p, "mallet")
    for turn in range(12):
        side = turn * math.pi / 4 + 0.6
        p.go(x + (near + 1) * math.sin(side), z + (near + 1) * math.cos(side), 1.0)
        for _ in range(9):
            p.look(x, ground(x, z) + 0.8, z)
            strikes(p, 1, 44)
            if done():
                return p.wait(30)
        if not p.is_on("has_mallet"):
            tool(p, "mallet")
    return p.fail(f"{name} never stands")


WIDE = {"cabin": 3.8, "house": 5}


def builds(p, name, x, z, away=5, near=3.0, flag=None):
    """From the notebook to the last blow of the mallet."""
    before = p.see(f"count_{name}.rules.Number.value") or 0
    places_it(p, name, x, z, away)
    x, z = p.stands[name]
    supplies(p, x, z, BOOK[name][2], near)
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
    supplies(p, *p.stands[name], BOOK["fire"][2], 1.6)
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
    return catches(p, many)


def cooks(p):
    """Two fish over the fire, eaten hot."""
    browns(p, "fish", 2)
    for _ in range(2):
        in_hand(p, "cooked").press("act", 2, 40)
    return p


def spits(p):
    """The spit, chosen in the notebook and built onto the fire that is there."""
    fetches(p, "stick", BOOK["spit"][2]["stick"])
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


def catches(p, fish):
    """Casts, waits for the bite, answers it, and keeps the tension where it must be."""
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
        if amount(p, "fish") >= fish:
            return p
        p.press("cancel", 2, 60)
    return p.fail("no fish")


def strikes(p, blows, rest=42):
    for _ in range(blows):
        p.press("act", 2, rest - 2)
    return p


def sees(p):
    """Goes to the shore in the morning, and looks at the yellow dot."""
    p.on("raft_there").go(24.5, 26, 1).go(*LOOKOUT, 1)
    return p.look(*RAFT_AT).on("sign_seen")


def mends(p):
    """The boards of the wreck and a rope, its page of the notebook, then the hull, which is seen to change each time."""
    empties(p, BOOK["boat"][2], 3)     # (all of it in one load)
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
    supplies(p, at["x"], at["z"], BOOK["boat"][2], 2.6)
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


def takes_leave(p):
    """Out of a talk one did not mean to begin: its last answer is always the one that ends it."""
    for _ in range(20):
        if not p.is_on("held_still"):
            break
        state, choices = p.see("talk.dialogue.Conversation.state", "talk.dialogue.Conversation.choices")
        if state == 3:
            for _ in range(int(choices) - 1):
                p.press("menu_down", 2, 20)
            p.press("accept", 2, 60)
        else:
            p.press("talk_on", 2, 90)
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
    for _ in range(4):      # (at work, she may walk on just as one speaks to her)
        for _ in range(8):
            x, _, z = p.see(*(f"maelle.transform3d.Position.{axis}" for axis in "xyz"))
            p.go(x, z, 2.2)
            at = p.see(*(f"maelle.transform3d.Position.{axis}" for axis in "xyz"))  # where she is now: she may have walked on
            p.look(at[0], at[1] + 0.25, at[2])
            if p.see("maelle.fps3d.WalkTo.arrived"):  # she does not go anywhere any more
                break
            p.wait(60)
        if p.look(at[0], at[1] + 0.25, at[2]).press("use", 2, 60).is_on("held_still"):
            break
    return talks(p, told, answers)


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


WRECK = -16.0             # its z: it lies across the beach
HEARTH, SHELTER, BENCH = (17.2, 16.0), (18.7, 22.0), (23.0, 14.0)
CABIN, HERS, BEACON = (18.2, 29.0), (15.2, 40.0), (18.2, 5.0)
STONE_HOUSE, RAIN_AT, DRYER_AT = (15.0, 50.0), (11.5, 24.0), (23.0, 19.0)
FOOT, WAY = (9.0, 20.5), ((4.0, 23.0), (-5.0, 29.0))      # of the way to the spring, and where it turns
SHORE, LOOKOUT = (26.55, 13.0), (25.8, 27.0)  # where one fishes, and where one sees the raft from
RAFT_AT = (104.0, 1.5, 37.0)  # sea.RAFT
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

def all_of(played, script):
    """Plays those whose name was asked for: each its own program, a few at once."""
    wanted = next((said for said in sys.argv[2:] if not said.startswith("--")), "")
    chosen = [wanted] if wanted in played else [name for name in played if wanted in name]
    began = time.time()
    if len(chosen) > 1:
        play = lambda name: subprocess.run([sys.executable, script, sys.argv[1], name, *(["--keep"] if KEEPS else [])]).returncode == 0
        with ThreadPoolExecutor(3) as several:
            good = list(several.map(play, chosen))
    else:
        good = [played[name](sys.argv[1]) for name in chosen]
    print(f"{sum(good)} of {len(good)} played, {time.time() - began:.0f} s")
    sys.exit(0 if all(good) else 1)


if __name__ == "__main__":
    all_of(PLAYED, __file__)
