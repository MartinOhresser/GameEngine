"""Trees that are felled: notched by the first blows, they crack, tip over away from who strikes and break into logs.

    prefabs = [fellable_palm(yaw=-9, scale=1.2)]

What a game hears: hit (of the arm that strikes, strike3d.Swing), falling, thud, taken. The models are named as those of
games/ilot/models, the sounds as those of its make_sounds.py."""

LOGS = (1.7, 3.2, 4.7)  # how far from the foot each one lies, metres


def colour(red_green_blue):
    return dict(zip(("red", "green", "blue"), red_green_blue))


def part(name, at, tipped=None, stage=None, **more):
    """A piece of a tree (strike3d), a part of its prefab: held at `at` (x, y, z) from its pivot, it
    tips over with it by `tipped` degrees, and is there only while the tree's share left is in `stage`
    (over, upto)."""
    attach = dict(zip(("x", "y", "z"), at)) | more.pop("turn", {})
    components = {"transform3d.Position": {}, "transform3d.Attach": attach}
    if tipped is not None:
        components["strike3d.Topple"] = {"angle": tipped, "give": 1.8 if stage else 0}
    if stage:
        components["strike3d.Stage"] = {"over": stage[0], "upto": stage[1]}
    return {"name": name, "components": components | more}


def heard(sound, action, **more):
    return {"sound.Sound": {"sound": sound, "action": action} | more,
            "sound3d.Source": {"full": 4, "reach": 45}}


def fellable_palm(yaw, scale, who="walker", name="fellable_palm"):
    """The prefab of a palm that four blows of a hatchet fell (strike3d): notched, it cracks, tips over away from who struck and
    breaks into a stump and three logs, each of which counts one in the rules.Number of `who` as they walk over it. The whole
    is not turned: a Topple's fall is read in its owner's frame, so only the model is, its notch
    (at +z, 1.2 times its scale up) towards yaw."""
    lift = 0.25  # the pivot above the ground, so that a log lies on it
    standing_yet = (0, 1)
    root = {
        "transform3d.Position": {},
        "terrain3d.OnGround": {"offset": lift},
        "tag.Tag": {"tag": "palm"},
        "strike3d.Sturdy": {"material": "wood", "strength": 8, "fall": 2.2, "falling_action": "falling",
                            "broken_action": "thud"},
        **heard("axe_1", "hit", variants=4, pitch_spread=0.05)}
    made = [
        # The trunk as it stands: whole, then notched by the first blow, then deeper.
        *[part(piece, (0, -0.1 - lift, 0), 88, stage, turn={"yaw": yaw},
               **{"model3d.Model": {"model": model, "scale": scale}})
          for piece, model, stage in (("palm_model", "palmier_a", (0.8, 1)),
                                     ("palm_notched", "palmier_entaille_a", (0.5, 0.8)),
                                     ("palm_notched_deep", "palmier_entaille_b", (0, 0.5)))],
        # What stops the walker and takes the blows, from the foot up: it tips over away from them.
        part("palm_body", (0, 3.5 - lift, 0), 88, standing_yet,
             **{"collision3d.Capsule": {"radius": 0.3, "height": 7}, "collision3d.Solid": {}}),
        part("palm_stump", (0, -0.1 - lift, 0), turn={"yaw": yaw}, **{"model3d.Model": {"model": "souche"}}),
        # The crown: leaves come down as it cracks and goes.
        part("palm_crown", (0, 5.9, 0), 88, standing_yet,
             **{"particles3d.Emitter": {
                 "rate": 0, "burst": 34, "action": "falling", "lifetime": 3, "speed": 0.7, "pitch": -20,
                 "spread": 360, "gravity": 1.1, "drag": 0.6, "wander": 1.4, "area_x": 2.4, "area_y": 0.8,
                 "area_z": 2.4, "size": 0.2, "end_size": 0.2, "shape": 3, "spin": 220, **colour((96, 142, 62)),
                 "end_red": 148, "end_green": 146, "end_blue": 70, "vary": 0.25}},
             **heard("tree_falls", "falling")),
        # A few leaves shaken loose by each blow.
        part("palm_shaken", (0, 5.9, 0), stage=standing_yet,
             **{"particles3d.Emitter": {
                 "rate": 0, "burst": 3, "action": "hit", "lifetime": 3.5, "speed": 0.3, "spread": 360,
                 "gravity": 0.9, "drag": 1.5, "wander": 0.8, "area_x": 2.4, "area_y": 0.6, "area_z": 2.4,
                 "size": 0.16, "end_size": 0.16, "shape": 3, "spin": 160, **colour((94, 122, 52)),
                 "end_red": 124, "end_green": 112, "end_blue": 56, "vary": 0.25}}),
    ]
    # The dust of the trunk and of the crown as they reach the ground.
    for piece, far in (("palm_dust", 2.4), ("palm_dust_far", 5.4)):
        made.append(part(piece, (0, far, 0), 88, **{"particles3d.Emitter": {
            "rate": 0, "burst": 55, "action": "thud", "lifetime": 1.1, "speed": 2.2, "speed_spread": 1.4,
            "spread": 360, "drag": 2.6, "gravity": 0.5, "area_x": 0.6, "area_y": 2.8, "area_z": 0.2,
            "size": 0.07, "end_size": 0.24, "size_spread": 0.7, "shape": 4, "vanish": 0.7,
            **colour((150, 124, 92)), "end_red": 164, "end_green": 140, "end_blue": 108, "vary": 0.2}}))
    # The logs, hidden in the trunk until it is down, lie where it fell.
    for number, far in enumerate(LOGS, 1):
        log = f"log_{number}"
        made.append(part(log, (0, far, 0), 90, (-1, 0), **{
            "model3d.Model": {"model": "rondin"},
            "collision3d.Box": {"width": 0.6, "height": 1.3, "depth": 0.6},
            "collision3d.Sensor": {"action": "taken", "field": "rules.Number.value", "value": 1,
                                   "source": who, "vanish": True}}))
    return {"schema_version": 1, "name": name, "components": root, "parts": made}
