"""What the scripts of games/ilot put together: things to use, counters, building sites. Nothing here
knows the story."""

import json
from pathlib import Path

from atmosphere import works
from kit import add, bind, entity, rgb, tag, there_while, toggle, xyz  # noqa: F401

AMOUNT = "reserve.Reserve.amount"
VALUE = "rules.Number.value"
KILOS = {"wood": 4, "plank": 2, "stone": 2, "big_stone": 6, "coconut": 1, "fish": 0.5, "dried": 0.5, "stick": 0.5, "rope": 0.5, "leaf": 0.25, "shell": 0.1,
         "coconut_open": 1, "cooked": 0.5, "shell_cooked": 0.1}


def on_ground(at, height=0.0, **more):
    return {"transform3d.Position": xyz(at[0], 0, at[1]), "terrain3d.OnGround": {"offset": height, **more}}


def carried(things):
    """The same things, now parts of what they are put on, wherever that is: (the parts, what has no place). Each keeps
    how far it was from (0, 0), and lies as high over the ground there."""
    parts, rest = [], []
    for one in things:
        own = one["components"]
        if "terrain3d.OnGround" not in own:
            rest.append(one)
            continue
        at = own["transform3d.Position"]
        own |= {"transform3d.Position": {}, "transform3d.Attach": xyz(at["x"], 0, at["z"])}
        if "toggle.ShownBy" in own:
            own.setdefault("transform2d.Hidden", {})
        if "toggle.ActiveBy" in own:
            own.setdefault("transform2d.Disabled", {})
        parts.append(one)
    return parts, rest


def usable(prompt, action, at, *more, radius=0.8, height=0.4, **fields):
    """Something to look at and to use: a point over the ground with a prompt."""
    return entity(None, on_ground(at, height), {
        "collision3d.Sphere": {"radius": radius},
        "interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, **fields}}, *more)


def taken(kind, many=1):
    """The fields of an interact3d.Usable that is picked up: so many of a kind for who has the strength left to carry them, and
    who is told when they have not (stores.carried)."""
    return {"source": kind, "field": AMOUNT, "value": many, "needs": KILOS[kind] * many, "needs_field": "reserve.Load.free",
            "needs_from": "carried", "refused_action": "too_loaded"}


def store(kind, amount=0, top=99):
    return entity(kind, tag(kind), {"reserve.Reserve": {"kind": kind, "amount": amount, "max": top}})


def spend(action, kind, price, done, refused="lacking"):
    return {"reserve.Purchase": {"action": action, "kind": kind, "price": price, "done_action": done,
                                 "refused_action": refused}}


def number(name):
    return entity(name, tag(name), {"rules.Number": {}})


def flag(name, turned_on, off=None, **more):
    return entity(name, tag(name), toggle(turned_on, off, **more))


def burst(name, at, height, action, count, **fields):
    """A handful of particles when an action comes."""
    return entity(name, on_ground(at, height), {"particles3d.Emitter": {
        "action": action, "burst": count, "rate": 0, **fields}})


# --------------------------------------------------------------------------- what lies on the ground
def found(name, model, kind, at, *more, scale=1.0, yaw=0, radius=0.55):
    """Something to pick up: it swells a little when looked at."""
    return entity(name, on_ground(at, lean=1), {
        "transform3d.Rotation": {"yaw": yaw}, "model3d.Model": {"model": model, "scale": scale},
        "collision3d.Sphere": {"radius": radius},
        "interact3d.Usable": {"prompt": f"do.{kind}", "action": f"got_{kind}", "vanish": True, **taken(kind)}},
        bind("interact3d.Usable.aimed", "model3d.Model.scale", out_low=scale, out_high=round(scale * 1.15, 3)), *more)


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


def stakes(half_x, half_z, when=None):
    """The four corners of a site that waits, or of a place that is there while `when` says so."""
    return [entity(None, {"transform3d.Position": {}, "transform3d.Attach": xyz(sx * half_x, 0.3, sz * half_z)}, when or in_stage(0, 0), {
        "mesh3d.Box": {"width": 0.08, "height": 0.8, "depth": 0.08}, "mesh3d.Material": rgb(0xB48C5C)})
        for sx in (-1, 1) for sz in (-1, 1)]


HEAPED = {      # what lies on a site, by kind: (model, scale, how long along the side, from how many)
    "wood": ("tas_rondins_a", ("buches_a", 1.1), 0.9, (0, 5, 11)), "plank": ("tas_planches_a", ("tas_planches_a", 0.6), 1.3, (0, 13)),
    "stone": ("tas_pierres_a", ("tas_pierres_a", 0.7), 0.7, (0, 9, 19)), "leaf": ("tas_feuilles_a", ("fibres_b", 1.1), 0.8, (0,)),
    "stick": ("tas_batons_a", ("bois_flotte_b", 0.5), 0.7, (0,)), "rope": ("corde", ("debris_d", 0.7), 0.5, (0,)),
}
MODELS = Path(__file__).resolve().parent.parent / "models"


def drawn(model, instead):
    """A model at its own size, or what takes its place until it is made: (its name, its scale)."""
    return (model, 1.0) if (MODELS / f"{model}.glb").exists() else instead


def bounds(model):
    """The corners of the box a model fills, at its own size: ((x, y, z), (x, y, z))."""
    data = (MODELS / f"{model}.glb").read_bytes()
    made = json.loads(data[20:20 + int.from_bytes(data[12:16], "little")])
    shapes = [made["accessors"][part["attributes"]["POSITION"]] for mesh in made["meshes"] for part in mesh["primitives"]]
    return tuple(min(one["min"][i] for one in shapes) for i in range(3)), tuple(max(one["max"][i] for one in shapes) for i in range(3))


def heaps(ground, stages):
    """What was brought and is not built with yet, in heaps along both sides of the ground: a heap more as there is more."""
    kinds = list(dict.fromkeys(kind for stage in stages for kind in stage))
    made, along = [], {-1: -ground[1] / 2, 1: -ground[1] / 2}
    for kind in kinds:
        most = sum(stage.get(kind, 0) for stage in stages)
        model, instead, long, froms = HEAPED[kind]
        model, scale = drawn(model, instead)
        for i, above in enumerate(one for one in froms if one < most):
            side = min(along, key=along.get)
            along[side] += long + 0.1
            made.append(entity(f"brought_{kind}_{i + 1}", {
                "transform3d.Position": {}, "terrain3d.OnGround": {"lean": 1}, "model3d.Model": {"model": model, "scale": scale},
                "transform3d.Attach": {**xyz(side * (ground[0] / 2 - 0.35), 0, along[side] - long / 2), "around": False, "yaw": 90 if long > 0.8 else 20},
                "build3d.Heap": {"kind": kind, "above": above}, "transform2d.Hidden": {}, "transform2d.Disabled": {}}))
    return made


HARD = {"wood": 10, "stone": 8}     # the blows, by their power, that take down what is built of it


def site(name, ground, height, work, stages, parts, built, knock="knock", of="wood", tears=None):
    """Something built in stages, with what is brought to it. Around it, a zone that hands and mallet reach but that stops no
    one; each blow of the mallet puts its power into the work. Built, it is what it is made of (`of`): the hatchet, or the
    pick, takes it down (`<name>_down`), and a part of what it took is given back; what is only laid there comes back whole."""
    zone = {"transform3d.Position": {}, "transform3d.Attach": {}, "collision3d.Sensor": {},
            "collision3d.Box": {"width": ground[0], "height": 2 * height, "depth": ground[1]}}
    return {"schema_version": 1, "name": name, "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "tag.Tag": {"tag": name},     # (what tells its stages looks for it)
        "scatter3d.Clearing": {"radius": max(ground) / 2 + 0.6},
        "build3d.Site": {"stages": len(stages), "work": work, "width": ground[0], "depth": ground[1],
                         "supplied_action": "supplied", "lacking_action": "site_hungry", "stage_action": "stage_done", "built_action": built},
        "build3d.Salvage": {"work": HARD[of], "carrier": "carried", "to": "stores", "action": f"{name}_down", "whole": True},
        "strike3d.Sturdy": {"material": "works", "strength": 0, "hit_action": knock},
        "strike3d.Yield": {"field": "build3d.Site.effort", "amount": 1, "each_hit": True, "by_power": True}},
        "parts": needs(*stages) + [
            entity("yard", zone, in_stage(0, len(stages) - 1)),
            # (one who stands on its ground is inside that zone, and sees nothing of it: they look down at this one)
            entity("yard_floor", zone, {"collision3d.Box": {"width": ground[0], "height": 1.1, "depth": ground[1]}}, in_stage(0, len(stages) - 1)),
            entity("whole", zone, in_stage(len(stages)), {
                "strike3d.Sturdy": {"material": f"built_{of}", "strength": 0, "hit_action": f"torn_{tears or of}"},
                "strike3d.Yield": {"source": name, "field": "build3d.Salvage.effort", "amount": 1, "each_hit": True, "by_power": True}}),
            *heaps(ground, stages)] + parts + works(name, ground, stages)}
