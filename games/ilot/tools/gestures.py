"""What the hands do with what is eaten, drunk and picked up in games/ilot, and the fish taken off the spit to be eaten when
one likes. The moves are those of tools/gamekit/moves.py; what eating and drinking give back is said in needs.py.

What to plug, in make_game.py: gestures.furnish(...) around the entities of the scene, + gestures.everything();
gestures.furnish_prefabs(...) around the prefabs."""

import copy
import os
import sys

from hands import PAGES
from kit import add, entity, on, press, tag
from pieces import AMOUNT, store

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tools"))
from gamekit import icons  # noqa: E402
from gamekit.moves import Move, lowered, moves, relays  # noqa: E402

WOODEN, DARK, PALE, IRON = 0x9A6236, 0x6B4024, 0xC98F58, 0x5C666E
icons.ICONS["mallet"] = icons.line([(30, 92), (56, 40)], 10, WOODEN) + [
    ([(28, 24), (76, 6), (90, 42), (42, 60)], 0x8A5630), ([(28, 24), (76, 6), (80, 17), (32, 35)], PALE),
    ([(76, 6), (90, 42), (79, 46), (65, 10)], DARK)]
icons.ICONS["pickaxe"] = icons.line([(30, 92), (58, 34)], 10, WOODEN) + icons.line(
    [(10, 46), (30, 24), (58, 16), (80, 26), (92, 48)], 9, IRON) + icons.line([(48, 40), (66, 22)], 12, DARK)
icons.ICONS["rod"] = icons.line([(12, 90), (44, 48), (84, 8)], 6, WOODEN) + icons.line([(12, 90), (28, 69)], 10, DARK) + \
    icons.line([(84, 8), (86, 62)], 2.4, 0x4A5560) + icons.line([(86, 62), (86, 74), (78, 80), (72, 73)], 4, IRON)
icons.ICONS["gourd"] = [
    (icons.round_shape(46, 66, 28, 26, corners=11), 0xC98A3E), (icons.round_shape(50, 32, 15, 16, corners=9), 0xD79C50),
    ([(20, 60), (30, 44), (46, 42), (40, 88), (26, 82)], 0xE3B06A), ([(66, 46), (74, 66), (64, 86), (52, 91), (58, 60)], 0xA66A2C),
    ([(43, 6), (57, 6), (58, 20), (42, 20)], DARK)] + icons.line([(35, 45), (62, 45)], 5, 0x7A4A24)
icons.ICONS["pot"] = [
    ([(12, 36), (88, 36), (82, 76), (66, 92), (34, 92), (18, 76)], 0x4A535B), ([(12, 36), (36, 36), (34, 92), (18, 76)], 0x6C7780),
    ([(70, 36), (88, 36), (82, 76), (66, 92), (62, 92)], 0x343B42), (icons.round_shape(50, 36, 40, 10, corners=16), 0x7D8992),
    (icons.round_shape(50, 37, 33, 7, corners=16), 0x23292E)] + icons.line([(12, 34), (26, 12), (74, 12), (88, 34)], 4, 0x343B42)

icons.ICONS["stick"] = icons.line([(12, 84), (88, 20)], 9, WOODEN) + icons.line([(48, 54), (52, 28)], 6, WOODEN) + icons.line([(14, 80), (86, 19)], 3, PALE)
icons.ICONS["spit"] = icons.line([(8, 40), (92, 40)], 5, WOODEN) + icons.line([(22, 92), (22, 40), (12, 22)], 6, DARK) + icons.line([(22, 40), (32, 22)], 6, DARK) + \
    icons.line([(78, 92), (78, 40), (68, 22)], 6, DARK) + icons.line([(78, 40), (88, 22)], 6, DARK)


# What the open hand holds of each thing: (model, scale).
HELD = {
    "wood": ("rondin", 0.45), "stick": ("baton", 0.6), "stone": ("caillou_a", 1.0), "leaf": ("fibres_a", 0.4), "plank": ("barque_epave_planche", 0.25),
    "rope": ("corde", 0.5), "fish": ("dorade_broche_crue", 0.62), "cooked_fish": ("dorade_broche_doree", 0.62),
    "dried": ("dorade_broche_doree", 0.5), "shell": ("coquillage_b", 0.9), "coconut": ("noix_de_coco_a", 0.5),
}
SPIT = (1, 2)  # the places of the spit

WORDS = {
    "do.take_fish": ("Prendre le poisson", "Take the fish"), "gain.cooked_fish": ("+{value}  Poisson cuit", "+{value}  Cooked fish"),
}
GAINS = {"cooked_fish": ("grilled_fish", "gain.cooked_fish")}


# ------------------------------------------------------------------------------------ the gestures
GONE = dict(x=-0.3, y=-0.85, z=-0.5)
EATS = {"eats": "cooked_fish", "ate_dried": "dried", "eats_shell": "shell"}
PICKS = {f"got_{kind}": kind for kind in ("stone", "wood", "stick", "leaf", "plank", "shell", "rope", "coconut")} | {f"takes_{one}": "cooked_fish" for one in SPIT}


def _hand(actions):
    """What the hand holds, by the action that says so, and the size of each."""
    return {"holds": {action: HELD[kind][0] for action, kind in actions.items()},
            "scale": {HELD[kind][0]: HELD[kind][1] for kind in actions.values()}}


# The poses are those of games/gestes3d (docs/GESTES.md), mirrored: all of this is done with the left hand, for the right
# one holds the tools.
EATEN = Move("hand_eats", "hand_brings_food", "hand_open_b", [
    (0, dict(GONE, yaw=0, pitch=0, roll=0)), (16, dict(x=-0.1, y=-0.14, z=-0.5, pitch=10)),
    (28, dict(x=-0.02, y=-0.12, z=-0.36, pitch=26)), (38, dict(x=-0.05, y=-0.14, z=-0.46, pitch=12)),
    (50, dict(x=-0.02, y=-0.12, z=-0.36, pitch=26)), (60, dict(x=-0.06, y=-0.15, z=-0.46, pitch=8)), (80, dict(GONE, pitch=0))],
    socket="palm", held=(0, 52), cues={26: "bites", 48: "bites"}, **_hand(EATS))
DRUNK = Move("hand_drinks", "drank_water", "gourde_vue", [
    (0, dict(GONE, yaw=0, pitch=0, roll=0)), (18, dict(x=-0.06, y=-0.1, z=-0.5, pitch=26)), (32, dict(x=0.0, y=-0.1, z=-0.42, pitch=74)),
    (44, dict(y=-0.11, pitch=66)), (56, dict(y=-0.08, pitch=88)), (84, dict(GONE, pitch=0))], cues={30: "gulps"})
NUT = Move("hand_nut", "drank_nut", "hand_open_b", [
    (0, dict(GONE, yaw=0, pitch=0, roll=0)), (18, dict(x=-0.08, y=-0.14, z=-0.5, pitch=14)), (32, dict(x=-0.02, y=-0.11, z=-0.38, pitch=48)),
    (58, dict(y=-0.09, pitch=60)), (84, dict(GONE, pitch=0))], socket="palm", cues={30: "gulps"}, **_hand({"drank_nut": "coconut"}))
PICKED = Move("hand_picks", "hand_picks_up", "hand_open_b", [
    (0, dict(GONE, yaw=0, pitch=-20, roll=0)), (12, dict(x=-0.1, y=-0.31, z=-0.8, pitch=-34)),
    (28, dict(x=-0.1, y=-0.13, z=-0.54, pitch=12)), (36, dict(x=-0.11, y=-0.14, z=-0.52)), (54, dict(GONE, pitch=20))],
    socket="palm", held=(13, 54), **_hand(PICKS))
MOVES = [EATEN, DRUNK, NUT, PICKED]
# The notebook one builds from lies on the left hand too, with what is drawn on it: it goes down with the tools.
NOTEBOOK = ("notebook", *(f"notebook_{place}" for place in PAGES))
# How high each tool is held, to lower it while the other hand is seen.
TOOLS = [(one, "model3d.InView.y") for one in NOTEBOOK] + [
    (f"{tool}_y", f"bind.Bind.{end}") for tool in ("axe", "pickaxe", "mallet") for end in ("out_low", "out_high")] + [
    ("rod_hand_lifts", f"bind.Bind.{end}") for end in ("out_low", "out_high")]
# (what the shell and the cooked fish are heard with is already said where they are eaten)
SOUNDS = (("bites", "eat_1", 3), ("gulps", "drink_1", 2))


def gestures():
    return moves(MOVES) + lowered(TOOLS, MOVES) + relays(list(EATS), "hand_brings_food") + relays(list(PICKS), "hand_picks_up") + [
        entity(f"heard_{action}", {"sound.Sound": {"sound": sound, "action": action, "variants": many, "pitch_spread": 0.05}})
        for action, sound, many in SOUNDS]


def everything(hud):
    return [
        *gestures(), store("cooked_fish"),
        # Said as for the rest of what is eaten in needs.py.
        *hud.news("gain.ate", "eats", size=27, seconds=1.4, at=(0.5, 0.36), colour=(236, 232, 222)),
        entity(None, on("eats", "help_consume", "bind.ShownWhen.max", -1)),
        *[entity(None, add(f"takes_{one}", "cooked_fish", AMOUNT, 1)) for one in SPIT],
        # Taken, it leaves the spit free, as when it was eaten there.
        *[entity(None, press(f"takes_{one}", f"eats_{one}")) for one in SPIT],
    ]


def furnish(entities):
    """The story's own entities: the fish off the spit is kept, and C takes it first."""
    made = []
    for one in entities:
        parts = one.get("components", {})  # (none: a prefab as it is)
        told = parts.get("rules.Press", {})
        if told.get("action") == "eats" and told.get("start") in [f"eats_{place}" for place in SPIT]:
            continue  # taken off the spit, the fish is not eaten yet
        bought = parts.get("reserve.Purchase", {})
        if (bought.get("action"), bought.get("kind")) == ("consume", "dried"):  # C: what is fresh first, then what keeps
            made.append({**one, "components": {**parts, "reserve.Purchase": {
                **bought, "kind": "cooked_fish", "done_action": "eats", "refused_action": "no_cooked"}}})
            parts = {**parts, "reserve.Purchase": {**bought, "action": "no_cooked"}}
        name = one.get("name")
        if name in {tool for tool, _ in TOOLS}:
            parts = {**parts, **tag(name)}
        made.append({**one, "components": parts} if parts else one)
    return made


def furnish_prefabs(prefabs):
    """The spit: what is cooked is taken, to be eaten when one likes."""
    made = copy.deepcopy(prefabs)
    for one in made:
        for part in one.get("parts", ()) if one["name"] == "fire" else ():
            used = part.get("components", {}).get("interact3d.Usable", {})
            if used.get("action", "").startswith("eats_"):
                used.update(prompt="do.take_fish", action=used["action"].replace("eats_", "takes_"))
    return made
