"""Things a player builds with their hands: a site that waits for what it is made of, brought in several trips and seen in heaps
on the ground, worked with a tool, stage after stage, then taken down for a part of what it took. A house, a kiln, a bridge pier, a
machine. Made of the module build3d (the plan, the site, what it gives back), strike3d (the tool), model3d and collision3d.

    BUILDS = Sites(heaps={"brick": ("brick_pile", 1.0, 0.7, (0, 9))}, hard={"brick": 8})
    prefabs = [BUILDS.site("kiln", (2, 2), 1.5, 4, [{"brick": 12}, {"clay": 3}], [
        *stakes(0.9, 0.9), modelled("walls", "kiln_walls", 1, 1), modelled("kiln", "kiln", 2)], "kiln_built", of="brick")]
    prefabs += [plan("kiln", 0, (2, 2), 1.5, "kiln", when=while_on("chosen_kiln"))]

A model is seen from a stage to another (modelled), stage 0 being the ground that waits. See docs/GAMEKIT.md."""

from .entities import entity, rgb, xyz


def needs(*stages):
    """What is to be brought at each stage: {resource: amount}."""
    return [{"components": {"build3d.Supply": {"stage": stage, "kind": kind, "amount": amount}}}
            for stage, kinds in enumerate(stages) for kind, amount in kinds.items()]


def in_stage(first, last=None):
    """There from a stage to another, or from then on."""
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
    """What stops who walks: a box, from a stage on."""
    return piece(None, first, None, at, **{
        "collision3d.Box": {"width": size[0], "height": size[1], "depth": size[2]}, "collision3d.Solid": {}})


def stakes(half_x, half_z, when=None, colour=0xB48C5C):
    """The four corners of a site that waits, or of a place that is there while `when` says so."""
    return [entity(None, {"transform3d.Position": {}, "transform3d.Attach": xyz(sx * half_x, 0.3, sz * half_z)}, when or in_stage(0, 0), {
        "mesh3d.Box": {"width": 0.08, "height": 0.8, "depth": 0.08}, "mesh3d.Material": rgb(colour)})
        for sx in (-1, 1) for sz in (-1, 1)]


def plan(name, order, ground, height, model, uneven=0.7, scale=1, stand=0, onto=None, when=None, builds=None):
    """The prefab plan_<name>: where it would stand, while it is the one chosen (when): its ghost, green where it may stand, red where
    it may not. onto: the kind of place it is added to (build3d.Mount), for what goes on something that stands already."""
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
        for when, tint in ((1, 0x7CFFA0), (2, 0xFF5A46)) for at, size in edges if not onto]
    return {"schema_version": 1, "name": f"plan_{name}", "components": {
        "build3d.Plan": {"order": order, "prefab": builds or name, "width": ground[0], "depth": ground[1], "height": height,
                         **({"on": onto} if onto else {"left": 1}), "uneven": uneven, **({"stand": stand} if stand else {})},
        "tag.Tag": {"tag": f"plan_{name}"}, **(when or {})}, "parts": parts}


class Sites:
    """How a game builds.

    heaps: {resource: (model, scale, how long along the side, from how many of it each heap more is seen)}, what lies on a site.
    hard: {material: the blows, by their power, that take down what is built of it}.
    carrier, stores: the tags of what is carried and of the common stock: where what is given back goes.
    works: the material of a site that is being built, that the tool of a builder alone works on; built_<material> once it stands.
    told: called with (name, ground, stages), gives parts more: what is heard and seen as each stage is done."""

    def __init__(self, heaps, hard, carrier="carried", stores="stores", works="works", told=None):
        self.looks, self.hard, self.carrier, self.stores, self.works, self.told = heaps, hard, carrier, stores, works, told

    def heaps(self, ground, stages):
        """What was brought and is not built with yet, in heaps along both sides of the ground: a heap more as there is more."""
        kinds = list(dict.fromkeys(kind for stage in stages for kind in stage))
        made, along = [], {-1: -ground[1] / 2, 1: -ground[1] / 2}
        for kind in kinds:
            most = sum(stage.get(kind, 0) for stage in stages)
            model, scale, long, froms = self.looks[kind]
            for i, above in enumerate(one for one in froms if one < most):
                side = min(along, key=along.get)
                along[side] += long + 0.1
                made.append(entity(f"brought_{kind}_{i + 1}", {
                    "transform3d.Position": {}, "terrain3d.OnGround": {"lean": 1}, "model3d.Model": {"model": model, "scale": scale},
                    "transform3d.Attach": {**xyz(side * (ground[0] / 2 - 0.35), 0, along[side] - long / 2), "around": False, "yaw": 90 if long > 0.8 else 20},
                    "build3d.Heap": {"kind": kind, "above": above}, "transform2d.Hidden": {}, "transform2d.Disabled": {}}))
        return made

    def site(self, name, ground, height, work, stages, parts, built, knock="knock", of="wood", tears=None, whole=None):
        """Something built in stages, with what is brought to it. Around it, a zone that hands and tool reach but that stops no
        one; each blow of the tool puts its power into the work. Built, it is what it is made of (`of`): the tool that suits
        takes it down (`<name>_down`), and a part of what it took is given back; what is only laid there comes back whole.
        whole: the box (width, height, depth) that this tool meets, for what has things to use that stick out of its ground."""
        zone = {"transform3d.Position": {}, "transform3d.Attach": {}, "collision3d.Sensor": {},
                "collision3d.Box": {"width": ground[0], "height": 2 * height, "depth": ground[1]}}
        return {"schema_version": 1, "name": name, "components": {
            "transform3d.Position": {}, "transform3d.Rotation": {}, "tag.Tag": {"tag": name},     # (what tells its stages looks for it)
            "scatter3d.Clearing": {"radius": max(ground) / 2 + 0.6},
            "build3d.Site": {"stages": len(stages), "work": work, "width": ground[0], "depth": ground[1],
                             "supplied_action": "supplied", "lacking_action": "site_hungry", "stage_action": "stage_done", "built_action": built},
            "build3d.Salvage": {"work": self.hard[of], "carrier": self.carrier, "to": self.stores, "action": f"{name}_down", "whole": True},
            "strike3d.Sturdy": {"material": self.works, "strength": 0, "hit_action": knock},
            "strike3d.Yield": {"field": "build3d.Site.effort", "amount": 1, "each_hit": True, "by_power": True}},
            "parts": needs(*stages) + [
                entity("yard", zone, in_stage(0, len(stages) - 1)),
                # (one who stands on its ground is inside that zone, and sees nothing of it: they look down at this one)
                entity("yard_floor", zone, {"collision3d.Box": {"width": ground[0], "height": 1.1, "depth": ground[1]}}, in_stage(0, len(stages) - 1)),
                entity("whole", zone, {"collision3d.Box": dict(zip(("width", "height", "depth"), whole))} if whole else {}, in_stage(len(stages)), {
                    "strike3d.Sturdy": {"material": f"built_{of}", "strength": 0, "hit_action": f"torn_{tears or of}"},
                    "strike3d.Yield": {"source": name, "field": "build3d.Salvage.effort", "amount": 1, "each_hit": True, "by_power": True}}),
                *self.heaps(ground, stages)] + parts + (self.told(name, ground, stages) if self.told else [])}
