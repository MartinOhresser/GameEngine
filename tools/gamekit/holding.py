"""What a first-person player has in hand, one thing at a time: gone through with a wheel, swung, used, thrown on the ground and
picked up again. There is no inventory screen: what is held is what is used.

    HOLDING = Holding("eye", "body", "carried")
    scene += HOLDING.choosing(["pick", "bread"], {"pick": "has_pick", "bread": "carries_bread"}) + HOLDING.carries(["bread"])
    scene += swung("pick_arm", "pick", "pick", "pick_in_hand", "pick_head", "struck", "glanced") + edges("pick_head", "pick", {"stone": 2, None: 0})
    scene += HOLDING.leaves({"dropped_bread": (0.3, -0.2, 0.5)}) + HOLDING.drops(["bread"])
    prefabs += [HOLDING.dropped("dropped_bread", "bread", "bread", 1.0, 0.45, GOODS.taken("bread"), away=1.4)]

Each thing is a phase of the hands (phase.Phase on the entity tagged hands), named as the thing, and others read holds_<name> (it is
in hand) and uses_<name> (what is raised when the button is pressed, while it is). Made of the modules phase, strike3d, reserve
(Wear, Drop), interact3d (PutDown), fps3d and model3d. See docs/GAMEKIT.md."""

import json
from pathlib import Path

from .entities import AMOUNT, ON, bind, entity, goes, held, on, press, tag, told_by, while_on


def box_of(model):
    """The corners of the box that a .glb fills, at its own size: ((x, y, z), (x, y, z))."""
    data = Path(model).read_bytes()
    made = json.loads(data[20:20 + int.from_bytes(data[12:16], "little")])
    shapes = [made["accessors"][part["attributes"]["POSITION"]] for mesh in made["meshes"] for part in mesh["primitives"]]
    return tuple(min(one["min"][i] for one in shapes) for i in range(3)), tuple(max(one["max"][i] for one in shapes) for i in range(3))


# ------------------------------------------------------------------------------------- the tools
AT_REST = {"x": 0.295, "y": -0.336, "z": -0.695, "yaw": 10, "pitch": -5, "roll": -1}      # where a tool rests in view (model3d.InView)
# How a blow goes, from wound up to struck: raised to the right, then down and across to the middle of the view, edge first.
CHOP = (("x", 0.34, 0.22), ("y", -0.366, -0.286), ("yaw", 2, 24), ("pitch", 22, -50), ("roll", -12, 18))
TAP = (("x", 0.25, 0.19), ("y", -0.26, -0.34), ("yaw", 6, 10), ("pitch", 26, -58), ("roll", -3, 3))       # short, straight down


def swung(arm, name, phase, model, tool, hit, glance, rest=None, blow=CHOP, eye="eye", scale=0.67, fov=50, act="act", reach=2.8,
          delay=0.28, pause=0.65, stop=0.07, windup=0.6):
    """A tool swung in the right hand. The arm (tag arm) strikes, the model (tag name) follows it; tool is the tag of what it is good at
    (edges); hit, glance: raised by a blow that bites, and by one that does not. rest: where it is in view between two blows; blow: the
    way it goes; reach, in metres; delay, pause, stop: the seconds before it lands, before the next one, and that it stays there."""
    swing, at = "strike3d.Swing.swing", {**AT_REST, **(rest or {})}       # -windup wound up, 1 struck, 0 at rest
    return [
        entity(arm, tag(arm), held(phase), {
            "transform3d.Position": {}, "fps3d.Carried": {"eye": eye, "x": 0, "y": 0, "z": 0},
            "strike3d.Swing": {"action": act, "tool": tool, "range": reach, "swing_action": "swung", "delay": delay,
                               "rest": pause, "stop": stop, "windup": windup, "hit_action": hit,
                               "glance_action": glance, "miss_action": "missed"}}),
        entity(name, tag(name), held(phase), {
            "model3d.Model": {"model": model, "scale": scale}, "model3d.InView": {**at, "fov": fov},
            "tween2d.Settle": {"field": "model3d.InView.fov", "toward": fov, "rate": 0.16}}),
        *[entity(f"{name}_{field}", bind(swing, f"model3d.InView.{field}", arm, name, low=-windup, out_low=wound, out_high=struck))
          for field, wound, struck in blow],
        entity(f"{name}_dip", bind("fps3d.Eye.step_dip", "model3d.InView.z", eye, name, out_low=at["z"], out_high=round(at["z"] - 0.04, 3))),
        # A blow that lands sends the hand back for an instant.
        entity(f"{name}_kicks", on(hit, name, "model3d.InView.fov", fov + 2)),
    ]


def edges(tool, phase, powers):
    """What a tool is good at: {material: power}, None for any material; 0 only glances off."""
    return [entity(None, tag(tool), {"strike3d.Edge": {**({"material": kind} if kind else {}), "power": power}}, held(phase))
            for kind, power in powers.items()]


def wear(tools, broken="tool_broke"):
    """Each tool wears as it is used, and breaks: another is made, or taken in the stores. tools: {tool: (the action that wears it, how
    many before it breaks, the phases it is held in)}."""
    return [entity(f"wear_{tool}", tag(f"wear_{tool}"), {"phase.ActiveIn": {"phases": list(phases)}, "reserve.Wear": {
        "kind": tool, "action": action, "uses": uses, "broken_action": broken}}) for tool, (action, uses, phases) in tools.items()]


# ------------------------------------------------------------------------------- one thing at a time
class Holding:
    """eye, body, carrier: the tags of the camera, of who walks and of what is carried (stocks.Stocks)."""

    def __init__(self, eye="eye", body="walker", carrier="carried"):
        self.eye, self.body, self.carrier = eye, body, carrier

    def choosing(self, has, uses="uses", empty="empty", following="next_tool", previous="previous_tool", also=None):
        """The wheel goes through all that one has and nothing else, in this order; what is used up, or breaks, gives way to the
        next thing, or leaves the hands empty. has: {thing: the flag that says there is one}; also: {thing: other phases it is
        held in}. uses is the action of the button that uses what is held."""
        made = [entity("wheel", tag("wheel"), {"phase.Wheel": {"next": following, "previous": previous, "from": [empty], "rest": empty}})]
        for order, (name, flag) in enumerate(has.items()):
            made += [
                entity(f"slot_{name}", tag(f"slot_{name}"), {"phase.Choice": {
                    "phase": name, "order": order, **({"also": also[name]} if name in (also or {}) else {})}}, while_on(flag)),
                entity(f"holds_{name}", tag(f"holds_{name}"), {"toggle.Toggle": {}},
                       bind("phase.Choice.chosen", ON, f"slot_{name}", copy=True)),
                entity(None, press(uses, f"uses_{name}"), {"phase.ActiveIn": {"phases": [name]}}),
            ]
        return made

    def carries(self, kinds):
        """carries_<kind>, while there is any of it on oneself."""
        return [one for kind in kinds for one in told_by(f"carries_{kind}", kind, AMOUNT)]

    def takes(self, tools, hands, when=None):
        """A key for each tool that one has: take_<tool>, from any of these phases of the hands."""
        return [entity(f"take_{tool}", goes(f"take_{tool}", hands, tool), while_on((when or {}).get(tool, f"has_{tool}"))) for tool in tools]

    # ---------------------------------------------------------------------------------- thrown
    def leaves(self, places):
        """Where each thing that is thrown leaves the hand: {prefab: (x, y, z) from the eye}."""
        return [entity(f"leaves_{name}", tag(f"leaves_{name}"), {"transform3d.Position": {}, "fps3d.Carried": {"eye": self.eye, **dict(zip("xyz", at))}})
                for name, at in places.items()]

    def flies(self, name, away, turns=1):
        """It leaves the hand (leaves), turns over so many times, and falls so far ahead."""
        return {"interact3d.PutDown": {"from": self.body, "distance": round(away, 2), "spread": 16, "fall": 3, "above": 0.02, "lean": 1, "leaves": f"leaves_{name}",
                                       "seconds": 0.42, "arc": 0.16, "turns": turns, "down_action": "dropped"}}

    def dropped(self, name, kind, model, scale, radius, taken, away=1.4, turns=1, prompt="do.pick_up"):
        """The prefab of what lies there once thrown. It holds what was thrown, however many; one takes of it what one can still
        carry (taken: stocks.Stocks.taken)."""
        return {"schema_version": 1, "name": name, "components": {
            "transform3d.Position": {}, "transform3d.Rotation": {}, **self.flies(name, away, turns),
            "model3d.Model": {"model": model, "scale": scale}, "collision3d.Sphere": {"radius": radius},
            "interact3d.Usable": {"prompt": prompt, "action": f"got_{kind}", "vanish": True, "needs_each": True, **taken}}, "parts": []}

    def drops(self, kinds, piles=(), one="drop_one", everything="drop_all", done="throws"):
        """What is in hand is thrown, one of it or all of it at once: a prefab dropped_<kind>, or heap_<kind> for many when it is in piles."""
        return [entity(f"drops_{kind}", {"reserve.Drop": {
            "kind": kind, "action": one, "all_action": everything, "prefab": f"dropped_{kind}", "carrier": self.carrier,
            "field": "interact3d.Usable.value", **({"pile": f"heap_{kind}"} if kind in piles else {}),
            "done_action": done}}, {"phase.ActiveIn": {"phases": [kind]}}) for kind in kinds]


def pressed_or_held(name, action, short, long, seconds=0.45, *when):
    """One key, two things: let go at once (short), or held so long (long)."""
    return entity(name, {"gesture.Charge": {"action": action, "full": seconds, "min": 1, "short_action": short, "released": long}}, *when)
