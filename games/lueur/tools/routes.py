"""Turns the route of a level (what a player does to cross it) into a scenario, by playing it in the
engine.

A route is a list of steps:
    ("go", 1)               hold right (-1: left, 0: let go)
    ("jump", 30)            press jump for 30 ticks (the next step starts at once)
    ("hold", "shine")       press an action and keep it; ("let", "shine") lets it go
    ("tap", "stay")         press an action for 4 ticks
    ("until", "x > 1450")   go on until this is true (a third value: at most so many ticks)
    ("wait", 30)            go on for 30 ticks
    ("check", "y < 400")    the scenario checks it there
    ("look", "name")        a good place for a picture of the level
    ("at", 400)             he must be near that y now (after a climb)
    ("caught", 300)         he is caught (in at most so many ticks), and starts again
    ("exit",)               hold right until the next scene comes
x, y, vx, vy are the child's; ground is 1 when he stands on something; any other number is written
in full ("pod_0.transform2d.Position.y > 400").

Each "until" is played for real (gerun) to find the tick where it comes true, so a route never
guesses a time: after a change to a level, running this again finds the ticks again, or says where
the child is stuck or caught.
"""
import hashlib
import json
import multiprocessing
import os
import re
import subprocess
import sys

import scenes
from world import prefabs

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.normpath(os.path.join(HERE, ".."))
ROOT = os.path.normpath(os.path.join(GAME, "..", ".."))
FADE = 34  # world.FADE
SHORT = {
    "x": "hero.transform2d.Position.x", "y": "hero.transform2d.Position.y",
    "vx": "hero.transform2d.Velocity.x", "vy": "hero.transform2d.Velocity.y",
    "ground": "hero.collision2d.Blocked.below", "caught": "hero.rules.Number.value",
}
# The last part of the fields that are true or false.
BOOLEANS = (".below", ".left", ".right", ".above", ".fired", ".on", ".gliding", ".solid",
            ".active", ".known", ".started", ".done")
LINE = re.compile(r'tick (\d+): "(.+?) == (?:987654321|true)" is false \(the value is (.+?)\)')


def gerun():
    for path in ("build/release/runner/gerun.exe", "build/dev/runner/gerun.exe",
                 "build/release/runner/gerun", "build/dev/runner/gerun"):
        if os.path.exists(os.path.join(ROOT, path)):
            return os.path.join(ROOT, path)
    raise SystemExit("gerun is not built")


def load_jsonc(path):
    with open(path, encoding="utf-8") as source:
        text = source.read()
    return json.loads(re.sub(r"^\s*//.*$", "", text, flags=re.M))


class Stuck(Exception):
    pass


class Player:
    def __init__(self, level, name=None, route=None):
        self.level = level
        self.route = level.route if route is None else route
        self.inputs = []
        self.tick = 0
        self.expect = []
        self.looks = []
        self.seen = {}  # field -> {tick: value}
        self.known = 0  # the trajectory is known up to this tick
        self.keys = {}
        self.fields = {SHORT["x"], SHORT["y"], SHORT["caught"], SHORT["ground"]}
        self.left_at = None
        for step in self.route:
            if step[0] in ("until", "check"):
                self.fields.add(self.parse(step[1])[0])
        manifest = load_jsonc(os.path.join(GAME, "game.json"))
        self.probe = f"probe_{name or level.name}"
        # The next scene is an empty one of that name: only getting there matters.
        self.next = os.path.join(GAME, "scenes", f"{self.probe}.json")
        manifest["scenes"] = [f"scenes/{level.name}.json"]
        if level.next_scene:
            manifest["scenes"].append(f"scenes/{self.probe}.json")
            with open(self.next, "w", encoding="utf-8") as out:
                json.dump({"schema_version": 1, "name": level.next_scene, "entities": [
                    {"name": "empty", "components": {"transform2d.Position": {}}}]}, out)
        manifest["start_scene"] = level.name
        manifest["scenarios"] = [f"scenarios/{self.probe}.json"]
        # Scenes left out: the prefabs and lists stay, they cost little.
        self.manifest = os.path.join(GAME, f"{self.probe}.game.json")
        with open(self.manifest, "w", encoding="utf-8") as out:
            json.dump(manifest, out)

    def close(self):
        for path in (self.manifest, self.next, os.path.join(GAME, "scenarios", self.probe + ".json")):
            if os.path.exists(path):
                os.remove(path)

    @staticmethod
    def parse(condition):
        field, sign, value = re.match(r"\s*([\w.]+)\s*(==|!=|<=|>=|<|>)\s*(\S+)\s*$",
                                      condition).groups()
        value = {"true": 1, "false": 0}.get(value, value)
        return SHORT.get(field, field), sign, float(value)

    def key(self, action, value):
        if self.keys.get(action, 0) == value:
            return
        self.keys[action] = value
        self.inputs.append((self.tick, action, value))
        self.known = min(self.known, self.tick)

    def play(self, ticks):
        """Plays up to `ticks`, and keeps every number the route looks at."""
        first = max(1, self.tick)
        checks = [{"at": tick, "check": f"{field} == "
                   + ("true" if field.endswith(BOOLEANS) else "987654321")}
                  for tick in range(first, ticks + 1) for field in sorted(self.fields)]
        if self.level.next_scene:
            checks += [{"at": tick, "check": f"scene is {self.level.name}"}
                       for tick in range(first, ticks + 1)]
        scenario = {"schema_version": 1, "name": self.probe, "scene": self.level.name,
                    "ticks": ticks, "inputs": self.written_inputs(), "expect": checks}
        with open(os.path.join(GAME, "scenarios", self.probe + ".json"), "w",
                  encoding="utf-8") as out:
            json.dump(scenario, out)
        done = subprocess.run([gerun(), os.path.relpath(self.manifest, ROOT).replace("\\", "/"),
                               "--test"], cwd=ROOT, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", check=False)
        text = done.stdout + done.stderr
        found = LINE.findall(text)
        if not found:
            raise Stuck("gerun said:\n" + text[:3000])
        for tick, field, value in found:
            number = {"true": 1.0, "false": 0.0}.get(value)
            self.seen.setdefault(field, {})[int(tick)] = (float(value) if number is None
                                                          else number)
        # A boolean that was true makes no line.
        for field in self.fields:
            if field.endswith(BOOLEANS):
                values = self.seen.setdefault(field, {})
                told = {int(tick) for tick, name, _ in found if name == field}
                for tick in range(first, ticks + 1):
                    if tick not in told:
                        values[tick] = 1.0
        left = re.search(rf'tick (\d+): "scene is {self.level.name}" is false', text)
        self.left_at = int(left.group(1)) if left else None
        self.known = ticks

    def written_inputs(self):
        return [{"tick": tick, "action": action, "value": value}
                for tick, action, value in self.inputs]

    def value(self, field, tick):
        return self.seen.get(field, {}).get(tick)

    def where(self, tick):
        x, y = self.value(SHORT["x"], tick), self.value(SHORT["y"], tick)
        return f"tick {tick}, x {x}, y {y}"

    def holds(self, condition, tick):
        field, sign, wanted = self.parse(condition)
        value = self.value(field, tick)
        if value is None:
            return False
        return {"==": value == wanted, "!=": value != wanted, "<": value < wanted,
                "<=": value <= wanted, ">": value > wanted, ">=": value >= wanted}[sign]

    def until(self, test, most, what, risky=False):
        start = self.tick
        tick = start
        while tick < start + most:
            tick += 1
            if tick > self.known:
                self.play(min(tick + 360, start + most + 1))
            if test(tick):
                self.tick = tick
                return
            if not risky and self.value(SHORT["caught"], tick) == 1.0:
                raise Stuck(f"caught at {self.where(tick)} before: {what}")
        trail = "; ".join(self.where(at) for at in range(start + 1, tick + 1,
                                                         max(1, most // 12)))
        raise Stuck(f"never: {what} (from {self.where(start + 1)}) {trail}")

    def step(self, step):
        kind = step[0]
        if kind == "go":
            self.key("move_x", step[1])
        elif kind == "jump":
            self.key("jump", 1)
            self.later(step[1] if len(step) > 1 else 30, "jump")
        elif kind == "hold":
            self.key(step[1], 1)
        elif kind == "let":
            self.key(step[1], 0)
        elif kind == "tap":
            self.key(step[1], 1)
            self.later(4, step[1])
        elif kind == "wait":
            self.tick += step[1]
        elif kind == "until":
            self.until(lambda tick: self.holds(step[1], tick),
                       step[2] if len(step) > 2 else 900, step[1])
        elif kind == "check":
            field, sign, value = self.parse(step[1])
            boolean = field.endswith(BOOLEANS)
            shown = str(bool(value)).lower() if boolean else f"{value:g}"
            self.expect.append({"at": self.tick, "check": f"{field} {sign} {shown}"})
        elif kind == "at":  # where he must be by now: a fall would make the rest of it a lie
            self.until(lambda tick: True, 1, "here")
            if abs(self.value(SHORT["y"], self.tick) - step[1]) > 16:
                raise Stuck(f"he is not at y {step[1]} but at {self.where(self.tick)}")
        elif kind == "look":
            self.looks.append((self.tick, step[1] if len(step) > 1 else ""))
        elif kind == "caught":
            self.until(lambda tick: self.value(SHORT["caught"], tick) == 1.0,
                       step[1] if len(step) > 1 else 300, "he is caught", risky=True)
            for action in ("move_x", "shine", "jump"):
                self.key(action, 0)
            self.expect.append({"at": self.tick + 2, "check": "story.phase.Phase.current == 2"})
            self.tick += FADE + 20
            self.expect.append({"at": self.tick,
                                "check": "keeper.checkpoint.Checkpoint.loads == 1"})
            self.expect.append({"at": self.tick, "check": "story.phase.Phase.current == 1"})
        elif kind == "exit":
            self.key("move_x", 1)
            self.until(lambda tick: self.left_at is not None and tick >= self.left_at,
                       step[1] if len(step) > 1 else 900, f"the way to {self.level.next_scene}")
            self.expect.append({"at": self.tick, "check": f"scene is {self.level.next_scene}"})
        else:
            raise SystemExit(f"unknown step {step}")

    def later(self, ticks, action):
        """Lets an action go some ticks from now, while the route goes on."""
        self.keys[action] = 0
        self.inputs.append((self.tick + ticks, action, 0))


def play_route(level, name=None, route=None, about=None):
    """Plays the route of a level (or another one, in it) and writes its scenario; the ticks of
    its looks."""
    title = name or f"{level.name}_through"
    route = level.route if route is None else route
    about = about or f"The whole of {level.name}, from end to end, without being caught."
    player = Player(level, name, route)
    try:
        for index, step in enumerate(route):
            try:
                player.step(step)
            except Stuck as stuck:
                raise Stuck(f"{title}, step {index} {step}: {stuck}") from None
    finally:
        player.close()
    player.inputs.sort(key=lambda one: one[0])
    seconds = player.tick / 60
    scenario = {
        "schema_version": 1, "name": title, "scene": level.name, "long": True,
        "ticks": player.tick, "inputs": player.written_inputs(),
        "expect": player.expect}
    path = os.path.join(GAME, "scenarios", f"{title}.json")
    with open(path, "w", encoding="utf-8", newline="\n") as out:
        out.write(f"// {about}\n// Written by tools/routes.py from a route: edit the route, not "
                  "this file.\n")
        out.write("{\n" + ",\n".join(
            f'  "{key}": ' + (json.dumps(value) if not isinstance(value, list) else
                              "[\n" + ",\n".join("    " + json.dumps(one) for one in value) +
                              "\n  ]")
            for key, value in scenario.items()) + "\n}\n")
    print(f"{title}: {player.tick} ticks ({seconds:.0f} s)", flush=True)
    return player.looks, player.tick


def mark(level, route):
    """What a scenario depends on: its scene, the prefabs, its route."""
    made = [route, scenes.scene(level), prefabs(), scenes.more_prefabs()]
    return hashlib.sha256(json.dumps(made).encode()).hexdigest()


def attempt(job):
    title, level, name, route, about = job
    try:
        looks, ticks = play_route(level, name, route, about)
        return title, {"mark": mark(level, route), "looks": looks, "ticks": ticks}
    except Stuck as stuck:
        print(f"STUCK {stuck}", flush=True)
        return title, None


def main():
    """Plays the levels and the trials named (all of them when none is), leaving out those already
    played as they are; looks.json keeps what is known of each (how long it is, where to look at
    it)."""
    import chapters
    import trials
    kept = os.path.join(HERE, "looks.json")
    known = {}
    if os.path.exists(kept):
        with open(kept, encoding="utf-8") as source:
            known = json.load(source)
    levels = {level.name: level for level in chapters.levels()}
    jobs = [(name, level, None, level.route, None) for name, level in levels.items()
            if level.route]
    jobs += [(name, levels[scene], name, route(levels[scene]), about)
             for name, scene, about, route in trials.TRIALS]
    wanted = sys.argv[1:]
    jobs = [job for job in jobs if (not wanted or job[0] in wanted)
            and known.get(job[0], {}).get("mark") != mark(job[1], job[3])]
    failed = []
    if jobs:
        with multiprocessing.Pool(min(4, len(jobs))) as pool:
            for name, one in pool.imap_unordered(attempt, jobs):
                if one is None:
                    failed.append(name)
                    continue
                known[name] = one
                with open(kept, "w", encoding="utf-8") as out:
                    json.dump(known, out)
    minutes = sum(known[name]["ticks"] for name in levels if name in known) / 3600
    print(f"{len(jobs)} played, {len(failed)} stuck: {' '.join(failed)}; all the levels "
          f"together: {minutes:.1f} minutes", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
