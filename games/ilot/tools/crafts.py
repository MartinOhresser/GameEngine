"""How each tool of games/ilot is made before one's eyes: the steps of tools/gamekit/crafting.py, as data. The recipe chosen in the
notebook closes it, and all goes by itself: the head is knapped out of a stone with another that breaks, set on its haft, then bound with
a rope that is not seen before, and the tool is in the hand. What it takes is taken at the end only; F, a talk or a faint stops it (hands.crafting).

A tool of a later age is one more line of STEPS."""

import os
import sys

from kit import entity, press, rgb, tag

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tools"))
from gamekit.crafting import Crafting, Held, Hands, Hold, InHand, Join, Raise, Shape, Tie, pose  # noqa: E402


# Where each tool rests once it is in the hand (hands.py, gestures.py): it takes its place there without a jump.
REST = {
    "axe": pose(0.295, -0.336, -0.695, 10.25, -5, -0.75), "pick": pose(0.295, -0.336, -0.695, 10.25, -5, -0.75),
    "mallet": pose(0.23, -0.287, -0.7, 7.33, -2, -1), "saw": pose(0.38, -0.27, -0.72, 34, -24, 8), "rod": pose(0.27, -0.54, -0.6, 0, -30, 0),
}
SIZE = 0.67       # that of the tools in the hand: the hands at work are at the same one, and what they hold is at its own
STRIKER = InHand("percuteur_vue", SIZE, "percuteur_casse_vue")
ROPE = Held("corde", 0.5)


def stages(raw, head):
    """What is knapped, from the raw stone to the head of the tool."""
    return [raw, *(Held(f"{head}{state}", 1.0) for state in ("_ebauche", "_a_moitie", ""))]


def joined(tool, meets):
    """The head set on its haft: the tool is bare until the rope is tied. meets: where the left hand brings the head (build it anew
    from the shapes when a model changes: the palm against the side of the haft, the head where the tool has it)."""
    return Join(InHand(f"{tool}_manche", SIZE), tool, SIZE, f"{tool}_nue", meets)


BOULDER = Held("grosse_pierre_a", 1.0)
# How much higher than Hands.struck the blow stops on each stage: it touches the stone there, and goes no further.
DEEP = {"axe": (0.055, 0.015, 0.007, 0.003), "pick": (0.083, 0.071, 0.051, 0.011), "saw": (0.083, 0.067, 0.003, -0.013)}
aside = lambda tool: tuple((0, y) for y in DEEP[tool])
RIGHT = lambda x, y, z, yaw=20: pose(x, y, z, yaw, 78, -90)      # a palm turned to the right, its fingers up
STEPS = {
    "axe": [Shape(stages(Held("caillou_a", 2.0), "tete_hachette"), STRIKER, strikes=5, aside=aside("axe")),
            joined("hachette_pierre_vue", RIGHT(0.02, 0.042, -0.637)), Tie(ROPE), Raise(REST["axe"])],
    "pick": [Shape(stages(BOULDER, "tete_pioche"), STRIKER, strikes=5, how_many=2, aside=aside("pick")),
             joined("pioche_vue", RIGHT(0.03, 0.052, -0.614)), Tie(ROPE, turns=3), Raise(REST["pick"])],
    "saw": [Shape(stages(BOULDER, "lame_scie"), STRIKER, strikes=4, how_many=2, aside=aside("saw")),
            joined("scie_vue", RIGHT(-0.094, -0.234, -0.713, 55)), Tie(ROPE, turns=3), Raise(REST["saw"])],
    "mallet": [Hold(Held("rondin", 0.4)), joined("maillet_vue", RIGHT(0.026, 0.017, -0.605)), Tie(ROPE, turns=4), Raise(REST["mallet"])],
    "rod": [Join(InHand("canne_peche_vue_nue", 0.72), "canne_peche_vue", 0.72, "canne_peche_vue_nue", comes=pose(0.75, -0.5, -0.62, roll=-75)),
            Tie(ROPE, turns=6, at=pose(0.01, -0.13, -0.57, pitch=12)), Raise(REST["rod"])],
}
# (high enough for what is said low in the view to stay under them; the forearm of what strikes comes from low on the right)
HANDS = Hands(left="main_porte_b", scale=SIZE, work=pose(-0.06, -0.11, -0.56, pitch=8), raised=pose(0.03, 0.035, -0.53, pitch=22),
              struck=pose(-0.01, -0.11, -0.57, pitch=-8), made=pose(0.06, -0.25, -0.62, yaw=20), ties=pose(0.0, -0.03, -0.58, pitch=16))
MADE = {tool: Crafting(f"craft_{tool}", f"make_{tool}", steps, HANDS) for tool, steps in STEPS.items()}
STOPS, STOPPED = "making_stops", "making_stopped"      # what gives it up, and what is raised then
FOV = 62     # that of the camera, wider than the one the hands are seen through


def recipe(tool):
    """What the recipe of a tool says of it (gamekit.recipes)."""
    made = MADE[tool]
    return {"ticks": made.ticks, "started": made.started, "stopped": STOPPED, "closes": True}


def everything():
    """The hands at work for each tool, the chips that fly and what is heard."""
    import math

    heard = {"strikes": ("knap_1", 2, 1), "breaks": ("stone_breaks_1", 2, 0.5), "joins": ("put_wood_1", 3, 0.6), "ties": ("braid_1", 2, 0.9)}
    wide = math.tan(math.radians(FOV / 2)) / math.tan(math.radians(HANDS.fov / 2))
    at = HANDS.struck
    chips = lambda name, action, many, size: entity(name, tag(name), {
        "transform3d.Position": {}, "fps3d.Carried": {"eye": "eye", "x": round(at["x"] * wide, 3), "y": round((at["y"] + 0.06) * wide, 3), "z": -at["z"]},
        "particles3d.Emitter": {"action": action, "burst": many, "rate": 0, "lifetime": 0.6, "speed": 1.3, "speed_spread": 0.7, "spread": 95, "gravity": 6,
                                "size": size, "end_size": size * 0.6, "lands": False, "shape": 2, "spin": 500, **rgb(0xC9C4BA), **rgb(0x7D786F, "end_")}})
    made = [one for crafting in MADE.values() for one in crafting.entities()]
    for cue, (sound, variants, volume) in heard.items():
        made += [entity(None, press(f"craft_{tool}_{cue}", f"craft_{cue}")) for tool, crafting in MADE.items() if any(
            action == f"craft_{tool}_{cue}" for _, action in crafting.cues)]
        made.append(entity(f"heard_craft_{cue}", {"sound.Sound": {"sound": sound, "action": f"craft_{cue}", "variants": variants, "volume": volume, "pitch_spread": 0.06}}))
    return made + [chips("craft_chips", "craft_strikes", 9, 0.014), chips("craft_shards", "craft_breaks", 16, 0.02),
                   entity(None, {"camera3d.Shake": {"action": "craft_strikes", "amount": 0.06}}), entity(None, {"camera3d.Shake": {"action": "craft_breaks", "amount": 0.12}})]
