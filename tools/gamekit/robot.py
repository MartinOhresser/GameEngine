"""A player that plays a game in the first person with gerun --play, sees where it is, and keeps what it did as a scenario.

Where a walk ends, when something bites or how long a thing takes depend on the ground and on the seed: this player looks at the
game as it goes, decides, and what it did is written down, tick by tick. Its calls can be chained:

    def bread_is_baked(gerun):
        p = Robot(gerun, GAME, "bread_is_baked", "Dough goes in the oven, bread comes out.", "bakery")
        p.to("dough_1").press("use")
        return p.go(0, -1).look(0, 0.8, -2).press("use").until("all_done.rules.Number.value", bool).then("all_done...== 1").written()

    if __name__ == "__main__":
        all_of({"bread_is_baked": bread_is_baked}, __file__)

A script of plays is run as "python3 play.py path/to/gerun [part of a name] [--keep] [--from part]": without --keep nothing is
written, it only plays. What a play leaves (leaves) is taken up by another that says since, so that the end of a long game is played
without its beginning. deeds.py knows how to use what gamekit makes (a wheel, a notebook, a site, a talk, a boat). A game says what
is its own in a class of its own: the tag of who walks, how it begins, what one walks around. No library needed."""

import json
import math
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

KEEPS = "--keep" in sys.argv
FROM = sys.argv.pop(sys.argv.index("--from") + 1) if "--from" in sys.argv else ""

# The CI replays on five machines the scenarios that are not `long`, most of them in a debug build, where a large scene takes about a
# fifteenth of a second a tick. Longer than this, one is for this computer alone.
SHORT = 1500  # ticks


class Unreachable(SystemExit):
    """No way was found there."""


def uncommented(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return json.loads("\n".join(line for line in lines if not line.startswith("//")))


def laid(scenario):
    """One input, one check a line."""
    rows = {key: value for key, value in scenario.items() if key not in ("inputs", "expect")}
    text = "{\n" + "".join(f"  {json.dumps(key)}: {json.dumps(value)},\n" for key, value in rows.items())
    for key, end in (("inputs", ","), ("expect", "")):
        text += f'  "{key}": [\n' + ",\n".join("    " + json.dumps(one) for one in scenario[key]) + f"\n  ]{end}\n"
    return text + "}\n"


class Relief:
    """How high the ground is at x, z: the table of heights of a terrain3d.Terrain, step metres between two of its numbers, that lies
    around the place of this entity of this scene."""

    def __init__(self, table, step, scene, entity):
        self.table, self.step, self.scene, self.entity, self.rows, self.middle = table, step, scene, entity, None, None

    def __call__(self, x, z):
        if self.rows is None:
            self.rows = uncommented(self.table)["rows"]
            at = next(one for one in uncommented(self.scene)["entities"] if one.get("name") == self.entity)["components"]["transform3d.Position"]
            self.middle = [at.get(axis, 0) for axis in "xz"]
        rows = self.rows
        across, down = (x - self.middle[0]) / self.step + (len(rows[0]) - 1) / 2, (z - self.middle[1]) / self.step + (len(rows) - 1) / 2
        i, j = int(across), int(down)
        u, v = across - i, down - j
        return ((rows[j][i] * (1 - u) + rows[j][i + 1] * u) * (1 - v) +
                (rows[j + 1][i] * (1 - u) + rows[j + 1][i + 1] * u) * v)


class Robot:
    """The game, played live: what is done is kept for the scenario. now is the tick reached."""

    WALKER = "player"               # the name of who walks, with its fps3d.Look
    EYE, SPEED = 0.8, 4.2 / 60      # how high its eyes are over its middle; metres a tick
    TURN = 0.12                     # degrees for one of look_x or look_y (fps3d.Look)
    WALK, USE = "move_y", "use"
    SEEN = ()                       # what is told when it fails, besides where it stands
    WRITER = "tools/play.py"        # the script that plays, named in what it writes
    KNOWN = ("now", "places")       # what a play that is taken up has to know, besides what the game does

    def __init__(self, gerun, game, name, comment, scene, since="", keeps=None):
        """scene: the one whose places are known, and where it starts unless begins() goes there by the title; since: the play that
        was left before this part (leaves), to go on with; keeps: whether the scenario is written (--keep)."""
        self.gerun, self.game, self.name, self.comment, self.scene = str(Path(gerun).resolve()), Path(game), name, comment, scene
        self.since, self.keeps = since, KEEPS if keeps is None else keeps
        self.now, self.inputs, self.expect = 0, [], []
        self.places = {one["name"]: one["components"]["transform3d.Position"]
                       for one in uncommented(self.game / "scenes" / f"{scene}.json")["entities"]
                       if "name" in one and "transform3d.Position" in one.get("components", {})}
        self.remembers()
        self.live = subprocess.Popen([self.gerun, str(self.game / "game.json"), "--play", *self.opens()], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, encoding="utf-8")
        if since:
            self.ask(f"take {self.left(since, 'save')}")
        self.begins()
        if since:
            known = json.loads(self.left(since, "json").read_text(encoding="utf-8"))
            del known["now"]        # (a scenario of its own counts its ticks from the start)
            self.__dict__ |= known
            self.wait(60)

    # ----------------------------------------------------------------------- what a game says of its own
    def remembers(self):
        """What it keeps in mind besides (its own numbers and lists)."""

    def opens(self):
        """How gerun starts: in the scene, or as the game does ([]) when begins() goes there."""
        return ["--scene", self.scene]

    def begins(self):
        """Before the first thing that is done: past a title, for one."""
        self.wait(1)

    def ground(self, x, z):
        return 0.0

    def held_up(self):
        """Something else than a wall stops who walks (someone speaks): dealt with here, and True."""
        return False

    # --------------------------------------------------------------------------------- one play after another
    def left(self, part, kind):
        return Path(self.gerun).parent / "plays" / f"{part}.{kind}"

    def leaves(self, part, saves="save_game"):
        """The play as it is before this part, for since: the game is saved by this action (module saved_game)."""
        self.press(saves, 2, 40)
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

    def told(self):
        """What it says of itself when it fails."""
        values = self.see(*self.SEEN) if len(self.SEEN) > 1 else [self.see(one) for one in self.SEEN]
        return ", ".join(f"{one.split('.')[0]} {one.split('.')[-1]} {value}" for one, value in zip(self.SEEN, values))

    def fail(self, why):
        raise (Unreachable if why.startswith("cannot reach") else SystemExit)(f"{self.name}, tick {self.now}: {why}\n  at {self.body()}, {self.told()}")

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
    def body(self):
        """Where it stands and looks: x, y, z, yaw, pitch."""
        return tuple(self.see(*(f"{self.WALKER}.transform3d.Position.{axis}" for axis in "xyz"), f"{self.WALKER}.fps3d.Look.yaw", f"{self.WALKER}.fps3d.Look.pitch"))

    def look(self, x, y, z, body=None):
        """Turns the eyes to a point of the world."""
        px, py, pz, yaw, pitch = body or self.body()
        dx, dy, dz = x - px, y - (py + self.EYE), z - pz
        turn = (math.degrees(math.atan2(-dx, -dz)) - yaw + 180) % 360 - 180
        lift = math.degrees(math.atan2(dy, math.hypot(dx, dz))) - pitch
        self.set("look_x", round(-turn / self.TURN, 3))
        self.set("look_y", round(-lift / self.TURN, 3))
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
            self.look(x, body[1] + self.EYE, z, body).hold(self.WALK, 24, -1).wait(2)
        return self.fail(f"cannot climb to {x:.1f}, {z:.1f} (at {body[0]:.1f}, {body[2]:.1f})")

    def height(self, name):
        """How high it is; what was put there by the hand has no name of its own, and lies on the ground."""
        seen = self.see(f"{name}.transform3d.Position.y")
        return self.ground(self.places[name]["x"], self.places[name]["z"]) if seen is None else seen

    def go(self, x, z, near=1.4, tries=40):
        """Goes near a point. A game with walls says here what is walked around first."""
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
            if stuck and self.held_up():
                before = None
                continue
            if stuck:
                aside += 1
                turn = (aside - 1) % 8
                side = math.radians((80, -80, 80, -80, 125, -125, 160, -160)[turn])
                dx, dz = x - body[0], z - body[2]
                tx = body[0] + dx * math.cos(side) - dz * math.sin(side)
                tz = body[2] + dx * math.sin(side) + dz * math.cos(side)
                self.look(tx, body[1] + self.EYE, tz, body).hold(self.WALK, (24, 48, 60, 80, 60, 90, 60, 90)[turn], -1).wait(4)
                before = None
                continue
            self.look(x, body[1] + self.EYE, z, body)
            self.hold(self.WALK, max(3, int((far - near) / self.SPEED)), -1).wait(6)
        return self.fail(f"cannot reach {x:.1f}, {z:.1f} (at {body[0]:.1f}, {body[2]:.1f})")

    def to(self, name, near=1.4, over=0.1, tries=40):
        """Walks to a thing of the scene, and looks at it."""
        at = self.places[name]
        self.go(at["x"], at["z"], near, tries)
        return self.look(at["x"], self.height(name) + over, at["z"])

    def take(self, *names):
        for name in names:
            self.to(name).press(self.USE)
        return self

    # ------------------------------------------------------------------ the end
    def then(self, check, at=None):
        self.expect.append({"at": self.now if at is None else at, "check": check})
        return self

    def written(self):
        """The end of the play: the scenario is written, with the play it goes on with (saves/)."""
        made = {"schema_version": 1, "name": self.name}
        if self.opens():
            made["scene"] = self.scene
        made["ticks"] = self.now + 1
        if self.now + 1 > SHORT:
            made["long"] = True
        if self.since:
            made["saved_game"] = f"saves/{self.since}.save"
        made.update(inputs=self.inputs, expect=self.expect)
        self.live.stdin.close()
        if self.keeps and self.since:
            kept = self.game / made["saved_game"]
            kept.parent.mkdir(exist_ok=True)
            shutil.copyfile(self.left(self.since, "save"), kept)
        if self.keeps:
            (self.game / "scenarios" / f"{self.name}.json").write_text(
                f"// {self.comment}\n// Written by {self.WRITER}, which played it.\n" + laid(made), encoding="utf-8",
                newline="\n")
        print(f"{self.name}: {self.now} ticks ({self.now / 3600:.1f} min)", flush=True)
        return True


def all_of(played, script, at_once=3):
    """Plays those whose name was asked for: each its own program, a few at once."""
    wanted = next((said for said in sys.argv[2:] if not said.startswith("--")), "")
    chosen = [wanted] if wanted in played else [name for name in played if wanted in name]
    began = time.time()
    if len(chosen) > 1:
        play = lambda name: subprocess.run([sys.executable, script, sys.argv[1], name, *(["--keep"] if KEEPS else [])]).returncode == 0
        with ThreadPoolExecutor(at_once) as several:
            good = list(several.map(play, chosen))
    else:
        good = [played[name](sys.argv[1]) for name in chosen]
    print(f"{sum(good)} of {len(good)} played, {time.time() - began:.0f} s")
    sys.exit(0 if all(good) else 1)
