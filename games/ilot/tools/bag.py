"""The bag of games/ilot: what is carried, seen in slots, on the paper of the notebook. Eaten and drunk from there,
taken in hand, put down and picked up again.

The stocks of the story stay the only count (docs/adr/0027): `furnish` lays them out in the slots, and adds those the
story has not: the cooked fish, taken off the spit, and one of each tool. What eating and drinking do is still said in
needs.py: using a thing here raises the action that is raised there.

What to plug:
    make_game.py    BINDINGS | bag.BINDINGS; the phase "bag" after the others (bag.PHASES) and the grid "bag"; in models(),
                    what a hand holds (model3d.Held); bag.furnish(...) around the entities of the scene, + bag.everything(hud.hud);
                    bag.furnish_prefabs(...) around the prefabs, + bag.prefabs(hud.hud), which hud.finish must read too
    hud.py          bag.words(language) with its texts, bag.GAINS with its gains"""

import copy
import os
import sys

from kit import add, bind, entity, on, press, tag, watch, while_on
from pieces import AMOUNT, VALUE, number, store

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tools"))
from gamekit import icons  # noqa: E402
from gamekit.bag import Bag, Thing  # noqa: E402
from gamekit.moves import Move, lowered, moves, relays  # noqa: E402

BAG = "bag"
ON = "toggle.Toggle.on"
COLUMNS, ROWS = 6, 4
PHASES = ["empty", "axe", "rod", "line_out", "plan", "boat", "mallet", BAG]  # those of make_game.py, and one more

WOODEN, DARK, PALE, IRON = 0x9A6236, 0x6B4024, 0xC98F58, 0x5C666E
icons.ICONS["mallet"] = icons.line([(30, 92), (56, 40)], 10, WOODEN) + [
    ([(28, 24), (76, 6), (90, 42), (42, 60)], 0x8A5630), ([(28, 24), (76, 6), (80, 17), (32, 35)], PALE),
    ([(76, 6), (90, 42), (79, 46), (65, 10)], DARK)]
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


class Kept:
    """One kind of thing. picture; its name in both languages; stack: how many a slot holds; use: (words, action) or None;
    ground: (model, scale, height of its middle, its turn) when it can be put down; hand: (model, scale) as it is picked up;
    made: for what the story does not count, the action that gives the only one there is."""

    def __init__(self, picture, name, stack=20, use=None, ground=None, hand=None, made=None):
        self.picture, self.name, self.stack, self.use, self.ground, self.hand, self.made = picture, name, stack, use, ground, hand, made


FLAT = {"pitch": 90}  # a fish lies on its side
KEPT = {
    "wood": Kept("wood", ("Bois", "Wood"), ground=("buches_b", 1.0, 0, {}), hand=("buches_b", 0.45)),
    "stone": Kept("stone", ("Pierre", "Stone"), ground=("caillou_a", 1.7, 0, {}), hand=("caillou_a", 1.0)),
    "leaf": Kept("leaf", ("Feuilles", "Leaves"), ground=("fibres_a", 0.8, 0, {}), hand=("fibres_a", 0.4)),
    "plank": Kept("plank", ("Planche", "Plank"), ground=("barque_epave_planche", 0.7, 0, {}), hand=("barque_epave_planche", 0.25)),
    "rope": Kept("rope", ("Corde", "Rope"), stack=10, ground=("debris_d", 1.0, 0, {}), hand=("debris_d", 0.4)),
    "canvas": Kept("canvas", ("Toile", "Sailcloth"), stack=10, ground=("toile", 0.45, 0, {}), hand=("toile", 0.18)),
    "fish": Kept("fish", ("Poisson cru", "Raw fish"), stack=5, ground=("dorade_broche_crue", 1.0, 0.06, FLAT), hand=("dorade_broche_crue", 0.62)),
    "cooked_fish": Kept("grilled_fish", ("Poisson cuit", "Cooked fish"), stack=5, use=("bag.eat", "eats"),
                        ground=("dorade_broche_doree", 1.0, 0.06, FLAT), hand=("dorade_broche_doree", 0.62)),
    "dried": Kept("dried", ("Poisson séché", "Dried fish"), stack=10, use=("bag.eat", "ate_dried"),
                  ground=("dorade_broche_doree", 0.8, 0.05, FLAT), hand=("dorade_broche_doree", 0.5)),
    "shell": Kept("shell", ("Coquillage", "Shellfish"), stack=10, use=("bag.eat", "eats_shell"),
                  ground=("coquillage_b", 1.4, 0, {}), hand=("coquillage_b", 0.9)),
    "coconut": Kept("coconut", ("Noix de coco", "Coconut"), stack=5, use=("bag.drink", "drank_nut"),
                    ground=("noix_de_coco_a", 1.0, 0, {}), hand=("noix_de_coco_a", 0.5)),
    "water": Kept("water", ("Eau bouillie", "Boiled water"), stack=5, use=("bag.drink", "drank_water"),
                  ground=("gourde", 1.0, 0, {}), hand=("gourde", 0.5)),
    # What one makes or finds once stays with the player: losing it would stop the story.
    "hatchet": Kept("hatchet", ("Hachette", "Hatchet"), 1, ("bag.hold", "bag_takes_axe"), made="axe_made"),
    "mallet": Kept("mallet", ("Maillet", "Mallet"), 1, ("bag.hold", "bag_takes_mallet"), made="mallet_made"),
    "rod": Kept("rod", ("Canne à pêche", "Fishing rod"), 1, ("bag.hold", "bag_takes_rod"), made="rod_made"),
    "gourd": Kept("gourd", ("Gourde", "Gourd"), 1, made="got_gourd"),
    "pot": Kept("pot", ("Marmite", "Cooking pot"), 1, made="got_pot"),
}
HELD = {"bag_takes_axe": "axe", "bag_takes_mallet": "mallet", "bag_takes_rod": "rod"}
ONCE = [kind for kind, one in KEPT.items() if one.made]
SPIT = (1, 2)  # the places of the spit

WORDS = {
    "bag.eat": ("Manger", "Eat"), "bag.drink": ("Boire", "Drink"), "bag.hold": ("Prendre en main", "Take in hand"),
    "do.take_back": ("Reprendre", "Take back"), "do.take_fish": ("Prendre le poisson", "Take the fish"),
    "gain.cooked_fish": ("+{value}  Poisson cuit", "+{value}  Cooked fish"),
    **{f"thing.{kind}": one.name for kind, one in KEPT.items()},
}

# I, or the small button beside Start: Tab and the upper button already go from one tool to the next.
BINDINGS = {**Bag.BINDINGS, "bag": {"key:i": 1, "pad:back": 1}}
GAINS = {"cooked_fish": ("grilled_fish", "gain.cooked_fish")}


# ------------------------------------------------------------------------------------ the gestures
GONE = dict(x=0.3, y=-0.85, z=-0.5)
EATS = {"eats": "cooked_fish", "ate_dried": "dried", "eats_shell": "shell"}
PICKS = {f"takes_back_{kind}": kind for kind, one in KEPT.items() if one.ground} | {
    f"got_{kind}": kind for kind in ("stone", "wood", "shell", "rope", "coconut")} | {f"takes_{one}": "cooked_fish" for one in SPIT}


def _hand(actions):
    """What the hand holds, by the action that says so, and the size of each."""
    return {"holds": {action: KEPT[kind].hand[0] for action, kind in actions.items()},
            "scale": {KEPT[kind].hand[0]: KEPT[kind].hand[1] for kind in actions.values()}}


# The poses are those of games/gestes3d (docs/GESTES.md).
EATEN = Move("hand_eats", "bag_eats", "hand_open_a", [
    (0, dict(GONE, yaw=0, pitch=0, roll=0)), (16, dict(x=0.1, y=-0.14, z=-0.5, pitch=10)),
    (28, dict(x=0.02, y=-0.12, z=-0.36, pitch=26)), (38, dict(x=0.05, y=-0.14, z=-0.46, pitch=12)),
    (50, dict(x=0.02, y=-0.12, z=-0.36, pitch=26)), (60, dict(x=0.06, y=-0.15, z=-0.46, pitch=8)), (80, dict(GONE, pitch=0))],
    socket="palm", held=(0, 52), cues={26: "bites", 48: "bites"}, **_hand(EATS))
DRUNK = Move("hand_drinks", "drank_water", "gourd_in_hand", [
    (0, dict(GONE, yaw=0, pitch=0, roll=0)), (18, dict(x=0.06, y=-0.1, z=-0.5, pitch=26)), (32, dict(x=0.0, y=-0.1, z=-0.42, pitch=74)),
    (44, dict(y=-0.11, pitch=66)), (56, dict(y=-0.08, pitch=88)), (84, dict(GONE, pitch=0))], cues={30: "gulps"})
NUT = Move("hand_nut", "drank_nut", "hand_open_a", [
    (0, dict(GONE, yaw=0, pitch=0, roll=0)), (18, dict(x=0.08, y=-0.14, z=-0.5, pitch=14)), (32, dict(x=0.02, y=-0.11, z=-0.38, pitch=48)),
    (58, dict(y=-0.09, pitch=60)), (84, dict(GONE, pitch=0))], socket="palm", cues={30: "gulps"}, **_hand({"drank_nut": "coconut"}))
PICKED = Move("hand_picks", "bag_picks", "hand_open_a", [
    (0, dict(GONE, yaw=0, pitch=-20, roll=0)), (12, dict(x=0.1, y=-0.31, z=-0.8, pitch=-34)),
    (28, dict(x=0.1, y=-0.13, z=-0.54, pitch=12)), (36, dict(x=0.11, y=-0.14, z=-0.52)), (54, dict(GONE, pitch=20))],
    socket="palm", held=(13, 54), **_hand(PICKS))
MOVES = [EATEN, DRUNK, NUT, PICKED]
# How high each tool is held, to lower it while the other hand is seen.
TOOLS = [(f"{tool}_y", f"bind.Bind.{end}") for tool in ("axe", "mallet") for end in ("out_low", "out_high")] + [
    ("rod_hand_lifts", f"bind.Bind.{end}") for end in ("out_low", "out_high")]
# (what the shell and the cooked fish are heard with is already said where they are eaten)
SOUNDS = (("bites", "eat_1", 3), ("gulps", "drink_1", 2), ("bag_gathered", "take_leaf_1", 3), ("bag_dropped", "put_wood_1", 3))


def gestures():
    return moves(MOVES) + lowered(TOOLS, MOVES) + relays(list(EATS), "bag_eats") + relays(list(PICKS), "bag_picks") + [
        entity(f"heard_{action}", {"sound.Sound": {"sound": sound, "action": action, "variants": many, "pitch_spread": 0.05}})
        for action, sound, many in SOUNDS]


# ----------------------------------------------------------------------------------------- the bag
def bag(hud):
    hud.things.extend(one.picture for one in KEPT.values() if one.picture not in hud.things)
    return Bag(hud, {kind: Thing(one.picture, f"thing.{kind}", stack=one.stack, use=(*one.use, 0 if one.made else 1) if one.use else None,
                                 drop=f"ground_{kind}" if one.ground else None) for kind, one in KEPT.items()},
               columns=COLUMNS, rows=ROWS, tag=BAG, limited=False, paper=True)


def lays_out(kind):
    return {"inventory.Stock": {"container": BAG, "kind": kind, "max_stack": KEPT[kind].stack, "prefab": f"{BAG}_{kind}"}}


def opening():
    """The hands let go of the tool while the bag is open, and take it again; or the one chosen there."""
    return [
        entity(None, watch(BAG, ON, "bag_opens", 1, 1, once=False)), entity(None, watch(BAG, ON, "bag_closes", 0, 0, once=False)),
        number("bag_hands"),
        entity(None, on("bag_opens", "bag_hands", VALUE, 0, **{"from": "hands", "from_field": "phase.Phase.current"})),
        entity(None, press("bag_opens", "bag_is_open", 1)),
        entity(None, on("bag_is_open", "hands", "phase.Phase.current", PHASES.index(BAG))),
        *[entity(None, on(action, "bag_hands", VALUE, PHASES.index(tool))) for action, tool in HELD.items()],
        entity(None, on("bag_closes", "hands", "phase.Phase.current", 0, **{"from": "bag_hands", "from_field": VALUE})),
        # Escape closes it, and is heard as a pause by what puts the screen away (hud.away): the screen comes back.
        entity(None, on("bag_closes", "hud_away", ON, 0), while_on("held_still", True)),
        # What is used is seen: the bag closes. So it does when the story speaks.
        *[entity(None, on(action, BAG, ON, 0)) for action in ("bag_used", "hold_still")],
    ]


def everything(hud):
    page = bag(hud).screen()
    for one in page:
        if one["name"] == BAG:  # not while someone speaks, nor at the oars
            one["components"].update(while_on("held_still", True, "rowing", True))
    return [
        *page, *opening(), *gestures(),
        entity(f"{BAG}_owner", tag(f"{BAG}_owner"), {"transform2d.Position": {}, "inventory.Gatherer": {
            "container": BAG, "radius": 0, "gathered_action": "bag_gathered", "full_action": "lacking"}}),
        entity("cooked_fish", store("cooked_fish")["components"], lays_out("cooked_fish")),
        # (kept_...: the models in the hands already answer to mallet and rod)
        *[entity(f"kept_{kind}", tag(f"kept_{kind}"), {"reserve.Reserve": {"kind": kind, "amount": 0, "max": 1}}, lays_out(kind))
          for kind in ONCE],
        *[entity(None, on(KEPT[kind].made, f"kept_{kind}", AMOUNT, 1)) for kind in ONCE],
        entity(None, watch("water", AMOUNT, "got_gourd", 1)),  # nothing gives the gourd in the story: the first water kept does
        # Said as for the rest of what is eaten in needs.py.
        *hud.news("gain.ate", "eats", size=27, seconds=1.4, at=(0.5, 0.36), colour=(236, 232, 222)),
        entity(None, on("eats", "help_consume", "bind.ShownWhen.max", -1)),
        *[entity(None, add(f"takes_{one}", "cooked_fish", AMOUNT, 1)) for one in SPIT],
        # Taken, it leaves the spit free, as when it was eaten there.
        *[entity(None, press(f"takes_{one}", f"eats_{one}")) for one in SPIT],
    ]


def furnish(entities):
    """The story's own entities, laid out in the bag, with what waits while it is open."""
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
        if name in KEPT and "reserve.Reserve" in parts:
            parts = {**parts, **lays_out(name)}
        elif name == "walker":
            parts = {**parts, **while_on("held_still", True, BAG, True)}
        elif name == "camera":  # nothing is aimed at behind the page
            parts = {**parts, **while_on(BAG, True)}
        elif name == "subtitle":  # nor does the name of the age cross it
            parts = {**parts, "toggle.ShownBy": {"toggle": BAG, "inverse": True}}
        elif name in {tool for tool, _ in TOOLS}:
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


def prefabs(hud):
    """What lies in the slots, and what lies on the ground once dropped, until it is taken back."""
    made = [{"schema_version": 1, "name": name, "components": parts} for name, parts in bag(hud).prefabs().items()]
    for kind, one in KEPT.items():
        if one.ground:
            model, scale, height, turn = one.ground
            made.append({"schema_version": 1, "name": f"ground_{kind}", "components": {
                "transform3d.Position": {}, "transform3d.Rotation": dict(turn), "transform2d.Position": {},
                "interact3d.PutDown": {"from": "eye", "distance": 2, "spread": 32, "fall": 6, "above": height},
                "model3d.Model": {"model": model, "scale": scale}, "collision3d.Sphere": {"radius": 0.45},
                "interact3d.Usable": {"prompt": "do.take_back", "action": f"takes_back_{kind}", "field": "inventory.Item.wanted", "value": 1},
                "inventory.Item": {"kind": kind, "max_stack": KEPT[kind].stack},
                **bind("interact3d.Usable.aimed", "model3d.Model.scale", out_low=scale, out_high=round(scale * 1.12, 3))}})
    return made


def words(language):
    return {**Bag.WORDS[language], **{key: said[("fr", "en").index(language)] for key, said in WORDS.items()}}
