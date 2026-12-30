"""A rowboat one gets into, rows stroke by stroke and gets out of, with a place on the bench for someone else.

    prefabs = [rowboat({"radius": 60, "soft": 12}, ((0, 0.55, -1.05), {"ride3d.Seat": {"y": 0}}))]
    walker = {**walker, **rider(leave="cancel", drop=1.2)}

It answers to `boat`, and floats on a water3d.Water. What a game hears: board, stroke, in_time, aground, bump. Its models are
`barque` (whose part `rames_rangees` is seen while nobody rows) and the oars as their rower sees them, `rame_vue_d` and
`rame_vue_g`: games/gestes3d/tools/make_models.py. See docs/GESTES.md."""

from .entities import bind, entity, tag, xyz

ROWLOCK = (0.738, 0.741, 0.14)
HELD = {"min": 1, "max": 1}
UNDER = 0.26  # how deep its keel is
SHORT = 14  # degrees of the sweep towards the bow: more, and the hands leave the view between strokes


def rowboat(stays, bench, oars=None, full_speed=2.6, manned=True, there=None, boards=None):
    """The prefab: the hull, the seat of who rows, the bench before it, and the oars with the hands on them.

    stays: the waters it is kept in (boat3d.Within); bench: (where, components) of what is on the bench, or of the bench itself;
    oars: other numbers of boat3d.Oars; full_speed: the one its wake is widest at; manned: it is rowed as soon as someone sits
    there, or the game says when; there: components of the hull and of what is seen of it, for a boat that is not there yet;
    boards: when one may get on, in place of `while nobody sits there`."""
    there = there or {}
    def part(name, at, yaw=0, **more):
        return entity(name, {"transform3d.Position": {}, "transform3d.Attach": dict(xyz(*at), yaw=yaw, around=False)}, more)

    def oar(side, model, field):
        name = "oar_" + field
        return [
            # The blade is 1.5 along the oar: it leaves a ring, and splashes as it goes in.
            part(name, (side * ROWLOCK[0], ROWLOCK[1], ROWLOCK[2]), 0 if side > 0 else 180, **{
                "water3d.Wake": {"width": 0.35, "step": 0.25, "life": 2.2, "grow": 0.15,
                                 "strength": 0.75, "full_speed": 1.2, "offset_x": 1.5,
                                 "touch": 0.02},
                "particles3d.Emitter": dict(
                    {"rate": 0, "burst": 14, "action": "stroke", "lifetime": 0.55,
                     "lifetime_spread": 0.4, "speed": 1.6, "speed_spread": 0.6, "pitch": 75,
                     "spread": 70, "gravity": 7, "size": 0.05, "end_size": 0.03, "area_z": 0.3,
                     "offset_x": 1.5}, red=235, green=245, blue=248, end_red=235, end_green=245,
                    end_blue=248),
                **tag(name), "model3d.Model": {"model": model},
                "bind.ShownWhen": dict(HELD, source="ride3d.Seat.taken", **{"from": "boat"})}),
            # The blade goes from the bow to the stern in the water, and comes back over it.
            entity(name + "_sweeps", bind("boat3d.Oars." + field, "transform3d.Attach.yaw", "boat", name,
                                          low=-1, high=1, out_low=SHORT if side > 0 else 180 - SHORT,
                                          out_high=-34 if side > 0 else 214)),
            entity(name + "_dips", bind("boat3d.Oars.%s_dip" % field, "transform3d.Attach.roll", "boat", name,
                                        out_low=3, out_high=-20)),
        ]
    hull = {
        "tag.Tag": {"tag": "boat"},
        "transform3d.Position": {}, "transform3d.Rotation": {}, "transform3d.Velocity": {},
        "water3d.Floats": {"offset": -UNDER, "span": 2.6, "lean": 0.8},
        # Its outline at the waterline: dry, so that the sea is not drawn on its planks.
        "water3d.Foam": {"width": 0.94, "depth": 3.96, "front": 0, "back": 0.52, "dry": True,
                         "reach": 0.28, "strength": 0.75},
        "water3d.Wake": {"width": 0.6, "step": 0.5, "life": 5, "grow": 0.18, "strength": 0.8,
                         "full_speed": full_speed, "offset_z": 1.7, "touch": 0.5},
        "boat3d.Hull": {"length": 3.9, "width": 1.6, "aground_action": "aground",
                        "bump_action": "bump"},
        "boat3d.Oars": {"action": "act", "manned": False, "stroke_action": "stroke",
                        "beat_action": "in_time", **(oars or {})},
        "boat3d.Within": stays,
        "ride3d.Seat": {"y": 0.5, "z": 0.62},
        "collision3d.Box": {"width": 1.4, "height": 0.8, "depth": 3.7}, "collision3d.Solid": {},
        **(bind("ride3d.Seat.taken", "boat3d.Oars.manned", copy=True) if manned else {}), **there,
    }
    return {"schema_version": 1, "name": "boat", "components": hull, "parts": [
        part("boat_drawn", (0, 0, 0), 180, **{
            "model3d.Model": {"model": "barque"},
            "model3d.Switch": {"off": "rames_rangees"},
            "bind.Bind": {"source": "ride3d.Seat.taken", "target": "model3d.Switch.on",
                          "from": "boat", "copy": True}, **there}),
        part("bench", bench[0], 180, **bench[1]),
        # What is looked at to get on: away once someone is on, or it would hide everything else.
        part("boat_board", (0, 0.5, 0), **{
            "tag.Tag": {"tag": "board"},
            "collision3d.Box": {"width": 1.7, "height": 1.1, "depth": 4.1},
            "interact3d.Usable": {"prompt": "do.board", "action": "board", "range": 3.2},
            **(boards or {"bind.ShownWhen": {"source": "ride3d.Seat.taken", "from": "boat", "min": 0, "max": 0}})}),
    ] + oar(1, "rame_vue_d", "right") + oar(-1, "rame_vue_g", "left")}


def rider(leave, drop, **more):
    """What someone needs to sit in it. leave: the action that gets off; drop: how far down the ground may be; more: other fields of
    ride3d.Rider, such as the actions it tells."""
    return {"ride3d.Rider": {
        "board": "board", "leave": leave, "seat": "boat", "range": 5, "sit": 0.05, "move_time": 0.7, "turned": "fps3d.Look.yaw",
        "step_out": 3, "drop": drop, **more}}
