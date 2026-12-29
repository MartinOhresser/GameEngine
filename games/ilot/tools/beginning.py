"""The long beginning of games/ilot: the shellfish of the beach, gathered by hand and eaten by the fire before there is
a rod; and the boat of the wreck, a recipe of the notebook (book.py) that is mended where it lies, in three times, with a
hull that shows how far it is.

What the rest of the game reads: the stock `shell`, the action `eats_shell` for each one eaten (by the fire, here), and the
flag has_planks."""

import make_island as isle
import settle
from kit import add, bind, entity, press, rgb, tag, there_while, watch, while_on, xyz
from pieces import (AMOUNT, VALUE, burst, flag, modelled, number, on_ground, piece, site, spend, taken, usable)

MEAL = 3                            # shellfish, for the first one
HANDFULS = (3.6, -1.2, -5.2)        # the z of where the sea left several, along the shore between the camp and the wreck
IN_ONE = ((0.7, 0.35), (-0.55, 0.95), (-0.4, -0.8), (0.5, -1.25))       # where the shells of one lie, from its middle
ON_SAND = ((11.6, 0.8), (8.4, 3.4), (1.4, 0.7), (-3.2, 3.4),
           (-12.4, 1.1), (-15.2, 2.2), (34.5, 1.4), (39.0, 2.1), (44.0, 1.0), (-22, 1.5), (-30, 1.0))     # z, metres inland
BACK, UNSEEN = 420, 14              # seconds before another one is there, and how far the player has to be, in metres
PLANKS, STAGE = 12, 4               # what the boat takes, and each time
BOAT = {"plank": PLANKS, "rope": 1}


# ---------------------------------------------------------------------------------- the first meal
def pools():
    """The places of the handfuls, by name (story.places)."""
    return {f"pool_{i + 1}": (isle.coast(z, 2.6), z) for i, z in enumerate(HANDFULS)}


def shellfish(name, model, scale, offset, lean):
    return {"schema_version": 1, "name": name, "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "terrain3d.OnGround": {"offset": offset, "lean": lean},
        "model3d.Model": {"model": model, "scale": scale}, "collision3d.Sphere": {"radius": 0.3},
        "interact3d.Usable": {"prompt": "do.shell", "action": "got_shell", "vanish": True, **taken("shell")},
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
        (x, z), turn = at[name], (1, -1, 0.8)[i]
        made += [
            entity(name, on_ground((x, z)), {"scatter3d.Clearing": {"radius": 1.9}}),
            *[lies(f"shell_{4 * i + j + 1}", "shell_in_pool", (x + turn * right, z + turn * along), 97 * (i + 2 * j))
              for j, (right, along) in enumerate(IN_ONE)],
        ]
    return made + [lies(f"shell_ashore_{i + 1}", "shell_ashore", (isle.coast(z, inland), z), 75 * i)
                   for i, (z, inland) in enumerate(ON_SAND)]


def meal(fire):
    """A shellfish, opened with a stone by this fire, and eaten there."""
    return [
        # (lower than all else that a fire is for: whoever carries some may still cook and boil)
        usable("eat_shell", "opens_shell", fire, while_on("fire_lit", False, "carries_shell"), radius=0.5, height=0.25),
        entity(None, spend("opens_shell", "shell", 1, "shell_opened")), entity(None, press("shell_opened", "eats_shell")),
        burst("shell_chips", fire, 0.7, "shell_opened", 14, lifetime=0.6, speed=2.2, speed_spread=1, spread=110, gravity=9,
              size=0.03, end_size=0.015, **rgb(0xF6E3D4), **rgb(0xD9A78E, "end_")),
    ]


def first_meal():
    """Three of them, whichever fire they are eaten by."""
    return [
        number("eaten_shells"), entity(None, add("eats_shell", "eaten_shells", VALUE, 1)),
        entity(None, watch("eaten_shells", VALUE, "shells_eaten", MEAL)),
        entity(None, watch("eaten_shells", VALUE, "shells_done", MEAL), while_on("step_shells")), entity(None, press("shells_done", "done_shells", 50)),
        entity(None, press("eats_shell", "first_shell", 20)),
        *[entity(None, {"sound.Sound": {"sound": sound, "variants": many, "action": action, "pitch_spread": 0.05}})
          for sound, many, action in (("take_shell_1", 3, "got_shell"), ("knap_1", 2, "eats_shell"), ("eat_1", 3, "shell_eaten"))],
        entity(None, press("eats_shell", "shell_eaten", 16)),
    ]


# ------------------------------------------------------------------------------------------ the boat
def boat():
    """The boat of the wreck, stove in, that lies there from the first day; planked again in three times once the notebook
    has it begun (boat_sited): its bottom, its sides, its benches. Until then a blow only says how it is. Mended, its site
    is empty, and the one that floats (sea.boat) is there instead."""
    made = site("wreck_boat", (2.0, 4.4), 1.4, 4, [{"plank": STAGE}, {"plank": STAGE}, {"plank": STAGE, "rope": 1}], [
        modelled("stove_in", "barque_a", 0, 0, (0, -0.1, 0), {"roll": 20, "pitch": -4}),
        modelled("bottom", "barque_tiers_2", 1, 1, (0, -0.08, 0), {"roll": 14, "pitch": -2}),
        modelled("planked", "barque_b", 2, 2, (0, -0.05, 0), {"roll": 6}),
        piece("hull", 0, 2, (0, 0.4, 0), **{"collision3d.Box": {"width": 1.4, "height": 0.9, "depth": 3.8},
                                            "collision3d.Solid": {}}),
        entity("holed", {"transform3d.Position": {}, "transform3d.Attach": xyz(0, 0.4, 0),
                         "collision3d.Box": {"width": 1.6, "height": 1.1, "depth": 4.0}, "collision3d.Sensor": {},
                         "strike3d.Sturdy": {"material": "frame", "strength": 0, "hit_action": "hull_is_holed"}}, there_while("boat_sited", True)),
    ], "boat_built")
    made["components"] |= tag("wreck_boat") | while_on("boat_sited")
    return made


BY_TWO = 2                          # planks in each of them


def board():
    """Planks of the wreck the sea has thrown up, still sound."""
    return {"schema_version": 1, "name": "board", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "terrain3d.OnGround": {"offset": 0.3},
        "model3d.Model": {"model": "barque_epave_planche", "scale": 1.2},
        "collision3d.Box": {"width": 2.3, "height": 0.9, "depth": 0.7}, "build3d.Footprint": {"width": 2.2, "depth": 0.5},
        "interact3d.Usable": {"prompt": "do.planks", "action": "board_off", "vanish": True, **taken("plank", BY_TWO)},
        **bind("interact3d.Usable.aimed", "model3d.Model.scale", out_low=1.2, out_high=1.3)}, "parts": []}


def boards(wreck):
    spots = [(*settle.by_the_wreck(wreck, along, out), yaw) for along, out, yaw in (
        (-6.3, 5.2, 20), (-3.6, 5.9, 70), (-0.9, 4.5, -15), (1.8, 5.4, 110), (4.4, 4.8, 35), (6.8, 3.6, 80))]
    return [{"name": f"board_{i + 1}", "prefab": "board", "components": {
        "transform3d.Position": xyz(at[0], 0, at[1]), "transform3d.Rotation": {"yaw": at[2] + 90, "pitch": 14}}}
        for i, at in enumerate(spots)]


def wreck_boat(at):
    """How many planks came off the wreck, whenever they did."""
    stage = "build3d.Site.stage"
    return [
        {"name": "wreck_boat", "prefab": "wreck_boat", "components": {
            "transform3d.Position": xyz(at[0], 0.0, at[1]), "transform3d.Rotation": {"yaw": 90}}},
        number("boat_planks"), entity(None, add("board_off", "boat_planks", VALUE, BY_TWO)),
        flag("has_planks", "planks_ready"), entity(None, watch("boat_planks", VALUE, "planks_ready", PLANKS)),
        *[entity(None, watch("wreck_boat", stage, f"hull_{done}", done)) for done in (1, 2)],
        entity(None, press("hull_is_holed", "knock")),
    ]


# What words_home.py does not say yet: hud.MEANWHILE.
WORDS = {
    "do.eat_shell": ("Ouvrir un coquillage et le manger", "Open a shellfish and eat it"),
    "say.shells": ("De quoi tenir jusqu'à midi", "Enough to last until noon"),
    "say.hull_holed": ("La coque est crevée", "The hull is stove in"),
    "say.boat_begun": ("La barque de l'épave a retrouvé un charpentier", "The wreck's boat has a carpenter again"),
}

def screen(hud):
    """What just happened, said for a moment."""
    small = {"size": 27, "seconds": 2.4, "at": (0.5, 0.36), "colour": (236, 232, 222)}
    return [*hud.news("say.shells", "shells_eaten"), *hud.news("say.hull_holed", "hull_is_holed", **small),
            *hud.news("say.boat_begun", "boat_begun", **small), *[one for done in (1, 2) for one in hud.news(
        f"say.hull_{done}", f"hull_{done}", size=30, seconds=2.8, colour=(236, 232, 222))]]


def prefabs():
    return [board(), boat(), shellfish("shell_in_pool", "coquillage_b", 1.5, 0.0, 1), shellfish("shell_ashore", "coquillage_a", 1.3, 0.0, 1)]


def everything(at):
    return [*shore(at), *boards(at["wreck"]), *wreck_boat(at["boat"])]
