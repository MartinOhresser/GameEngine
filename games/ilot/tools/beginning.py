"""The long beginning of games/ilot: the shellfish of the rock pools, gathered by hand and eaten by the fire before there is
a rod; and, on the third day, the boat of the wreck, mended in three times, with a hull that shows how far it is.

What the rest of the game reads: the stock `shell`, the action `eats_shell` for each one eaten (by the fire, here), and the
flags shells_found, has_planks, can_mend."""

import make_island as isle
import settle
from kit import add, bind, entity, press, rgb, tag, there_while, watch, while_on, xyz
from pieces import (AMOUNT, VALUE, burst, flag, mark, modelled, number, on_ground, piece, site, spark, spend, usable)

MEAL = 3                            # shellfish, for the first one
POOLS = (3.6, -1.2, -5.2)           # the z of the rock pools, along the shore between the camp and the wreck
SIZES = (1.0, 0.72, 0.88)
WATER = 0.15                        # of a pool, over the sand
IN_POOL = ((0.34, 0.12), (-0.26, 0.3), (-0.2, -0.36), (0.22, -0.3))     # where the shells of one lie, from its middle
ON_SAND = ((11.6, 0.8), (8.4, 3.4), (1.4, 0.7), (-3.2, 3.4),
           (-12.4, 1.1), (-15.2, 2.2), (34.5, 1.4), (39.0, 2.1), (44.0, 1.0), (-22, 1.5), (-30, 1.0))     # z, metres inland
BACK, UNSEEN = 420, 14              # seconds before another one is there, and how far the player has to be, in metres
PLANKS, STAGE = 12, 4               # what the boat takes, and each time


# ---------------------------------------------------------------------------------- the first meal
def pools():
    """Their places, by name (story.places)."""
    return {f"pool_{i + 1}": (isle.coast(z, 2.6), z) for i, z in enumerate(POOLS)}


def shellfish(name, model, scale, offset, lean):
    return {"schema_version": 1, "name": name, "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "terrain3d.OnGround": {"offset": offset, "lean": lean},
        "model3d.Model": {"model": model, "scale": scale}, "collision3d.Sphere": {"radius": 0.3},
        "interact3d.Usable": {"prompt": "do.shell", "action": "got_shell", "vanish": True, "source": "shell", "field": AMOUNT},
        **bind("interact3d.Usable.aimed", "model3d.Model.scale", out_low=scale, out_high=round(scale * 1.25, 3))}, "parts": []}


def lies(name, prefab, at, yaw):
    """A place where one lies, and where another will."""
    return entity(name, on_ground(at), {
        "transform3d.Rotation": {"yaw": yaw}, "build3d.Covered": {"margin": 0.4}, "renew.Spot": {
            "prefab": prefab, "after": BACK, "source": "walker", "away": UNSEEN, "barred": "build3d.Covered.over"}})


def shore(at):
    """Every shell that is seen is one to take: no other lies on the island (make_game.nature)."""
    made = []
    for i, name in enumerate(pools()):
        x, z = at[name]
        made += [
            entity(name, on_ground((x, z)), {
                "transform3d.Rotation": {"yaw": 70 * i}, "model3d.Model": {"model": f"flaque_{'abc'[i % 3]}", "scale": SIZES[i]},
                "scatter3d.Clearing": {"radius": 1.9}}),
            entity(f"{name}_water", on_ground((x, z), WATER * SIZES[i]), {"model3d.Model": {"model": "flaque_eau", "scale": SIZES[i], "opacity": 0.32}}),
            mark(name, (x, z), 1.3, there_while("step_shells", False, "shells_found", True)),
            *[lies(f"shell_{4 * i + j + 1}", "shell_in_pool", (x + right * SIZES[i], z + along * SIZES[i]), 97 * (i + 2 * j))
              for j, (right, along) in enumerate(IN_POOL)],
        ]
    return made + [lies(f"shell_ashore_{i + 1}", "shell_ashore", (isle.coast(z, inland), z), 75 * i)
                   for i, (z, inland) in enumerate(ON_SAND)]


def meal(fire):
    """Three of them, opened with a stone by the fire, and eaten there."""
    eating = ("step_shells", False, "shells_found")
    return [
        entity(None, watch("shell", AMOUNT, "enough_shells", MEAL), while_on("step_shells")), flag("shells_found", "enough_shells"),
        usable("eat_shell", "opens_shell", fire, while_on(*eating)), entity(None, spend("opens_shell", "shell", 1, "eats_shell")),
        mark("fire_shells", fire, 1.7, there_while(*eating)), number("eaten_shells"),
        entity(None, add("eats_shell", "eaten_shells", VALUE, 1), while_on("step_shells")),
        entity(None, watch("eaten_shells", VALUE, "shells_eaten", MEAL)), entity(None, press("shells_eaten", "done_shells", 50)),
        entity(None, press("eats_shell", "first_shell", 20)),
        # The pot does not go on a fire one eats by (water.boiling).
        entity(None, press("enough_shells", "fire_wanted")), entity(None, press("shells_eaten", "fire_free")),
        burst("shell_chips", fire, 0.7, "eats_shell", 14, lifetime=0.6, speed=2.2, speed_spread=1, spread=110, gravity=9,
              size=0.03, end_size=0.015, **rgb(0xF6E3D4), **rgb(0xD9A78E, "end_")),
        *[entity(None, {"sound.Sound": {"sound": sound, "variants": many, "action": action, "pitch_spread": 0.05}})
          for sound, many, action in (("take_shell_1", 3, "got_shell"), ("knap_1", 2, "eats_shell"), ("eat_1", 3, "shell_eaten"))],
        entity(None, press("eats_shell", "shell_eaten", 16)),
    ]


# ------------------------------------------------------------------------------------------ the boat
def boat():
    """The boat of the wreck, stove in, that lies there from the first day; planked again in three times when its step comes:
    its bottom, its sides, its benches. Once it is mended its site is empty, and the one that floats (sea.boat) is there
    instead."""
    made = site("wreck_boat", (2.0, 4.4), 1.4, 4, [{"plank": STAGE}, {"plank": STAGE}, {"plank": STAGE, "rope": 1}], [
        modelled("stove_in", "barque_a", 0, 0, (0, -0.1, 0), {"roll": 20, "pitch": -4}),
        modelled("bottom", "barque_tiers_2", 1, 1, (0, -0.08, 0), {"roll": 14, "pitch": -2}),
        modelled("planked", "barque_b", 2, 2, (0, -0.05, 0), {"roll": 6}),
        piece("hull", 0, 2, (0, 0.4, 0), **{"collision3d.Box": {"width": 1.4, "height": 0.9, "depth": 3.8},
                                            "collision3d.Solid": {}}),
    ], "boat_built")
    made["components"] |= tag("wreck_boat") | while_on("step_boat")
    return made


def board():
    """A plank of the wreck, still sound: the hatchet frees it. It is pointed at while the boat asks for it."""
    return {"schema_version": 1, "name": "board", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "terrain3d.OnGround": {"offset": 0.3},
        "model3d.Model": {"model": "barque_epave_planche", "scale": 1.2},
        "collision3d.Box": {"width": 2.3, "height": 0.7, "depth": 0.36},
        "collision3d.Solid": {},
        "strike3d.Sturdy": {"material": "wood", "strength": 5, "vanish": True, "hit_action": "chop",
                            "broken_action": "board_off"},
        "strike3d.Yield": {"source": "plank", "field": AMOUNT, "amount": 2}}, "parts": [
            entity("mark_board", {"transform3d.Position": {}, "transform3d.Attach": {**xyz(0, 1.2, 0), "around": False}},
                   spark(), there_while("step_boat"))]}


def boards(wreck):
    spots = [(*settle.by_the_wreck(wreck, along, out), yaw) for along, out, yaw in (
        (-6.3, 5.2, 20), (-3.6, 5.9, 70), (-0.9, 4.5, -15), (1.8, 5.4, 110), (4.4, 4.8, 35), (6.8, 3.6, 80))]
    return [{"name": f"board_{i + 1}", "prefab": "board", "components": {
        "transform3d.Position": xyz(at[0], 0, at[1]), "transform3d.Rotation": {"yaw": at[2] + 90, "pitch": 14}}}
        for i, at in enumerate(spots)]


def wreck_boat(at):
    """How many planks came off the wreck, whenever they did; the boat calls as soon as there are enough for a third of it."""
    stage = "build3d.Site.stage"
    return [
        {"name": "wreck_boat", "prefab": "wreck_boat", "components": {
            "transform3d.Position": xyz(at[0], 0.0, at[1]), "transform3d.Rotation": {"yaw": 90}}},
        number("boat_planks"), entity(None, add("board_off", "boat_planks", VALUE, 2)),
        flag("has_planks", "planks_ready"), entity(None, watch("boat_planks", VALUE, "planks_ready", PLANKS)),
        flag("can_mend", "enough_to_mend", "short_of_planks"),
        entity(None, watch("plank", AMOUNT, "enough_to_mend", STAGE, once=False)),
        entity(None, watch("plank", AMOUNT, "short_of_planks", -1, STAGE - 0.5, once=False)),
        mark("boat", at, 2.0, there_while("step_boat", False, "can_mend")),
        *[entity(None, watch("wreck_boat", stage, f"hull_{done}", done)) for done in (1, 2)],
    ]


# What words_home.py does not say yet: hud.MEANWHILE.
WORDS = {
    "do.eat_shell": ("Ouvrir un coquillage et le manger", "Open a shellfish and eat it"),
    "goal.shells.eat": ("Mangés près du feu : {value} / 3", "Eaten by the fire: {value} / 3"),
    "goal.boat.mend": ("Réparer la coque : {value} / 3", "Mend the hull: {value} / 3"),
    "say.shells": ("De quoi tenir jusqu'à midi", "Enough to last until noon"),
    "say.hull_1": ("Le fond est refait. Au tour des flancs.", "The bottom is whole. Now for the sides."),
    "say.hull_2": ("Plus un trou. Restent les bancs et l'amarre.", "Not a hole left. Now the benches and the rope."),
}
GOALS = {
    "shells": [("shell", "shell", AMOUNT, MEAL), ("eat", "eaten_shells", VALUE, MEAL)],
    "boat": [("plank", "boat_planks", VALUE, PLANKS), ("rope", "rope", AMOUNT, 1), ("mend", "wreck_boat", "build3d.Site.stage", 3)],
}


def screen(hud):
    """What just happened, said for a moment."""
    return [*hud.news("say.shells", "shells_eaten"), *[one for done in (1, 2) for one in hud.news(
        f"say.hull_{done}", f"hull_{done}", size=30, seconds=2.8, colour=(236, 232, 222))]]


def prefabs():
    return [board(), boat(), shellfish("shell_in_pool", "coquillage_b", 1.5, 0.05, 0), shellfish("shell_ashore", "coquillage_a", 1.3, 0.0, 1)]


def everything(at):
    return [*shore(at), *meal(at["fire"]), *boards(at["wreck"]), *wreck_boat(at["boat"])]
