"""Making something with one's two hands, seen in first person: what a recipe takes is worked, put together, and the
thing is in the hand. Described as a list of steps, not as an animation: the poses, the ticks and the cues come from them.

    AXE = Crafting("axe", recipe="make_axe", steps=[
        Shape(["stone", "stone_half", "stone_head"], Held("pebble", 1.0), strikes=6, broken=["shard_a", "shard_b"]),
        Join(InHand("axe_haft_in_hand", 0.67), "axe_in_hand", 0.67, "axe_untied", meets=pose(0, 0.05, -0.6, pitch=78, roll=-90)), Tie(Held("rope", 0.4)), Raise(REST)])
    prefab = recipes.recipe("make_axe", ..., ticks=AXE.ticks, started=AXE.started, stopped="stops")
    scene += AXE.entities()

It plays along recipes.Recipe.elapsed, for as long as the recipe is being made: given up (Book.stop), all of it is gone
at once, and it starts over the next time. Cues are raised on the way for the sounds, the chips and the jolts:
<name>_strikes, <name>_breaks, <name>_joins, <name>_ties. Made of the modules recipes, bind (what is seen when), tween2d
(the poses), model3d (the hands) and rules (the cues, what a hand holds). See docs/GAMEKIT.md.

The left hand, open, holds what is worked; the right one, closed, strikes and brings. A game gives its own poses with
hands=Hands(...)."""
import math
from dataclasses import dataclass, field, replace

from .entities import entity, press, rgb, tag

AXES = ("x", "y", "z", "yaw", "pitch", "roll")
KEYS = 6  # that one tween2d.Track holds
ELAPSED = "recipes.Recipe.elapsed"
SETTLES = 3  # ticks before the first pose is written: nothing is seen until then


def pose(x=0.0, y=0.0, z=-0.56, yaw=0.0, pitch=0.0, roll=0.0):
    """Where something is in view (model3d.InView): x to the right, y up, z below 0 in front."""
    return {"x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch, "roll": roll}


@dataclass(frozen=True)
class Held:
    """What a hand holds: a model, its size, where in the hand (a socket of the hand's model) and by what (one of its own)."""
    model: str
    scale: float = 1.0
    socket: str | None = None
    grip: str | None = None


@dataclass(frozen=True)
class InHand:
    """A model drawn with the right hand already closed on it: seen in place of that hand. broken: the same just after it broke."""
    model: str
    scale: float = 1.0
    broken: str | None = None


@dataclass(frozen=True)
class Hands:
    """The hands of a crafting and their poses, seen through fov."""
    left: str = "hand_open_b"
    right: str = "hand_grip"
    palm: str = "palm"      # the socket of the left one
    fist: str = "handle"    # that of the right one
    scale: float = 1.0      # of both hands, and of what they hold with them
    fov: float = 50
    left_gone: dict = field(default_factory=lambda: pose(-0.3, -0.85, -0.5))
    right_gone: dict = field(default_factory=lambda: pose(0.3, -0.85, -0.5))
    work: dict = field(default_factory=lambda: pose(-0.06, -0.16, -0.56, pitch=8))      # what is worked, before the eyes
    raised: dict = field(default_factory=lambda: pose(0.12, 0.02, -0.54, pitch=20, roll=20))
    struck: dict = field(default_factory=lambda: pose(0.0, -0.07, -0.54, pitch=-10, roll=50))
    brings: dict = field(default_factory=lambda: pose(0.16, -0.1, -0.58))       # what is added, beside it
    joined: dict = field(default_factory=lambda: pose(0.02, -0.1, -0.58))       # and on it
    made: dict = field(default_factory=lambda: pose(0.06, -0.3, -0.62, yaw=20))         # what comes of it, in the right hand
    ties: dict = field(default_factory=lambda: pose(-0.03, -0.12, -0.56, pitch=12))     # the left hand around it


class _Part:
    """One thing in view: its poses along the ticks, what it holds along the ticks, and when it is seen."""

    def __init__(self, name, model, at, scale=1.0, first=0, smooth=True):
        self.name, self.model, self.scale, self.smooth = name, model, scale, smooth
        self.poses, self.holds = [(0, dict(at))], []
        self.first, self.last = first, None

    def to(self, tick, at):
        """It is there at that tick; from where it was before, it has moved since the last one."""
        if tick > self.poses[-1][0]:
            self.poses.append((tick, dict(at)))
        else:
            self.poses[-1] = (self.poses[-1][0], dict(at))

    def stays(self, tick):
        self.to(tick, self.poses[-1][1])

    def takes(self, tick, held):
        self.holds.append((tick, held))


class Crafting:
    """The steps of one recipe. name: before the names of all that is made here; recipe: the tag of the recipes.Recipe that is
    followed; started: what it raises as it begins (its started_action). ticks: how long it all takes, for the Recipe."""

    def __init__(self, name, recipe, steps, hands=None, started=None):
        self.name, self.recipe, self.hands = name, recipe, hands or Hands()
        self.started = started or f"{name}_starts"
        self.now, self.cues, self.loose = 0, [], []
        self.left = _Part(f"{name}_left", self.hands.left, self.hands.left_gone, self.hands.scale)
        self.right = _Part(f"{name}_right", self.hands.right, self.hands.right_gone, self.hands.scale)
        self.thing = None       # what is made, once it is in one piece
        self.tied = None        # what it is seen as once it is tied
        self.drawn = []         # hands drawn with what they hold
        for step in steps:
            step.play(self)
        self.ticks = self.now

    # ------------------------------------------------------------------ for the steps
    def cue(self, tick, what):
        self.cues.append((tick, f"{self.name}_{what}"))

    def drops(self, tick, models, at, scale):
        """These fall out of view from there, turning."""
        for i, model in enumerate(models):
            side = 1 if i % 2 else -1
            part = _Part(f"{self.name}_loose_{len(self.loose)}", model, {**at, "yaw": 40 * side, "pitch": 0, "roll": 0}, scale, tick, smooth=False)
            part.stays(tick)
            for part_of in (0.25, 0.5, 0.75, 1.0):
                part.to(tick + round(32 * part_of), {
                    "x": at["x"] + side * 0.12 * part_of, "y": at["y"] + 0.06 * part_of - 0.75 * part_of ** 2, "z": at["z"],
                    "yaw": 40 * side, "pitch": 160 * part_of, "roll": -side * 220 * part_of})
            part.last = tick + 32
            self.loose.append(part)

    # ------------------------------------------------------------------ the entities
    def entities(self):
        made = []
        for part in (self.left, self.right, *([self.thing] if self.thing else []), *self.drawn, *self.loose):
            made += self._part(part)
        named = {}
        for tick, action in self.cues:
            named.setdefault(action, []).append(tick)
        return made + [self._at(tick, action, f"{action}_{i}") for action, ticks in named.items() for i, tick in enumerate(ticks)]

    def _at(self, tick, action, name):
        """The action, raised each time the making comes to that tick."""
        return {"name": name, "components": {"rules.Watch": {
            "source": self.recipe, "own": False, "field": ELAPSED, "min": tick, "action": action, "once": False}}}

    def _part(self, part):
        first = max(part.first, SETTLES)
        seen = {"source": ELAPSED, "from": self.recipe, "min": first, **({"max": part.last} if part.last else {})}
        parts = {"tag.Tag": {"tag": part.name}, "model3d.Model": {"model": part.model, **({"scale": part.scale} if part.scale != 1 else {})},
                 "model3d.InView": {**part.poses[0][1], "fov": self.hands.fov}, "bind.ShownWhen": seen, "transform2d.Hidden": {}}
        made = [{"name": part.name, "components": parts}]
        if part.holds:
            first_held = next(held for _, held in part.holds if held)
            parts["model3d.Held"] = {**self._held(first_held, part), "shown": part.holds[0][1] is not None}
            made += self._holding(part)
        for axis in AXES:
            keys = [(tick, at[axis]) for tick, at in part.poses]
            if len({value for _, value in keys}) > 1:
                made += self._track(part, axis, keys)
        return made

    def _held(self, held, part):
        socket = held.socket or (self.hands.palm if part is self.left else self.hands.fist)
        return {"model": held.model, "scale": held.scale, "socket": socket, **({"grip": held.grip} if held.grip else {})}

    def _holding(self, part):
        """What a hand holds, from one tick to the next: each thing is kept apart, and lent to the hand when its time comes."""
        made, kept = [], {}
        for i, (tick, held) in enumerate(part.holds):
            action = f"{part.name}_takes_{i}"
            made.append(self._at(max(tick, 1), action, action))
            does = {"action": action, "source": part.name}
            made.append({"name": f"{action}_shown", "components": {"rules.OnAction": {
                **does, "field": "model3d.Held.shown", "value": float(held is not None)}}})
            if held is None:
                continue
            if held not in kept:
                kept[held] = f"{part.name}_thing_{len(kept)}"
                made.append({"name": kept[held], "components": {"tag.Tag": {"tag": kept[held]}, "model3d.Held": self._held(held, part)}})
            made += [{"name": f"{action}_{what}", "components": {"rules.OnAction": {
                **does, "field": f"model3d.Held.{what}", "from": kept[held], "from_field": f"model3d.Held.{what}"}}}
                for what in ("model", "scale", "socket", "grip")]
        return made

    def _track(self, part, axis, keys):
        """The entities that play one number of a thing in view, as many tracks as its keys take."""
        name, made = f"{part.name}_{axis}", []
        for first in range(0, len(keys), KEYS):
            own, number = keys[first:first + KEYS], first // KEYS
            track = {"keys": len(own)}
            for i, (tick, value) in enumerate(own):
                track |= {f"t{i}": tick, f"v{i}": round(value, 4)}
            if number == 0:
                track |= {"field": f"model3d.InView.{axis}", "onto": part.name, "start": self.started, "again": True, "let_go": True,
                          "smooth": part.smooth}
            if first + KEYS < len(keys):
                track["more"] = f"{name}_{number + 1}"
            made.append({"name": f"{name}_{number}", "components": {
                **({"tag.Tag": {"tag": f"{name}_{number}"}} if number else {}), "tween2d.Track": track}})
        return made


# ------------------------------------------------------------------------------------------ the steps
@dataclass
class Shape:
    """A thing is struck into another. stages: its models, from the raw one to the finished one (names, or Held), one after the
    other as the blows fall; by: what strikes it, in the right hand, that breaks at its last blow into the models broken,
    which fall (none, and no InHand.broken: it holds); each of how_many of them gives strikes blows, one every `every` ticks. aside: how far
    each stage is struck from Hands.struck, (x, y), for what is larger or smaller (none: all of them right there)."""
    stages: list
    by: Held | InHand
    strikes: int = 6
    how_many: int = 1
    broken: tuple = ()
    every: int = 26
    scale: float = 1.0
    aside: tuple = ()

    def play(self, craft):
        hands, left, right = craft.hands, craft.left, craft.right
        stages = [one if isinstance(one, Held) else Held(one, self.scale) for one in self.stages]
        begins, blow, stage = craft.now, 0, 0
        left.takes(begins, stages[0])
        left.stays(begins)
        left.to(begins + 16, hands.work)
        for _ in range(self.how_many):
            whole = isinstance(self.by, InHand)
            if whole:
                hand = _Part(f"{craft.name}_striker_{len(craft.drawn)}", self.by.model, hands.right_gone, self.by.scale, craft.now)
                craft.drawn.append(hand)
            else:
                hand = right
                hand.takes(craft.now, self.by)
            hand.stays(craft.now)
            hand.to(craft.now + 16, hands.raised)
            craft.now += 16
            for strike in range(self.strikes):
                blow += 1
                falls = craft.now + 9
                x, y = self.aside[stage] if self.aside else (0, 0)
                struck = {**hands.struck, "x": hands.struck["x"] + x, "y": hands.struck["y"] + y}
                hand.stays(craft.now + 3)
                hand.to(falls, struck)
                left.stays(falls - 1)
                left.to(falls + 2, {**hands.work, "y": hands.work["y"] - 0.018, "pitch": hands.work["pitch"] - 3})
                left.to(falls + 9, hands.work)
                craft.cue(falls, "strikes")
                last = strike == self.strikes - 1
                at = blow * (len(stages) - 1) // (self.strikes * self.how_many)
                if at > (blow - 1) * (len(stages) - 1) // (self.strikes * self.how_many):
                    left.takes(falls, stages[at])
                stage = at
                if last and (self.broken or (isinstance(self.by, InHand) and self.by.broken)):
                    craft.cue(falls, "breaks")
                    hand = self._breaks(craft, hand, falls)
                    craft.drops(falls, self.broken, {**struck, "y": struck["y"] + 0.02}, self.by.scale)
                    hand.to(falls + 8, {**struck, "x": struck["x"] + 0.03, "y": struck["y"] + 0.03})
                else:
                    hand.to(falls + 3, struck)
                    hand.to(craft.now + self.every, hands.raised)
                craft.now += self.every
            hand.stays(craft.now - 4)
            hand.to(craft.now + 10, hands.right_gone)
            craft.now += 12

    def _breaks(self, craft, hand, tick):
        """What strikes breaks: the hand is empty, or drawn with the halves in it; it is the one to move from then on."""
        if not isinstance(self.by, InHand):
            hand.takes(tick, None)
            return hand
        if self.by.broken is None:
            return hand
        hand.stays(tick)
        hand.last = tick - 1
        after = _Part(f"{craft.name}_striker_{len(craft.drawn)}", self.by.broken, hand.poses[-1][1], self.by.scale, tick)
        craft.drawn.append(after)
        return after


@dataclass
class Hold:
    """Something is brought before the eyes in the left hand, to be worked on (what is not struck first)."""
    what: Held

    def play(self, craft):
        craft.left.takes(craft.now, self.what)
        craft.left.stays(craft.now)
        craft.left.to(craft.now + 16, craft.hands.work)
        craft.now += 10


@dataclass
class Join:
    """The right hand brings something to what the left one holds; from then on both are the thing made, in one piece: a model with
    the right hand on it, seen as untied until a Tie is done. what: Held in the right hand, or better InHand: the very haft of the
    thing made, so that nothing but the head changes hands. meets: where the left hand is once what it holds is in its place on that
    haft (none: nothing is brought to it, the right hand comes with all there is). model None: it is put with the rest, and the right
    hand comes away empty (another one comes after)."""
    what: Held | InHand
    model: str | None = None
    scale: float = 1.0
    untied: str | None = None
    meets: dict | None = None
    comes: dict | None = None       # where the right hand comes from (none: Hands.right_gone), for what is long: out of view, lying aside

    def play(self, craft):
        hands, left, begins = craft.hands, craft.left, craft.now
        if isinstance(self.what, InHand):
            right = _Part(f"{craft.name}_bringer_{len(craft.drawn)}", self.what.model, self.comes or hands.right_gone, self.what.scale, begins)
            craft.drawn.append(right)
            right.stays(begins)
            right.to(begins + 18, {**hands.made, "x": hands.made["x"] + (0.05 if self.meets else 0)})
            meets = begins + (36 if self.meets else 19)
            if self.meets:
                left.stays(begins + 12)
                left.to(meets, self.meets)
            right.to(meets, hands.made)
        else:
            right, meets = craft.right, begins + 30
            right.takes(begins, self.what)
            right.stays(begins)
            right.to(begins + 18, hands.brings)
            right.to(meets, hands.joined)
        craft.cue(meets, "joins")
        if self.model is None:
            right.takes(meets + 2, None)
            right.to(meets + 16, hands.right_gone)
        else:
            right.last = meets - 1
            craft.thing = _Part(f"{craft.name}_thing", self.untied or self.model, hands.made, self.scale, meets)
            craft.thing.stays(meets)
            craft.tied = self.model if self.untied else None
            if left.holds:
                left.takes(meets, None)
                left.stays(meets + 5)
                left.to(meets + 16, hands.left_gone)
        craft.now = meets + (16 if self.model is None or left.holds else 2)


@dataclass
class Tie:
    """The left hand brings something and winds it round the thing made, turns times (None: nothing is seen in it)."""
    what: Held | None
    turns: int = 2
    every: int = 16
    wide: float = 0.035
    at: dict | None = None      # where (none: Hands.ties)

    def play(self, craft):
        hands, left, there = craft.hands, craft.left, self.at or craft.hands.ties
        left.takes(craft.now, self.what)
        left.stays(craft.now)
        left.to(craft.now + 14, there)
        craft.now += 14
        for _ in range(self.turns):
            craft.cue(craft.now, "ties")
            for part, (across, up, turned) in enumerate(((1, 0.6, 14), (0, 1, 0), (-1, 0.4, -14), (0, 0, 0)), 1):
                left.to(craft.now + self.every * part // 4, {
                    **there, "x": there["x"] + across * self.wide, "y": there["y"] + up * self.wide, "roll": there["roll"] + turned})
            if craft.thing:
                craft.thing.stays(craft.now)
                craft.thing.to(craft.now + self.every // 2, {**hands.made, "roll": hands.made["roll"] + 4})
                craft.thing.to(craft.now + self.every, hands.made)
            craft.now += self.every
        left.takes(craft.now, None)
        left.to(craft.now + 14, hands.left_gone)
        if craft.thing and craft.tied:
            before, craft.thing = craft.thing, _Part(f"{craft.name}_thing_tied", craft.tied, hands.made, craft.thing.scale, craft.now)
            craft.thing.stays(craft.now)
            before.last, craft.tied = craft.now - 1, None
            craft.drawn.append(before)
        craft.now += 4


@dataclass
class Raise:
    """The thing made is looked at for a moment, then goes to where the hand holds it (the pose at rest): the thing itself takes its
    place there without a jump."""
    rest: dict
    ticks: int = 34

    def play(self, craft):
        thing, hands = craft.thing, craft.hands
        thing.stays(craft.now)
        thing.to(craft.now + self.ticks // 2, {**hands.made, "y": hands.made["y"] + 0.05, "yaw": hands.made["yaw"] - 14})
        thing.to(craft.now + self.ticks, self.rest)
        craft.now += self.ticks


def scaled(held, by):
    """The same thing, larger or smaller in the hand."""
    return replace(held, scale=round(held.scale * by, 3))


def effects(craftings, hands, heard=None, fov=60, eye="eye", chips=(0xC9C4BA, 0x7D786F), size=0.014, shake=0.06):
    """What is seen and heard of all these Craftings while the hands work: chips fly at each strike, more when the striker breaks, and
    the view shakes a little. heard: {what is done (strikes, breaks, joins, ties): (sound, variants, volume)}, each raised as craft_<it>.
    fov is that of the camera, the hands being seen through their own."""
    craftings = list(craftings)
    wide = math.tan(math.radians(fov / 2)) / math.tan(math.radians(hands.fov / 2))
    at = hands.struck
    flying = lambda name, action, many, size: entity(name, tag(name), {
        "transform3d.Position": {}, "fps3d.Carried": {"eye": eye, "x": round(at["x"] * wide, 3), "y": round((at["y"] + 0.06) * wide, 3), "z": -at["z"]},
        "particles3d.Emitter": {"action": action, "burst": many, "rate": 0, "lifetime": 0.6, "speed": 1.3, "speed_spread": 0.7, "spread": 95, "gravity": 6,
                                "size": size, "end_size": size * 0.6, "lands": False, "shape": 2, "spin": 500, **rgb(chips[0]), **rgb(chips[1], "end_")}})
    made = [one for crafting in craftings for one in crafting.entities()]
    for cue in ("strikes", "breaks", "joins", "ties"):
        made += [entity(None, press(f"{crafting.name}_{cue}", f"craft_{cue}")) for crafting in craftings
                 if any(action == f"{crafting.name}_{cue}" for _, action in crafting.cues)]
        if cue in (heard or {}):
            sound, variants, volume = heard[cue]
            made.append(entity(f"heard_craft_{cue}", {"sound.Sound": {
                "sound": sound, "action": f"craft_{cue}", "variants": variants, "volume": volume, "pitch_spread": 0.06}}))
    return made + [flying("craft_chips", "craft_strikes", 9, size), flying("craft_shards", "craft_breaks", 16, round(size * 10 / 7, 4)),
                   entity(None, {"camera3d.Shake": {"action": "craft_strikes", "amount": shake}}),
                   entity(None, {"camera3d.Shake": {"action": "craft_breaks", "amount": 2 * shake}})]
