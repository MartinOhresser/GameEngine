"""Fresh water, in games/ilot: the pot of the wreck, the spring on the hill, the fire that makes it good to drink, and
later the canvas that catches the rain (days.py makes it fall).

Flags that the screen reads too: has_pot, spring_found, pot_full, has_drunk, has_rainwater."""

import math

import atmosphere
import make_island as isle
import settle
from kit import add, bind, entity, on, press, tag, there_while, while_on, xyz
from pieces import AMOUNT, flag, modelled, on_ground, piece, site, spend, stakes, usable

SPRING = (-12.8, 33.0)              # on the side of the hill, 12 metres over the sea
LEVEL = 11.4                        # how high the ground is made level around it
POOL = (-12.0, 33.0)                # the middle of its pool: a point of the relief, that alone is dug
FALL = (SPRING[0] - 0.34, LEVEL - 0.2, SPRING[1])     # where the water falls in it
SCALE = 1.3                         # that of its models, whose water lies 0.17 under the grass (models/age0_camp.py)
WAY = [(4.0, 23.0), (-5.0, 29.0)]   # where the way up turns
FOOT = (9.0, 20.5)                  # where the way leaves the beach
A_POT, A_RAIN = 3, 7                # measures of water
SHORE = range(-50, 48, 4)           # along the beach, where the sea is tasted


def pot(wreck):
    """Thrown up by the sea, by the wreck."""
    at = settle.by_the_wreck(wreck, -12, 7)
    return [
        entity("pot", on_ground(at, -0.02, lean=1), {
            "transform3d.Rotation": {"yaw": 35}, "model3d.Model": {"model": "marmite_echouee"}, "collision3d.Sphere": {"radius": 0.8},
            "interact3d.Usable": {"prompt": "do.pot", "action": "got_pot", "vanish": True}}),
        flag("has_pot", "got_pot"),
    ]


def trail():
    """The way up, where nothing grows: it is seen from the camp."""
    made, ends = [], [FOOT, *WAY, SPRING]
    for (ax, az), (bx, bz) in zip(ends, ends[1:]):
        steps = round(math.hypot(bx - ax, bz - az) / 2)
        made += [entity(None, {"transform3d.Position": xyz(ax + (bx - ax) * i / steps, 0, az + (bz - az) * i / steps),
                               "scatter3d.Clearing": {"radius": 2.8}}) for i in range(steps)]
    return made


def spring():
    """Water that comes out of the rock, into a pool: where the pot is filled, as often as one likes."""
    return [
        # A niche in the slope, for water lies flat, then the eight points of the relief around the pool, all at the same
        # height: its grass goes under the ground there (flush.py checks it). Then the pool, dug in the middle of them.
        entity(None, {"transform3d.Position": xyz(SPRING[0] - 1.4, 0, SPRING[1]), "terrain3d.Shape": {
            "mode": 3, "height": LEVEL, "length_x": 13, "length_z": 13, "flat": 0.6}}),
        entity(None, {"transform3d.Position": xyz(POOL[0], 0, POOL[1]), "terrain3d.Shape": {
            "mode": 3, "height": LEVEL, "length_x": 12, "length_z": 12, "flat": 0.55, "square": True, "order": 1}}),
        entity(None, {"transform3d.Position": xyz(POOL[0], 0, POOL[1]), "terrain3d.Shape": {
            "mode": 2, "height": LEVEL - 1.0, "length_x": 4, "length_z": 4, "flat": 0.5, "order": 2}}),
        # One walks on that grass, not on the ground dug under it.
        entity("spring_lawn", {"transform3d.Position": xyz(POOL[0], LEVEL - 0.6, POOL[1])}, {
            "collision3d.Box": {"width": 6, "height": 1.2, "depth": 6}, "collision3d.Solid": {}}),
        *[entity(None, {"transform3d.Position": xyz(SPRING[0], 0, SPRING[1]), "scatter3d.Clearing": {"radius": 9, "scatter": rocks}})
          for rocks in ("hill_rocks", "hill_rocks_steep")],
        *[entity(None, {"transform3d.Position": xyz(SPRING[0], LEVEL, SPRING[1]), "transform3d.Rotation": {"yaw": 90},
                        "model3d.Model": {"model": model, "scale": SCALE, "opacity": opacity}})
          for model, opacity in (("source_eau", 0.3), ("source_ecume", 0.7))],
        entity("spring", {"transform3d.Position": xyz(SPRING[0], LEVEL, SPRING[1])}, {
            "transform3d.Rotation": {"yaw": 90}, "model3d.Model": {"model": "source", "scale": SCALE},
            "collision3d.Box": {"width": 3.4, "height": 1.2, "depth": 4.2}, "collision3d.Solid": {},
            "scatter3d.Clearing": {"radius": 5}}),
        entity("spring_rock", {"transform3d.Position": xyz(SPRING[0] - 1.6, LEVEL + 0.9, SPRING[1])}, {
            "transform3d.Rotation": {"yaw": 90}, "collision3d.Box": {"width": 4.4, "height": 2.2, "depth": 1.2}, "collision3d.Solid": {}}),
        entity("heard_spring", on_ground(SPRING, 0.5), {
            "sound.Loop": {"sound": "brook", "fade": 1.5}, "sound3d.Source": {"full": 3, "reach": 34}}),
        entity("spring_near", on_ground(SPRING), {
            "collision3d.Sphere": {"radius": 7}, "collision3d.Sensor": {"action": "spring_seen"}}),
        flag("spring_found", "spring_seen"),
        usable("fill", "fills_pot", SPRING, while_on("has_pot", False, "pot_full", True), radius=1.7, height=1.0, range=4),
        usable("fill", "no_pot", SPRING, while_on("has_pot", True), radius=1.7, height=1.0, range=4),
        {"name": "raw_spring", **usable("drink", "raw", SPRING, while_on("pot_full"), radius=1.7, height=1.0, range=4)},
        flag("pot_full", "fills_pot", "pot_on"), entity(None, press("fills_pot", "pot_filled")),
    ]


def boiling(fire):
    """The pot over the fire, for a piece of wood. The first one is drunk there, the others are kept."""
    return [
        # The fire is not free while it is lit, while it cooks, nor while it has to be fed.
        entity("fire_busy", tag("fire_busy"), {"toggle.Toggle": {"on": True, "turn_on": "fire_wanted", "off": "fire_free"}}),
        *[entity(None, press(start, "fire_wanted")) for start in ("spit_taken", "fire_sinks", "fire_out")],
        flag("spit_bears", "spit_taken", "spit_emptied"),
        *[entity(None, press(start, "fire_free"), while_on("spit_bears", True)) for start in ("lights", "fire_saved")],
        entity(None, press("spit_emptied", "fire_free"), while_on("fire_lit", False, "fire_low", True)),
        usable("boil", "boils", fire, while_on("pot_full", False, "fire_busy", True), height=0.6),
        entity(None, spend("boils", "wood", 1, "pot_on", "no_wood")),
        flag("pot_there", "pot_on", "pot_taken"),
        # Too soon: it does not boil yet.
        flag("pot_raw", "pot_on", "boiled"), {"name": "raw_pot", **usable("drink", "raw", fire, while_on("pot_raw", False, "fire_lit"), height=0.9)},
        *[entity(name, on_ground(fire, lean=1), {
            "model3d.Model": {"model": "marmite"}, "model3d.Switch": {"on": True, "part": "eau", bubbles: "bouillons"}},
            there_while("pot_there", False, "fire_lit", out)) for name, bubbles, out in (("pot_on_fire", "part2", False), ("pot_on_ashes", "off", True))],
        # What is left before it boils, in seconds: they only go by over flames.
        entity("pot_heats", tag("pot_heats"), {"reserve.Reserve": {"kind": "heat", "amount": 0, "fill": 0, "max": 4, "drain": 1, "empty_action": "boiled"}},
               while_on("pot_raw", False, "fire_lit")), entity(None, on("pot_on", "pot_heats", AMOUNT, 4)), entity(None, add("boiled", "water", AMOUNT, A_POT)),
        entity(None, press("boiled", "pot_taken", 60), while_on("step_water", True)),
        entity(None, press("boiled", "may_drink"), while_on("step_water")),
        flag("to_drink", "may_drink", "drinks"), usable("drink", "drinks", fire, while_on("to_drink"), height=0.9),
        entity(None, add("drinks", "water", AMOUNT, -1)), flag("has_drunk", "drinks"),
        *[entity(None, press("drinks", then, wait)) for then, wait in (
            ("first_drink", 0), ("pot_taken", 1), ("done_water", 60))],
    ]


def sea(start_z):
    """The edge of the sea, for who is thirsty and has found nothing better yet."""
    return [entity(f"sea_edge_{i + 1}", {
        "transform3d.Position": xyz(isle.coast(start_z + along, -1.9), 0.05, start_z + along),
        "collision3d.Box": {"width": 4, "height": 0.1, "depth": 4},
        "interact3d.Usable": {"prompt": "do.drink", "action": "salty"}}, while_on("step_water"))
        for i, along in enumerate(SHORE)]


# -------------------------------------------------------------------------------------- the rain
def rainwater():
    """A canvas on four poles, over a barrel."""
    part = {"transform3d.Position": {}}
    return site("rainwater", (3.2, 3.2), 2, 4, [{"plank": 4}, {"leaf": 8, "rope": 2}], [
        *stakes(1.4, 1.4), modelled("boards", "tas_planches_b", 1, 1),
        entity("catcher", part, {
            "transform3d.Attach": {}, "model3d.Model": {"model": "recuperateur_pluie"}, "model3d.Switch": {"part": "eau"},
            "build3d.InStage": {"first": 2}, "transform2d.Hidden": {}, "transform2d.Disabled": {}},
            bind("toggle.Toggle.on", "model3d.Switch.on", "barrel_full")),
        piece("barrel", 2, None, (0, 0.5, 0), **{
            "collision3d.Capsule": {"radius": 0.45, "height": 1.0}, "collision3d.Solid": {}}),
        entity("draw", part, {
            "transform3d.Attach": xyz(0, 0.9, 0), "collision3d.Sphere": {"radius": 0.9},
            "interact3d.Usable": {"prompt": "do.draw", "action": "draws", "range": 4}}, while_on("barrel_full")),
        *atmosphere.barrel(),
    ], "rainwater_built")


def collecting():
    """What goes with every rain collector: whether it stands, and whether there is water in it."""
    return [
        flag("rainwater_up", "rainwater_built", "rainwater_down"), flag("barrel_full", "barrel_is_full", "barrel_is_dry"),
        entity(None, press("barrel_fills", "barrel_is_full"), while_on("rainwater_up")),
        *[entity(None, press(start, "barrel_is_dry")) for start in ("draws", "rainwater_down")],
    ]


def everything(wreck, camp_z):
    return [*pot(wreck), *trail(), *spring(), *sea(camp_z), entity(None, add("draws", "water", AMOUNT, A_RAIN))]
