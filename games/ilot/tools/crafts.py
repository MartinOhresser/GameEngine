"""How each tool of games/ilot is made before one's eyes: the steps of tools/gamekit/crafting.py, as data. The recipe chosen in the
notebook closes it, and all goes by itself: the head is knapped out of a stone with another that breaks, then the stick and the rope
join it, and the tool is in the hand. What it takes is taken at the end only; F, a talk or a faint stops it (hands.crafting).

A tool of a later age is one more line of STEPS."""

import os
import sys

from kit import entity, press, rgb, tag
from pieces import drawn

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tools"))
from gamekit.crafting import Crafting, Held, Hands, Hold, Join, Raise, Shape, Tie, pose  # noqa: E402


def there(model, *instead, **more):
    """A thing in a hand: the model, or what takes its place until it is made."""
    name, scale = drawn(model, instead)
    return Held(name, scale, **more)


# Where each tool rests once it is in the hand (hands.py, gestures.py): it takes its place there without a jump.
REST = {
    "axe": pose(0.295, -0.336, -0.695, 10.25, -5, -0.75), "pick": pose(0.295, -0.336, -0.695, 10.25, -5, -0.75),
    "mallet": pose(0.23, -0.287, -0.7, 7.33, -2, -1), "saw": pose(0.38, -0.27, -0.72, 34, -24, 8), "rod": pose(0.27, -0.54, -0.6, 0, -30, 0),
}
PEBBLE = there("caillou_frappe", "caillou_a", 0.75, grip=None)
SHARDS = [drawn(f"caillou_casse_{side}", (instead, 0))[0] for side, instead in (("a", "caillou_b"), ("b", "caillou_c"))]
STICK, ROPE = there("manche", "baton", 0.6), Held("corde", 0.3)


def head(tool, *instead):
    """The states of what is knapped, from the raw stone to the head: those that are drawn, or stones."""
    made = [there(f"{tool}_{i + 1}", model, scale) for i, (model, scale) in enumerate(instead)]
    return made


STEPS = {
    "axe": [
        Shape(head("tete_hachette", ("caillou_a", 1.25), ("caillou_c", 1.2), ("caillou_b", 1.0)), PEBBLE, strikes=5, broken=SHARDS),
        Join(STICK, "hachette_pierre_vue", 0.67), Tie(ROPE), Raise(REST["axe"])],
    "pick": [
        Shape(head("tete_pioche", ("caillou_a", 1.9), ("caillou_c", 1.7), ("caillou_c", 1.5), ("caillou_b", 1.3)), PEBBLE, strikes=5, how_many=2,
              broken=SHARDS),
        Join(STICK, "pioche_vue", 0.67), Tie(ROPE), Raise(REST["pick"])],
    "saw": [
        Shape(head("lame_scie", ("caillou_a", 1.4), ("caillou_c", 1.3), ("caillou_b", 1.1)), PEBBLE, strikes=3, how_many=2, broken=SHARDS),
        Join(STICK), Join(STICK, "scie_vue", 0.67), Tie(ROPE), Raise(REST["saw"])],
    "mallet": [Hold(Held("rondin", 0.33)), Join(STICK, "maillet_vue", 0.67), Tie(ROPE), Raise(REST["mallet"])],
    "rod": [Hold(ROPE), Join(STICK, "canne_peche_vue", 0.72), Tie(ROPE), Raise(REST["rod"])],
}
HANDS = Hands()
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
        "transform3d.Position": {}, "fps3d.Carried": {"eye": "eye", "x": round(at["x"] * wide, 3), "y": round((at["y"] - 0.02) * wide, 3), "z": -at["z"]},
        "particles3d.Emitter": {"action": action, "burst": many, "rate": 0, "lifetime": 0.6, "speed": 1.3, "speed_spread": 0.7, "spread": 95, "gravity": 6,
                                "size": size, "end_size": size * 0.6, "lands": False, "shape": 2, "spin": 500, **rgb(0xC9C4BA), **rgb(0x7D786F, "end_")}})
    made = [one for crafting in MADE.values() for one in crafting.entities()]
    for cue, (sound, variants, volume) in heard.items():
        made += [entity(None, press(f"craft_{tool}_{cue}", f"craft_{cue}")) for tool, crafting in MADE.items() if any(
            action == f"craft_{tool}_{cue}" for _, action in crafting.cues)]
        made.append(entity(f"heard_craft_{cue}", {"sound.Sound": {"sound": sound, "action": f"craft_{cue}", "variants": variants, "volume": volume, "pitch_spread": 0.06}}))
    return made + [chips("craft_chips", "craft_strikes", 9, 0.014), chips("craft_shards", "craft_breaks", 16, 0.02),
                   entity(None, {"camera3d.Shake": {"action": "craft_strikes", "amount": 0.06}}), entity(None, {"camera3d.Shake": {"action": "craft_breaks", "amount": 0.12}})]
