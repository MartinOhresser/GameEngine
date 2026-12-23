#!/usr/bin/env python3
"""Plays the scenarios of gestes3d whose inputs answer the game, and writes them.

    python3 games/gestes3d/tools/play.py [path/to/gerun] [part of a scenario's name]

When a bite comes and how the line pulls depend on the seed: this player reads the game with
gerun as it goes (a check that fails tells the value it found), decides, plays again from the
start with one more input, and keeps the result as a scenario. Run it again after a change of
the rules, then run make_assets.py, which lists the scenarios in the manifest.
"""
import json
import math
import os
import re
import subprocess
import sys

from make_assets import laid_out

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.normpath(os.path.join(HERE, ".."))
SCENARIOS = os.path.join(GAME, "scenarios")
# (Named after this process: several may play at once, each its own scenarios.)
PROBE_NAME = "probe_%d" % os.getpid()
PROBE_GAME = os.path.join(GAME, PROBE_NAME + ".game.json")
PROBE = os.path.join(SCENARIOS, PROBE_NAME + ".json")
VALUE = re.compile(r"tick (\d+): \"(\S+) == -9999\" is false \(the value is (\S+)\)")
# Longer than this, a scenario is left out of a quick pass (the CI), but for one per gesture.
LONG = 300
WHOLE = ("a_catch", "a_cabin_is_built")
UNTRUE = re.compile(r"tick (\d+): \"(\S+) == true\" is false")


def uncommented(path):
    with open(path, encoding="utf-8") as lines:
        return json.loads("".join(line for line in lines if not line.startswith("//")))


class Player:
    """A game played from its start again and again, with one more input each time."""

    def __init__(self, gerun, name, scene="jetty", screen=None):
        self.gerun, self.name, self.scene, self.screen = gerun, name, scene, screen
        self.inputs = []
        self.expect = []

    def do(self, tick, action, value=1):
        self.inputs.append({"tick": tick, "action": action, "value": value})

    def see(self, fields, first, last):
        """What these fields are at every tick from first to last: {field: {tick: value}}. The
        name of a boolean ends with a question mark."""
        checks = [{"at": t, "check": "%s == true" % f[:-1] if f[-1] == "?" else "%s == -9999" % f}
                  for f in fields for t in range(first, last + 1)]
        scenario = self.scenario(PROBE_NAME, last + 1, checks)
        with open(PROBE, "w", encoding="utf-8") as out:
            json.dump(scenario, out)
        said = self.run(PROBE_NAME)
        seen = {f: dict.fromkeys(range(first, last + 1), 1.0) if f[-1] == "?" else {}
                for f in fields}
        for tick, field in UNTRUE.findall(said):
            seen[field + "?"][int(tick)] = 0.0
        for tick, field, value in VALUE.findall(said):
            seen[field][int(tick)] = float(value)
        if "tick" not in said or any(len(seen[f]) != last - first + 1 for f in fields):
            sys.exit("%s: not all was seen\n%s" % (self.name, said[:3000]))
        return seen

    def run(self, name):
        """Plays one scenario of the game, and gives what gerun says of it."""
        game = uncommented(os.path.join(GAME, "game.json"))
        game["scenarios"] = ["scenarios/%s.json" % name]
        with open(PROBE_GAME, "w", encoding="utf-8") as out:
            json.dump(game, out)
        return subprocess.run([self.gerun, PROBE_GAME, "--test"], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, encoding="utf-8", check=False).stdout

    def first(self, field, good, start, horizon=1500):
        """The first tick from start when the field is good."""
        for tick, value in sorted(self.see([field], start, start + horizon)[field].items()):
            if good(value):
                return tick
        return sys.exit("%s: %s is never good" % (self.name, field))

    def scenario(self, name, ticks, expect):
        out = {"schema_version": 1, "name": name, "scene": self.scene, "ticks": ticks}
        if ticks > LONG and name not in WHOLE and name != PROBE_NAME:
            out["long"] = True
        if self.screen:
            out["screen"] = {"width": self.screen[0], "height": self.screen[1]}
        out["inputs"] = sorted(self.inputs, key=lambda i: i["tick"])
        out["expect"] = expect
        return out

    def keep(self, ticks, story):
        """Writes the scenario, after checking that it holds."""
        path = os.path.join(SCENARIOS, self.name + ".json")
        with open(path, "w", encoding="utf-8", newline="\n") as out:
            out.write("// Played by tools/play.py. %s\n" % story)
            out.write(laid_out(self.scenario(self.name, ticks, self.expect)))
            out.write("\n")
        said = self.run(self.name)
        if "PASS" not in said:
            sys.exit("%s does not hold\n%s" % (self.name, said))
        print("%-34s %5d ticks, %3d inputs" % (self.name, ticks, len(self.inputs)))


# ------------------------------------------------------------------------------------- the hands

class Hand:
    """Holds and lets go the use button: a key, or a finger on the button of a touch screen."""

    def __init__(self, player, finger=None):
        self.player, self.finger, self.down = player, finger, False

    def hold(self, tick, down):
        if down == self.down:
            return
        self.down = down
        if self.finger is None:
            self.player.do(tick, "act", 1 if down else 0)
            return
        if down:
            self.player.do(tick, "touch_x", self.finger[0])
            self.player.do(tick, "touch_y", self.finger[1])
        self.player.do(tick, "touch_down", 1 if down else 0)


def cast(player, hand, tick, hold):
    """Loads the throw for hold ticks and lets go; gives the tick the float is on the water."""
    hand.hold(tick, True)
    hand.hold(tick + hold, False)
    return player.first("float.launch3d.Thrown.state", lambda v: v == 3, tick + hold, 240)


def strike(player, hand, start, late=14):
    """Waits for the bite and answers it, late ticks after it."""
    tick = player.first("catcher.reaction.Cue.open", lambda v: v > 0, start) + late
    hand.hold(tick, True)
    return player.first("catcher.tug.Tug.on?", lambda v: v == 1, tick, 10)


def fight(player, hand, start, aim=0.0, look=8, until="wins"):
    """Keeps the tension aim above the middle of the band until it ends; gives the last tick."""
    fields = ["catcher.tug.Tug." + f for f in ("tension", "center", "surging?", "on?", until)]
    tick = start
    while tick < start + 6000:
        seen = {f.rsplit(".", 1)[1].rstrip("?"): v[tick] for f, v in player.see(fields, tick, tick).items()}
        if not seen["on"]:
            assert seen[until] == 1, "%s: it ended another way" % player.name
            return tick
        # A surge pulls by itself: let go early.
        middle = seen["center"] + aim - (0.08 if seen["surging"] else 0.0)
        hand.hold(tick + 1, seen["tension"] < middle)
        tick += look
    return sys.exit("%s: no end" % player.name)


# -------------------------------------------------------------------------------------- fishing

def fish_caught(gerun, name="a_catch", hold=45, screen=None, finger=None):
    player = Player(gerun, name, screen=screen)
    hand = Hand(player, finger)
    wet = cast(player, hand, 20, hold)
    hooked = strike(player, hand, wet)
    end = fight(player, hand, hooked)
    hand.hold(end + 1, False)
    home = player.first("hands.phase.Phase.current", lambda v: v == 0, end, 240)
    player.expect = [
        {"at": 20 + hold - 1, "check": "caster.gesture.Charge.load > 0.5"},
        {"at": wet, "check": "float.launch3d.Thrown.distance > 5"},
        {"at": wet + 2, "check": "catcher.lottery.Draw.held == true"},
        {"at": hooked, "check": "catcher.reaction.Cue.hits == 1"},
        {"at": hooked, "check": "fight.toggle.Toggle.on == true"},
        {"at": home + 5, "check": "float.launch3d.Thrown.state == 0"},
        "catcher.tug.Tug.wins == 1",
        "catcher.lottery.Draw.taken == 1",
        "basket.rules.Number.value == 1",
        "fight.toggle.Toggle.on == false",
        "hands.phase.Phase.current == 0",
    ]
    player.keep(home + 40, "A line thrown, a bite answered in time, the tension kept in its "
                           "band: a catch.")


def on_a_phone(gerun):
    # 2400 by 1080 pixels are a view of 1600 by 720: the button is near its bottom right corner.
    fish_caught(gerun, "a_catch_on_a_phone", screen=(2400, 1080), finger=(1470, 580))


def line_snapped(gerun):
    player = Player(gerun, "the_line_snaps")
    hand = Hand(player)
    hooked = strike(player, hand, cast(player, hand, 20, 45))
    end = player.first("catcher.tug.Tug.breaks", lambda v: v == 1, hooked, 1200)
    hand.hold(end + 10, False)
    player.expect = ["catcher.tug.Tug.breaks == 1", "catcher.lottery.Draw.taken == 0",
                     "basket.rules.Number.value == 0", "float.launch3d.Thrown.state == 0",
                     "hands.phase.Phase.current == 0"]
    player.keep(end + 150, "Pulling without ever letting go breaks the line, and what bit is lost.")


def it_got_away(gerun):
    player = Player(gerun, "it_gets_away")
    hand = Hand(player)
    hooked = strike(player, hand, cast(player, hand, 20, 45))
    hand.hold(hooked + 6, False)
    end = player.first("catcher.tug.Tug.slips", lambda v: v == 1, hooked, 1200)
    player.expect = ["catcher.tug.Tug.slips == 1", "basket.rules.Number.value == 0",
                     "float.launch3d.Thrown.state == 0"]
    player.keep(end + 150, "A line left slack: what bit gets away.")


def struck_too_soon(gerun):
    player = Player(gerun, "struck_too_soon")
    hand = Hand(player)
    wet = cast(player, hand, 20, 45)
    hand.hold(wet + 60, True)
    hand.hold(wet + 66, False)
    player.expect = ["catcher.reaction.Cue.early == 1", "catcher.reaction.Cue.hits == 0",
                     "catcher.tug.Tug.on == false", "float.launch3d.Thrown.state == 3"]
    player.keep(wet + 90, "A strike before the bite hooks nothing; the line stays in the water.")


def bite_missed(gerun):
    player = Player(gerun, "a_bite_is_missed")
    hand = Hand(player)
    wet = cast(player, hand, 20, 45)
    missed = player.first("catcher.reaction.Cue.misses", lambda v: v == 1, wet)
    player.expect = ["catcher.reaction.Cue.misses == 1", "catcher.tug.Tug.on == false",
                     "catcher.reaction.Cue.state == 1"]
    player.keep(missed + 10, "Nobody answers the bite: it is missed, and another one is awaited.")


def brought_home(gerun):
    player = Player(gerun, "the_line_is_brought_home")
    hand = Hand(player)
    wet = cast(player, hand, 20, 70)
    player.do(wet + 30, "home", 1)
    player.do(wet + 34, "home", 0)
    player.expect = [{"at": wet, "check": "float.launch3d.Thrown.distance > 14"},
                     "float.launch3d.Thrown.state == 0", "catcher.reaction.Cue.state == 0",
                     "hands.phase.Phase.current == 0"]
    player.keep(wet + 200, "A full throw goes far; the line comes home when it is asked to.")


def on_dry_land(gerun):
    player = Player(gerun, "thrown_on_dry_land")
    hand = Hand(player)
    # Half a turn first: the beach is behind.
    player.do(5, "turn_x", 1)
    player.do(72, "turn_x", 0)
    hand.hold(100, True)
    hand.hold(112, False)
    player.expect = ["float.launch3d.Thrown.throws == 1", "catcher.lottery.Draw.draws == 0",
                     "float.launch3d.Thrown.state == 0", "hands.phase.Phase.current == 0"]
    player.keep(420, "On dry land nothing can bite: the line comes back by itself.")


# ------------------------------------------------------------------------------------- striking

def tap(player, tick, action):
    player.do(tick, action, 1)
    player.do(tick + 3, action, 0)


def tree_felled(gerun):
    player = Player(gerun, "a_tree_is_felled", scene="beach")
    tap(player, 5, "take_axe")
    # In rhythm: a swing may follow the one before after 0.6 seconds, 36 ticks.
    for blow in range(5):
        tap(player, 20 + (36 * blow), "act")
    player.expect = [
        {"at": 18, "check": "hands.phase.Phase.current == 2"},
        {"at": 176, "check": "arm.strike3d.Swing.combo == 4"},
        {"at": 210, "check": "tree_1.strike3d.Sturdy.broken == false"},
        {"at": 210, "check": "wood.reserve.Reserve.amount == 0"},
        "tree_1.strike3d.Sturdy.broken == true",
        "tree_1_stump.transform3d.Position.y > 1",
        "wood.reserve.Reserve.amount >= 3", "wood.reserve.Reserve.amount <= 5",
        "tree_2.strike3d.Sturdy.share == 1", "arm.strike3d.Swing.hits == 5",
    ]
    player.keep(290, "Five blows of the axe in rhythm, each stronger than the one before: the "
                     "tree falls, and gives its wood.")


def tree_by_holding(gerun):
    player = Player(gerun, "a_tree_is_felled_by_holding", scene="beach")
    tap(player, 5, "take_axe")
    player.do(20, "act", 1)
    player.do(220, "act", 0)
    player.expect = [{"at": 160, "check": "tree_1.strike3d.Sturdy.share > 0"},
                     "tree_1.strike3d.Sturdy.broken == true", "arm.strike3d.Swing.combo == 0",
                     "wood.reserve.Reserve.amount >= 3"]
    player.keep(330, "Held, the axe swings by itself, one blow more than in rhythm.")


def rock_and_tool(gerun):
    player = Player(gerun, "a_rock_needs_the_pick", scene="beach")
    # To the rock: right along the beach, then a look down.
    player.do(5, "take_axe", 1)
    player.do(8, "take_axe", 0)
    player.do(10, "move_x", 1)
    there = player.first("player.transform3d.Position.x", lambda v: v > 4.7, 10, 300)
    player.do(there, "move_x", 0)
    player.do(there + 10, "turn_y", 1)
    down = player.first("player.fps3d.Look.pitch", lambda v: v < -38, there + 10, 60)
    player.do(down, "turn_y", 0)
    tap(player, down + 10, "act")
    tap(player, down + 60, "take_pick")
    player.do(down + 80, "act", 1)
    player.do(down + 240, "act", 0)
    player.expect = [
        {"at": down + 50, "check": "rock_1.strike3d.Sturdy.taken == 0"},
        {"at": down + 50, "check": "arm.strike3d.Swing.blows == 1"},
        {"at": down + 50, "check": "tough.text2d.Text.alpha > 0"},
        "rock_1.strike3d.Sturdy.broken == true", "stone.reserve.Reserve.amount >= 2",
        "wood.reserve.Reserve.amount == 0"]
    player.keep(down + 260, "The axe glances off a rock; the pick splits it.")


def takes_a_board(player):
    """Walks to the wreck and takes its first board off; returns the tick the axe is let go."""
    tap(player, 5, "take_axe")
    player.do(10, "move_x", 1)
    there = player.first("player.transform3d.Position.x", lambda v: v > 9.95, 10, 400)
    player.do(there, "move_x", 0)
    player.do(there + 10, "move_y", -1)
    player.do(there + 22, "move_y", 0)
    player.do(there + 30, "act", 1)
    player.do(there + 110, "act", 0)
    return there + 110


def wreck_apart(gerun):
    player = Player(gerun, "a_wreck_is_taken_apart", scene="beach")
    done = takes_a_board(player)
    player.expect = ["tide_board.renew.Spot.taken == 1", "plank_5 alive",
                     "wood.reserve.Reserve.amount == 1"]
    player.keep(done + 20, "A board of the wreck comes off, and is one more piece of wood.")


def board_brought_back(gerun):
    player = Player(gerun, "the_sea_brings_a_board_back", scene="beach")
    done = takes_a_board(player)
    waited = done + 600
    player.do(waited, "move_x", -1)
    player.do(waited + 140, "move_x", 0)
    state = "tide_board.renew.Spot.state"
    player.expect = [{"at": waited, "check": state + " == 3"}, state + " == 2",
                     "tide_board.renew.Spot.taken == 1", "wood.reserve.Reserve.amount == 1"]
    player.keep(waited + 150, "A board taken from the wreck comes back, but not while one stands "
                              "there to see it.")


def blow_at_nothing(gerun):
    player = Player(gerun, "a_blow_at_nothing")
    tap(player, 5, "take_axe")
    tap(player, 20, "act")
    player.expect = ["arm.strike3d.Swing.blows == 1", "arm.strike3d.Swing.hits == 0",
                     "wood.reserve.Reserve.amount == 0", "float.launch3d.Thrown.throws == 0"]
    player.keep(80, "An axe swung over the sea hits nothing, and throws no line.")


def one_tool_at_a_time(gerun):
    player = Player(gerun, "tools_follow_one_another")
    for i in range(5):
        tap(player, 5 + (10 * i), "next_tool")
    tap(player, 55, "take_rod")
    wet = cast(player, Hand(player), 65, 45)
    tap(player, wet + 5, "take_axe")
    tap(player, wet + 15, "next_tool")
    player.expect = [{"at": 12, "check": "hands.phase.Phase.current == 3"},
                     {"at": 22, "check": "hands.phase.Phase.current == 4"},
                     {"at": 32, "check": "hands.phase.Phase.current == 2"},
                     {"at": 42, "check": "hands.phase.Phase.current == 0"},
                     "hands.phase.Phase.current == 1"]
    player.keep(wet + 30, "One tool after the other, and back to the rod; none may be taken while "
                          "the line is out.")


def tree_on_a_phone(gerun):
    player = Player(gerun, "a_tree_is_felled_on_a_phone", scene="beach", screen=(2400, 1080))
    tool, use = Hand(player, (1330, 510)), Hand(player, (1470, 580))
    for step in range(3):  # from the rod: the pick, the hammer, the axe
        tool.hold(5 + (15 * step), True)
        tool.hold(10 + (15 * step), False)
    for blow in range(5):
        use.hold(50 + (36 * blow), True)
        use.hold(55 + (36 * blow), False)
    player.expect = ["hands.phase.Phase.current == 2", "tree_1.strike3d.Sturdy.broken == true",
                     "arm.strike3d.Swing.hits == 5", "wood.reserve.Reserve.amount >= 3"]
    player.keep(320, "On a touch screen: a button goes to the axe, another one strikes.")


# ------------------------------------------------------------------------------------- building

SITE = "carrier.build3d.Bringer."


def place(player, hand, tick):
    """Opens the plans and places the one that is shown, straight ahead; the tick after it."""
    hand.hold(tick + 20, True)
    hand.hold(tick + 25, False)
    return tick + 26


def walk_up(player, tick):
    """Walks to the site ahead; the tick it is within reach."""
    player.do(tick, "move_y", -1)
    near = player.first(SITE + "site", lambda v: v != 0, tick, 400) + 6
    player.do(near, "move_y", 0)
    return near + 10


def cabin_placed(player):
    hand = Hand(player)
    tap(player, 5, "plan")
    return hand, walk_up(player, place(player, hand, 5))


def cabin_built(player):
    """A cabin from its plan to its roof, the button held all along; the tick it is built."""
    hand, there = cabin_placed(player)
    hand.hold(there, True)
    built = player.first(SITE + "share", lambda v: v == 1, there, 2400)
    hand.hold(built + 5, False)
    return hand, built


def step_back(player, tick):
    """A few steps back, to see it whole."""
    player.do(tick, "move_y", 1)
    player.do(tick + 90, "move_y", 0)


def built_cabin(gerun):
    player = Player(gerun, "a_cabin_is_built", scene="yard")
    _, built = cabin_built(player)
    step_back(player, built + 30)
    player.expect = [
        {"at": 20, "check": "planner.build3d.Builder.valid == true"},
        "planner.build3d.Builder.placed == 1", "hands.phase.Phase.current == 4",
        "wood.reserve.Reserve.amount == 11", "stone.reserve.Reserve.amount == 10",
        SITE + "brought == 15", {"at": built + 25, "check": SITE + "share == 1"}]
    player.keep(built + 180, "A cabin is placed, then built in three stages: what each one needs is "
                            "brought, then the hammer does the rest.")


def built_on_a_slope(gerun):
    player = Player(gerun, "a_cabin_is_built_on_a_slope", scene="hill")
    _, built = cabin_built(player)
    step_back(player, built + 30)
    player.expect = [
        {"at": 20, "check": "planner.build3d.Builder.valid == true"},
        "planner.build3d.Builder.placed == 1", SITE + "brought == 15",
        {"at": built + 25, "check": SITE + "share == 1"}]
    player.keep(built + 180, "On the side of a hill, a cabin stands halfway up its ground, which is "
                            "levelled as the work begins.")


def cabin_to_house(gerun):
    player = Player(gerun, "a_cabin_becomes_a_house", scene="yard")
    hand, built = cabin_built(player)
    tap(player, built + 20, "use")
    hand.hold(built + 50, True)
    done = player.first(SITE + "share", lambda v: v == 1, built + 50, 1500)
    hand.hold(done + 5, False)
    player.expect = [
        {"at": built + 45, "check": SITE + "missing == 4"},
        {"at": built + 45, "check": SITE + "share == 0"},
        "wood.reserve.Reserve.amount == 8", "stone.reserve.Reserve.amount == 3",
        {"at": done + 25, "check": SITE + "share == 1"}]
    step_back(player, done + 30)
    player.keep(done + 180, "Built, the cabin makes way for a house where it stands, which is built "
                           "in its turn.")


def plan_refused(gerun):
    player = Player(gerun, "a_plan_is_refused", scene="beach")
    hand = Hand(player)
    tap(player, 5, "plan")
    place(player, hand, 5)
    player.expect = ["planner.build3d.Builder.valid == false", "planner.build3d.Builder.placed == 0",
                     "planner.build3d.Builder.why > 0", "hands.phase.Phase.current == 5"]
    player.keep(60, "Where the beach goes down to the sea, no cabin may stand: nothing is placed.")


def plan_by_the_water(gerun):
    player = Player(gerun, "a_rack_needs_the_shore", scene="yard")
    hand = Hand(player)
    tap(player, 5, "plan")
    tap(player, 15, "next_tool")
    tap(player, 25, "next_tool")
    player.do(50, "move_y", -1)
    near = player.first("planner.build3d.Builder.valid?", lambda v: v == 1, 50, 400) + 5
    player.do(near, "move_y", 0)
    place(player, hand, near)
    player.expect = [{"at": 45, "check": "planner.build3d.Builder.choice == 2"},
                     {"at": 45, "check": "planner.build3d.Builder.why == 5"},
                     "planner.build3d.Builder.placed == 1"]
    player.keep(near + 40, "A rack to dry fish may only stand by the water.")


def plan_turned(gerun):
    player = Player(gerun, "a_plan_is_turned_on_the_grid", scene="yard")
    tap(player, 5, "plan")
    player.do(20, "turn_plan", 1)
    player.do(50, "turn_plan", 0)
    tap(player, 60, "to_grid")
    tap(player, 70, "turn_back")
    tap(player, 80, "home")
    player.expect = [{"at": 55, "check": "planner.build3d.Builder.yaw > 40"},
                     {"at": 55, "check": "planner.build3d.Builder.yaw < 60"},
                     {"at": 66, "check": "planner.build3d.Builder.yaw == 45"},
                     {"at": 78, "check": "planner.build3d.Builder.yaw == 0"},
                     {"at": 78, "check": "planner.build3d.Builder.z == 9"},
                     "planner.build3d.Builder.placed == 0", "hands.phase.Phase.current == 4"]
    player.keep(100, "Turned freely, then by steps on the grid; closed, nothing is placed.")


def nothing_to_bring(gerun):
    player = Player(gerun, "nothing_to_build_with", scene="beach")
    hand = Hand(player)
    # Away from the tree, towards the middle of the beach.
    player.do(3, "turn_x", 1)
    player.do(36, "turn_x", 0)
    tap(player, 40, "plan")
    tap(player, 50, "next_tool")
    there = walk_up(player, place(player, hand, 55))
    hand.hold(there, True)
    hand.hold(there + 200, False)
    player.expect = ["planner.build3d.Builder.placed == 1", SITE + "missing == 4",
                     SITE + "share == 0", SITE + "brought == 0",
                     {"at": there + 40, "check": "empty.text2d.Text.alpha > 0"}]
    player.keep(there + 210, "With no wood and no stone, the hammer builds nothing.")


def cabin_taken_down(gerun):
    player = Player(gerun, "a_cabin_is_taken_down", scene="yard")
    hand, there = cabin_placed(player)
    hand.hold(there, True)
    hand.hold(there + 80, False)
    tap(player, there + 120, "demolish")
    player.expect = [{"at": there + 110, "check": "wood.reserve.Reserve.amount == 20"},
                     "wood.reserve.Reserve.amount == 22", SITE + "site == 0"]
    player.keep(there + 150, "Taken down, what was brought is given back by half.")


def cabin_on_a_phone(gerun):
    player = Player(gerun, "a_cabin_is_started_on_a_phone", scene="yard", screen=(2400, 1080))
    plan, use = Hand(player, (1190, 630)), Hand(player, (1470, 580))
    plan.hold(5, True)
    plan.hold(10, False)
    there = walk_up(player, place(player, use, 5))
    use.hold(there, True)
    use.hold(there + 480, False)
    player.expect = ["planner.build3d.Builder.placed == 1", SITE + "share > 0.33",
                     "wood.reserve.Reserve.amount < 20"]
    player.keep(there + 490, "On a touch screen: a button opens the plans, another one places, "
                             "brings and strikes.")


# ---------------------------------------------------------------------------------------- the boat

HULL = ["boat.transform3d.Position.x", "boat.transform3d.Position.z", "boat.transform3d.Rotation.yaw",
        "boat.boat3d.Hull.speed"]
RAFT = (-2, -24)
SEATED, ASHORE = 2, 0


def on_board(player, tick=5):
    """Walks to the boat and gets in; the tick the player is seated."""
    player.do(tick, "move_y", -1)
    near = player.first("eye.interact3d.Aim.has_target?", lambda v: v == 1, tick, 400)
    player.do(near, "move_y", 0)
    tap(player, near + 10, "use")
    return player.first("player.ride3d.Rider.stage", lambda v: v == SEATED, near + 10, 120)


def row_to(player, tick, target, within, step=70):
    """Rows to a point, a look at the heading every step ticks; the tick it is that near."""
    player.do(tick, "move_y", -1)
    for now in range(tick + 1, tick + 6000, step):
        x, z, yaw, _ = (v[now] for v in player.see(HULL, now, now).values())
        away = (target[0] - x, target[1] - z)
        if math.hypot(*away) < within:
            player.do(now, "move_x", 0)
            player.do(now, "move_y", 0)
            return now
        aside = (math.degrees(math.atan2(-away[0], -away[1])) - yaw + 180) % 360 - 180
        player.do(now, "move_x", round(max(-1.0, min(1.0, -aside / 25)), 2) if abs(aside) > 4 else 0)
        # A sharp turn is made on the spot.
        player.do(now, "move_y", 0 if abs(aside) > 60 else -1)
    return sys.exit("%s: never within %s of %s" % (player.name, within, target))


def look_at(player, tick, who, height):
    """Turns the eyes to height metres above an entity, as a mouse does."""
    fields = ["%s.transform3d.%s" % (one, part) for one, part in [
        ("eye", "Position.x"), ("eye", "Position.y"), ("eye", "Position.z"), (who, "Position.x"),
        (who, "Position.y"), (who, "Position.z"), ("eye", "Rotation.yaw"), ("eye", "Rotation.pitch")]]
    x, y, z, there_x, there_y, there_z, yaw, pitch = \
        (v[tick] for v in player.see(fields, tick, tick).values())
    way = (there_x - x, there_y + height - y, there_z - z)
    aside = (math.degrees(math.atan2(-way[0], -way[2])) - yaw + 180) % 360 - 180
    lift = math.degrees(math.atan2(way[1], math.hypot(way[0], way[2]))) - pitch
    # 0.12 degree a pixel.
    player.do(tick, "look_x", round(-aside / 0.12))
    player.do(tick, "look_y", round(-lift / 0.12))
    player.do(tick + 1, "look_x", 0)
    player.do(tick + 1, "look_y", 0)


def someone_fetched(gerun):
    player = Player(gerun, "someone_is_fetched_from_a_raft", scene="cove")
    seated = on_board(player)
    there = row_to(player, seated + 20, RAFT, 5.2)
    look_at(player, there + 80, "guest", 0)
    tap(player, there + 90, "use")
    taken = player.first("raft.ride3d.Seat.taken?", lambda v: v == 0, there + 90, 200)
    back = row_to(player, taken + 30, (0, 14), 6.2)
    tap(player, back + 120, "use")
    tap(player, back + 200, "home")
    player.expect = [{"at": seated, "check": "boat.ride3d.Seat.taken == true"},
                     {"at": seated, "check": "guest_mood.rules.Number.value == 0"},
                     {"at": there, "check": "guest_mood.rules.Number.value == 2"},
                     # Taken along at the pace of the oars, she sits still.
                     {"at": back - 60, "check": "guest_mood.rules.Number.value == 4"},
                     {"at": back - 60, "check": "guest_pace.rules.Number.value == 0"},
                     "guest_mood.rules.Number.value == 5",
                     {"at": back, "check": "raft.ride3d.Seat.taken == false"},
                     "guest.ride3d.Rider.stage == 0", "player.ride3d.Rider.stage == 0",
                     "boat.ride3d.Seat.taken == false", "boat.boat3d.Oars.manned == false",
                     "player.transform3d.Position.z > 3", "guest.transform3d.Position.z > 3"]
    player.keep(back + 290, "Out to the raft, someone comes aboard, and both get off on the beach.")


def rowed_in_rhythm(gerun):
    player = Player(gerun, "rowed_in_rhythm", scene="cove")
    seated = on_board(player)
    player.do(seated + 10, "move_y", -1)
    # A stroke lasts 1.6 seconds, 96 ticks: a press as each one starts.
    for stroke in range(1, 4):
        tap(player, seated + 10 + 96 * stroke, "act")
    end = seated + 10 + 96 * 4
    player.expect = [{"at": end - 60, "check": "boat.boat3d.Oars.combo == 3"},
                     {"at": end - 60, "check": "boat.boat3d.Hull.speed > 1.8"},
                     "boat.transform3d.Position.z < 2"]
    player.keep(end, "A press as each stroke starts, and the boat goes faster and faster.")


def no_way_off(gerun):
    player = Player(gerun, "no_way_off_at_sea", scene="cove")
    seated = on_board(player)
    there = row_to(player, seated + 20, (-14, -14), 6)
    tap(player, there + 20, "home")
    player.expect = [{"at": seated + 10, "check": "player.ride3d.Rider.can_leave == true"},
                     "player.ride3d.Rider.can_leave == false", "player.ride3d.Rider.stage == 2",
                     "boat.ride3d.Seat.taken == true"]
    player.keep(there + 60, "Out where the water is deep, no one gets off.")


def boat_on_a_phone(gerun):
    player = Player(gerun, "rowed_on_a_phone", scene="cove", screen=(2400, 1080))
    use = Hand(player, (1300, 510))
    near = 110
    player.do(5, "move_y", -1)
    player.do(near, "move_y", 0)
    use.hold(near + 10, True)
    use.hold(near + 16, False)
    seated = player.first("player.ride3d.Rider.stage", lambda v: v == SEATED, near + 10, 120)
    # A finger on the stick, up and a little to the right.
    player.do(seated + 10, "touch_x", 140)
    player.do(seated + 10, "touch_y", 580)
    player.do(seated + 10, "touch_down", 1)
    player.do(seated + 14, "touch_x", 165)
    player.do(seated + 14, "touch_y", 520)
    player.expect = ["boat.transform3d.Position.z < 5", "boat.transform3d.Rotation.yaw < -5",
                     "boat.boat3d.Oars.strokes > 2"]
    player.keep(seated + 280, "On a touch screen: a button gets in, the stick rows and turns.")


PLAYED = [rowed_in_rhythm, no_way_off, boat_on_a_phone, someone_fetched, built_on_a_slope, fish_caught, on_a_phone, line_snapped, it_got_away, struck_too_soon, bite_missed,
          brought_home, on_dry_land,
          tree_felled, tree_by_holding, rock_and_tool, wreck_apart, board_brought_back, blow_at_nothing,
          one_tool_at_a_time, tree_on_a_phone,
          built_cabin, cabin_to_house, plan_refused, plan_by_the_water, plan_turned,
          nothing_to_bring, cabin_taken_down, cabin_on_a_phone]


def main():
    words = sys.argv[1:]
    gerun = os.path.abspath(words.pop(0)) if words and os.path.exists(words[0]) else \
        os.path.join(GAME, "..", "..", "build", "dev", "runner", "gerun")
    os.makedirs(SCENARIOS, exist_ok=True)
    try:
        for play in PLAYED:
            if not words or any(word in play.__name__ for word in words):
                play(gerun)
    finally:
        for path in (PROBE, PROBE_GAME):
            if os.path.exists(path):
                os.remove(path)


if __name__ == "__main__":
    main()
