"""The first age of games/ilot, step by step: what the player is asked, what is there to do it with, and what
it gives. Each step is a toggle, `step_<name>`, on from the action `begin_<name>` to `done_<name>`; the words
on the screen (hud.py), the marks in the world and the things to use follow it.

The day follows the story: each step has its hour, and the sun slides there while the player works."""

import json
import math
import random

import ambiance
import maelle
import make_island as isle
import sea
import settle

from kit import (add, bind, entity, on, press, rgb, tag, there_while, toggle, track, watch, while_on, xyz)

# name, the hour the day goes to (it goes on counting: 30 is 6 the next morning), ticks after the step before
STEPS = [
    ("wake", 6.7, 0), ("axe", 7.0, 40), ("fire", 7.4, 70), ("rod", 8.2, 150), ("fish", 9.6, 70),
    ("shelter", 17.8, 150), ("camp", 20.9, 160),
    ("wood", 36.0, 60), ("cabin", 39.4, 60), ("night", 44.9, 160),
    ("sign", 55.2, 60), ("boat", 57.5, 40), ("sail", 58.4, 40), ("raft", 59.4, 20), ("home", 61.0, 20),
    ("settle", 63.4, 60), ("beacon", 64.4, 60), ("end", 67.6, 1),
]
DAWN = 5.7              # the hour of the morning one wakes up at
EVENING = 16.9          # when it is said that the sun goes down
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
    stones += strewn(start)
    nuts = [(x - 0.9, z - 7.6), (x - 7.4, z - 12.5), (x - 9, z - 25), (x - 6, z + 8)]
    return [
        *[found(f"driftwood_{i + 1}", f"bois_flotte_{'abcd'[i % 4]}", "wood", at, scale=1.05, yaw=47 * i, radius=0.8)
          for i, at in enumerate(wood)],
        *[found(f"stone_{i + 1}", f"caillou_{'abc'[i % 3]}", "stone", at, scale=1.7, yaw=80 * i)
          for i, at in enumerate(stones)],
        *[found(f"coconut_{i + 1}", f"noix_de_coco_{'abc'[i % 3]}", "coconut", at, scale=1.2, yaw=60 * i, radius=0.5)
          for i, at in enumerate(nuts)],
    ]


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
        "bench": (x - 3.6, z - 11.4), "fire": isle.hearth(start),
        "rope": (isle.coast(z - 16.5, 2.2), z - 16.5), "shore": (isle.coast(z - 21, 0.6), z - 21),
        "wreck": (isle.coast(z - 50, 5) + 1.0, z - 50), "boat": (isle.coast(z - 43, -0.3), z - 43),
        "maelle": (isle.coast(z - 8.5, 5.5), z - 8.5),
    }


def bench(at):
    """A flat rock where the first tools are made, each in three strikes."""
    made = []
    for name, prompt, when in (("axe", "knap", ("step_axe",)), ("rod", "tie", ("step_rod", False, "rod_ready"))):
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
        entity(None, add("rod_made", "wood", AMOUNT, -1)), flag("rod_ready", "rod_stocked"),
        entity(None, watch("wood", AMOUNT, "rod_stocked", 1), while_on("step_rod", False, "has_rope")),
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
        *cooking(at),
        # The nights.
        flag("camp_fed", "camp_is_fed"),
        *[one for step, logs, enough, ready in (
            ("camp", "camp_logs", "camp_is_fed", "camp_fed"), ("night", "night_logs", "night_is_fed", "fire_fed")) for one in (
            number(logs), entity(None, add("fed", logs, VALUE, 1), during(step)), entity(None, watch(logs, VALUE, enough, 2)),
            usable("feed", "feed", at, while_on(f"step_{step}", False, ready, True)),
            mark(f"fire_{step}", at, 1.9, there_while(f"step_{step}", False, ready, True)))],
        burst("fed_flares", at, 0.4, "fed", 24, lifetime=1.4, speed=2.2, speed_spread=1, spread=50, gravity=-0.5,
              size=0.035, end_size=0.012, glow=1.2, glow_end=1, **rgb(0xFFD678), **rgb(0xD6360A, "end_")),
        mark("fire", at, 1.5, there_while("step_fire")), mark("fire_grill", at, 1.9, there_while("can_grill")),
    ]


COOKS = 25 * 60         # ticks a fish takes over the fire
SPIT = 0.92             # how high it hangs, in metres
ON_SPIT = {1: -0.27, 2: 0.27}   # the fish, along the spit


def cooking(at):
    """The fish of the first meal: each is put on the spit, browns there in plain sight, and is eaten."""
    made = [
        entity(None, watch("fish", AMOUNT, "enough_fish", 2), during("fish")), flag("caught_enough", "enough_fish"),
        flag("can_grill", "enough_fish", "puts_2"), usable("grill", "grill", at, while_on("can_grill"), radius=0.6),
        entity(None, spend("grill", "fish", 1, "grills")),
        # The first goes on the free side.
        entity(None, press("grills", "puts_1"), while_on("on_spit_1", True)),
        entity(None, press("grills", "puts_2"), while_on("on_spit_1", False, "on_spit_2", True)),
        flag("spit_up", "grills"), {"name": "spit", "prefab": "spit", "components": on_ground(at)},
        number("cooked"), number("eaten"), entity(None, watch("eaten", VALUE, "well_fed", len(ON_SPIT))),
        entity(None, press("well_fed", "done_fish", 50)),
    ]
    for one in ON_SPIT:
        made += [
            flag(f"on_spit_{one}", f"puts_{one}", f"eats_{one}"), flag(f"done_{one}", f"cooked_{one}", f"eats_{one}"),
            entity(f"cooks_{one}", tag(f"cooks_{one}"), {"rules.Number": {}},
                   track(None, VALUE, f"puts_{one}", [(0, 0), (COOKS, 1)], smooth=False, end_action=f"cooked_{one}")),
            entity(None, press(f"cooked_{one}", "fish_ready")), entity(None, press(f"eats_{one}", "eats")),
            *[entity(None, bind(VALUE, f"model3d.Model.{channel}", f"cooks_{one}", f"spit_fish_{one}", low=0.15, out_low=255,
                                out_high=brown)) for channel, brown in (("red", 176), ("green", 104), ("blue", 52))],
        ]
    return [*made, entity(None, add("fish_ready", "cooked", VALUE, 1)), entity(None, add("eats", "eaten", VALUE, 1))]


def spit():
    """Two forked sticks and a third across, over the hearth, with a place for each fish."""
    part = {"transform3d.Position": {}}
    bark, seen = {"mesh3d.Material": {**rgb(0x6B4A30)}}, there_while("spit_up")

    def stick(at, length, thick=0.025, **turned):
        return entity(None, part, seen, bark, {
            "transform3d.Attach": {**xyz(*at), "around": False, **turned}, "mesh3d.Cylinder": {"radius": thick, "height": length}})

    parts = [stick((0, SPIT, 0), 1.9, 0.018, roll=90)]
    for side in (-1, 1):
        parts += [stick((side * 0.8, SPIT / 2, 0), SPIT), stick((side * 0.8, SPIT + 0.05, 0.05), 0.18, 0.018, pitch=35),
                  stick((side * 0.8, SPIT + 0.05, -0.05), 0.18, 0.018, pitch=-35)]
    for one, along in ON_SPIT.items():
        parts += [
            entity(f"spit_fish_{one}", part, tag(f"spit_fish_{one}"), {
                "transform3d.Attach": {**xyz(along, SPIT - 0.09, 0), "around": False, "yaw": 90},
                "model3d.Model": {"model": "dorade", "scale": 1.1}}, there_while(f"on_spit_{one}")),
            entity(None, part, {
                "transform3d.Attach": xyz(along, SPIT + 0.1, 0), "particles3d.Emitter": {
                    "rate": 0, "lifetime": 1.8, "speed": 0.6, "spread": 14, "size": 0.12, "end_size": 0.42, "size_spread": 0.35,
                    "wind": 0.4, "wander": 0.2, "shape": 4, "appear": 0.2, "vanish": 0.2, "opacity": 0.2, "opacity_end": 0.0,
                    **rgb(0xE8E2DA), **rgb(0xC8C4C2, "end_")}},
                bind(VALUE, "particles3d.Emitter.rate", f"cooks_{one}", low=0.35, out_high=18), there_while(f"on_spit_{one}")),
            entity(None, part, {
                "transform3d.Attach": xyz(along, SPIT, 0), "collision3d.Sphere": {"radius": 0.3},
                "interact3d.Usable": {"prompt": "do.eat", "action": f"eats_{one}"}}, while_on(f"done_{one}"))]
    return {"schema_version": 1, "name": "spit", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {"yaw": -14}, "terrain3d.OnGround": {}}, "parts": parts}


def ropes(at, wreck):
    return [
        found("rope_ashore", "debris_d", "rope", at, there_while("step_rod"), scale=1.3),
        mark("rope", at, 1.2, there_while("step_rod", False, "has_rope", True)), flag("has_rope", "got_rope"),
        found("rope_wreck", "debris_d", "rope", (wreck[0] - 5.5, wreck[1] + 7.5), there_while("step_boat"), scale=1.3),
        mark("rope_wreck", (wreck[0] - 5.5, wreck[1] + 7.5), 1.2, there_while("step_boat", False, "has_rope_wreck", True)),
        flag("has_rope_wreck", "got_rope", "slept"),
    ]


# ------------------------------------------------------------------------------------- the trees
def palms(start):
    """The palms that can be felled: smaller than the others, at the edge of the sand."""
    x, z = start
    spots = [(x - 9.5, z - 6.5), (x - 11.5, z - 1), (x - 9.5, z - 28), (x - 10.5, z + 5), (x - 9, z - 34),
             (x - 9.5, z + 11), (x - 8, z - 41), (x - 10.5, z + 17), (x - 14, z - 31), (x - 13.5, z - 10),
             (x - 14.5, z + 8), (x - 12, z + 23)]
    standing = lambda i: {"bind.ShownWhen": {"from": f"palm_to_fell_{i}", "source": "renew.Spot.state", "min": 2, "max": 2,
                                             "also_from": "wants_palms", "also": "toggle.Toggle.on", "also_min": 1, "also_max": 1}}
    return [entity(f"palm_to_fell_{i + 1}", on_ground(at), tag(f"palm_to_fell_{i + 1}"), {
        # Felled, another comes from the stump, once nobody is there to see it.
        "renew.Spot": {"prefab": "young_palm", "after": GROWS, "source": "walker", "away": UNSEEN,
                       "spent": "strike3d.Sturdy.broken"},
        "scatter3d.Clearing": {"radius": 4.6}}) for i, at in enumerate(spots)] + [
        mark(f"palm_{i + 1}", (at[0] + 0.7, at[1]), 1.9, standing(i + 1)) for i, at in enumerate(spots[:6])] + [
        # They are pointed at while their wood and their leaves are asked for.
        flag("wants_palms", "calls_palms", "calls_no_palm"), *[entity(None, press(start, end)) for start, end in (
            ("begin_shelter", "calls_palms"), ("shelter_stocked", "calls_no_palm"), ("begin_wood", "calls_palms"),
            ("done_wood", "calls_no_palm"))]]


GROWS, UNSEEN = 600, 25  # seconds for a palm to come back, and how far the player has to be, in metres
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


def shelter():
    """The first roof: palm leaves on a frame of branches. One sleeps there the first night."""
    part, by = {"transform3d.Position": {}}, SHELTER
    half, high, front, back = 1.4 * by, 1.9 * by, 1.0 * by, -1.1 * by
    long, leans = math.hypot(high, front - back), math.degrees(math.atan2(front - back, high))
    bark = {"mesh3d.Material": {**rgb(0x7A5636)}}

    def branch(at, length, thick=0.06, **turned):
        made = piece(None, 1, 1, at, **bark, **{"mesh3d.Cylinder": {"radius": thick, "height": length}})
        made["components"]["transform3d.Attach"].update({"around": False, **turned})
        return made

    ready = ("step_camp", False, "camp_fed")
    return site("shelter", (4.6, 3.4), 2.4, 4, [{"wood": 4}, {"leaf": 6}], [
        *stakes(2.0, 1.5),
        *[one for side in (-1, 1) for one in (
            branch((side * half, high / 2, front), high),
            branch((side * half, high / 2, (front + back) / 2), long, 0.05, pitch=leans))],
        branch((0, high, front), 2 * half + 0.7, roll=90), branch((0, high / 2, 0), 2 * half + 0.5, 0.04, roll=90),
        modelled("roof", "abri_palmes", 2, scale=by),
        entity("nap", part, {
            "transform3d.Attach": xyz(0, 0.7, 0), "collision3d.Sphere": {"radius": 1.1},
            "interact3d.Usable": {"prompt": "do.sleep", "action": "camp_sleep", "range": 4.5}}, while_on(*ready)),
        entity("mark_shelter", part, {"transform3d.Attach": xyz(0, 2.9, 1.2), **spark()}, there_while(*ready)),
    ], "shelter_built")


SHELTER = 1.25          # how big it is, next to its model
DAYLIGHT = {name: ambiance.indoors(f"{name}_light") for name in ("cabin", "cabin_two")}  # what a light wears, its hours


def cabin_parts(name):
    """What a cabin is made of: its floor, its frame, its walls and its roof, and the light in it."""
    floor = [wall(1, (0, 0.3, 0), (4.2, 0.75, 3.5)), wall(1, (0, 0.12, 2.05), (1.3, 0.55, 0.7))]
    walls = [wall(3, (0, 1.7, -1.7), (4.2, 2.4, 0.16)), wall(3, (-2.05, 1.7, 0), (0.16, 2.4, 3.4)),
             wall(3, (2.05, 1.7, 0), (0.16, 2.4, 3.4)), wall(3, (-1.35, 1.7, 1.75), (1.5, 2.4, 0.16)),
             wall(3, (1.35, 1.7, 1.75), (1.5, 2.4, 0.16))]
    part = {"transform3d.Position": {}}
    return [
        *stakes(2.3, 2.2), modelled("floor", "cabane_a", 1, 1), modelled("frame", "cabane_b", 2, 2),
        modelled("house", "cabane_c", 3), modelled("bed", "lit_palmes", 3, None, (-1.33, 0.68, -0.45)), *floor, *walls,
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
    ready = ("step_night", False, "fire_fed")
    return site("cabin", (5.2, 5.4), 3.4, 5, [{"wood": 3}, {"wood": 4}, {"wood": 3, "leaf": 4}], [
        *cabin_parts("cabin"),
        entity("sleep", part, {
            "transform3d.Attach": xyz(0, 1.5, 1.7), "collision3d.Sphere": {"radius": 1.0},
            "interact3d.Usable": {"prompt": "do.sleep", "action": "sleep", "range": 4.5}}, while_on(*ready)),
        entity("mark_cabin", part, {
            "transform3d.Attach": xyz(0, 3.2, 2.6), **spark()}, there_while(*ready)),
    ], "cabin_built")


def cabin_two():
    """The same for Maelle, of planks, that the wreck gives."""
    third = settle.CABIN_PLANKS // 3
    return site("cabin_two", (5.2, 5.4), 3.4, 6, [
        {"plank": third, "wood": 4}, {"plank": third, "wood": 4, "rope": 1}, {"plank": third, "leaf": 6, "rope": 1}],
        cabin_parts("cabin_two"), "cabin_two_built")


def her():
    """Maelle, with what she is spoken to by."""
    made = maelle.prefab(when=there_while("raft_there"))
    made["parts"] += [settle.ear(),
                      settle.over_her("ship", spark(2.5), there_while("step_settle", False, "wreck_told", True)),
                      settle.over_her("thanks", spark(2.5), there_while("cabin_two_waits"))]
    return made


BEACON_WOOD, BOAT_PLANKS = 20, 12


def beacon():
    """A pile of wood taller than a man, seen from the open sea."""
    part, lit = {"transform3d.Position": {}}, there_while("beacon_lit")
    return site("beacon", (4.2, 4.2), 3, 6, [{"wood": BEACON_WOOD}], [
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
    """The boat of the wreck, stove in, that lies there from the first day; planked again when its step comes. Once it is
    mended its site is empty, and the one that floats (sea.boat) is there instead."""
    made = site("wreck_boat", (2.0, 4.4), 1.4, 4, [{"plank": 4}, {"plank": 4}, {"plank": 4, "rope": 1}], [
        modelled("stove_in", "barque_a", 0, 1, (0, -0.1, 0), {"roll": 20, "pitch": -4}),
        modelled("planked", "barque_b", 2, 2, (0, -0.05, 0), {"roll": 8}),
        piece("hull", 0, 2, (0, 0.4, 0), **{"collision3d.Box": {"width": 1.4, "height": 0.9, "depth": 3.8},
                                            "collision3d.Solid": {}}),
    ], "boat_built")
    made["components"] |= tag("wreck_boat") | during("boat")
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
    spots = [(*settle.by_the_wreck(wreck, along, out), yaw) for along, out, yaw in (
        (-6.3, 5.2, 20), (-3.6, 5.9, 70), (-0.9, 5.9, -15), (1.8, 5.4, 110), (4.4, 4.8, 35), (6.8, 3.6, 80))]
    return [{"name": f"board_{i + 1}", "prefab": "board", "components": {
        "transform3d.Position": xyz(at[0], 0, at[1]), "transform3d.Rotation": {"yaw": at[2] + 90, "pitch": 14}}}
        for i, at in enumerate(spots)] + [
        mark(f"board_{i + 1}", at, 1.5, there_while("step_boat", False, "has_planks", True))
        for i, at in enumerate(spots)]


def plan(name, order, ground, height, model, step=None, uneven=0.7, scale=1):
    """A page of the notebook: its ghost, green where it may stand, red where it may not."""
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
                         "left": 1, "uneven": uneven}, **tag(f"plan_{name}"), **during(step or name)}, "parts": parts}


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


def wreck_boat(at):
    return [
        {"name": "wreck_boat", "prefab": "wreck_boat", "components": {
            "transform3d.Position": xyz(at[0], 0.0, at[1]), "transform3d.Rotation": {"yaw": 90}}},
        flag("has_planks", "planks_ready"), entity(None, watch("plank", AMOUNT, "planks_ready", BOAT_PLANKS), during("boat")),
        mark("boat", at, 2.0, there_while("step_boat", False, "has_planks")),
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
        entity("a_day_goes_by", track("day", "blend.Blend.now", "last_view", [(0, 67.2), (420, 68.6), (1080, 80.8)])),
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
        # Enough for the shelter, then for the cabin.
        flag("shelter_wood", "enough_for_shelter"), entity(None, watch("wood", AMOUNT, "enough_for_shelter", 4), during("shelter")),
        entity(None, watch("leaf", AMOUNT, "shelter_stocked", 6), while_on("step_shelter", False, "shelter_wood")),
        entity(None, press("shelter_stocked", "opens_book")), flag("has_shelter", "shelter_built"),
        flag("shelter_ready", "shelter_stocked"), flag("cabin_ready", "done_wood"),
        entity(None, press("shelter_built", "done_shelter", 90)),
        entity(None, watch("day", "blend.Blend.now", "evening_nears", EVENING), during("shelter")),
        # What is placed is told step by step.
        entity(None, press("placed", "cabin_placed"), during("cabin")), flag("cabin_sited", "cabin_placed"),
        flag("wood_ready", "enough_wood"), entity(None, watch("wood", AMOUNT, "enough_wood", 10), during("wood")),
        entity(None, watch("leaf", AMOUNT, "done_wood", 4), while_on("step_wood", False, "wood_ready")),
        # The notebook, whenever there is something to place from it.
        flag("book_due", "opens_book", "placed"), flag("may_plan", "shows_book", "hides_book"),
        *[entity(None, press(start, end)) for start, end in (
            ("opens_book", "shows_book"), ("placed", "hides_book"), ("hold_still", "hides_book"))],
        entity(None, press("let_go", "shows_book"), while_on("book_due")),
        entity(None, press("begin_cabin", "opens_book")),
        entity(None, press("logs_ready", "opens_book")),
        flag("has_cabin", "cabin_built"), entity(None, press("cabin_built", "done_cabin", 90)),
        flag("has_beacon", "beacon_built"),
        # The night comes faster once all is ready for it, and the beacon waits for the dark.
        *[entity(None, on(when, "day", "tween2d.Settle.rate", rate)) for when, rate in (
            ("begin_shelter", 0.0003), ("begin_camp", 0.0025), ("camp_slept", 0.0006), ("begin_night", 0.0025), ("slept", 0.0006),
            ("beacon_built", 0.006))],
        entity(None, on("beacon_built", "day", "tween2d.Settle.toward", 67.2)),
        flag("night_falls", "beacon_waited"), entity(None, press("beacon_built", "beacon_waited", 420)),
        flag("has_logs", "logs_ready"), entity(None, watch("wood", AMOUNT, "logs_ready", BEACON_WOOD), during("beacon")),
        # Something is being built.
        flag("building", "work_begins", "work_ends"),
        *[entity(None, press(start, end)) for start, end in (
            ("placed", "work_begins"), ("begin_boat", "work_begins"), ("shelter_built", "work_ends"), ("cabin_built", "work_ends"),
            ("boat_built", "work_ends"), ("cabin_two_built", "work_ends"), ("beacon_built", "work_ends"))],
        flag("evening", "dusk", "dawn"),
        *[entity(None, press(start, end)) for start, end in (("begin_camp", "dusk"), ("begin_night", "dusk"), ("begin_beacon", "dusk"),
                                                             ("camp_slept", "dawn"), ("slept", "dawn"), ("last_view", "dawn"))],
        # A night under the palm leaves, and the next in the cabin.
        *[one for sleep, slept, done, days in (("camp_sleep", "camp_slept", "done_camp", 1), ("sleep", "slept", "done_night", 2))
          for one in (
            entity(None, press(sleep, "hold_still")), entity(None, press(sleep, "go_dark")), entity(None, press(sleep, slept, 110)),
            entity(None, on(slept, "day", "blend.Blend.now", 24 * days + DAWN)),
            entity(None, on(slept, "day", "tween2d.Settle.toward", 24 * days + DAWN + 0.7)),
            entity(None, press(slept, "go_light", 40)), entity(None, press(slept, "let_go", 90)), entity(None, press(slept, done, 100)))],
    ]


def prefabs():
    return [young_palm(), board(), spit(), shelter(), cabin(), cabin_two(), beacon(), boat(), settle.wreck_prefab(), sea.boat(), her(), gulls(),
            plan("shelter", 3, (4.6, 3.4), 2, "abri_palmes", uneven=1, scale=SHELTER), plan("cabin", 0, (5.2, 5.4), 3, "cabane_c"), plan("beacon", 1, (4.2, 4.2), 2, "grand_feu"),
            plan("cabin_two", 2, (5.2, 5.4), 3, "cabane_c", "settle", 0.9)]


def everything(start):
    at = places(start)
    return [
        *thread(), *washed_up(start), *bench(at["bench"]), *ropes(at["rope"], at["wreck"]), *fire(at["fire"]),
        *[one for _, hours in DAYLIGHT.values() for one in hours], *palms(start), *boards(at["wreck"]), *wreck_boat(at["boat"]), *sea.everything(at["boat"], at["maelle"], mark),
        *settle.everything(at["wreck"], mark),
        *ending(start),
        mark("shore", at["shore"], 1.8, there_while("step_fish", False, "caught_enough", True), near=6),
        {"name": "gulls", "prefab": "gulls",
         "components": {"transform3d.Position": xyz(start[0] + 26, 0, start[1] - 30)}},
        {"name": "plan_shelter", "prefab": "plan_shelter"}, {"name": "plan_cabin", "prefab": "plan_cabin"}, {"name": "plan_beacon", "prefab": "plan_beacon"},
        {"name": "plan_cabin_two", "prefab": "plan_cabin_two"},
    ]
