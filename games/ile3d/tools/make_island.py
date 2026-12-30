#!/usr/bin/env python3
"""The island of games/ile3d: its heights, where its forest and its palms grow, and the scene.

    python3 games/ile3d/tools/make_island.py      # needs numpy (WSL)
    python3 games/ile3d/tools/ambiance.py         # its sounds

Writes grids/*.json, scenes/beach.json and the "models" of game.json (run make_models.py first), and the sounds and words of
the felling. World units are metres, x to the right, z towards the
south; the bay opens to the east (+x). The sea is at height 0.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from ambiance import START, ambiance, skies
from gamekit import bay
from gamekit.bay import CELL, OFFING, SIZE, coast
from gamekit.relief import clearing, footprints, ground, stand
from gamekit.trees import colour, fellable_palm

GAME = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- the scene
DARK = 0x7A6C70  # what the stones of the shore are multiplied by: wet basalt


def hearth(eye):
    """Where the fire of the camp burns."""
    return (eye[0] - 2.8, eye[1] - 18)


def camp(eye):
    """The castaway's beach: placed by hand around where the player wakes up, looking north."""
    x, z = eye
    wreck = (coast(z - 50, 5) + 1.0, z - 50)
    fire = hearth(eye)
    shelter = (x - 7.3, z - 19.5)
    trunk = {"collision3d.Capsule": {"radius": 0.3, "height": 7}, "collision3d.Solid": {}}
    rock = {"collision3d.Sphere": {"radius": 1.1}, "collision3d.Solid": {}}
    return [
        stand("wreck", "epave", wreck, yaw=30, offset=-0.2),
        stand("shelter", "abri_palmes", shelter, yaw=78, scale=1.25),
        stand("fire", "feu_de_camp", fire, lean=1),
        # Two tall palms frame the view.
        {"name": "palm_near", "prefab": "fellable_palm",
         "components": {"transform3d.Position": {"x": round(x - 8.6, 2), "z": round(z - 14, 2)}}},
        stand("palm_behind", "palmier_c", (x - 11.5, z - 22), yaw=-60, scale=1.2, offset=-0.1, **trunk),
        # On the sand before the player.
        stand("log", "bois_flotte_a", (x + 3.6, z - 7.5), yaw=12, scale=1.7, lean=1),
        stand("coconut", "noix_de_coco_a", (x - 1.3, z - 5.6), yaw=40, scale=1.2),
        stand("coconut_far", "noix_de_coco_c", (x + 0.8, z - 10.5), yaw=200, scale=1.2),
        stand("crate_camp", "debris_a", (x - 3.9, z - 22), yaw=25),
        stand("crate", "debris_a", (coast(z - 24, 1.5), z - 24), yaw=60, lean=1),
        stand("barrel", "debris_b", (coast(z - 14, 1.0), z - 14), yaw=15, lean=1, scale=1.2),
        stand("planks", "debris_c", (coast(z - 11, 2.0), z - 11), yaw=80, lean=1, scale=1.3),
        stand("rope", "debris_d", (coast(z - 30, 4.0), z - 30), yaw=10, lean=1),
        # From the sea to where the player stands, then to the fire.
        *footprints("step", [(coast(z - 9, 1.5), z - 9), (x + 1.6, z - 4.5), (x + 0.4, z - 3.2), (x - 0.4, z - 6),
                        (x - 2.2, z - 15)]),
        # Boulders between the camp and the wreck.
        stand("boulder_1", "rocher_grand_a", (coast(z - 33, 6), z - 33), yaw=30, scale=1.0, tint=DARK, **rock),
        stand("boulder_2", "rocher_grand_b", (coast(z - 27, 2.5), z - 27), yaw=140, scale=0.8, tint=DARK, **rock),
        stand("boulder_3", "rocher_grand_c", (coast(z - 38, 8), z - 38), yaw=250, scale=0.9, tint=DARK, **rock),
        clearing(fire, 4.5), clearing(shelter, 4), clearing(wreck, 9, width=22, depth=11),
        clearing((x, z), 3), clearing((x + 3.6, z - 7.5), 2.5),
        # Nothing tall between the player and the view.
        clearing((x - 2, z - 16), 0, width=16, depth=44, scatter="palms"),
        clearing((x - 2, z - 16), 0, width=16, depth=44, scatter="young_palms"),
    ]


def player(start):
    """The one who walks the island, seen from their own eyes (fps3d), the hatchet in hand."""
    return [
        {"name": "walker", "components": {
            "transform3d.Position": {"x": round(start[0], 2), "y": 3, "z": start[1]},
            "transform3d.Velocity": {},
            "tag.Tag": {"tag": "walker"},
            "collision3d.Capsule": {"radius": 0.35, "height": 1.8},
            "collision3d.Contacts": {},
            # North, a little east, as the concept looks. The sea is at 0: waist deep at most.
            "fps3d.Look": {"yaw": -9},
            "fps3d.Walk": {"min_ground": -1.0},
            "rules.Number": {},  # the wood gathered
            "sound.Sound": {"sound": "take_wood_1", "variants": 3, "action": "taken", "pitch_spread": 0.05},
            "toggle.ActiveBy": {"toggle": "paused", "inverse": True}}},
        {"name": "camera", "components": {
            "transform3d.Position": {},
            "tag.Tag": {"tag": "eye"},
            "camera3d.Camera": {"fov": 62, "near_clip": 0.05, "far_clip": 3000},
            "fps3d.Eye": {"body": "walker", "height": 0.8},
            # The blows go where the eyes look; holding the button chops in rhythm.
            "strike3d.Swing": {"action": "strike", "tool": "hand", "hit_action": "hit", "hold": True,
                               "delay": 0.28, "rest": 0.65, "stop": 0.07, "windup": 0.6, "range": 2.6}}},
        # The tool in hand: its grip where the models' preview holds it.
        {"name": "hand", "components": {
            "tag.Tag": {"tag": "hand"},
            "model3d.Model": {"model": "hachette_pierre_vue", "scale": 0.67},
            "model3d.InView": {"x": 0.295, "y": -0.386, "z": -0.695, "yaw": 10, "pitch": -5, "roll": -1,
                               "fov": 50},
            "strike3d.Edge": {"material": "wood", "power": 2},
            # A blow that lands sends the hand back for an instant (seen wider, it looks farther).
            "rules.OnAction": {"action": "hit", "own": True, "field": "model3d.InView.fov",
                               "value": 9, "add": True},
            "tween2d.Settle": {"field": "model3d.InView.fov", "toward": 50, "rate": 0.16}}},
        # It dips with each step.
        {"name": "hand_dip", "components": {
            "bind.Bind": {"source": "fps3d.Eye.step_dip", "from": "eye", "target": "model3d.InView.z",
                          "onto": "hand", "low": 0, "high": 1, "out_low": -0.695, "out_high": -0.735}}},
        # The arm of the blow (Swing.swing: -0.6 wound up, 1 struck, 0 at rest) turns the hatchet.
        *[{"name": f"hand_{field}", "components": {
            "bind.Bind": {"source": "strike3d.Swing.swing", "from": "eye",
                          "target": f"model3d.InView.{field}", "onto": "hand",
                          "low": -0.6, "high": 1, "out_low": wound, "out_high": struck}}}
          # A side chop, edge first: raised on the right, then down and across to the middle of the
          # view, where the trunk that is aimed at stands. At rest (0) it is 3/8 of the way.
          for field, wound, struck in (("x", 0.34, 0.22), ("y", -0.42, -0.33), ("yaw", 2, 24),
                                       ("pitch", 22, -50), ("roll", -12, 18))],
        # Chips fly from where the blade meets the wood, back towards who strikes.
        {"name": "chips", "components": {
            "tag.Tag": {"tag": "chips"},
            "transform3d.Position": {},
            "transform3d.Rotation": {},
            "particles3d.Emitter": {
                "rate": 0, "burst": 18, "action": "hit", "lifetime": 0.8, "speed": 2.4, "speed_spread": 1.2,
                "pitch": 35, "spread": 100, "gravity": 9, "drag": 0.5, "size": 0.08, "end_size": 0.07,
                "size_spread": 0.5, "shape": 2, "spin": 600, **colour((196, 134, 72)), "end_red": 160,
                "end_green": 108, "end_blue": 64, "vary": 0.25}}},
        *[{"name": f"chips_{axis}", "components": {
            "bind.Bind": {"source": f"strike3d.Swing.hit_{axis}", "from": "eye",
                          "target": f"transform3d.Position.{axis}", "onto": "chips",
                          "low": -1000, "high": 1000, "out_low": -1000 + lower, "out_high": 1000 + lower}}}
          # The eye aims level with itself, the blade lands lower: the chips leave from there.
          for axis, lower in (("x", 0), ("y", -0.35), ("z", 0))],
        {"name": "chips_yaw", "components": {
            "bind.Bind": {"source": "strike3d.Sturdy.away", "from": "palm", "target": "transform3d.Rotation.yaw",
                          "onto": "chips", "low": -180, "high": 180, "out_low": 0, "out_high": 360}}},
        # A blow that lands holds the world for an instant and jolts the view; so does the trunk
        # as it reaches the ground.
        {"name": "blow", "components": {
            "transform2d.Hitstop": {"action": "hit", "ticks": 4},
            "camera3d.Shake": {"action": "hit", "amount": 0.3, "decay": 2}}},
        {"name": "ground_shakes", "components": {
            "camera3d.Shake": {"action": "thud", "amount": 0.55, "decay": 1.4}}},
        # The wood gathered.
        {"name": "wood", "components": {
            "transform2d.Position": {},
            "transform2d.Anchor": {"anchor_x": 0.0, "anchor_y": 0.0, "offset_x": 24, "offset_y": 20},
            "text2d.Text": {"font": "font", "string": "ile.wood", "size": 30, "screen": True},
            "bind.Bind": {"source": "rules.Number.value", "from": "walker", "target": "text2d.Text.value",
                          "low": 0, "high": 1000, "out_low": 0, "out_high": 1000}}},
        {"name": "dot", "components": {
            "transform2d.Position": {},
            "transform2d.Anchor": {"anchor_x": 0.5, "anchor_y": 0.5},
            "text2d.Text": {"font": "font", "string": "ile.dot", "size": 36, "pivot_x": 0.5, "pivot_y": 0.5,
                            "screen": True, "alpha": 170}}},
        # Escape pauses the walker and gives the pointer back.
        {"name": "pause", "components": {
            "tag.Tag": {"tag": "paused"},
            "toggle.Toggle": {"action": "menu"}}},
        # On a touch screen: a stick to walk, a finger elsewhere to look, a button to jump.
        {"name": "stick", "components": {
            "transform2d.Position": {},
            "transform2d.Anchor": {"anchor_x": 0.0, "anchor_y": 1.0, "offset_x": 180, "offset_y": -180},
            "touch_controls.TouchStick": {"action_x": "move_x", "action_y": "move_y", "radius": 90,
                                          "zone": 170}}},
        {"name": "jump_button", "components": {
            "transform2d.Position": {},
            "transform2d.Anchor": {"anchor_x": 1.0, "anchor_y": 1.0, "offset_x": -140, "offset_y": -140},
            "touch_controls.TouchButton": {"action": "jump", "width": 150, "height": 150}}},
        {"name": "strike_button", "components": {
            "transform2d.Position": {},
            "transform2d.Anchor": {"anchor_x": 1.0, "anchor_y": 1.0, "offset_x": -320, "offset_y": -140},
            "touch_controls.TouchButton": {"action": "strike", "width": 150, "height": 150}}},
        {"name": "look_zone", "components": {
            "transform2d.Position": {},
            "transform2d.Anchor": {"anchor_x": 0.5, "anchor_y": 0.5},
            "touch_controls.TouchDrag": {"action_x": "look_x", "action_y": "look_y", "scale": 0.8,
                                         "width": 4000, "height": 4000}}},
    ]


def write_prefab(prefab):
    (GAME / "prefabs").mkdir(exist_ok=True)
    (GAME / "prefabs" / f"{prefab['name']}.json").write_text(
        "// Written by tools/make_island.py: change it there.\n" + json.dumps(prefab, indent=2) + "\n",
        encoding="utf-8", newline="\n")


def sounds():
    """The sounds of the felling, copied from Ilot's: the hatchet in wood, the tree that cracks and
    comes down (its fall lasts as long as the Sturdy's), a log picked up."""
    (GAME / "sounds").mkdir(exist_ok=True)
    names = [f"axe_{i}" for i in range(1, 5)] + [f"take_wood_{i}" for i in range(1, 4)] + ["tree_falls"]
    for name in names:
        shutil.copyfile(GAME.parent / "ilot" / "sounds" / f"{name}.wav", GAME / "sounds" / f"{name}.wav")


def texts():
    """The few words of the screen; their font is in art/."""
    (GAME / "text").mkdir(exist_ok=True)
    for locale, wood in (("fr", "Bois : {value}"), ("en", "Wood: {value}")):
        (GAME / "text" / f"{locale}.json").write_text(
            json.dumps({"schema_version": 1, "locale": locale, "entries": {"ile.wood": wood, "ile.dot": "·"}},
                       ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def scene():
    start = (coast(34.0, 13), 34.0)
    entities = [
        # The sky, the sun and the haze, by the hour (tools/gamekit/skies.py): before anything with a sky.
        *skies.sky(START),
        ground(SIZE, SIZE, CELL),
        *bay.LAYERS,
        *bay.nature(),
        *camp(start),
        *ambiance(hearth(start), (coast(start[1] - 18), start[1] - 18), (start[0] - 60, start[1] - 18)),
        # The sea, whose swell comes in from the south, to the beach.
        {"name": "sea", "components": {
            "transform3d.Position": {},
            "water3d.Water": {"swell": 0.35, "length": 16, "yaw": 15, "clarity": 8, "foam": 0.45}}},
        # Marks the place; a game puts there what is to be reached by boat.
        {"name": "offing", "components": {
            "transform3d.Position": {"x": OFFING[0], "z": OFFING[1]}, "tag.Tag": {"tag": "offing"}}},
        *player(start),
    ]
    write_scene("beach", entities)
    write_prefab(fellable_palm(yaw=-9, scale=1.2))
    sounds()
    texts()
    manifest()


def manifest():
    """The models of the manifest: this game's own, and those of Ilot's kit that the scene uses, copied
    here (a game only reads its own folder)."""
    own = sorted(path.name for path in (GAME / "models").glob("*.glb"))
    text = "".join(path.read_text(encoding="utf-8")
                   for path in (GAME / "scenes" / "beach.json", GAME / "prefabs" / "fellable_palm.json"))
    copies = GAME / "models" / "ilot"
    shutil.rmtree(copies, ignore_errors=True)
    copies.mkdir()
    used = [path for path in sorted((GAME.parent / "ilot" / "models").glob("*.glb"))
            if f'"model": "{path.name.split(".")[0]}"' in text]
    for path in used:
        shutil.copyfile(path, copies / path.name)
    skies.burning(copies / "feu_de_camp.glb")
    lines = [f'"models/{name}"' for name in own] + [f'"models/ilot/{path.name}"' for path in used]
    path = GAME / "game.json"
    before, rest = path.read_text(encoding="utf-8").split('  "models": [\n')
    after = rest.split("\n  ],\n", 1)[1]
    path.write_text(before + '  "models": [\n    ' + ",\n    ".join(lines) + "\n  ],\n" + after, encoding="utf-8",
                    newline="\n")
    print(f"{len(own)} models of its own, {len(used)} of ilot")


def write_scene(name, entities):
    lines = ",\n    ".join(json.dumps(entity) for entity in entities)
    (GAME / "scenes" / f"{name}.json").write_text(
        "// Written by tools/make_island.py: change it there.\n"
        f'{{\n  "schema_version": 1,\n  "name": "{name}",\n  "entities": [\n    {lines}\n  ]\n}}\n',
        encoding="utf-8", newline="\n")


if __name__ == "__main__":
    (GAME / "grids").mkdir(exist_ok=True)
    bay.tables(GAME)
    scene()
