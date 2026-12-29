"""The first age of games/ilot: what lies on the beach, what is made and built of it, and what comes of that.

What happens on the island follows what is so (FACTS: a fire burns, someone was met), never what the player is asked; the
hours go by on their own (days.py), and what is made comes from the notebook of recipes (book.py).
Nothing on the screen says what comes next: each of STEPS is a toggle, `step_<name>`, on from the action `begin_<name>` to
`done_<name>`, that the story and what is thought follow; it is passed over at once when it is done already."""

import json
import math
import random

import ambiance
import atmosphere
import beginning
import book
import copies
import days
import ending
import maelle
import needs as hunger
import make_island as isle
import sea
import settle
import stores
import summit
import tasks
import water

from kit import (add, bind, entity, on, press, rgb, tag, there_while, toggle, track, watch, while_on, xyz)
from pieces import (AMOUNT, VALUE, burst, carried, drawn, flag, found, in_stage, modelled, number, on_ground, piece, site, spend,
                    stakes, taken, usable, wall)

# name, ticks after the step before (after what BEGINS says, when it is there)
STEPS = [("fire", 70), ("shells", 150), ("water", 60), ("fish", 70), ("boat", 60), ("sail", 170), ("raft", 20), ("home", 20),
         ("settle", 60), ("beacon", 60), ("basile", 1)]
# (nobody is asked to fish without a rod, nor to mend a boat before there is someone to fetch)
BEGINS = {"fire": "axe_made", "fish": "asks_for_fish", "boat": "asks_for_boat"}
FIRST_DAY = ("shells", "water", "fish")     # passed over by whoever has better to do
NAMES = [name for name, _ in STEPS]
# step: the flag that says it is done, whenever that was
FACTS = {"fire": "fire_lit", **dict.fromkeys(FIRST_DAY, "first_day_over"), "boat": "boat_ready", "sail": "aboard",
         "raft": "has_met", "home": "she_is_home", "settle": "has_cabin_two", "beacon": "beacon_out", "basile": "basile_home"}


def during(name):
    return while_on(f"step_{name}")


# --------------------------------------------------------------------------- what lies on the sand
def washed_up(start):
    """Where the stones of the beach are, the first ones right before the eyes, with the sticks (come_back)."""
    x, z = start
    stones = [(x + 1.0, z - 4.2), (x - 2.6, z - 9.2), (x + 3.0, z - 13)]
    stones += [(isle.coast(z + along + 3, 2 + 3 * (i % 2)), z + along + 3) for i, along in enumerate((-22, -29, -35, -41, -58, -66, 8, 14, 21, 28))]
    return [at for at in (*stones, *strewn(start)) if not under_the_wreck(at, start)]


def under_the_wreck(at, start, margin=0.45):
    """Whether its keel, its ribs or its hull lie over a point: no hand gets there (settle.wreck, turned by 30 degrees)."""
    wx, wz = places(start)["wreck"]
    dx, dz, turn = at[0] - wx, at[1] - wz, math.radians(30)
    x, z = dx * math.cos(turn) - dz * math.sin(turn), dx * math.sin(turn) + dz * math.cos(turn)
    return any(abs(x - cx) < wide / 2 + margin and abs(z - cz) < deep / 2 + margin
               for cx, cz, wide, deep in ((-4.4, -0.6, 11.4, 5.2), (5.4, -0.9, 8, 2.6), (0.8, -1.4, 17, 0.9)))


def come_back(start):
    """Where coconuts fall, and where the sea leaves small wood: at arm's length of whoever wakes there first."""
    x, z = start
    nuts = [(-0.9, -7.6), (-7.4, -12.5), (-9, -25), (-6, 8), (-12, 4), (-11, -18), (-6.5, 15), (-7, -36)]
    sticks = [(x + 3.4, z - 7.0), (x - 1.6, z - 5.4), (x + 1.4, z - 11.5), (x + 4.4, z - 3.2), (x + 2.2, z + 3.6)] + [
        (isle.coast(z + along, 3.5 + 2.5 * (i % 3)), z + along) for i, along in enumerate(
            (-22, -29, -35, -41, -58, -66, 8, 14, 21, 28, -18, -25, -32, -38, -53, -62, 5, 11, 18, 25, 32))]
    return [(x + right, z + along) for right, along in nuts], sticks


def strewn(start, count=34):
    """Stones all along the beach: whatever looks like one that fits in the hand is one to take."""
    dice, made = random.Random(11), []
    while len(made) < count:
        z = start[1] + dice.uniform(-72, 40)
        at = (isle.coast(z, dice.uniform(0.8, 11)), z)
        if all(math.dist(at, other) > 3.2 for other in [*made, *places(start).values(), start]):
            made.append(at)
    return made


# ------------------------------------------------------------------------------------- the places
def places(start):
    x, z = start
    return {
        "notebook": (x + 1.0, z - 8.95), "crate": (x + 0.6, z - 9.4), "camp": isle.hearth(start),
        "rope": (isle.coast(z - 16.5, 2.2), z - 16.5), "shore": (isle.coast(z - 21, 0.6), z - 21),
        "wreck": (isle.coast(z - 50, 5) + 1.0, z - 50), "boat": (isle.coast(z - 43, -0.3), z - 43),
        "maelle": (isle.coast(z - 8.5, 5.5), z - 8.5), "pile": (x - 6, z + 30),     # (for who has no shelter)
        **beginning.pools(),
    }


WORDS = {       # said here until words_home.py says it
    "do.put_spit": ("Poser la broche", "Set the spit"), "do.log": ("Ramasser les rondins", "Pick up the logs"), "do.fronds": ("Ramasser les feuilles", "Pick up the leaves"),
    "do.saw": ("Scier le rondin", "Saw the log"), "do.lay_log": ("Poser un rondin", "Lay a log"),
    "help.held_nut": ("{key:drop_item} : jeter, puis un coup de hachette l'ouvre     {key:next_tool} : changer",
                      "{key:drop_item}: drop, then a blow of the hatchet opens it     {key:next_tool}: change"),
    "say.both_go": ("Si je défais ce feu, sa broche part avec.", "If I take this fire apart, its spit goes with it."),
    "say.log_not_held": ("Un rondin en main, et je le pose là.", "With a log in my hands, I can lay it there."),
    "say.saw_not_held": ("Pour scier, il me faut la scie en main.", "To saw it, I need the saw in my hand."),
    "say.no_saw": ("Sans scie, ce rondin restera un rondin.", "Without a saw, this log will stay a log."),
    "say.saw_broke": ("La scie a perdu ses dernières dents.", "The saw has lost its last teeth."),
    "do.take_planks": ("Prendre les planches", "Take the planks"), "do.stones": ("Ramasser les pierres", "Pick up the stones"),
}
HERE = (0, 0)       # the middle of the fire, for all that is on it, by it and over it


def hearth():
    """All that belongs to one fire, wherever the player lays it: a spark that is rubbed for, then flames that cook and that keep
    the night away, the pot, the spit, the shellfish opened there, the rain on it, and where one wakes by it."""
    burning = there_while("fire_lit", False, "fire_low", True)     # low: days.storm has its flames
    flames = ambiance.fire(HERE)
    for one in flames:
        if "blend.Key" not in one["components"]:
            one["components"].update(there_while("fire_lit") if one.get("name") == "smoke" else burning)
    return carried([
        *flames, flag("fire_lit", "lights", "fire_out"), flag("fire_there", "fire_laid", "fire_down"), entity(None, press("fire_down", "fire_out")),
        entity("ember", tag("ember"), {"reserve.Reserve": {"kind": "heat", "amount": 0, "fill": 0, "max": 1, "drain": 0.12}}),
        usable("rub", "rub", HERE, while_on("fire_lit", True, "fire_there"), radius=0.6, source="ember", field=AMOUNT, value=0.24),
        entity(None, watch("ember", AMOUNT, "lights", 0.9, once=False)), entity(None, on("fire_down", "ember", AMOUNT, 0)),
        entity("first_smoke", on_ground(HERE, 0.3), {"particles3d.Emitter": {
            "rate": 0, "lifetime": 1.6, "speed": 0.8, "spread": 14, "size": 0.05, "end_size": 0.22, "wind": 0.4,
            "shape": 4, **rgb(0x8A8488), **rgb(0xA8A2A6, "end_")}},
            bind(AMOUNT, "particles3d.Emitter.rate", "ember", out_high=26), there_while("fire_lit", inverse=True)),
        burst("first_flames", HERE, 0.3, "lights", 60, lifetime=0.9, speed=3, speed_spread=1.5, spread=70, gravity=1,
              size=0.09, end_size=0.02, glow=1.4, glow_end=1, **rgb(0xFFD070), **rgb(0xE0400E, "end_")),
        # The pot or the spit: a fire has room for one of them. The pot is taken off a fire that is taken apart.
        flag("hearth_taken", "hearth_takes", "hearth_frees", on=True), *[entity(None, press(start, does)) for start, does in (
            ("fire_laid", "hearth_frees"), ("pot_taken", "hearth_frees"), ("pot_on", "hearth_takes"), ("spit_set", "hearth_takes"), ("fire_down", "hearth_takes"))],
        entity(None, press("fire_down", "pot_taken"), while_on("pot_there")),
        *cooking(),
        entity(None, spend("feed", "stick", 1, "fed", "no_wood")),
        burst("fed_flares", HERE, 0.4, "fed", 24, lifetime=1.4, speed=2.2, speed_spread=1, spread=50, gravity=-0.5,
              size=0.035, end_size=0.012, glow=1.2, glow_end=1, **rgb(0xFFD678), **rgb(0xD6360A, "end_")),
        *beginning.meal(HERE), *water.boiling(HERE), *days.sinks(HERE), *atmosphere.hearth(HERE), *hunger.by_the_fire(HERE),
        # What is built over a fire comes down with it, and each blow says so: there is time to stop.
        entity(None, press("torn_fire", "both_go", 1), while_on("has_spit")),
        entity("heard_fire", tag("heard_fire"), on_ground(HERE, 0.5), {"sound.Loop": {"sound": "fire", "volume": 1.0, "fade": 1.5}},
               atmosphere.from_there(1.5, 18), there_while("fire_lit")),
        entity(None, bind("reserve.Reserve.fill", "sound.Loop.volume", "fire_life", "heard_fire", out_low=0.12)),
    ])


FIRE = (2.2, 2.2)


def fire():
    """The camp fire: laid as soon as its sticks are there, without a blow; the hatchet scatters it."""
    made = site("fire", FIRE, 0.7, 0, [book.COSTS["fire"]], [
        *stakes(0.9, 0.9), modelled("hearth", "feu_de_camp", 1), *hearth()[0], *spit()], "fire_laid", tears="fire")
    hearth_model = next(one for one in made["parts"] if one.get("name") == "hearth")["components"]
    # The hatchet meets the fire before all that one looks at over it (to feed it, to cook, to eat there), that belongs to it as well.
    next(one for one in made["parts"] if one.get("name") == "whole")["components"]["collision3d.Box"] = {"width": FIRE[0], "height": 2 * 1.3, "depth": FIRE[1]}
    hearth_model |= {"model3d.Switch": {"part": "allume", "off": "eteint"}, **bind("toggle.Toggle.on", "model3d.Switch.on", "fire_lit")}
    return made


COOKS = 25 * 60         # ticks a fish takes over the fire
SPIT = 0.915            # how high it hangs, in metres
ACROSS = -14            # degrees: how it is turned over the hearth
ON_SPIT = {1: -0.25, 2: 0.25}   # the fish, along the spit


def cooking():
    """The spit the player puts over this fire, once they have made one, and two places on it: each fish browns there in plain sight,
    over flames, and is eaten hot."""
    made = [
        usable("put_spit", "puts_spit", HERE, while_on("carries_spit", False, "hearth_taken", True), radius=0.65, height=0.5),
        entity(None, spend("puts_spit", "spit", 1, "spit_set")), flag("has_spit", "spit_set", "fire_down"),
        flag("can_grill", "spit_opens", "spit_closes"), usable("grill", "grill", HERE, while_on("can_grill", False, "carries_fish"), radius=0.6),
        flag("spit_loaded", "spit_full", "spit_has_room"),
        *[entity(None, press(start, "spit_asks", 5)) for start in ("lights", "spit_set", *[f"eats_{one}" for one in ON_SPIT])],
        entity(None, press("spit_asks", "spit_may"), while_on("has_spit", False, "fire_lit")),
        entity(None, press("spit_may", "spit_opens"), while_on("spit_loaded", True)),
        *[entity(None, press(start, "spit_closes")) for start in ("spit_full", "fire_out")],
        number("spitted"), *[entity(None, add(f"{does}_{one}", "spitted", VALUE, by)) for does, by in (("puts", 1), ("eats", -1)) for one in ON_SPIT],
        *[entity(None, watch("spitted", VALUE, told, low, high, once=False)) for told, low, high in (("spit_full", 2, 2), ("spit_has_room", 0, 1))],
        entity(None, on("fire_down", "spitted", VALUE, 0)),
        entity(None, spend("grill", "fish", 1, "grills")),
        # The first goes on the free side.
        entity(None, press("grills", "puts_1"), while_on("on_spit_1", True)),
        entity(None, press("grills", "puts_2"), while_on("on_spit_1", False, "on_spit_2", True)),
    ]
    for one in ON_SPIT:
        made += [
            flag(f"on_spit_{one}", f"puts_{one}", f"eats_{one}"), flag(f"done_{one}", f"cooked_{one}", f"eats_{one}"),
            *[entity(None, on("fire_down", what, "toggle.Toggle.on", 0)) for what in (f"on_spit_{one}", f"done_{one}")],
            # What is left of it, in seconds: they only go by over flames.
            entity(f"cooks_{one}", tag(f"cooks_{one}"), {"reserve.Reserve": {
                "kind": "heat", "amount": 0, "fill": 0, "max": COOKS / 60, "drain": 1, "empty_action": f"cooked_{one}"}}, while_on("fire_lit", False, f"on_spit_{one}")),
            entity(None, on(f"puts_{one}", f"cooks_{one}", AMOUNT, COOKS / 60)),
            entity(None, press(f"cooked_{one}", "fish_ready")), entity(None, press(f"eats_{one}", "eats")),
            *[entity(None, bind(AMOUNT, f"model3d.Model.{channel}", f"cooks_{one}", f"spit_fish_{one}", low=0.85 * COOKS / 60, high=0, out_low=255,
                                out_high=brown)) for channel, brown in (("red", 226), ("green", 178), ("blue", 132))],
        ]
    return made


def cooked():
    """What is counted of it, over all the fires, and what the player has to cook."""
    return [
        number("cooked"), number("eaten"), entity(None, watch("eaten", VALUE, "well_fed", len(ON_SPIT))),
        entity(None, watch("cooked", VALUE, "done_fish", len(ON_SPIT)), during("fish")),
        entity(None, add("fish_ready", "cooked", VALUE, 1)), entity(None, add("eats", "eaten", VALUE, 1)),
        # (what is only said of the first of the fires)
        flag("was_lit", "first_fire"), entity(None, press("lights", "first_fire"), while_on("was_lit", True)),
        *beginning.first_meal(),
    ]


def spit():
    """The parts of the spit over the hearth, and a place for each fish: it browns there, and is golden once it is done."""
    part = {"transform3d.Position": {}}
    parts = [entity(None, part, there_while("has_spit"), {
        "transform3d.Attach": {"yaw": ACROSS}, "model3d.Model": {"model": "broche"}})]
    for one, along in ON_SPIT.items():
        hangs = {"transform3d.Attach": {**xyz(along, SPIT, 0), "yaw": ACROSS}}
        parts += [
            entity(f"spit_fish_{one}", part, hangs, tag(f"spit_fish_{one}"), {
                "model3d.Model": {"model": "dorade_broche_crue"}}, there_while(f"on_spit_{one}", False, f"done_{one}", True)),
            entity(None, part, hangs, {"model3d.Model": {"model": "dorade_broche_doree"}}, there_while(f"done_{one}")),
            entity(None, part, {
                "transform3d.Attach": {**xyz(along, SPIT + 0.1, 0), "yaw": ACROSS}, "particles3d.Emitter": {
                    "rate": 0, "lifetime": 1.8, "speed": 0.6, "spread": 14, "size": 0.12, "end_size": 0.42, "size_spread": 0.35,
                    "wind": 0.4, "wander": 0.2, "shape": 4, "appear": 0.2, "vanish": 0.2, "opacity": 0.2, "opacity_end": 0.0,
                    **rgb(0xE8E2DA), **rgb(0xC8C4C2, "end_")}},
                bind(AMOUNT, "particles3d.Emitter.rate", f"cooks_{one}", low=0.65 * COOKS / 60, high=0, out_high=18), there_while(f"on_spit_{one}", False, "fire_lit")),
            entity(None, part, {
                "transform3d.Attach": {**xyz(along, SPIT, 0), "yaw": ACROSS}, "collision3d.Sphere": {"radius": 0.3},
                "interact3d.Usable": {"prompt": "do.eat", "action": f"eats_{one}"}}, while_on(f"done_{one}"))]
    for one in parts:
        one["components"].update({"transform2d.Hidden": {}} if "toggle.ShownBy" in one["components"] else {})
    return parts


def ropes(at, wreck):
    return [
        found("rope_ashore", "debris_d", "rope", at, scale=1.3), flag("has_rope", "got_rope"),
        found("rope_wreck", "debris_d", "rope", (wreck[0] - 5.5, wreck[1] + 7.5), scale=1.3),
    ]


# ------------------------------------------------------------------------------------- the trees
def palms(start):
    """The palms that can be felled: smaller than the others, at the edge of the sand."""
    x, z = start
    spots = [(x - 9.5, z - 6.5), (x - 11.5, z - 1), (x - 9.5, z - 28), (x - 10.5, z + 5), (x - 9, z - 34),
             (x - 9.5, z + 11), (x - 8, z - 41), (x - 10.5, z + 17), (x - 14, z - 31), (x - 13.5, z - 10),
             (x - 14.5, z + 8), (x - 12, z + 23)]
    return [entity(f"palm_to_fell_{i + 1}", on_ground(at), tag(f"palm_to_fell_{i + 1}"), {
        # Felled, another comes from the stump, once nobody is there to see it.
        "renew.Spot": {"prefab": "young_palm", "after": GROWS, "source": "walker", "away": UNSEEN,
                       "spent": "strike3d.Sturdy.broken", "barred": "build3d.Covered.over"}, "build3d.Covered": {"margin": 0.6},
        "scatter3d.Clearing": {"radius": 4.6}}) for i, at in enumerate(spots)]


GROWS, UNSEEN = 600, 25  # seconds for a palm to come back, and how far the player has to be, in metres
A_LOG, FRONDS = 2, 8  # wood in each of its logs, and the leaves of its crown
YOUNG = 0.45  # how big the palms that are felled are, next to the tall ones
TRUNKS = {"palmier_a": "jeune_cocotier", "souche": "jeune_cocotier_souche", "rondin": "jeune_cocotier_rondin_a",
          **{f"palmier_entaille_{cut}": f"jeune_cocotier_entaille_{cut}" for cut in "ab"}}
UP = {"log_1": 0.65, "log_2": 1.8, "log_3": 2.95, "palm_crown": 3.7, "palm_dust_far": 3.5,       # metres up its trunk
      **{f"shaken_{i}": 3.7 for i in (1, 2, 3)}}


def scaled(parts, by):
    """The same prefab, bigger or smaller."""
    lengths = {"transform3d.Attach": "xyz", "terrain3d.OnGround": ("offset",),
               "collision3d.Capsule": ("radius", "height"), "collision3d.Box": ("width", "height", "depth"),
               "mesh3d.Cylinder": ("radius", "height"), "particles3d.Emitter": ("area_x", "area_y", "area_z")}
    for one in parts:
        for component, fields in one["components"].items():
            for field in lengths.get(component, ()):
                if field in fields:
                    fields[field] = round(fields[field] * by, 3)
            if component == "model3d.Model":
                fields["scale"] = round(fields.get("scale", 1) * by, 3)
    return parts


def young_palm():
    """The palm games/ile3d fells (notched, it cracks, tips over and breaks into logs), a little younger, and that
    there are many of: what one of them does is seen and heard from it alone. Its logs are the wood."""
    isle.fellable_palm(yaw=75, scale=1.1)  # its notch, on +z, faces the beach
    path = isle.GAME / "prefabs" / "fellable_palm.json"
    made = json.loads("\n".join(line for line in path.read_text(encoding="utf-8").splitlines()
                                if not line.startswith("//")))
    path.unlink()
    made["name"] = "young_palm"
    root = made["components"]
    del root["tag.Tag"], root["sound.Sound"]
    root["strike3d.Sturdy"].update(hit_action="chop", falling_action="timber", broken_action="felled")
    root |= {"sound.OnChange": {"sound": "tree_falls", "field": "strike3d.Sturdy.falling", "crosses": True}}
    parts, shaken = [], None
    # (over, upto) of what happens once: a Stage puts the emitter there, which lets its burst out as it comes.
    moments = {"falling": (0, 0.001), "thud": (-1, 0)}
    unseen = {"transform2d.Hidden": {}, "transform2d.Disabled": {}}
    for one in made["parts"]:
        if one.get("name", "").startswith("palm_notch"):
            continue  # the trunk itself is cut, below
        its = one["components"]
        if one.get("name") == "palm_model":
            for model, over, upto in (("palmier_entaille_a", 0.5, 0.8), ("palmier_entaille_b", 0, 0.5)):
                cut = json.loads(json.dumps(one)) | {"name": f"palm_{model[8:]}"}
                cut["components"]["model3d.Model"]["model"] = model
                cut["components"]["strike3d.Stage"].update(over=over, upto=upto)
                cut["components"].update(unseen)
                parts.append(cut)
            its["strike3d.Stage"].update(over=0.8, upto=1)
        its.pop("sound.Sound", None)
        its.pop("sound3d.Source", None)
        emitter = its.get("particles3d.Emitter")
        if emitter and emitter["action"] == "hit":
            shaken = its
            continue
        if emitter:
            over, upto = moments[emitter.pop("action")]
            its.update({"strike3d.Stage": {"over": over, "upto": upto}}, **unseen)
        if "collision3d.Sensor" in its:        # a log: two men's worth of it, taken one at a time
            del its["collision3d.Sensor"]
            its["interact3d.Usable"] = {"prompt": "do.log", "action": "got_wood", "vanish": True, "range": 3, **taken("wood", A_LOG)}
            # It may have fallen across a slope: it lies on it.
            its["terrain3d.OnGround"] = {"offset": 0.16 / YOUNG}
            its["collision3d.Box"].update(width=1.3 / YOUNG, depth=1.3 / YOUNG)
        parts.append(one)
    del shaken["particles3d.Emitter"]["action"]
    parts += [entity(f"shaken_{i + 1}", json.loads(json.dumps(shaken)), {
        "strike3d.Stage": {"over": left - 0.2, "upto": left}}, unseen) for i, left in enumerate((0.8, 0.55, 0.3))]
    for one in scaled(parts, YOUNG):
        looks, name = one["components"].get("model3d.Model"), one.get("name", "")
        if name in UP:
            one["components"]["transform3d.Attach"]["y"] = UP[name]
        if looks:       # drawn at its own size
            looks.update(model=TRUNKS[looks["model"]], scale=1)
        leaves = one["components"].get("particles3d.Emitter", {})
        if leaves.get("shape") == 3:        # they fall before one's eyes
            leaves.update(size=0.09, end_size=0.09)
        if "collision3d.Capsule" in one["components"]:
            one["components"]["collision3d.Capsule"]["radius"] = 0.2      # thicker than it is: one aims at it
    # What the fallen palm leaves takes its ground: nothing is built over its stump, nor over a log not yet taken.
    for one in parts:
        name = one.get("name", "")
        if name == "palm_stump" or name.startswith("log_"):
            one["components"]["build3d.Footprint"] = {"width": 1.0, "depth": 1.0}
    broad, big = drawn("tas_feuilles_a", ("fibres_b", 1.5))
    made["parts"] = parts + [entity("fronds", {
        "transform3d.Position": {}, "transform3d.Attach": xyz(0.3, UP["palm_crown"] + 0.5, 0), "terrain3d.OnGround": {"offset": 0, "lean": 1},
        "model3d.Model": {"model": broad, "scale": big}, "collision3d.Sphere": {"radius": 0.6}, "strike3d.Topple": {"angle": 90, "give": 0}, "strike3d.Stage": {"over": -1, "upto": 0},
        "interact3d.Usable": {"prompt": "do.fronds", "action": "got_leaf", "vanish": True, "range": 3, **taken("leaf", FRONDS)}}, unseen)]
    root["terrain3d.OnGround"]["offset"] = round(root["terrain3d.OnGround"]["offset"] * YOUNG, 3)
    return made


# ------------------------------------------------------------------------------- what is built
def shelter():
    """The first roof: branches that hold each other up, and broad leaves over them. One sleeps there until there is better."""
    return site("shelter", (4.6, 3.4), 2.4, 4, [{"stick": 10}, {"leaf": 12}], [
        *stakes(2.0, 1.5), modelled("frame", "abri_batons_a", 1, 1), modelled("roof", "abri_batons", 2),
        inside("shelter", (3.4, 2.2, 2.6), 2),
        entity("nap", {"transform3d.Position": {}, "transform3d.Attach": xyz(*hunger.BEDS["shelter"][0]), "collision3d.Sphere": {"radius": hunger.BEDS["shelter"][1]},
            "interact3d.Usable": {"prompt": "do.sleep", "action": "rests", "range": 4.5}}, while_on("shelter_up", False, "may_rest")),
        *stores.depot("shelter"),
    ], "shelter_built")


def inside(name, size, last, high=1.0):
    """What tells that the player is in there."""
    return entity("air", {"transform3d.Position": {}, "transform3d.Attach": xyz(0, high, 0), "collision3d.Sensor": {},
                          "collision3d.Box": dict(zip(("width", "height", "depth"), size))}, tag(f"{name}_air"), in_stage(last))


DAYLIGHT = ambiance.indoors("cabin_light")      # what a light wears, its hours


CABIN_STANDS = 0.35  # of the unevenness of its ground, taken by its posts: the sand does not come through the floor


def ramp(first, wide, top, foot, thick=0.3):
    """What is walked on over steps, whose treads are shorter than the walker is wide: from top to foot, each (y, z)."""
    leans, middle = math.atan2(top[0] - foot[0], foot[1] - top[1]), [(a + b) / 2 for a, b in zip(top, foot)]
    made = wall(first, (0, middle[0] - thick / 2 * math.cos(leans), middle[1] - thick / 2 * math.sin(leans)),
                (wide, thick, math.dist(top, foot)))
    made["components"]["transform3d.Attach"].update(pitch=round(math.degrees(leans), 2), around=False)
    return made


def cabin():
    """A home: its floor, its frame, its walls and its roof, the light in it, and where one sleeps."""
    # The floor goes on as a porch, whose rail leaves the way of the steps; these go on in the sand, for a door that looks
    # down the slope (tools/models/age0.py: hut_steps).
    floor = [wall(1, (0, 0.3, 0.45), (4.2, 0.8, 4.3)), ramp(1, 1.2, (0.7, 2.6), (-0.42, 3.96))]
    rail = [wall(3, (side * 1.33, 1.15, 2.55), (1.26, 0.9, 0.08)) for side in (-1, 1)]
    walls = [wall(3, (0, 1.7, -1.7), (4.2, 2.4, 0.16)), wall(3, (-2.05, 1.7, 0), (0.16, 2.4, 3.4)),
             wall(3, (2.05, 1.7, 0), (0.16, 2.4, 3.4)), wall(3, (-1.35, 1.7, 1.75), (1.5, 2.4, 0.16)),
             wall(3, (1.35, 1.7, 1.75), (1.5, 2.4, 0.16))]
    part = {"transform3d.Position": {}}
    return site("cabin", CABIN, 3.4, 6, [{"plank": 14, "wood": 3, "rope": 1}, {"plank": 6, "wood": 3, "rope": 2}, {"plank": 20, "leaf": 20, "rope": 1}], [
        *stakes(2.3, 2.2), modelled("floor", "cabane_a", 1, 1), modelled("frame", "cabane_b", 2, 2),
        modelled("house", "cabane_c", 3), modelled("bed", "lit_palmes", 3, None, (-1.33, 0.68, -0.45)), *floor, *rail, *walls,
        inside("cabin", (3.9, 2.4, 3.2), 3, 1.7),
        entity("daylight", part, {"transform3d.Attach": xyz(0, 1.9, 0), "light3d.PointLight": {"radius": 6}},
               {field.replace("__", "."): value for field, value in DAYLIGHT[0].items()}, in_stage(3)),
        entity("lamp", part, {
            "transform3d.Attach": xyz(-0.9, 2.8, 2.4),
            "light3d.PointLight": {**rgb(0xFFB060), "radius": 7, "intensity": 1.1, "flicker": 0.12}},
            there_while("evening", False, "cabin_up")),
        entity("rest", part, {
            "transform3d.Attach": xyz(*hunger.BEDS["cabin"][0]), "collision3d.Sphere": {"radius": hunger.BEDS["cabin"][1]},
            "interact3d.Usable": {"prompt": "do.sleep", "action": "rests", "range": 4.5}}, while_on("may_rest", False, "cabin_up")),
        *stores.depot("cabin"),
    ], "cabin_built")


CABIN = (5.2, 5.4)


def home(name):
    """What goes with every place to sleep in: it stands or not, one is in it or not, and looks out of it on waking."""
    return [
        *stores.keeping(name, while_on(f"{name}_up", False, *(("cabin_hers", True) if name == "cabin" else ()))),      # (not in Maelle's)
        flag(f"{name}_up", f"{name}_built", f"{name}_down"), flag(f"in_{name}", f"{name}_entered", f"{name}_left"),
        entity(None, watch(f"{name}_air", "collision3d.Sensor.inside", f"{name}_entered", 1, 1e6, once=False)),
        entity(None, watch(f"{name}_air", "collision3d.Sensor.inside", f"{name}_left", -1, 0, once=False)),
        entity(None, press(f"{name}_down", f"{name}_left")), *hunger.looking_out(name),
    ]


def bench():
    """Where a log laid across it is sawn into planks, that fall in a pile on the ground at its end until they are taken."""
    part, pile_at = {"transform3d.Position": {}}, 1.32
    model, scale = drawn("etabli_nu", drawn("etabli", ("table_a", 1.15)))      # (the log it is drawn with comes and goes)
    log, large = drawn("rondin_etabli", ("rondin", 1.15))
    pile, small = drawn("tas_planches_a", ("tas_planches_a", 0.6))

    def use(prompt, action, x, *when, up=0.95, wide=0.55):
        return entity(None, part, {"transform3d.Attach": xyz(x, up, 0), "collision3d.Sphere": {"radius": wide}, "interact3d.Usable": {
            "prompt": f"do.{prompt}", "action": action, "range": 3.4}}, while_on(*when), {"transform2d.Disabled": {}})

    return site("bench", BENCH, 1.2, 4, [book.COSTS["bench"]], [
        *stakes(1.0, 0.6), modelled("top", model, 1, None, scale=scale),
        piece("legs", 1, None, (0, 0.45, 0), **{"collision3d.Box": {"width": 1.8, "height": 0.9, "depth": 0.8}, "collision3d.Solid": {}}),
        entity("air", part, {"transform3d.Attach": {}, "collision3d.Sensor": {}, "collision3d.Box": {"width": 6.4, "height": 1, "depth": 5.4}},
               tag("bench_air"), in_stage(1)),
        use("lay_log", "lays", 0, "bench_up", False, "log_on", True), use("saw", "asks_saw", 0, "log_on", False, "holds_saw", True),
        use("take_planks", "takes_sawn", pile_at, "bench_up", False, "bench_full", up=0.35, wide=0.75),
        # The log: only the saw does anything to it. It is met before the bench itself, that a hatchet takes apart (pieces.site).
        entity("log", part, {
            "transform3d.Attach": xyz(0, 0.9, 0), "collision3d.Box": {"width": 2, "height": 0.7, "depth": 1.7},
            "strike3d.Sturdy": {"material": "sawn_log", "strength": 0, "hit_action": "log_bitten"}, "transform2d.Hidden": {}, "transform2d.Disabled": {}}, there_while("log_on")),
        entity("log_seen", part, {"transform3d.Attach": xyz(0, 0 if log == "rondin_etabli" else 0.9, 0), "model3d.Model": {"model": log, "scale": large}},
               {"transform2d.Hidden": {}, "transform2d.Disabled": {}}, there_while("log_on")),
        entity("sawn", tag("bench_stock"), {"reserve.Reserve": {"kind": "plank", "amount": 0, "max": 999, "fill": 0}, "reserve.Stash": {
            "carrier": "carried", "kind": "plank", "take": "takes_sawn", "take_action": "took_plank"}}),
        *[entity(f"sawn_{i + 1}", part, {
            "transform3d.Attach": {**xyz(pile_at, 0.135 * i, 0), "around": False, "yaw": 90 + 3 * i}, "model3d.Model": {"model": pile, "scale": 0.72 * small},
            "transform2d.Hidden": {}, "bind.ShownWhen": {"source": AMOUNT, "from": "bench_stock", "min": least, "max": 1e6}}) for i, least in enumerate((1, 10, 22))],
        entity("sawdust", part, {"transform3d.Attach": xyz(0.1, 0.98, 0), "particles3d.Emitter": {
            "action": "log_bitten", "burst": 14, "rate": 0, "lifetime": 0.9, "speed": 1.2, "speed_spread": 0.7, "spread": 100, "gravity": 6, "size": 0.03,
            "end_size": 0.02, **rgb(0xE2C48E), **rgb(0xC9A06E, "end_")}}),
    ], "bench_built")


BENCH, IN_A_LOG = (3.2, 1.6), 3     # its ground, and the planks of a log
STROKES = 6                         # of the saw through a log (gestures.STROKE says how long each takes)


def sawing():
    """What goes with every workbench: a log is laid there from the hand, or from what one carries while the saw is held;
    each stroke of the saw (log_bitten) cuts it a little more, and the last one makes it planks. How far it is through the log one
    stands by is told to the screen (sawing)."""
    return [
        flag("bench_up", "bench_built", "bench_down"), flag("log_on", "log_laid", "log_gone"), flag("by_the_bench", "bench_neared", "bench_quit"),
        entity(None, watch("bench_air", "collision3d.Sensor.inside", "bench_neared", 1, 1e6, once=False)),
        entity(None, watch("bench_air", "collision3d.Sensor.inside", "bench_quit", -1, 0, once=False)),
        *[entity(None, press("lays", "lays_log"), while_on(f"holds_{held}")) for held in ("wood", "saw")],
        entity(None, press("lays", "log_not_held"), while_on("holds_wood", True, "holds_saw", True)),
        entity(None, spend("lays_log", "wood", 1, "log_laid", "no_log")),
        # Without the saw in hand, it says which is missing: the saw itself, or only to hold it.
        *[entity(None, press("asks_saw", said), while_on("has_saw", there_is_none)) for said, there_is_none in (("saw_not_held", False), ("no_saw", True))],
        entity(None, press("axe_glances", "asks_saw", 16), while_on("log_on", False, "by_the_bench")),
        number("log_cut"), entity(None, add("log_bitten", "log_cut", VALUE, 1)),
        entity(None, bind(VALUE, VALUE, "log_cut", "sawing", copy=True, rests=True), while_on("by_the_bench")), entity(None, on("bench_quit", "sawing", VALUE, 0)),
        entity(None, watch("log_cut", VALUE, "planks_made", STROKES, once=False)),
        *[entity(None, press(over, "log_gone")) for over in ("planks_made", "bench_down")], entity(None, on("log_gone", "log_cut", VALUE, 0)),
        entity(None, add("planks_made", "bench_stock", AMOUNT, IN_A_LOG)), flag("bench_full", "bench_fills", "bench_empties"),
        entity(None, watch("bench_stock", AMOUNT, "bench_fills", 1, once=False)), entity(None, watch("bench_stock", AMOUNT, "bench_empties", -1, 0, once=False)),
        entity(None, press("bench_down", "bench_empties")), entity(None, press("bench_down", "bench_quit")),
    ]


def her():
    """Maelle, with what she is spoken to by."""
    made = maelle.prefab("maelle_looks", when=there_while("raft_there", False, "she_is_in", True))
    made["parts"] += [settle.ear(), atmosphere.steps_of("maelle")]
    return made


PLANKS = settle.LOADS * settle.PLANKS + 6 * 2      # all there are: those of the wreck, and the boards beside it


def plan(name, order, ground, height, model, uneven=0.7, scale=1, stand=0):
    """Where a building of the notebook would stand, while it is the one chosen (book.plans): its ghost, green where it may stand, red where it may not."""
    def shown(when, **more):
        return {"transform3d.Position": {}, "transform2d.Hidden": {}, "build3d.Ghost": {"when": when, **more}}

    edges = [((0, 0.06, sz * ground[1] / 2), (ground[0], 0.05, 0.08)) for sz in (-1, 1)] + [
        ((sx * ground[0] / 2, 0.06, 0), (0.08, 0.05, ground[1])) for sx in (-1, 1)]
    parts = [entity(None, shown(when), {
        "model3d.Model": {"model": model, "scale": scale, **rgb(tint), "opacity": 0.5, "glow": 0.35}})
             for when, tint in ((1, 0x9CFFB8), (2, 0xFF6A54))]
    parts += [entity(None, shown(when, **xyz(*at)), {
        "mesh3d.Box": {"width": size[0], "height": size[1], "depth": size[2]},
        "mesh3d.Material": {**rgb(tint), "glow": 0.8}})
        for when, tint in ((1, 0x7CFFA0), (2, 0xFF5A46)) for at, size in edges]
    return {"schema_version": 1, "name": f"plan_{name}", "components": {
        "build3d.Plan": {"order": order, "prefab": name, "width": ground[0], "depth": ground[1], "height": height,
                         "left": 1, "uneven": uneven, **({"stand": stand} if stand else {})}, **tag(f"plan_{name}"), **while_on(f"chosen_{name}")}, "parts": parts}


# ------------------------------------------------------------------------------------- the others
# ------------------------------------------------------------------------------------- the thread
def thread():
    """What is asked, one line after the other, and what each kind of thing is kept in."""
    made = []
    for i, (name, wait) in enumerate(STEPS):
        made.append(entity(f"step_{name}", tag(f"step_{name}"), toggle(f"begin_{name}", f"done_{name}")))
        if name in FACTS:
            made.append(entity(None, watch(FACTS[name], "toggle.Toggle.on", f"done_{name}", 1), during(name)))
        made.append(entity(None, press(BEGINS.get(name) or f"done_{NAMES[i - 1]}", f"begin_{name}", wait),
                           while_on("first_day_over", True) if name in FIRST_DAY else {}))
    return made + [
        flag("has_eaten", "done_water"), entity(None, watch("has_rod", "toggle.Toggle.on", "asks_for_fish", 1), while_on("has_eaten")),
        entity(None, watch("raft_there", "toggle.Toggle.on", "asks_for_boat", 1), while_on("has_cabin", False, "was_lit")),
        flag("first_day_over", "asks_for_boat"),
        # What stands (the families say it of what may stand several times).
        *[entity(None, press(f"{name}_down", "comes_down", 3)) for name in book.PLANS],
        # (a site given up before it was built is no loss)
        entity(None, press("comes_down", "torn_down"), while_on("given_up", True)),
        flag("given_up", "site_undone", "given_up_told"), entity(None, press("site_undone", "given_up_told", 20)),
        flag("has_beacon", "beacon_built", "beacon_down"), flag("night_falls", "beacon_waited"),
    ]


def families(start=None):
    """What may stand several times."""
    grounds = {"fire": 1.8, "shelter": 4.6, "cabin": 5.4, "dryer": 3.0, "rainwater": 3.2, "bench": 3.2}
    ghosts = {
        "fire": plan("fire", 7, FIRE, 1.6, "feu_de_camp"), "shelter": plan("shelter", 5, (4.6, 3.4), 2, "abri_batons", uneven=1),
        "cabin": plan("cabin", 0, CABIN, 3, "cabane_c", uneven=1, stand=CABIN_STANDS), "bench": plan("bench", 8, BENCH, 1.5, *drawn("etabli", ("table_a", 1.15))),
        "rainwater": plan("rainwater", 3, (3.2, 3.2), 2, "recuperateur_pluie"), "dryer": plan("dryer", 4, (3.0, 1.8), 1.9, "sechoir_poisson")}
    made = {
        "fire": (fire(), hearth()[1], ("fire_lit", "has_spit")), "shelter": (shelter(), home("shelter"), ()),
        "cabin": (cabin(), [*home("cabin"), *settle.for_her(), *atmosphere.room("cabin"), *DAYLIGHT[1]], ()),
        "dryer": (stores.dryer(), stores.drying(), ()), "rainwater": (water.rainwater(), water.collecting(), ()), "bench": (bench(), sawing(), ())}
    return [copies.Family(name, book.MANY[name], [hunger.furnish([root])[0], ghosts[name]], [
        *rules, *book.placed(name), *tasks.stands_there(name, grounds[name])], anys, own=OWN.get(name, ())) for name, (root, rules, anys) in made.items()]


# What the rest of the game asks of one of them, by its number: that its place be chosen, that it be Maelle's.
OWN = {name: (f"picks_{name}", f"{name}_sited", *(("cabin_is_hers", "cabin_spare") if name == "cabin" else ())) for name in book.MANY}


def prefabs():
    return [*[one for family in families() for one in family.prefabs()], young_palm(), *beginning.prefabs(), *ending.prefabs(), settle.wreck_prefab(), sea.boat(), her(), *map(atmosphere.gull, range(len(atmosphere.GULLS))),
            plan("beacon", 1, ending.PYRE, 2, "grand_feu"), plan("house", 6, ending.GROUND, 3.2, "maison_pierre_d", uneven=ending.UNEVEN, stand=0.5),
            tasks.her_cabin(), *stores.prefabs()]


def everything(start):
    at, several = places(start), families()
    made = [
        *stores.everything(*come_back(start), washed_up(start)),      # (first: the stocks that serve are the oldest)
        *hunger.everything({**at, "start": start}),
        *thread(), *cooked(), *book.everything(at["notebook"], at["crate"]), *ropes(at["rope"], at["wreck"]),
        *palms(start), *beginning.everything(at), *sea.everything(at["boat"], at["maelle"]),
        *settle.everything(at["wreck"]), *settle.her_cabin(book.MANY["cabin"]), *water.everything(at["wreck"], at["camp"][1]), *days.everything(),
        *tasks.everything(start, at, at["maelle"]), *summit.everything(), *ending.everything(start), *book.placed("beacon"), *book.placed("house"),
    ]
    return [*made, *[one for family in several for one in family.rules()]], several
