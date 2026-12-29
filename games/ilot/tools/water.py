"""Fresh water, in games/ilot: the spring on the hill, where one drinks and pays for it (needs.belly), whatever one does; and the
rain, the only good water, that leaves over a bowl catch (days.py makes it fall), with the damp of the night. One drinks there
on the spot, or fills the gourd when it is in the hand: nobody carries water but in it.

Flags that the screen reads too: spring_found, has_rainwater, barrel_full, has_gourd, gourd_raw; and the stock `gourd_water`,
in sips."""

import math

import atmosphere
import make_island as isle
from kit import add, bind, both, entity, on, press, tag, watch, while_on, xyz
from pieces import AMOUNT, flag, modelled, on_ground, piece, site, spend, stakes

SPRING = (-12.8, 33.0)              # on the side of the hill, 12 metres over the sea
LEVEL = 11.4                        # how high the ground is made level around it
POOL = (-12.0, 33.0)                # the middle of its pool: a point of the relief, that alone is dug
FALL = (SPRING[0] - 0.34, LEVEL - 0.2, SPRING[1])     # where the water falls in it
POURS = (FALL[0], LEVEL + 0.9, FALL[2])               # the middle of what falls
SCALE = 1.3                         # that of its models, whose water lies 0.17 under the grass (models/age0_camp.py)
WAY = [(4.0, 23.0), (-5.0, 29.0)]   # where the way up turns
FOOT = (9.0, 20.5)                  # where the way leaves the beach
A_GOURD, HOLDS = 3, 7               # sips, in the gourd and in the bowl of a rain collector
DAMP = 2                            # those that a night leaves in that bowl, without rain
SHORE = range(-50, 48, 4)           # along the beach, where the sea is tasted


def trail():
    """The way up, where nothing grows: it is seen from the camp."""
    made, ends = [], [FOOT, *WAY, SPRING]
    for (ax, az), (bx, bz) in zip(ends, ends[1:]):
        steps = round(math.hypot(bx - ax, bz - az) / 2)
        made += [entity(None, {"transform3d.Position": xyz(ax + (bx - ax) * i / steps, 0, az + (bz - az) * i / steps),
                               "scatter3d.Clearing": {"radius": 2.8}}) for i in range(steps)]
    return made


def spring():
    """Water that comes out of the rock, into a pool: it never runs dry."""
    return [
        # A niche in the slope, for water lies flat, then the eight points of the relief around the pool, all at the same
        # height: its grass goes under the ground there (flush.py checks it). Then the pool, dug in the middle of them.
        entity(None, {"transform3d.Position": xyz(SPRING[0] - 1.4, 0, SPRING[1]), "terrain3d.Shape": {
            "mode": 3, "height": LEVEL, "length_x": 13, "length_z": 13, "flat": 0.6}}),
        entity(None, {"transform3d.Position": xyz(POOL[0], 0, POOL[1]), "terrain3d.Shape": {
            "mode": 3, "height": LEVEL, "length_x": 12, "length_z": 12, "flat": 0.55, "square": True, "order": 1}}),
        entity(None, {"transform3d.Position": xyz(POOL[0], 0, POOL[1]), "terrain3d.Shape": {
            "mode": 2, "height": LEVEL - 1.0, "length_x": 4, "length_z": 4, "flat": 0.5, "order": 2}}),
        *basin(),
        *[entity(None, {"transform3d.Position": xyz(SPRING[0], 0, SPRING[1]), "scatter3d.Clearing": {"radius": 9, "scatter": rocks}})
          for rocks in ("hill_rocks", "hill_rocks_steep")],
        *[entity(None, {"transform3d.Position": xyz(SPRING[0], LEVEL, SPRING[1]), "transform3d.Rotation": {"yaw": 90},
                        "model3d.Model": {"model": model, "scale": SCALE, "opacity": opacity}})
          for model, opacity in (("source_eau", 0.3), ("source_ecume", 0.7))],
        entity("spring", {"transform3d.Position": xyz(SPRING[0], LEVEL, SPRING[1])}, {
            "transform3d.Rotation": {"yaw": 90}, "model3d.Model": {"model": "source", "scale": SCALE}, "scatter3d.Clearing": {"radius": 5}}),
        entity("heard_spring", on_ground(SPRING, 0.5), {
            "sound.Loop": {"sound": "brook", "fade": 1.5}, "sound3d.Source": {"full": 3, "reach": 34}}),
        entity("spring_near", on_ground(SPRING), {
            "collision3d.Sphere": {"radius": 7}, "collision3d.Sensor": {"action": "spring_seen"}}),
        flag("spring_found", "spring_seen"),
        # One drinks there, wherever one looks at the water, or fills the gourd one holds (gourd).
        *[at_water(prompt, action, at, size, while_on("dips_raw", held)) for at, size in (
            ((POOL[0], LEVEL - 0.2, POOL[1]), (3.0, 0.3, 3.0)), (POURS, (1.2, 1.5, 1.2)))
          for prompt, action, held in (("gourd", "fills_gourd_raw", False), ("drink", "drinks_spring", True))],
    ]


def basin():
    """What one stands on there, for the ground is dug deeper than what is seen: the grass around the pool, a step of gravel and
    its bed, that one walks down to and up from with water to the calves. Its rock stops who walks, and so do the two big stones."""
    def solid(name, x, y, z, size, yaw=0):
        return entity(name, {"transform3d.Position": xyz(x, y, z), "transform3d.Rotation": {"yaw": yaw}, "collision3d.Box": dict(zip(("width", "height", "depth"), size)),
                             "collision3d.Solid": {}})

    def around(name, inner, deep, wide, top, ways):
        """Slabs around the middle of the pool, on these sides of it, their tops so high over the grass: inside of them it is free."""
        return [solid(f"{name}_{i + 1}", round(POOL[0] + (inner + deep / 2) * math.sin(math.radians(way)), 3), LEVEL + top - 0.6,
                      round(POOL[1] + (inner + deep / 2) * math.cos(math.radians(way)), 3), (wide, 1.2, deep), way) for i, way in enumerate(ways)]

    # The grass ends where the relief is level no more (3 metres, in a square): farther it would be a wall, seen from below.
    return [
        *around("spring_lawn", 1.42, 1.58, 6, 0, range(0, 360, 90)), *around("spring_corner", 1.42, 0.6, 1.2, 0, range(45, 360, 90)),
        *around("spring_step", 0.85, 0.6, 3, -0.3, range(0, 360, 45)), solid("spring_bed", POOL[0], LEVEL - 0.6 - 0.52, POOL[1], (2.2, 1.2, 2.2)),
        solid("spring_rock", SPRING[0] - 1.65, LEVEL + 0.5, SPRING[1], (1.4, 3.0, 4.5)),
        *[solid(f"spring_stone_{i + 1}", SPRING[0] + 0.07, LEVEL, SPRING[1] + side * 1.86, (0.7, 0.6, 0.7)) for i, side in enumerate((1, -1))],
        entity("in_the_pool", {"transform3d.Position": xyz(POOL[0], LEVEL - 0.35, POOL[1])}, tag("pool_air"), {
            "collision3d.Box": {"width": 2.2, "height": 0.3, "depth": 2.2}, "collision3d.Sensor": {}}),
        flag("in_pool", "pool_entered", "pool_left"), entity(None, press("pool_entered", "wades", 60)), entity(None, watch("pool_air", "collision3d.Sensor.inside", "pool_entered", 1, 1e6, once=False)),
        entity(None, watch("pool_air", "collision3d.Sensor.inside", "pool_left", -1, 0, once=False)),
    ]


def at_water(prompt, action, at, size, *more):
    """Water to look at: a box of it."""
    return entity(None, {"transform3d.Position": xyz(*at), "collision3d.Box": dict(zip(("width", "height", "depth"), size)),
                         "interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, "range": 4}}, *more)


# ------------------------------------------------------------------------------------- the gourd
def gourd():
    """What water is carried in, once it is made: three sips, raw or not. Any drink of raw water is raw_drunk (needs.belly)."""
    return [
        flag("has_gourd", "gourd_made"),
        entity("gourd_water", tag("gourd_water"), {"reserve.Reserve": {"kind": "gourd_water", "amount": 0, "max": A_GOURD}}),
        *[entity(None, press(start, "gourd_takes", 2)) for start in ("gourd_made", "drank_water")],
        # There is room in it, for the spring; and something to make of it, for clean water: what is raw is then thrown away.
        flag("gourd_room", "gourd_takes", "gourd_filled"), flag("gourd_wants", "gourd_to_clean", "fills_clean"),
        flag("gourd_raw", "fills_gourd_raw", "fills_clean"),
        *[entity(None, press(start, "gourd_to_clean", 2)) for start in ("gourd_takes", "fills_gourd_raw")],
        *[entity(None, press(start, "gourd_filled")) for start in ("fills_gourd_raw", "fills_clean")],
        # In the hand it is dipped in the water one looks at; anywhere else, or full, one drinks there.
        *both("dips_raw", "holds_gourd", "gourd_room"), *both("dips_clean", "holds_gourd", "gourd_wants"),
        entity(None, on("fills_gourd_raw", "gourd_water", AMOUNT, A_GOURD)), entity(None, on("fills_clean", "gourd_water", AMOUNT, 0), while_on("gourd_raw")),
        entity(None, press("drank_water", "raw_drunk"), while_on("gourd_raw")), entity(None, press("drinks_spring", "raw_drunk")),
        # The first thirst is over, whatever quenched it.
        *[entity(None, press(start, "done_water", 60)) for start in ("drinks", "drinks_spring", "drank_water", "drank_nut")],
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
    """Broad leaves held up by four poles, over a bowl."""
    part = {"transform3d.Position": {}}
    return site("rainwater", (3.2, 3.2), 2, 4, [{"stick": 6}, {"leaf": 8, "rope": 2}], [
        *stakes(1.4, 1.4), modelled("sticks", "tas_batons_b", 1, 1),
        entity("catcher", part, {
            "transform3d.Attach": {}, "model3d.Model": {"model": "recuperateur_pluie"}, "model3d.Switch": {"part": "eau"},
            "build3d.InStage": {"first": 2}, "transform2d.Hidden": {}, "transform2d.Disabled": {}},
            bind("toggle.Toggle.on", "model3d.Switch.on", "barrel_full")),
        piece("barrel", 2, None, (0, 0.5, 0), **{
            "collision3d.Capsule": {"radius": 0.45, "height": 1.0}, "collision3d.Solid": {}}),
        *[entity(None, part, {
            "transform3d.Attach": xyz(0, 0.9, 0), "collision3d.Sphere": {"radius": 0.9},
            "interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, "range": 4}}, while_on("barrel_full", False, "dips_clean", inverse))
          for prompt, action, inverse in (("gourd", "fills_from_barrel", False), ("drink", "sips_barrel", True))],
        entity("barrel_water", tag("barrel_water"), {"reserve.Reserve": {"kind": "barrel_water", "amount": 0, "max": HOLDS}}),
        entity(None, spend("sips_barrel", "barrel_water", 1, "drinks")),
        entity(None, {"reserve.Transfer": {"from": "barrel_water", "to": "gourd_water"}}, while_on("barrel_pours")), *atmosphere.barrel(),
    ], "rainwater_built")


def collecting():
    """What goes with every rain collector: whether it stands, and whether there is water in it."""
    return [
        flag("rainwater_up", "rainwater_built", "rainwater_down"), flag("barrel_full", "barrel_holds", "barrel_dry"),
        entity(None, watch("barrel_water", AMOUNT, "barrel_holds", 1, once=False)), entity(None, watch("barrel_water", AMOUNT, "barrel_dry", 0, 0, once=False)),
        entity(None, add("barrel_fills", "barrel_water", AMOUNT, HOLDS), while_on("rainwater_up")),
        entity(None, add("morning_comes", "barrel_water", AMOUNT, DAMP), while_on("rainwater_up")),
        entity(None, press("rainwater_down", "barrel_dry")),
        # What the gourd holds of it, tipped in for as long as it takes.
        entity(None, press("fills_from_barrel", "fills_clean")), flag("barrel_pours", "barrel_tips", "barrel_rights"),
        entity(None, press("fills_from_barrel", "barrel_tips", 2)), entity(None, press("barrel_tips", "barrel_rights", 3)),
    ]


def everything(camp_z):
    return [*trail(), *spring(), *gourd(), *sea(camp_z)]
