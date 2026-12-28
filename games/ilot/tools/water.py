"""Fresh water, in games/ilot: the spring on the hill, where one drinks and pays for it (needs.belly), the pot of the wreck and
the fire that makes it good to drink, the gourd that carries it, and later the canvas that catches the rain (days.py makes it
fall) and the damp of the night. Nobody carries water but in the gourd.

Flags that the screen reads too: has_pot, spring_found, pot_full, pot_ready, has_drunk, has_rainwater, barrel_full, has_gourd,
gourd_raw; and the stock `gourd_water`, in sips."""

import math

import atmosphere
import make_island as isle
import settle
from kit import add, bind, entity, on, press, tag, there_while, watch, while_on, xyz
from pieces import AMOUNT, flag, modelled, on_ground, piece, site, spend, stakes, usable

SPRING = (-12.8, 33.0)              # on the side of the hill, 12 metres over the sea
LEVEL = 11.4                        # how high the ground is made level around it
POOL = (-12.0, 33.0)                # the middle of its pool: a point of the relief, that alone is dug
FALL = (SPRING[0] - 0.34, LEVEL - 0.2, SPRING[1])     # where the water falls in it
POURS = (FALL[0], LEVEL + 0.9, FALL[2])               # the middle of what falls
SCALE = 1.3                         # that of its models, whose water lies 0.17 under the grass (models/age0_camp.py)
WAY = [(4.0, 23.0), (-5.0, 29.0)]   # where the way up turns
FOOT = (9.0, 20.5)                  # where the way leaves the beach
A_GOURD, HOLDS = 3, {"pot": 6, "barrel": 7}     # sips
DAMP = 2                            # those that a night leaves in the barrel, without rain
WORDS = {                           # said here until words_home.py says it
    "help.gourd": ("{key:consume} : boire à la gourde", "{key:consume}: drink from the gourd"),
    "do.gourd": ("Remplir la gourde", "Fill the gourd"), "say.gourd_made": ("Gourde", "Gourd"),
    "say.raw_water": ("Bien fraîche. Mon ventre, lui, se méfie.", "Nice and cool. My stomach has its doubts."),
    "say.gourd_raw": ("La gourde est pleine. D'eau crue, hélas.", "The gourd is full. Of raw water, alas."),
    "say.gourd_safe": ("La gourde est pleine d'eau saine.", "The gourd is full of safe water."),
    "say.gourd_empty": ("La gourde est vide. J'ai vérifié en la secouant.", "The gourd is empty. I shook it to make sure."),
    "say.pot_waits": ("L'eau a bouilli. Elle attend dans la marmite.", "The water has boiled. It is waiting in the pot."),
}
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
        # One drinks from the pool, and fills what one has where the water falls: first the pot, then the gourd.
        at_water("drink", "drinks_raw", (POOL[0], LEVEL + 0.6, POOL[1]), None),
        at_water("drink", "drinks_raw", POURS, 0.7, while_on("gourd_room", True, "pot_empty", True)),
        at_water("fill", "fills_pot", POURS, 0.7, while_on("pot_empty")),
        at_water("gourd", "fills_gourd_raw", POURS, 0.7, while_on("gourd_room", False, "pot_empty", True)),
        # (what it is over the fire is another matter: boiling)
        flag("pot_empty", "pot_empties", "fills_pot"),
        *[entity(None, press(start, "pot_empties", 2)) for start in ("got_pot", "pot_taken")],
        flag("pot_full", "fills_pot", "pot_on"), entity(None, press("fills_pot", "pot_filled")),
    ]


def at_water(prompt, action, at, radius, *more):
    """radius: None for the whole of the pool (above the stone that holds it: spring)."""
    shape = {"collision3d.Sphere": {"radius": radius}} if radius else {"collision3d.Box": {"width": 2.4, "height": 0.4, "depth": 2.8}}
    return entity(None, {"transform3d.Position": xyz(*at), **shape,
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
        entity(None, on("fills_gourd_raw", "gourd_water", AMOUNT, A_GOURD)), entity(None, on("fills_clean", "gourd_water", AMOUNT, 0), while_on("gourd_raw")),
        entity(None, press("drank_water", "raw_drunk"), while_on("gourd_raw")), entity(None, press("drinks_raw", "raw_drunk")),
        *[one for source in ("pot", "barrel") for one in pours(source)],
        # The first thirst is over, whatever quenched it.
        *[entity(None, press(start, "done_water", 60)) for start in ("drinks", "drinks_raw", "drank_water")],
    ]


def pours(source):
    """The clean water that stands there: a sip of it, or what the gourd holds."""
    kind = f"{source}_water"
    return [
        entity(kind, tag(kind), {"reserve.Reserve": {"kind": kind, "amount": 0, "max": HOLDS[source]}}),
        entity(None, spend(f"sips_{source}", kind, 1, "drinks")),
        entity(None, press(f"fills_from_{source}", "fills_clean")),
        flag(f"{source}_pours", f"{source}_tips", f"{source}_rights"),
        entity(None, press(f"fills_from_{source}", f"{source}_tips", 2)), entity(None, press(f"{source}_tips", f"{source}_rights", 3)),
        entity(None, {"reserve.Transfer": {"from": kind, "to": "gourd_water"}}, while_on(f"{source}_pours")),
    ]


def boiling(fire):
    """The pot over the fire, for a piece of wood."""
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
        flag("pot_raw", "pot_on", "boiled"),
        *[entity(name, on_ground(fire, lean=1), {
            "model3d.Model": {"model": "marmite"}, "model3d.Switch": {"on": True, "part": "eau", bubbles: "bouillons"}},
            there_while("pot_there", False, "fire_lit", out)) for name, bubbles, out in (("pot_on_fire", "part2", False), ("pot_on_ashes", "off", True))],
        # What is left before it boils, in seconds: they only go by over flames.
        entity("pot_heats", tag("pot_heats"), {"reserve.Reserve": {"kind": "heat", "amount": 0, "fill": 0, "max": 4, "drain": 1, "empty_action": "boiled"}},
               while_on("pot_raw", False, "fire_lit")), entity(None, on("pot_on", "pot_heats", AMOUNT, 4)),
        # Good to drink, it waits there for whoever comes. Empty, one has the pot in hand again.
        entity(None, on("boiled", "pot_water", AMOUNT, HOLDS["pot"])), flag("pot_ready", "pot_is_ready", "pot_taken"),
        entity(None, press("boiled", "pot_is_ready", 2)),
        usable("gourd", "fills_from_pot", fire, while_on("pot_ready", False, "gourd_wants"), height=0.9),
        usable("drink", "sips_pot", fire, while_on("pot_ready", False, "gourd_wants", True), height=0.9),
        entity(None, watch("pot_water", AMOUNT, "pot_dry", 0, 0, once=False), while_on("pot_ready")), entity(None, press("pot_dry", "pot_taken", 4)),
        flag("has_drunk", "drinks"), entity(None, press("drinks", "first_drink")),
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
    return site("rainwater", (3.2, 3.2), 2, 4, [{"plank": 4}, {"canvas": 1, "rope": 1}], [
        *stakes(1.4, 1.4), modelled("boards", "tas_planches_b", 1, 1),
        entity("catcher", part, {
            "transform3d.Attach": {}, "model3d.Model": {"model": "recuperateur_pluie"}, "model3d.Switch": {"part": "eau"},
            "build3d.InStage": {"first": 2}, "transform2d.Hidden": {}, "transform2d.Disabled": {}},
            bind("toggle.Toggle.on", "model3d.Switch.on", "barrel_full")),
        piece("barrel", 2, None, (0, 0.5, 0), **{
            "collision3d.Capsule": {"radius": 0.45, "height": 1.0}, "collision3d.Solid": {}}),
        *[entity(None, part, {
            "transform3d.Attach": xyz(0, 0.9, 0), "collision3d.Sphere": {"radius": 0.9},
            "interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, "range": 4}}, while_on("barrel_full", False, "gourd_wants", inverse))
          for prompt, action, inverse in (("gourd", "fills_from_barrel", False), ("drink", "sips_barrel", True))],
        *atmosphere.barrel(),
    ], "rainwater_built")


def everything(wreck, camp_z):
    return [
        *pot(wreck), *trail(), *spring(), *gourd(), *sea(camp_z),
        flag("has_rainwater", "rainwater_built"), flag("barrel_full", "barrel_holds", "barrel_dry"),
        entity(None, watch("barrel_water", AMOUNT, "barrel_holds", 1, once=False)), entity(None, watch("barrel_water", AMOUNT, "barrel_dry", 0, 0, once=False)),
        entity(None, add("barrel_fills", "barrel_water", AMOUNT, HOLDS["barrel"])),
        entity(None, add("morning_comes", "barrel_water", AMOUNT, DAMP), while_on("has_rainwater")),
    ]
