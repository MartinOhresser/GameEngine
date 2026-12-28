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
from pieces import (AMOUNT, VALUE, burst, carried, flag, found, in_stage, modelled, number, on_ground, piece, site, spend,
                    stakes, store, usable, wall)

# name, ticks after the step before (after what BEGINS says, when it is there)
STEPS = [("fire", 70), ("shells", 150), ("water", 60), ("fish", 70), ("boat", 60), ("sail", 170), ("raft", 20), ("home", 20),
         ("settle", 60), ("beacon", 60), ("basile", 1)]
# (nobody is asked to fish without a rod, nor to mend a boat before there is someone to fetch)
BEGINS = {"fire": "axe_made", "fish": "asks_for_fish", "boat": "asks_for_boat"}
FIRST_DAY = ("shells", "water", "fish")     # passed over by whoever has better to do
NAMES = [name for name, _ in STEPS]
# step: the flag that says it is done, whenever that was
FACTS = {"fire": "fire_lit", **dict.fromkeys(FIRST_DAY, "first_day_over"), "boat": "boat_ready", "sail": "aboard",
         "raft": "has_met", "home": "she_is_home", "settle": "has_settled", "beacon": "beacon_out", "basile": "basile_home"}


def during(name):
    return while_on(f"step_{name}")


# --------------------------------------------------------------------------- what lies on the sand
def washed_up(start):
    """Wood and stones along the beach, the first ones right before the eyes."""
    x, z = start
    wood = [(x + 3.4, z - 7.0), (x - 1.6, z - 5.4), (x + 1.4, z - 11.5)]
    stones = [(x + 1.0, z - 4.2), (x - 2.6, z - 9.2), (x + 3.0, z - 13)]
    for i, along in enumerate((-22, -29, -35, -41, -58, -66, 8, 14, 21, 28)):
        wood.append((isle.coast(z + along, 3.5 + 2.5 * (i % 3)), z + along))
        stones.append((isle.coast(z + along + 3, 2 + 3 * (i % 2)), z + along + 3))
    stones += strewn(start)
    return [
        *[found(f"driftwood_{i + 1}", f"bois_flotte_{'abcd'[i % 4]}", "wood", at, scale=1.05, yaw=47 * i, radius=0.8)
          for i, at in enumerate(wood)],
        *[found(f"stone_{i + 1}", f"caillou_{'abc'[i % 3]}", "stone", at, scale=1.7, yaw=80 * i)
          for i, at in enumerate(stones)],
    ]


def come_back(start):
    """Where coconuts fall, and where the tide leaves its wood."""
    x, z = start
    nuts = [(-0.9, -7.6), (-7.4, -12.5), (-9, -25), (-6, 8), (-12, 4), (-11, -18), (-6.5, 15), (-7, -36)]
    return [(x + right, z + along) for right, along in nuts], [
        (isle.coast(z + along, 2.5), z + along) for along in (-24, -33, 6, 17)]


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


HERE = (0, 0)       # the middle of the fire, for all that is on it, by it and over it


def hearth():
    """All that belongs to the fire, wherever the player lays it: a spark that is rubbed for, then flames that cook and that keep
    the night away, the pot, the spit, the shellfish opened there, the rain on it, and where one wakes by it."""
    burning = there_while("fire_lit", False, "fire_low", True)     # low: days.storm has its flames
    flames = ambiance.fire(HERE)
    for one in flames:
        if "blend.Key" not in one["components"]:
            one["components"].update(there_while("fire_lit") if one.get("name") == "smoke" else burning)
    return carried([
        *flames, flag("fire_lit", "lights", "fire_out"), entity(None, press("fire_down", "fire_out")),
        # Laid with the wood it asked for, then lit.
        entity(None, spend("fire_placed", "wood", book.COSTS["fire"]["wood"], "fire_laid", "no_wood")),
        entity("ember", tag("ember"), {"reserve.Reserve": {"kind": "heat", "amount": 0, "max": 1, "drain": 0.12}}),
        usable("rub", "rub", HERE, while_on("fire_lit", True), radius=0.6, source="ember", field=AMOUNT, value=0.24),
        entity(None, watch("ember", AMOUNT, "lights", 0.9, once=False)),
        # (what is only said of the first of them)
        flag("was_lit", "first_fire"), entity(None, press("lights", "first_fire"), while_on("was_lit", True)),
        entity("first_smoke", on_ground(HERE, 0.3), {"particles3d.Emitter": {
            "rate": 0, "lifetime": 1.6, "speed": 0.8, "spread": 14, "size": 0.05, "end_size": 0.22, "wind": 0.4,
            "shape": 4, **rgb(0x8A8488), **rgb(0xA8A2A6, "end_")}},
            bind(AMOUNT, "particles3d.Emitter.rate", "ember", out_high=26), there_while("fire_lit", inverse=True)),
        burst("first_flames", HERE, 0.3, "lights", 60, lifetime=0.9, speed=3, speed_spread=1.5, spread=70, gravity=1,
              size=0.09, end_size=0.02, glow=1.4, glow_end=1, **rgb(0xFFD070), **rgb(0xE0400E, "end_")),
        *cooking(),
        entity(None, spend("feed", "wood", 1, "fed", "no_wood")),
        burst("fed_flares", HERE, 0.4, "fed", 24, lifetime=1.4, speed=2.2, speed_spread=1, spread=50, gravity=-0.5,
              size=0.035, end_size=0.012, glow=1.2, glow_end=1, **rgb(0xFFD678), **rgb(0xD6360A, "end_")),
        *beginning.meal(HERE), *water.boiling(HERE), *days.storm(HERE), *atmosphere.hearth(HERE), hunger.by_the_fire(HERE), *undone(HERE),
        entity("heard_fire", tag("heard_fire"), on_ground(HERE, 0.5), {"sound.Loop": {"sound": "fire", "volume": 1.0, "fade": 1.5}},
               atmosphere.from_there(1.5, 18), there_while("fire_lit")),
    ])


FOR_EVER = 2**31 - 1     # ticks


def undone(at):
    """The fire is taken apart by its stones, when nothing cooks on it and it needs nobody: its wood is given back, what goes with
    it goes too, and the notebook offers it again. The spit is of the notebook: it is over the next one as well."""
    spot = lambda when: entity(None, on_ground(at, 0.1), {
        "collision3d.Box": {"width": 1.9, "height": 0.34, "depth": 1.9},
        "interact3d.Usable": {"prompt": "do.undo_fire", "action": "fire_down"}}, when)
    return [
        # Burning, it waits a moment after it was of use: whoever takes the last fish and presses once more keeps their fire.
        spot(while_on("may_undo")), flag("may_undo", "undo_opens", "undo_closes"),
        *[entity(None, press(start, "hearth_waits", 50)) for start in ("fire_free", "pot_taken", "opens_shell")],
        entity(None, press("hearth_waits", "undo_opens"), while_on("fire_busy", True, "pot_there", True)),
        *[entity(None, press(start, "undo_closes")) for start in ("fire_wanted", "pot_on", "opens_shell")],
        # Not lit yet, it may be laid better, but not while one rubs.
        spot({**while_on("fire_lit", True, "ember_warm", True), **bind(VALUE, "interact3d.Usable.range", "on_hearth", out_high=0.01)}), flag("ember_warm", "ember_warms", "ember_cools"),
        entity(None, watch("ember", AMOUNT, "ember_warms", 0.01, once=False)), entity(None, watch("ember", AMOUNT, "ember_cools", 0, 0.009, once=False)),
        # (a pot or a fish may be on a fire that went out: they are for the next flames)
        number("on_hearth"), *[entity(None, add(does, "on_hearth", VALUE, by)) for does, by in (
            ("pot_on", 1), ("pot_taken", -1), *[(f"puts_{one}", 1) for one in ON_SPIT], *[(f"eats_{one}", -1) for one in ON_SPIT])],
        entity(None, press("fire_down", "fire_undone")),
        entity(None, on("fire_down", "ember", AMOUNT, 0)), entity(None, add("fire_down", "wood", AMOUNT, book.COSTS["fire"]["wood"])),
        entity(None, on("fire_down", "fire", "lifetime.Lifetime.ticks", 1)),
        # Maelle no longer walks around it (tasks.stands_there).
        *[entity(None, on("fire_down", "under_fire", f"transform2d.Position.{way}", -500)) for way in "xy"],
        entity(None, on("fire_undone", "under_fire", "grid2d.GridPos.from_position", 1)),
    ]


def fire():
    """The camp fire, that takes its ground though nobody is stopped by it."""
    return {"schema_version": 1, "name": "fire", "components": {
        "tag.Tag": {"tag": "fire"}, "lifetime.Lifetime": {"ticks": FOR_EVER}, "transform3d.Position": {}, "transform3d.Rotation": {}, "terrain3d.OnGround": {"lean": 1},
        "build3d.Footprint": {"width": 2.2, "depth": 2.2}, "scatter3d.Clearing": {"radius": 1.4},
        "model3d.Model": {"model": "feu_de_camp"}, "model3d.Switch": {"part": "allume", "off": "eteint"},
        **bind("toggle.Toggle.on", "model3d.Switch.on", "fire_lit")}, "parts": [*hearth()[0], *spit()]}


COOKS = 25 * 60         # ticks a fish takes over the fire
SPIT = 0.915            # how high it hangs, in metres
ACROSS = -14            # degrees: how it is turned over the hearth
ON_SPIT = {1: -0.25, 2: 0.25}   # the fish, along the spit


def cooking():
    """Two places on the spit, for whoever has made it, a fish, and a fire without the pot on it: each browns there in plain sight,
    and the fire is free again once they are taken."""
    made = [
        flag("holds_fish", "fish_held", "no_fish_held"), entity(None, watch("fish", AMOUNT, "fish_held", 1, once=False)),
        entity(None, watch("fish", AMOUNT, "no_fish_held", -1, 0, once=False)),
        flag("can_grill", "spit_opens", "spit_closes"), usable("grill", "grill", HERE, while_on("can_grill", False, "holds_fish"), radius=0.6),
        # It opens over flames, when the pot is not there and a side is free.
        flag("has_spit", "spit_made"), flag("spit_loaded", "spit_full", "spit_has_room"),
        *[entity(None, press(start, "spit_asks", 5)) for start in ("lights", "spit_made", "pot_taken", *[f"eats_{one}" for one in ON_SPIT])],
        entity(None, press("spit_asks", "spit_may"), while_on("has_spit", False, "fire_lit")),
        entity(None, press("spit_may", "spit_opens"), while_on("pot_there", True, "spit_loaded", True)),
        *[entity(None, press(start, "spit_closes")) for start in ("pot_on", "spit_full", "fire_out")],
        number("spitted"), *[entity(None, add(f"{does}_{one}", "spitted", VALUE, by)) for does, by in (("puts", 1), ("eats", -1)) for one in ON_SPIT],
        *[entity(None, watch("spitted", VALUE, told, low, high, once=False)) for told, low, high in (
            ("spit_full", 2, 2), ("spit_taken", 1, 2), ("spit_has_room", 0, 1))],
        entity(None, watch("spitted", VALUE, "spit_emptied", 0, 0, once=False), while_on("has_spit")),
        entity(None, spend("grill", "fish", 1, "grills")),
        # The first goes on the free side.
        entity(None, press("grills", "puts_1"), while_on("on_spit_1", True)),
        entity(None, press("grills", "puts_2"), while_on("on_spit_1", False, "on_spit_2", True)),
        number("cooked"), number("eaten"), entity(None, watch("eaten", VALUE, "well_fed", len(ON_SPIT))),
        entity(None, watch("cooked", VALUE, "done_fish", len(ON_SPIT)), during("fish")),
    ]
    for one in ON_SPIT:
        made += [
            flag(f"on_spit_{one}", f"puts_{one}", f"eats_{one}"), flag(f"done_{one}", f"cooked_{one}", f"eats_{one}"),
            # What is left of it, in seconds: they only go by over flames.
            entity(f"cooks_{one}", tag(f"cooks_{one}"), {"reserve.Reserve": {
                "kind": "heat", "amount": 0, "fill": 0, "max": COOKS / 60, "drain": 1, "empty_action": f"cooked_{one}"}}, while_on("fire_lit", False, f"on_spit_{one}")),
            entity(None, on(f"puts_{one}", f"cooks_{one}", AMOUNT, COOKS / 60)),
            entity(None, press(f"cooked_{one}", "fish_ready")), entity(None, press(f"eats_{one}", "eats")),
            *[entity(None, bind(AMOUNT, f"model3d.Model.{channel}", f"cooks_{one}", f"spit_fish_{one}", low=0.85 * COOKS / 60, high=0, out_low=255,
                                out_high=brown)) for channel, brown in (("red", 226), ("green", 178), ("blue", 132))],
        ]
    return [*made, entity(None, add("fish_ready", "cooked", VALUE, 1)), entity(None, add("eats", "eaten", VALUE, 1))]


def spit():
    """The parts of the spit over the hearth, and a place for each fish: it browns there, and is golden once it is done."""
    part = {"transform3d.Position": {}}
    parts = [entity(None, part, there_while("has_spit", False, "pot_there", True), {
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
        if "collision3d.Sensor" in its:
            its["collision3d.Sensor"].update(source="wood", field=AMOUNT, value=2)
            # It may have fallen across a slope: it lies on it, and is taken from a step away.
            its["terrain3d.OnGround"] = {"offset": 0.16 / YOUNG}
            its["collision3d.Box"].update(width=1.76 / YOUNG, depth=1.76 / YOUNG)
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
    made["parts"] = parts + [
        {"components": {"strike3d.Yield": {"source": "leaf", "field": AMOUNT, "amount": 2, "high": 2}}}]
    root["terrain3d.OnGround"]["offset"] = round(root["terrain3d.OnGround"]["offset"] * YOUNG, 3)
    return made


# ------------------------------------------------------------------------------- what is built
def shelter():
    """The first roof: palm leaves on a frame of branches. One sleeps there until there is better."""
    part, by = {"transform3d.Position": {}}, SHELTER
    half, high, front, back = 1.4 * by, 1.9 * by, 1.0 * by, -1.1 * by
    long, leans = math.hypot(high, front - back), math.degrees(math.atan2(front - back, high))
    bark = {"mesh3d.Material": {**rgb(0x7A5636)}}

    def branch(at, length, thick=0.06, **turned):
        made = piece(None, 1, 1, at, **bark, **{"mesh3d.Cylinder": {"radius": thick, "height": length}})
        made["components"]["transform3d.Attach"].update({"around": False, **turned})
        return made

    return site("shelter", (4.6, 3.4), 2.4, 4, [{"wood": 4}, {"leaf": 6}], [
        *stakes(2.0, 1.5),
        *[one for side in (-1, 1) for one in (
            branch((side * half, high / 2, front), high),
            branch((side * half, high / 2, (front + back) / 2), long, 0.05, pitch=leans))],
        branch((0, high, front), 2 * half + 0.7, roll=90), branch((0, high / 2, 0), 2 * half + 0.5, 0.04, roll=90),
        modelled("roof", "abri_palmes", 2, scale=by),
        entity("nap", part, {
            "transform3d.Attach": xyz(0, 0.7, 0), "collision3d.Sphere": {"radius": 1.1},
            "interact3d.Usable": {"prompt": "do.sleep", "action": "rests", "range": 4.5}}, while_on("may_rest", False, "has_cabin", True)),
    ], "shelter_built")


SHELTER = 1.25          # how big it is, next to its model
DAYLIGHT = {name: ambiance.indoors(f"{name}_light") for name in ("cabin", "cabin_two")}  # what a light wears, its hours


CABIN_STANDS = 0.35  # of the unevenness of its ground, taken by its posts: the sand does not come through the floor


def ramp(first, wide, top, foot, thick=0.3):
    """What is walked on over steps, whose treads are shorter than the walker is wide: from top to foot, each (y, z)."""
    leans, middle = math.atan2(top[0] - foot[0], foot[1] - top[1]), [(a + b) / 2 for a, b in zip(top, foot)]
    made = wall(first, (0, middle[0] - thick / 2 * math.cos(leans), middle[1] - thick / 2 * math.sin(leans)),
                (wide, thick, math.dist(top, foot)))
    made["components"]["transform3d.Attach"].update(pitch=round(math.degrees(leans), 2), around=False)
    return made


def cabin_parts(name):
    """What a cabin is made of: its floor, its frame, its walls and its roof, and the light in it."""
    # The floor goes on as a porch, whose rail leaves the way of the steps; these go on in the sand, for a door that looks
    # down the slope (tools/models/age0.py: hut_steps).
    floor = [wall(1, (0, 0.3, 0.45), (4.2, 0.8, 4.3)), ramp(1, 1.2, (0.7, 2.6), (-0.42, 3.96))]
    rail = [wall(3, (side * 1.33, 1.15, 2.55), (1.26, 0.9, 0.08)) for side in (-1, 1)]
    walls = [wall(3, (0, 1.7, -1.7), (4.2, 2.4, 0.16)), wall(3, (-2.05, 1.7, 0), (0.16, 2.4, 3.4)),
             wall(3, (2.05, 1.7, 0), (0.16, 2.4, 3.4)), wall(3, (-1.35, 1.7, 1.75), (1.5, 2.4, 0.16)),
             wall(3, (1.35, 1.7, 1.75), (1.5, 2.4, 0.16))]
    part = {"transform3d.Position": {}}
    return [
        *stakes(2.3, 2.2), modelled("floor", "cabane_a", 1, 1), modelled("frame", "cabane_b", 2, 2),
        modelled("house", "cabane_c", 3), modelled("bed", "lit_palmes", 3, None, (-1.33, 0.68, -0.45)), *floor, *rail, *walls,
        entity("air", part, tag(f"{name}_air"), {
            "transform3d.Attach": xyz(0, 1.7, 0), "collision3d.Box": {"width": 3.9, "height": 2.4, "depth": 3.2},
            "collision3d.Sensor": {}}, in_stage(3)),
        entity("daylight", part, {"transform3d.Attach": xyz(0, 1.9, 0), "light3d.PointLight": {"radius": 6}},
               {field.replace("__", "."): value for field, value in DAYLIGHT[name][0].items()}, in_stage(3)),
        entity("lamp", part, {
            "transform3d.Attach": xyz(-0.9, 2.8, 2.4),
            "light3d.PointLight": {**rgb(0xFFB060), "radius": 7, "intensity": 1.1, "flicker": 0.12}},
            there_while("evening", False, f"has_{name}")),
    ]


def cabin():
    """The cabin that stays until the end."""
    part = {"transform3d.Position": {}}
    return site("cabin", (5.2, 5.4), 3.4, 5, [{"wood": 3}, {"wood": 4}, {"wood": 3, "leaf": 4}], [
        *cabin_parts("cabin"),
        entity("rest", part, {
            "transform3d.Attach": xyz(0, 1.5, 1.7), "collision3d.Sphere": {"radius": 1.0},
            "interact3d.Usable": {"prompt": "do.sleep", "action": "rests", "range": 4.5}}, while_on("may_rest")),
    ], "cabin_built")


def cabin_two():
    """The same for Maelle, of planks, that the wreck gives."""
    third = settle.CABIN_PLANKS // 3
    made = site("cabin_two", (5.2, 5.4), 3.4, 6, [
        {"plank": third, "wood": 4}, {"plank": third, "wood": 4, "rope": 1}, {"plank": third, "leaf": 6, "rope": 1}],
        [*cabin_parts("cabin_two"), *tasks.door()], "cabin_two_built")
    made["components"] |= tag("cabin_two")
    return made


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
def gulls():
    """Three gulls that turn over the bay."""
    return {"schema_version": 1, "name": "gulls", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {},
        "tween2d.Track": {"field": "transform3d.Rotation.yaw", "smooth": False, "keys": 2, "t0": 0, "v0": 0,
                          "t1": 2600, "v1": 360, "loop": True}},
        "parts": [entity(None, {
            "transform3d.Position": {},
            "transform3d.Attach": {**xyz(far * math.sin(turn), up, far * math.cos(turn)), "around": False,
                                   "yaw": round(math.degrees(turn) + 90, 1)},
            "model3d.Model": {"model": "mouette_vol", "scale": 1.3}})
            for far, up, turn in ((26, 17, 0.0), (31, 21, 0.5), (22, 24, 2.4))]}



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
        *[entity(kind, store(kind)["components"], tasks.wanted(kind))
          for kind in ("wood", "stone", "leaf", "fish", "rope", "plank", "coconut", "water", "canvas", "dried", "shell")],
        # What stands (hands.py knows of the tools).
        flag("has_shelter", "shelter_built"), flag("has_cabin", "cabin_built"),
        flag("has_beacon", "beacon_built"), flag("night_falls", "beacon_waited"),
    ]


def prefabs():
    return hunger.furnish([young_palm(), *beginning.prefabs(), fire(), shelter(), cabin(), cabin_two(), *ending.prefabs(), settle.wreck_prefab(), sea.boat(), her(), gulls(),
            plan("shelter", 5, (4.6, 3.4), 2, "abri_palmes", uneven=1, scale=SHELTER),
            plan("cabin", 0, (5.2, 5.4), 3, "cabane_c", uneven=1, stand=CABIN_STANDS), plan("beacon", 1, (4.2, 4.2), 2, "grand_feu"),
            plan("cabin_two", 2, (5.2, 5.4), 3, "cabane_c", uneven=1, stand=CABIN_STANDS),
            plan("rainwater", 3, (3.2, 3.2), 2, "recuperateur_pluie"),
            plan("fire", 7, (2.2, 2.2), 1.6, "feu_de_camp"),
            plan("dryer", 4, (3.0, 1.8), 1.9, "sechoir_poisson"),
            plan("house", 6, ending.GROUND, 3.2, "maison_pierre_d", uneven=ending.UNEVEN, stand=0.5),
            water.rainwater(), stores.dryer(), stores.week_pile(), stores.coconut(), stores.flotsam()])


def everything(start):
    at = places(start)
    return [
        *hunger.everything({**at, "start": start}),
        *thread(), *book.everything(at["notebook"], at["crate"]), *washed_up(start), *ropes(at["rope"], at["wreck"]), *hearth()[1],
        *[one for _, hours in DAYLIGHT.values() for one in hours], *palms(start), *beginning.everything(at), *sea.everything(at["boat"], at["maelle"]),
        *settle.everything(at["wreck"]), *water.everything(at["wreck"], at["camp"][1]), *days.everything(),
        *tasks.everything(start, at, at["maelle"]),
        *stores.everything(at["pile"], *come_back(start)), *summit.everything(),
        *ending.everything(start),
        {"name": "gulls", "prefab": "gulls",
         "components": {"transform3d.Position": xyz(start[0] + 26, 0, start[1] - 30)}},
        *[{"name": f"plan_{name}", "prefab": f"plan_{name}"} for name in book.PLANS],
    ]
