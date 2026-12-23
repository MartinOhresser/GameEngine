"""The first age of games/ilot, step by step: what the player is asked, what is there to do it with, and what
it gives. Each step is a toggle, `step_<name>`, on from the action `begin_<name>` to `done_<name>`; the words
on the screen (hud.py), the marks in the world and the things to use follow it.

The day follows the story: each step has its hour, and the sun slides there while the player works."""

import json
import math

import ambiance
import make_island as isle

from kit import (add, bind, entity, on, press, rgb, tag, there_while, toggle, track, watch, while_on, xyz)

# name, the hour the day goes to (it goes on counting: 30 is 6 the next morning), ticks after the step before
STEPS = [
    ("wake", 6.7, 0), ("axe", 7.0, 40), ("fire", 7.4, 70), ("rod", 8.2, 150), ("fish", 9.6, 70), ("wood", 12.0, 150),
    ("cabin", 15.4, 60), ("night", 20.9, 160), ("maelle", 30.9, 60), ("boat", 33.5, 40), ("beacon", 38.8, 160),
    ("end", 43.6, 1),
]
NAMES = [name for name, _, _ in STEPS]
WAKES_AT = 6.1
AMOUNT = "reserve.Reserve.amount"
VALUE = "rules.Number.value"


def during(name):
    return while_on(f"step_{name}")


def on_ground(at, height=0.0, **more):
    return {"transform3d.Position": xyz(at[0], 0, at[1]), "terrain3d.OnGround": {"offset": height, **more}}


def usable(prompt, action, at, *more, radius=0.8, height=0.4, **fields):
    """Something to look at and to use: a point over the ground with a prompt."""
    return entity(None, on_ground(at, height), {
        "collision3d.Sphere": {"radius": radius},
        "interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, **fields}}, *more)


def store(kind, amount=0, top=99):
    return entity(kind, tag(kind), {"reserve.Reserve": {"kind": kind, "amount": amount, "max": top}})


def spend(action, kind, price, done, refused="lacking"):
    return {"reserve.Purchase": {"action": action, "kind": kind, "price": price, "done_action": done,
                                 "refused_action": refused}}


def number(name):
    return entity(name, tag(name), {"rules.Number": {}})


def flag(name, turned_on, off=None):
    return entity(name, tag(name), toggle(turned_on, off))


def spark(near=4.0):
    """The look of a mark: a small golden ball, that goes out once whoever it calls is near."""
    return {"mesh3d.Sphere": {"radius": 0.075}, "mesh3d.Material": {**rgb(0xFFD25A), "glow": 1.3},
            "collision3d.Sphere": {"radius": near}, "collision3d.Sensor": {},
            **bind("collision3d.Sensor.inside", "mesh3d.Material.alpha", out_low=255, out_high=0)}


def mark(name, at, height, *when, near=4.0):
    """A golden point that floats over what the step is about."""
    return entity(f"mark_{name}", on_ground(at, height), {
        **spark(near),
        "tween2d.Track": {"field": "terrain3d.OnGround.offset", "keys": 3, "t0": 0, "v0": height, "t1": 50,
                          "v1": height + 0.18, "t2": 100, "v2": height, "loop": True}}, *when)


def burst(name, at, height, action, count, **fields):
    """A handful of particles when an action comes."""
    return entity(name, on_ground(at, height), {"particles3d.Emitter": {
        "action": action, "burst": count, "rate": 0, **fields}})


# --------------------------------------------------------------------------- what lies on the sand
def found(name, model, kind, at, *more, scale=1.0, yaw=0, radius=0.55):
    """Something to pick up: it swells a little when looked at."""
    return entity(name, on_ground(at, lean=1), {
        "transform3d.Rotation": {"yaw": yaw}, "model3d.Model": {"model": model, "scale": scale},
        "collision3d.Sphere": {"radius": radius},
        "interact3d.Usable": {"prompt": f"do.{kind}", "action": f"got_{kind}", "vanish": True, "source": kind,
                              "field": AMOUNT}},
        bind("interact3d.Usable.aimed", "model3d.Model.scale", out_low=scale, out_high=round(scale * 1.15, 3)), *more)


def washed_up(start):
    """Wood and stones along the beach, the first ones right before the eyes."""
    x, z = start
    wood = [(x + 3.4, z - 7.0), (x - 1.6, z - 5.4), (x + 1.4, z - 11.5)]
    stones = [(x + 1.0, z - 4.2), (x - 2.6, z - 9.2), (x + 3.0, z - 13)]
    for i, along in enumerate((-22, -29, -35, -41, -58, -66, 8, 14, 21, 28)):
        wood.append((isle.coast(z + along, 3.5 + 2.5 * (i % 3)), z + along))
        stones.append((isle.coast(z + along + 3, 2 + 3 * (i % 2)), z + along + 3))
    nuts = [(x - 0.9, z - 7.6), (x - 7.4, z - 12.5), (x - 9, z - 25), (x - 6, z + 8)]
    return [
        *[found(f"driftwood_{i + 1}", f"bois_flotte_{'abcd'[i % 4]}", "wood", at, scale=1.05, yaw=47 * i, radius=0.8)
          for i, at in enumerate(wood)],
        *[found(f"stone_{i + 1}", f"galets_{'abc'[i % 3]}", "stone", at, scale=1.5, yaw=80 * i)
          for i, at in enumerate(stones)],
        *[found(f"coconut_{i + 1}", f"noix_de_coco_{'abc'[i % 3]}", "coconut", at, scale=1.2, yaw=60 * i, radius=0.5)
          for i, at in enumerate(nuts)],
    ]


# ------------------------------------------------------------------------------------- the places
def places(start):
    x, z = start
    return {
        "bench": (x - 3.6, z - 11.4), "fire": isle.hearth(start),
        "rope": (isle.coast(z - 16.5, 2.2), z - 16.5), "shore": (isle.coast(z - 21, 0.6), z - 21),
        "wreck": (isle.coast(z - 50, 5) + 1.0, z - 50), "boat": (isle.coast(z - 5, 0.8), z - 5),
        "maelle": (isle.coast(z - 8.5, 5.5), z - 8.5),
    }


def bench(at):
    """A flat rock where the first tools are made, each in three strikes."""
    made = []
    for name, prompt, when in (("axe", "knap", ("step_axe",)), ("rod", "tie", ("step_rod", False, "has_rope"))):
        made += [
            usable(prompt, f"knap_{name}", at, while_on(*when), height=0.5),
            mark(f"bench_{name}", at, 1.5, there_while(*when)), number(f"knapped_{name}"),
            entity(None, add(f"knap_{name}", f"knapped_{name}", VALUE, 1)),
            entity(None, watch(f"knapped_{name}", VALUE, f"{name}_made", 3)),
            entity(None, press(f"{name}_made", f"done_{name}")),
        ]
    return [
        entity("bench", on_ground(at, -0.1), {
            "transform3d.Rotation": {"yaw": 25}, "model3d.Model": {"model": "rocher_b", "scale": 1.15},
            "collision3d.Sphere": {"radius": 0.55}, "collision3d.Solid": {}}),
        *made,
        burst("knap_chips", at, 0.75, "knap_axe", 16, lifetime=0.6, speed=2.6, speed_spread=1, spread=120, gravity=9,
              size=0.035, end_size=0.02, glow=0.8, **rgb(0xFFE0A0), **rgb(0x9A9AA0, "end_")),
        entity(None, add("axe_made", "wood", AMOUNT, -1)), entity(None, add("axe_made", "stone", AMOUNT, -2)),
        entity(None, add("rod_made", "rope", AMOUNT, -1)),
    ]


def fire(at):
    """The hearth: two logs, a spark that is rubbed for, then flames that cook and that keep the night away."""
    burning = there_while("fire_lit")
    flames = ambiance.fire(at)
    for one in flames:
        if "blend.Key" not in one["components"]:
            one["components"].update(burning)
    return [
        entity("fire", on_ground(at, lean=1), {
            "model3d.Model": {"model": "feu_de_camp"}, "model3d.Switch": {"part": "allume", "off": "eteint"}},
            bind("toggle.Toggle.on", "model3d.Switch.on", "fire_lit")),
        *flames, flag("fire_lit", "lights"), flag("two_logs", "logs_laid"), flag("fire_fed", "night_is_fed", "slept"),
        # Lighting it.
        entity(None, spend("feed", "wood", 1, "fed")), number("logs"), entity(None, add("fed", "logs", VALUE, 1)),
        entity(None, watch("logs", VALUE, "logs_laid", 2)),
        usable("feed", "feed", at, while_on("step_fire", False, "two_logs", True)),
        entity("ember", tag("ember"), {"reserve.Reserve": {"kind": "heat", "amount": 0, "max": 1, "drain": 0.12}}),
        usable("rub", "rub", at, while_on("two_logs", False, "fire_lit", True), source="ember", field=AMOUNT, value=0.24),
        entity(None, watch("ember", AMOUNT, "lights", 0.9)), entity(None, press("lights", "done_fire", 60)),
        entity("first_smoke", on_ground(at, 0.3), {"particles3d.Emitter": {
            "rate": 0, "lifetime": 1.6, "speed": 0.8, "spread": 14, "size": 0.05, "end_size": 0.22, "wind": 0.4,
            "shape": 4, **rgb(0x8A8488), **rgb(0xA8A2A6, "end_")}},
            bind(AMOUNT, "particles3d.Emitter.rate", "ember", out_high=26), there_while("fire_lit", inverse=True)),
        burst("first_flames", at, 0.3, "lights", 60, lifetime=0.9, speed=3, speed_spread=1.5, spread=70, gravity=1,
              size=0.09, end_size=0.02, glow=1.4, glow_end=1, **rgb(0xFFD070), **rgb(0xE0400E, "end_")),
        # The fish on it.
        entity(None, watch("fish", AMOUNT, "enough_fish", 2), during("fish")), flag("caught_enough", "enough_fish"),
        flag("can_grill", "enough_fish", "grills"), usable("grill", "grill", at, while_on("can_grill")),
        entity(None, spend("grill", "fish", 1, "grills")), entity(None, press("grills", "grilled", 200)),
        flag("on_fire", "grills", "eats"), flag("cooked", "grilled", "eats"),
        entity("fish_on_fire", on_ground(at, 0.75), {
            "transform3d.Rotation": {"yaw": 50, "roll": 90}, "model3d.Model": {"model": "dorade", "scale": 0.8}},
            there_while("on_fire")),
        usable("eat", "eats", at, while_on("cooked"), height=0.6), entity(None, press("eats", "done_fish", 50)),
        # The night.
        number("night_logs"), entity(None, add("fed", "night_logs", VALUE, 1), during("night")),
        entity(None, watch("night_logs", VALUE, "night_is_fed", 2)),
        usable("feed", "feed", at, while_on("step_night", False, "fire_fed", True)),
        burst("fed_flares", at, 0.4, "fed", 24, lifetime=1.4, speed=2.2, speed_spread=1, spread=50, gravity=-0.5,
              size=0.035, end_size=0.012, glow=1.2, glow_end=1, **rgb(0xFFD678), **rgb(0xD6360A, "end_")),
        mark("fire", at, 1.5, there_while("step_fire")), mark("fire_grill", at, 1.9, there_while("can_grill")),
        mark("fire_night", at, 1.9, there_while("step_night", False, "fire_fed", True)),
    ]


def ropes(at, wreck):
    return [
        found("rope_ashore", "debris_d", "rope", at, there_while("step_rod"), scale=1.3),
        mark("rope", at, 1.2, there_while("step_rod", False, "has_rope", True)), flag("has_rope", "got_rope"),
        found("rope_wreck", "debris_d", "rope", (wreck[0] - 5.5, wreck[1] + 7.5), there_while("maelle_here"), scale=1.3),
        mark("rope_wreck", (wreck[0] - 5.5, wreck[1] + 7.5), 1.2, there_while("step_boat", False, "has_rope_wreck", True)),
        flag("has_rope_wreck", "got_rope", "slept"),
    ]


# ------------------------------------------------------------------------------------- the trees
def palms(start):
    """The palms that can be felled: smaller than the others, at the edge of the sand."""
    x, z = start
    spots = [(x - 9.5, z - 6.5), (x - 11.5, z - 1), (x - 9.5, z - 28), (x - 10.5, z + 5), (x - 9, z - 34),
             (x - 9.5, z + 11), (x - 8, z - 41), (x - 10.5, z + 17)]
    return [{"name": f"palm_to_fell_{i + 1}", "prefab": "young_palm", "components": {
        "transform3d.Position": xyz(at[0], 0, at[1])}} for i, at in enumerate(spots)] + [
        mark(f"palm_{i + 1}", at, 1.9, there_while("step_wood")) for i, at in enumerate(spots[:3])]


YOUNG = 0.8  # how big the palms that are felled are, next to the tall ones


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
    root |= {"scatter3d.Clearing": {"radius": 4.6}, "sound.OnChange": {
        "sound": "tree_falls", "field": "strike3d.Sturdy.falling", "crosses": True}}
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
            its["collision3d.Box"].update(width=2.2, depth=2.2)
        parts.append(one)
    del shaken["particles3d.Emitter"]["action"]
    parts += [entity(f"shaken_{i + 1}", json.loads(json.dumps(shaken)), {
        "strike3d.Stage": {"over": left - 0.2, "upto": left}}, unseen) for i, left in enumerate((0.8, 0.55, 0.3))]
    made["parts"] = scaled(parts, YOUNG) + [
        {"components": {"strike3d.Yield": {"source": "leaf", "field": AMOUNT, "amount": 2, "high": 2}}}]
    root["terrain3d.OnGround"]["offset"] = round(root["terrain3d.OnGround"]["offset"] * YOUNG, 3)
    return made


# ------------------------------------------------------------------------------- what is built
def needs(*stages):
    return [{"components": {"build3d.Supply": {"stage": stage, "kind": kind, "amount": amount}}}
            for stage, kinds in enumerate(stages) for kind, amount in kinds.items()]


def in_stage(first, last=None):
    made = {"build3d.InStage": {"first": first} | ({} if last is None else {"last": last})}
    if first > 0:
        made |= {"transform2d.Hidden": {}, "transform2d.Disabled": {}}
    return made


def piece(name, first, last=None, at=(0, 0, 0), **more):
    return entity(name, {"transform3d.Position": {}, "transform3d.Attach": xyz(*at)}, in_stage(first, last), more)


def modelled(name, model, first, last=None, at=(0, 0, 0), turned=None, **look):
    made = piece(name, first, last, at, **{"model3d.Model": {"model": model, **look}})
    if turned:
        made["components"]["transform3d.Attach"] |= {"around": False, **turned}
    return made


def wall(first, at, size):
    return piece(None, first, None, at, **{
        "collision3d.Box": {"width": size[0], "height": size[1], "depth": size[2]}, "collision3d.Solid": {}})


def stakes(half_x, half_z):
    return [piece(None, 0, 0, (sx * half_x, 0.3, sz * half_z), **{
        "mesh3d.Box": {"width": 0.08, "height": 0.8, "depth": 0.08}, "mesh3d.Material": rgb(0xB48C5C)})
        for sx in (-1, 1) for sz in (-1, 1)]


def site(name, ground, height, work, stages, parts, built):
    """Something built in stages. Around it, a zone that hands and hatchet reach but that stops no one; each
    blow puts its power into the work."""
    return {"schema_version": 1, "name": name, "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {},
        "collision3d.Box": {"width": ground[0], "height": 2 * height, "depth": ground[1]}, "collision3d.Sensor": {},
        "scatter3d.Clearing": {"radius": max(ground) / 2 + 0.6},
        "build3d.Site": {"stages": len(stages), "work": work, "width": ground[0], "depth": ground[1],
                         "supplied_action": "supplied", "stage_action": "stage_done", "built_action": built},
        "strike3d.Sturdy": {"material": "frame", "strength": 0, "hit_action": "knock"},
        "strike3d.Yield": {"field": "build3d.Site.effort", "amount": 1, "each_hit": True, "by_power": True}},
        "parts": needs(*stages) + parts}


DAYLIGHT, DAYLIGHT_HOURS = ambiance.indoors("cabin_light")
DAYLIGHT = {name.replace("__", "."): fields for name, fields in DAYLIGHT.items()}


def cabin():
    """The cabin that stays until the end: its floor, its frame, its walls and its roof."""
    floor = [wall(1, (0, 0.3, 0), (4.2, 0.75, 3.5)), wall(1, (0, 0.12, 2.05), (1.3, 0.55, 0.7))]
    walls = [wall(3, (0, 1.7, -1.7), (4.2, 2.4, 0.16)), wall(3, (-2.05, 1.7, 0), (0.16, 2.4, 3.4)),
             wall(3, (2.05, 1.7, 0), (0.16, 2.4, 3.4)), wall(3, (-1.35, 1.7, 1.75), (1.5, 2.4, 0.16)),
             wall(3, (1.35, 1.7, 1.75), (1.5, 2.4, 0.16))]
    part = {"transform3d.Position": {}}
    ready = ("step_night", False, "fire_fed")
    return site("cabin", (5.2, 5.4), 3.4, 5, [{"wood": 3}, {"wood": 4}, {"wood": 3, "leaf": 4}], [
        *stakes(2.3, 2.2), modelled("floor", "cabane_a", 1, 1), modelled("frame", "cabane_b", 2, 2),
        modelled("house", "cabane_c", 3), modelled("bed", "lit_palmes", 3, None, (-1.33, 0.68, -0.45)), *floor, *walls,
        entity("sleep", part, {
            "transform3d.Attach": xyz(0, 1.5, 1.7), "collision3d.Sphere": {"radius": 1.0},
            "interact3d.Usable": {"prompt": "do.sleep", "action": "sleep", "range": 4.5}}, while_on(*ready)),
        entity("mark_cabin", part, {
            "transform3d.Attach": xyz(0, 3.2, 2.6), **spark()}, there_while(*ready)),
        entity("daylight", part, {"transform3d.Attach": xyz(0, 1.9, 0), "light3d.PointLight": {"radius": 6}},
               DAYLIGHT, in_stage(3)),
        entity("lamp", part, {
            "transform3d.Attach": xyz(-0.9, 2.8, 2.4),
            "light3d.PointLight": {**rgb(0xFFB060), "radius": 7, "intensity": 1.1, "flicker": 0.12}},
            there_while("evening", False, "has_cabin")),
    ], "cabin_built")


def beacon():
    """A pile of wood taller than a man, seen from the open sea."""
    part, lit = {"transform3d.Position": {}}, there_while("beacon_lit")
    return site("beacon", (4.2, 4.2), 3, 6, [{"wood": 8}], [
        *stakes(1.9, 1.9),
        entity("pile", part, {"transform3d.Attach": {}, "model3d.Model": {"model": "grand_feu"},
                              "model3d.Switch": {"part": "allume", "off": "eteint"}}, in_stage(1),
               bind("toggle.Toggle.on", "model3d.Switch.on", "beacon_lit")),
        piece("body", 1, None, (0, 1.2, 0), **{"collision3d.Capsule": {"radius": 1.1, "height": 2.6},
                                               "collision3d.Solid": {}}),
        piece("torch", 1, None, (0, 1.2, 0), **{
            "collision3d.Sphere": {"radius": 1.9},
            "interact3d.Usable": {"prompt": "do.light", "action": "lights_beacon", "range": 4.5}} | while_on(
                "night_falls", False, "beacon_lit", True)),
        *[entity(f"beacon_{name}", part, lit, {"transform3d.Attach": xyz(0, height, 0), "particles3d.Emitter": fields})
          for name, (height, fields) in ambiance.blaze(2.2, 4.6).items()],
        entity("beacon_roars", part, there_while("beacon_lit"), {
            "transform3d.Attach": xyz(0, 1.2, 0), "sound.Loop": {"sound": "fire_big", "fade": 1.5},
            "sound3d.Source": {"full": 3, "reach": 45}}),
        entity("beacon_light", part, lit, {"transform3d.Attach": xyz(0, 3.2, 0), "light3d.PointLight": {
            **rgb(0xFF8A3A), "radius": 34, "intensity": 2.4, "flicker": 0.2}}),
    ], "beacon_built")


def boat():
    """Maelle's boat, once she is there: stove in, planked again, then afloat. Its first stage waits for
    her: nothing is seen, and only the story moves it on."""
    made = site("boat", (2.0, 4.4), 1.4, 4, [{}, {"plank": 3}, {"plank": 3, "rope": 1}], [
        entity("boat_waits", tag("boat_waits"), {"build3d.Supply": {"stage": 0, "kind": "story", "amount": 1}}),
        modelled("stove_in", "barque_a", 1, 1, (0, -0.1, 0), {"roll": 20, "pitch": -4}),
        modelled("planked", "barque_b", 2, 2, (0, -0.05, 0), {"roll": 8}),
        modelled("afloat", "barque", 3),
        piece("hull", 1, None, (0, 0.4, 0), **{"collision3d.Box": {"width": 1.4, "height": 0.9, "depth": 3.8},
                                               "collision3d.Solid": {}}),
    ], "boat_built")
    made["components"] |= tag("boat") | while_on("maelle_here")
    return made


def board():
    """A plank of the wreck, still sound: the hatchet frees it."""
    return {"schema_version": 1, "name": "board", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "terrain3d.OnGround": {"offset": 0.3},
        "model3d.Model": {"model": "barque_epave_planche", "scale": 1.2},
        "collision3d.Box": {"width": 2.3, "height": 0.7, "depth": 0.36},
        "collision3d.Solid": {},
        "strike3d.Sturdy": {"material": "wood", "strength": 5, "vanish": True, "hit_action": "chop",
                            "broken_action": "board_off"},
        "strike3d.Yield": {"source": "plank", "field": AMOUNT, "amount": 2}}, "parts": []}


def boards(wreck):
    x, z = wreck
    spots = [(x - 6.8, z + 5.4, 20), (x - 4.6, z + 6.3, 70), (x - 2.2, z + 6.9, -15), (x - 8.6, z + 3.6, 110)]
    return [{"name": f"board_{i + 1}", "prefab": "board", "components": {
        "transform3d.Position": xyz(at[0], 0, at[1]), "transform3d.Rotation": {"yaw": at[2] + 90, "pitch": 14}}}
        for i, at in enumerate(spots)] + [
        mark(f"board_{i + 1}", at, 1.5, there_while("step_boat", False, "has_planks", True))
        for i, at in enumerate(spots[:3])]


def plan(name, order, ground, height, model):
    """A page of the notebook: its ghost, green where it may stand, red where it may not."""
    def shown(when, **more):
        return {"transform3d.Position": {}, "transform2d.Hidden": {}, "build3d.Ghost": {"when": when, **more}}

    edges = [((0, 0.06, sz * ground[1] / 2), (ground[0], 0.05, 0.08)) for sz in (-1, 1)] + [
        ((sx * ground[0] / 2, 0.06, 0), (0.08, 0.05, ground[1])) for sx in (-1, 1)]
    parts = [entity(None, shown(when), {"model3d.Model": {"model": model, **rgb(tint), "opacity": 0.5, "glow": 0.35}})
             for when, tint in ((1, 0x9CFFB8), (2, 0xFF6A54))]
    parts += [entity(None, shown(when, **xyz(*at)), {
        "mesh3d.Box": {"width": size[0], "height": size[1], "depth": size[2]},
        "mesh3d.Material": {**rgb(tint), "glow": 0.8}})
        for when, tint in ((1, 0x7CFFA0), (2, 0xFF5A46)) for at, size in edges]
    return {"schema_version": 1, "name": f"plan_{name}", "components": {
        "build3d.Plan": {"order": order, "prefab": name, "width": ground[0], "depth": ground[1], "height": height,
                         "left": 1, "uneven": 0.7}, **during(name)}, "parts": parts}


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


# How Maelle holds herself: a set of clips each, in the order of the game's list.
MOODS = ["waits", "hails", "stands"]


def moods():
    """She sits on the sand; when someone comes she gets up, turns to them and waves; then she stands, breathing,
    her eyes on them."""
    def clip(mood, animation, **more):
        return entity(None, {"animation3d.Clip": {"set": mood, "animation": animation, **more}})

    def becomes(mood, action):
        return entity(None, on(action, "maelle", "animation3d.Animator.set", MOODS.index(mood)))

    return [
        clip("waits", "asseoir", undo=True), clip("hails", "saluer", fade=0.35), clip("stands", "repos", fade=0.4),
        *[clip(mood, "marche", priority=1, field="animation3d.Animator.moving", min=0.25) for mood in MOODS],
        entity(None, watch("maelle", "animation3d.Heading.near", "maelle_sees", 1)), becomes("hails", "maelle_sees"),
        entity(None, press("maelle_sees", "maelle_waved", 330)), becomes("stands", "maelle_waved"),
        becomes("stands", "talk"),
    ]


def maelle(at, boat_at):
    """She is there at the second dawn, by her boat."""
    return [
        flag("maelle_here", "slept"),
        entity("maelle", on_ground(at), {
            "transform3d.Rotation": {"yaw": -75}, "model3d.Model": {"model": "maelle"},
            "animation3d.Animator": {"set": MOODS[0]},
            "animation3d.Heading": {"turn": 110, "toward": "walker", "within": 13},
            "collision3d.Capsule": {"radius": 0.35, "height": 1.7}, "collision3d.Solid": {}},
            tag("maelle"), there_while("maelle_here")),
        *moods(),
        usable("talk", "talk", at, while_on("step_maelle", False, "talking", True), height=1.1, range=4),
        mark("maelle", at, 2.3, there_while("step_maelle", False, "talking", True)),
        flag("talking", "talk", "talked"),
        entity(None, press("talked", "let_go")), entity(None, press("talked", "done_maelle")),
        # Her boat, that waited out of sight for her.
        {"name": "boat", "prefab": "boat", "components": {
            "transform3d.Position": xyz(boat_at[0], 0.0, boat_at[1]), "transform3d.Rotation": {"yaw": 80}}},
        entity(None, on("slept", "boat_waits", "build3d.Supply.brought", 1)),
        entity(None, press("slept", "boat_comes", 3)), entity(None, on("boat_comes", "boat", "build3d.Site.effort", 50)),
        entity(None, press("boat_built", "done_boat", 40)), flag("has_planks", "planks_ready"),
        entity(None, watch("plank", AMOUNT, "planks_ready", 6), during("boat")),
        mark("boat", boat_at, 2.0, there_while("step_boat", False, "has_planks")),
    ]


# ---------------------------------------------------------------------------------- the last scene
def ending(start):
    """The beacon burns: seen from where the player woke up, a day goes by, and a raft answers."""
    x, z = start
    raft_z = z - 30
    far, near = isle.coast(raft_z) + 95, isle.coast(raft_z) + 13
    seen = [("transform3d.Position.x", x + 1.5), ("transform3d.Position.z", z - 4), ("fps3d.Look.yaw", -28),
            ("fps3d.Look.pitch", 2)]
    comes = track(None, "transform3d.Position.x", "last_view", [(0, far), (1080, near)], let_go=False)
    return [
        flag("beacon_lit", "lights_beacon"), entity(None, press("lights_beacon", "done_beacon", 130)),
        entity(None, press("begin_end", "hold_still")), entity(None, press("begin_end", "go_dark")),
        entity(None, press("begin_end", "last_view", 70)), entity(None, press("last_view", "go_light", 20)),
        *[entity(None, on("last_view", "walker", field, round(value, 2))) for field, value in seen],
        entity(None, on("last_view", "day", "tween2d.Settle.rate", 0)),
        entity("a_day_goes_by", track("day", "blend.Blend.now", "last_view", [(0, 43.2), (420, 44.6), (1080, 56.8)])),
        flag("raft_comes", "last_view"),
        entity("raft", {"transform3d.Position": xyz(far, -0.1, raft_z), "transform3d.Rotation": {"yaw": 90},
                        "model3d.Model": {"model": "radeau", "scale": 1.3}}, comes, there_while("raft_comes")),
        entity("raft_lamp", {
            "transform3d.Position": xyz(far, 2.6, raft_z), "mesh3d.Sphere": {"radius": 0.16},
            "mesh3d.Material": {**rgb(0xFFD890), "glow": 3},
            "light3d.PointLight": {**rgb(0xFFC070), "radius": 12, "intensity": 1.6}}, comes, there_while("raft_comes")),
        entity(None, press("last_view", "title_end", 420)), entity(None, press("title_end", "done_end")),
    ]


# ------------------------------------------------------------------------------------- the thread
def thread():
    """One step after the other, the hours that go with them, and what makes each one done."""
    made = []
    for i, (name, hour, wait) in enumerate(STEPS):
        first = {"on": True} if i == 0 else {}
        made.append(entity(f"step_{name}", tag(f"step_{name}"), toggle(f"begin_{name}", f"done_{name}", **first)))
        if i > 0:
            made.append(entity(None, press(f"done_{NAMES[i - 1]}", f"begin_{name}", wait)))
            made.append(entity(None, on(f"begin_{name}", "day", "tween2d.Settle.toward", hour)))
    return made + [
        *[store(kind) for kind in ("wood", "stone", "leaf", "fish", "rope", "plank", "coconut")],
        # Three pieces of wood, and two stones.
        flag("wood_found", "found_wood"), entity(None, watch("wood", AMOUNT, "found_wood", 3), during("wake")),
        entity(None, watch("stone", AMOUNT, "done_wake", 2), while_on("step_wake", False, "wood_found")),
        # Enough for the cabin.
        flag("wood_ready", "enough_wood"), entity(None, watch("wood", AMOUNT, "enough_wood", 10), during("wood")),
        entity(None, watch("leaf", AMOUNT, "done_wood", 4), while_on("step_wood", False, "wood_ready")),
        # The notebook, whenever there is something to place from it.
        flag("may_plan", "opens_book", "placed"), entity(None, press("begin_cabin", "opens_book")),
        entity(None, press("logs_ready", "opens_book")),
        flag("has_cabin", "cabin_built"), entity(None, press("cabin_built", "done_cabin", 90)),
        flag("has_beacon", "beacon_built"),
        # The night comes faster once all is ready for it, and the beacon waits for the dark.
        *[entity(None, on(when, "day", "tween2d.Settle.rate", rate)) for when, rate in (
            ("begin_night", 0.0025), ("slept", 0.0006), ("beacon_built", 0.006))],
        entity(None, on("beacon_built", "day", "tween2d.Settle.toward", 43.2)),
        flag("night_falls", "beacon_waited"), entity(None, press("beacon_built", "beacon_waited", 420)),
        flag("has_logs", "logs_ready"), entity(None, watch("wood", AMOUNT, "logs_ready", 8), during("beacon")),
        # Something is being built.
        flag("building", "work_begins", "work_ends"),
        *[entity(None, press(start, end)) for start, end in (
            ("placed", "work_begins"), ("begin_boat", "work_begins"), ("cabin_built", "work_ends"),
            ("boat_built", "work_ends"), ("beacon_built", "work_ends"))],
        flag("evening", "dusk", "dawn"),
        *[entity(None, press(start, end)) for start, end in (("begin_night", "dusk"), ("begin_beacon", "dusk"),
                                                             ("slept", "dawn"), ("last_view", "dawn"))],
        # A night in the cabin.
        entity(None, press("sleep", "hold_still")), entity(None, press("sleep", "go_dark")),
        entity(None, press("sleep", "slept", 110)), entity(None, on("slept", "day", "blend.Blend.now", 29.7)),
        entity(None, on("slept", "day", "tween2d.Settle.toward", 30.4)),
        entity(None, press("slept", "go_light", 40)), entity(None, press("slept", "let_go", 90)),
        entity(None, press("slept", "done_night", 100)),
    ]


def prefabs():
    return [young_palm(), board(), cabin(), beacon(), boat(), gulls(),
            plan("cabin", 0, (5.2, 5.4), 3, "cabane_c"), plan("beacon", 1, (4.2, 4.2), 2, "grand_feu")]


def everything(start):
    at = places(start)
    return [
        *thread(), *washed_up(start), *bench(at["bench"]), *ropes(at["rope"], at["wreck"]), *fire(at["fire"]),
        *DAYLIGHT_HOURS, *palms(start), *boards(at["wreck"]), *maelle(at["maelle"], at["boat"]), *ending(start),
        mark("shore", at["shore"], 1.8, there_while("step_fish", False, "caught_enough", True), near=6),
        {"name": "gulls", "prefab": "gulls",
         "components": {"transform3d.Position": xyz(start[0] + 26, 0, start[1] - 30)}},
        {"name": "plan_cabin", "prefab": "plan_cabin"}, {"name": "plan_beacon", "prefab": "plan_beacon"},
    ]
