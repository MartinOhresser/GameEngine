#!/usr/bin/env python3
"""Writes the scene of promenade3d (scenes/walk.json): a courtyard walked in first person.

The player starts at z = 6 looking towards -Z. On the left (x = -4), stairs climb to a terrace;
on the right (x = 4), a low wall to jump over; ahead, a wall with a door to open (z = -6), and
behind it a gem to pick up. Run it from anywhere: python3 games/promenade3d/tools/make_scene.py
"""

import json
from pathlib import Path

GAME = Path(__file__).resolve().parent.parent

STONE = {"red": 150, "green": 140, "blue": 128}
DARK_STONE = {"red": 112, "green": 104, "blue": 98}
GRASS = {"red": 96, "green": 128, "blue": 78}
WOOD = {"red": 150, "green": 98, "blue": 60}

# The stairs: five steps of 20 cm, 35 cm deep, going up towards -Z from z = 2.
STEPS = 5
RISER = 0.2
TREAD = 0.35
STAIRS_X = -4.0
STAIRS_START = 2.0


def solid_box(name, x, y, z, width, height, depth, colour, friction=0.0):
    """A box that is drawn and that bodies stand on and bump into (y is its centre)."""
    return {
        "name": name,
        "components": {
            "transform3d.Position": {"x": x, "y": y, "z": z},
            "mesh3d.Box": {"width": width, "height": height, "depth": depth},
            "mesh3d.Material": dict(colour),
            "collision3d.Box": {"width": width, "height": height, "depth": depth},
            "collision3d.Solid": {"friction": friction},
        },
    }


def stairs():
    entities = []
    for step in range(1, STEPS + 1):
        top = round(RISER * step, 3)
        near = STAIRS_START - TREAD * (step - 1)
        entities.append(solid_box(f"step_{step}", STAIRS_X, top / 2, round(near - TREAD / 2, 3),
                                  2.0, top, TREAD, STONE))
    terrace_near = STAIRS_START - TREAD * STEPS
    terrace_far = -3.0
    top = round(RISER * STEPS, 3)
    entities.append(solid_box("terrace", STAIRS_X, top / 2,
                              round((terrace_near + terrace_far) / 2, 3), 2.0, top,
                              round(terrace_near - terrace_far, 3), STONE))
    return entities


def ground():
    """One box to stand on, drawn as tiles: small faces sort well where the processor draws."""
    entities = [{
        "name": "ground",
        "components": {
            "transform3d.Position": {"x": 0.0, "y": -0.5, "z": 0.0},
            "collision3d.Box": {"width": 40.0, "height": 1.0, "depth": 40.0},
            "collision3d.Solid": {"friction": 0.0},
        },
    }]
    for row in range(20):
        for column in range(20):
            shade = 4 * ((row + column) % 2)
            entities.append({
                "name": f"tile_{row}_{column}",
                "components": {
                    "transform3d.Position": {"x": -19.0 + 2.0 * column, "y": -0.001,
                                             "z": -19.0 + 2.0 * row},
                    "mesh3d.Box": {"width": 2.0, "height": 0.002, "depth": 2.0},
                    "mesh3d.Material": {key: value + shade for key, value in GRASS.items()},
                },
            })
    return entities


def door_wall():
    """A wall across the courtyard at z = -6, a door in its middle."""
    return [
        solid_box("wall_left", -8.25, 1.5, -6.0, 15.0, 3.0, 0.3, DARK_STONE),
        solid_box("wall_right", 8.25, 1.5, -6.0, 15.0, 3.0, 0.3, DARK_STONE),
        solid_box("lintel", 0.0, 2.6, -6.0, 1.5, 0.8, 0.3, DARK_STONE),
        {
            "name": "door",
            "components": {
                "transform3d.Position": {"x": 0.0, "y": 1.1, "z": -6.0},
                "mesh3d.Box": {"width": 1.5, "height": 2.2, "depth": 0.2},
                "mesh3d.Material": dict(WOOD),
                "collision3d.Box": {"width": 1.5, "height": 2.2, "depth": 0.2},
                "collision3d.Solid": {},
                # Used, it raises open_door; the latch switches on and the door is gone.
                "interact3d.Usable": {"prompt": "promenade.open", "action": "open_door"},
                "toggle.ShownBy": {"toggle": "latch", "inverse": True},
            },
        },
        {
            "name": "latch",
            "components": {
                "tag.Tag": {"tag": "latch"},
                "toggle.Toggle": {"turn_on": "open_door"},
            },
        },
    ]


def hud():
    """The prompt of what is aimed at, the key beside it, a dot in the middle, touch controls."""
    text = {"font": "font", "size": 28, "pivot_x": 0.5, "pivot_y": 0.5, "screen": True}
    return [
        {
            "name": "dot",
            "components": {
                "transform2d.Position": {},
                "transform2d.Anchor": {"anchor_x": 0.5, "anchor_y": 0.5},
                "text2d.Text": dict(text, string="promenade.dot", size=40, alpha=200),
            },
        },
        {
            "name": "prompt",
            "components": {
                "transform2d.Position": {},
                "transform2d.Anchor": {"anchor_x": 0.5, "anchor_y": 0.5, "offset_x": 24,
                                       "offset_y": 80},
                "text2d.Text": dict(text, pivot_x=0.0),
                "interact3d.Prompt": {},
            },
        },
        {
            "name": "prompt_key",
            "components": {
                "transform2d.Position": {},
                "transform2d.Anchor": {"anchor_x": 0.5, "anchor_y": 0.5, "offset_x": -12,
                                       "offset_y": 80},
                "text2d.Text": dict(text, string="promenade.key", pivot_x=1.0, red=255,
                                    green=220, blue=140),
                "interact3d.Prompt": {"own_text": True},
            },
        },
        # On a touch screen: a stick on the left to walk, the rest of the screen to look (a short
        # touch uses what is aimed at), a button on the right to jump.
        {
            "name": "stick",
            "components": {
                "transform2d.Position": {},
                "transform2d.Anchor": {"anchor_x": 0.0, "anchor_y": 1.0, "offset_x": 180,
                                       "offset_y": -180},
                "touch_controls.TouchStick": {"action_x": "move_x", "action_y": "move_y",
                                              "radius": 90, "zone": 170},
            },
        },
        {
            "name": "jump_button",
            "components": {
                "transform2d.Position": {},
                "transform2d.Anchor": {"anchor_x": 1.0, "anchor_y": 1.0, "offset_x": -140,
                                       "offset_y": -140},
                "touch_controls.TouchButton": {"action": "jump", "width": 150, "height": 150},
            },
        },
        {
            "name": "look_zone",
            "components": {
                "transform2d.Position": {},
                "transform2d.Anchor": {"anchor_x": 0.5, "anchor_y": 0.5},
                "touch_controls.TouchDrag": {"action_x": "look_x", "action_y": "look_y",
                                             "scale": 0.8, "width": 4000, "height": 4000,
                                             "tap": "use"},
            },
        },
    ]


def pause():
    """Escape pauses: the player stops, the pointer is given back to the system."""
    return [
        {
            "name": "pause",
            "components": {
                "tag.Tag": {"tag": "paused"},
                "toggle.Toggle": {"action": "menu"},
            },
        },
        {
            "name": "paused_text",
            "components": {
                "transform2d.Position": {},
                "transform2d.Anchor": {"anchor_x": 0.5, "anchor_y": 0.3},
                "text2d.Text": {"font": "font", "string": "promenade.paused", "size": 36,
                                "pivot_x": 0.5, "pivot_y": 0.5, "screen": True},
                "toggle.ShownBy": {"toggle": "paused"},
            },
        },
    ]


def scene():
    entities = [
        {
            "name": "world",
            "components": {
                "light3d.Sky": {"top_red": 92, "top_green": 140, "top_blue": 210,
                                "horizon_red": 236, "horizon_green": 214, "horizon_blue": 180},
                "light3d.Sun": {"yaw": 200, "elevation": 40, "red": 255, "green": 236,
                                "blue": 206, "intensity": 1.05, "rim": 0.3},
                "light3d.Fog": {"start": 20, "end": 70, "sky": True},
            },
        },
        {
            "name": "player",
            "components": {
                "tag.Tag": {"tag": "player"},
                "transform3d.Position": {"x": 0.0, "y": 0.9, "z": 6.0},
                "transform3d.Velocity": {},
                "collision3d.Capsule": {"radius": 0.4, "height": 1.8},
                "collision3d.Contacts": {},
                "fps3d.Look": {},
                "fps3d.Walk": {},
                "toggle.ActiveBy": {"toggle": "paused", "inverse": True},
                # What the player picked up.
                "reserve.Reserve": {"amount": 0, "max": 99},
            },
        },
        {
            "name": "eye",
            "components": {
                "transform3d.Position": {"x": 0.0, "y": 1.6, "z": 6.0},
                "camera3d.Camera": {"fov": 70, "near_clip": 0.05, "far_clip": 120},
                "fps3d.Eye": {"body": "player"},
                "interact3d.Aim": {"range": 2.5},
                "toggle.ActiveBy": {"toggle": "paused", "inverse": True},
            },
        },
        solid_box("low_wall", 4.0, 0.35, 0.0, 3.0, 0.7, 0.3, STONE),
        {
            "name": "gem",
            "components": {
                "transform3d.Position": {"x": 0.0, "y": 1.0, "z": -9.0},
                "mesh3d.Sphere": {"radius": 0.2},
                "mesh3d.Material": {"red": 120, "green": 220, "blue": 255, "glow": 0.6},
                "collision3d.Sphere": {"radius": 0.25},
                "interact3d.Usable": {"prompt": "promenade.take", "vanish": True,
                                      "field": "reserve.Reserve.amount", "source": "player"},
            },
        },
        {
            "name": "pedestal",
            "components": {
                "transform3d.Position": {"x": 0.0, "y": 0.4, "z": -9.0},
                "mesh3d.Cylinder": {"radius": 0.3, "height": 0.8},
                "mesh3d.Material": dict(STONE),
            },
        },
    ]
    entities += ground() + stairs() + door_wall() + hud() + pause()
    return {"schema_version": 1, "name": "walk", "entities": entities}


def written(content):
    """The scene's JSON, an entity a line."""
    lines = ",\n".join("    " + json.dumps(entity, ensure_ascii=False)
                       for entity in content["entities"])
    name = json.dumps(content["name"])
    return (f'{{\n  "schema_version": 1,\n  "name": {name},\n  "entities": [\n{lines}\n  ]\n}}')


def main():
    header = ("// Generated by tools/make_scene.py: edit the script.\n"
              "// A courtyard walked in first person: stairs to a terrace on the left, a low wall to\n"
              "// jump on the right, a door to open ahead and a gem to pick up behind it.\n")
    path = GAME / "scenes" / "walk.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(header + written(scene()) + "\n",
                    encoding="utf-8", newline="\n")
    print(f"wrote {path.relative_to(GAME.parent.parent)}")


if __name__ == "__main__":
    main()
