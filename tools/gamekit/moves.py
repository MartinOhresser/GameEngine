"""What hands do, seen in first person: a hand comes into view with a thing in it, follows a few poses, makes its
sounds and leaves, in about a second, while the player goes on walking and looking. A move is a table of poses, not
code: the same few lines make a drink, a bite, a stone picked up. Made of the modules tween2d (the poses),
model3d (the hand, and what it holds), toggle (it is there only meanwhile), rules and sound. See docs/GESTES.md.

    DRINK = Move("drink", "drinks", "gourd_in_hand", [(0, dict(x=.2, y=-.8, z=-.5)), (20, dict(y=-.1, pitch=60)),
                                                      (55, {}), (75, dict(y=-.8, pitch=0))], cues={24: "gulp"})
    scene += moves([DRINK, ...]) + lowered([("lamp", "model3d.InView.y")], [DRINK, ...])
"""
import math

AXES = ("x", "y", "z", "yaw", "pitch", "roll")
KEYS = 6  # that one tween2d.Track holds; the next ones go on in another, which more names


class Move:
    """One hand of a move.

    name: the tag of the hand. action: what starts it (again from its first pose when it comes meanwhile).
    model: the hand. poses: [(tick, {x, y, z, yaw, pitch, roll})], 60 ticks a second: where it is in view (as
    model3d.InView: x to the right, y up, z below 0 in front); what a pose leaves out stays as it was. The first is
    where it comes from and the last where it goes, out of view.
    holds: a model, or {action: model}: what is in the hand, by the action that says so (what is eaten; what the
    stone has become). socket: where in the hand; grip: by which socket of its own; scale: its size, or {model: size}.
    held: (from, to), the ticks between which it is
    there (picked up on the way, left at the end); the whole move when None.
    cues: {tick: action}, for what happens on the way: a sound, drops of water, the thing that is really taken."""

    def __init__(self, name, action, model, poses, holds=None, socket=None, grip=None, scale=1.0, held=None,
                 cues=None, fov=50):
        self.name, self.action, self.model, self.poses = name, action, model, poses
        self.holds = holds if isinstance(holds, dict) or holds is None else {action: holds}
        self.socket, self.grip, self.held, self.cues, self.fov = socket, grip, held, dict(cues or {}), fov
        self.scale = scale if isinstance(scale, dict) else {model: scale for model in (self.holds or {}).values()}
        ticks = [tick for tick, _ in poses]
        if ticks != sorted(set(ticks)) or ticks[0] != 0:
            raise ValueError(f"{name}: the poses go from tick 0 upwards")

    @property
    def ticks(self):
        return self.poses[-1][0]

    @property
    def done(self):
        """The action raised once it is over."""
        return f"{self.name}_done"

    def curves(self):
        """{field: [(tick, value)]}: every number of the hand that changes, along the poses that name it."""
        made = {}
        for axis in AXES:
            keys = [(tick, pose[axis]) for tick, pose in self.poses if axis in pose]
            if keys and keys[0][0] != 0:
                keys.insert(0, (0, 0))
            if len({value for _, value in keys}) > 1:
                made[axis] = keys
        # One of them says when it is over: it goes on to the last pose.
        first = next(iter(made.values()))
        if first[-1][0] < self.ticks:
            first.append((self.ticks, first[-1][1]))
        return made

    def start(self):
        return {axis: self.poses[0][1].get(axis, 0) for axis in AXES}

    def entities(self):
        hand, toggle = self.name, f"{self.name}_on"
        model = {"tag.Tag": {"tag": hand}, "model3d.Model": {"model": self.model},
                 "model3d.InView": {**self.start(), "fov": self.fov}, "toggle.ShownBy": {"toggle": toggle}}
        made = [{"name": toggle, "components": {
            "tag.Tag": {"tag": toggle}, "toggle.Toggle": {"turn_on": self.action, "off": self.done}}}]
        if self.holds:
            first = next(iter(self.holds.values()))
            model["model3d.Held"] = {"model": first, "socket": self.socket, "scale": self.scale[first],
                                     "shown": self.held is None, **({"grip": self.grip} if self.grip else {})}
        made.append({"name": hand, "components": model})
        for i, (axis, keys) in enumerate(self.curves().items()):
            made += self._track(f"model3d.InView.{axis}", keys, **({} if i else {"end_action": self.done}))
        if self.holds and self.held:
            first, last = self.held
            made += self._track("model3d.Held.shown", [
                (0, float(first == 0)), *([(first - 1, 0.0), (first, 1.0)] if first else []), (last - 1, 1.0),
                (last, 0.0)])
        made += [self._press(tick, cue) for tick, cue in sorted(self.cues.items())]
        return made + self._holding()

    def _track(self, field, keys, **more):
        """The entities that play field along its keys, as many tracks as it takes."""
        name = f"{self.name}_{field.rsplit('.', 1)[1]}"
        made = []
        for part in range(math.ceil(len(keys) / KEYS)):
            own = keys[part * KEYS:(part + 1) * KEYS]
            track = {"keys": len(own)}
            for i, (tick, value) in enumerate(own):
                track.update({f"t{i}": tick, f"v{i}": value})
            if part == 0:
                track.update(field=field, onto=self.name, start=self.action, again=True, let_go=True, **more)
            if (part + 1) * KEYS < len(keys):
                track["more"] = f"{name}_{part + 1}"
            tag = {"tag.Tag": {"tag": f"{name}_{part}"}} if part else {}
            made.append({"name": f"{name}_{part}" if part else name, "components": {**tag, "tween2d.Track": track}})
        return made

    def _press(self, tick, action):
        return {"name": f"{self.name}_{action}_at_{tick}", "components": {
            "rules.Press": {"start": self.action, "action": action, "delay": tick, "ticks": 1}}}

    def _holding(self):
        """When it may hold several things, or what it holds changes: a thing apart keeps each model."""
        made = []
        for action, model in (self.holds or {}).items() if len(self.holds or {}) > 1 else ():
            tag = f"{self.name}_{model}"
            if not any(one["name"] == tag for one in made):
                made.append({"name": tag, "components": {"tag.Tag": {"tag": tag}, "model3d.Held": {
                    "model": model, "scale": self.scale[model]}}})
            made += [{"name": f"{self.name}_{part}_on_{action}", "components": {"rules.OnAction": {
                "action": action, "source": self.name, "field": f"model3d.Held.{part}", "from": tag,
                "from_field": f"model3d.Held.{part}"}}} for part in ("model", "scale")]
        return made


def moves(made):
    """The entities of these moves. Two hands that work together are two moves with the same action."""
    return [entity for move in made for entity in move.entities()]


def lowered(numbers, made, by=1.3):
    """The tool in the hand goes down out of the way during each of these moves, and comes back: it is not put away.
    numbers: [(tag, field)], what says how high it is: [("lamp", "model3d.InView.y")]; for a tool that a bind.Bind
    moves, both ends of that Bind ([("axe_y", "bind.Bind.out_low"), ("axe_y", "bind.Bind.out_high")]), which would
    write over the rest. by is the push: it goes down by about a third of it."""
    longest = {}
    for move in made:
        longest[move.action] = max(longest.get(move.action, 0), move.ticks)
    return [{"name": f"{tag}_{field.rsplit('.', 1)[1]}_makes_way_for_{action}", "components": {"tween2d.Punch": {
        "action": action, "onto": tag, "field": field, "amount": -by, "ticks": ticks, "swings": 0.5}}}
        for action, ticks in longest.items() for tag, field in numbers]


def gives_way(numbers, made, by=1.2, back=16, name="gives_way"):
    """The hand that makes these moves is the one that holds something: what rests in it is out of view from the first tick of a
    move, which starts from that very pose, and comes up again back ticks after its end, whatever is held by then.
    numbers: [(tag, field, its value at rest)], how high each thing that this hand may hold is; for one that a bind.Bind moves,
    both ends of that Bind. One number (the tag name) says how far away they are, and all follow it."""
    longest = {}
    for move in made:
        longest[move.action] = max(longest.get(move.action, 0), move.ticks)
    return [{"name": name, "components": {"tag.Tag": {"tag": name}, "rules.Number": {}}}] + [
        {"name": f"{name}_for_{action}", "components": {"tween2d.Track": {
            "field": "rules.Number.value", "onto": name, "start": action, "again": True, "let_go": True, "keys": 3,
            "t0": 0, "v0": 1, "t1": ticks, "v1": 1, "t2": ticks + back, "v2": 0}}} for action, ticks in longest.items()] + [
        {"name": f"{tag}_{field.rsplit('.', 1)[1]}_{name}", "components": {"bind.Bind": {
            "source": "rules.Number.value", "from": name, "target": field, "onto": tag, "out_low": rest, "out_high": round(rest - by, 3)}}}
        for tag, field, rest in numbers]


def relays(actions, into):
    """Each of these actions raises into as well: whatever is eaten starts the same move."""
    return [{"name": f"{action}_is_{into}", "components": {
        "rules.Press": {"start": action, "action": into, "ticks": 1}}} for action in actions]
