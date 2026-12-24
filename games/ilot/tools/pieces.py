"""What the scripts of games/ilot put together: things to use, golden points, counters, building sites. Nothing here
knows the story."""

from atmosphere import works
from kit import add, bind, entity, rgb, tag, there_while, toggle, xyz  # noqa: F401

AMOUNT = "reserve.Reserve.amount"
VALUE = "rules.Number.value"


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


# --------------------------------------------------------------------------- what lies on the ground
def found(name, model, kind, at, *more, scale=1.0, yaw=0, radius=0.55):
    """Something to pick up: it swells a little when looked at."""
    return entity(name, on_ground(at, lean=1), {
        "transform3d.Rotation": {"yaw": yaw}, "model3d.Model": {"model": model, "scale": scale},
        "collision3d.Sphere": {"radius": radius},
        "interact3d.Usable": {"prompt": f"do.{kind}", "action": f"got_{kind}", "vanish": True, "source": kind,
                              "field": AMOUNT}},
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


def site(name, ground, height, work, stages, parts, built, knock="knock"):
    """Something built in stages. Around it, a zone that hands and mallet reach but that stops no one; each
    blow puts its power into the work. Nothing else is of its material: only the mallet works it."""
    return {"schema_version": 1, "name": name, "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "tag.Tag": {"tag": name},     # (what tells its stages looks for it)
        "collision3d.Box": {"width": ground[0], "height": 2 * height, "depth": ground[1]}, "collision3d.Sensor": {},
        "scatter3d.Clearing": {"radius": max(ground) / 2 + 0.6},
        "build3d.Site": {"stages": len(stages), "work": work, "width": ground[0], "depth": ground[1],
                         "supplied_action": "supplied", "stage_action": "stage_done", "built_action": built},
        "strike3d.Sturdy": {"material": "works", "strength": 0, "hit_action": knock},
        "strike3d.Yield": {"field": "build3d.Site.effort", "amount": 1, "each_hit": True, "by_power": True}},
        "parts": needs(*stages) + parts + works(name, ground, stages)}
