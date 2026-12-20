"""The mine of Profondeurs: its five layers, what is in them, the rig, the rules of an expedition.

Five terrains of terrain2d lie one above another (stacked), each with its own rock, its own liquid
and its own strip of scatter2d: the ores, the dangers. All draw from one seed, the number of the
expedition, which is saved: each expedition has its own mine, and always the same one.
"""
import balance
from balance import (BOTTOM_Y, CELL, COLUMNS, LAYERS, LAYER_HEIGHT, LAYER_ROWS, METRE, ORES,
                     STATS, MAX_LEVEL, SURFACE_ROWS, SURFACE_Y, WIDTH)
from front import pause
from noises import heard, of_the_mine
from paint import LAYER_LOOKS, ORE_COLOURS
from parts import (EMBER, FOREVER, INK, LEAVING, MINING, OVER, PALE, RED, RELICS, SEA, VIOLET, Scene, at,
                   bind, centred, comes_and_goes, copy, leave, levels, light, panel, rgb, saved,
                   sprite, stat, text, track, veil)

MIDDLE = WIDTH / 2
PAD_X = MIDDLE - 40
ZOOM = 1.45
GROUND = ["ground"]
HURTS = {"layers": ["rig"], "field": "reserve.Reserve.amount", "min": 0, "max": FOREVER}
WORKING = {"phase.ActiveIn": {"phases": [LEAVING, MINING]}}
WAY = {"way_x": "move_x", "way_y": "move_y"}
GATE_Y = BOTTOM_Y - 4 * CELL - 100


# --- the things of the mine --------------------------------------------------------------------------

def embedded(needs, **more):
    return {"terrain2d.Embedded": {"layers": GROUND, "needs": needs, **more}}


def burst(count, colour, life, speed, size, layer, **more):
    return {"particles2d.Emitter": {
        "rate": 0, "burst": count, "lifetime": life, "lifetime_spread": life * 0.4, "speed": speed,
        "speed_spread": speed * 0.6, "spread": 360, "drag": 0.85, "size": size, "end_size": 2,
        **rgb(colour), "unlit": True, "layer": layer, **more}}


PLACED = {"transform2d.Position": {}, "scatter2d.Placed": {}}


def ores():
    made = {}
    for number, (name, worth) in enumerate(ORES.items()):
        colour = ORE_COLOURS[name]
        made[f"ore_{name}"] = {
            **PLACED, **embedded(1),
            "sprite2d.Sprite": {"atlas": "ore", "frame": number, "width": 46, "height": 46,
                                "layer": 12, "unlit": number >= 5},
            "pickup.Pickup": {"kind": "cargo", "value": 1, "radius": 15, "needs_room": True},
            "reserve.Yield": {"kind": "haul", "amount": worth},
            **light(70 + 9 * number, colour, 0.35 + 0.05 * number, flicker=0.25, flicker_speed=0.7),
        }
        if number >= 4:  # the rich ones glitter
            made[f"ore_{name}"]["particles2d.Emitter"] = {
                "rate": 1.6, "lifetime": 1.5, "speed": 7, "spread": 360, "size": 4, "end_size": 1,
                **rgb(colour), "alpha": 220, "unlit": True, "layer": 13, "area_width": 34,
                "area_height": 30, "max": 6}
    made["ore_burst"] = {"transform2d.Position": {}, "lifetime.Lifetime": {"ticks": 40},
                         **burst(16, EMBER, 0.6, 130, 5, 22)}
    made["wreck"] = {"transform2d.Position": {}, "lifetime.Lifetime": {"ticks": 60},
                     **light(380, EMBER, 1.0, flicker=0.6),
                     **burst(90, (255, 140, 60), 1.0, 260, 18, 25, gravity_y=120)}
    return made


def liquids():
    """A pocket in the rock, and what is in it."""
    water = {"red": 40, "green": 96, "blue": 120, "alpha": 165, "top_red": 170, "top_green": 226,
             "top_blue": 236, "top_alpha": 235, "drag": 2.6, "lift": 160, "harm": balance.WATER_HARM}
    lava = {"red": 222, "green": 74, "blue": 22, "alpha": 250, "top_red": 255, "top_green": 214,
            "top_blue": 110, "top_alpha": 255, "surface": 5, "unlit": True, "drag": 4.5,
            "flow": 0.22, "spread": 0.16, "harm": balance.LAVA_HARM}
    made = {}
    for name, radius, volume, look in (("water", 46, 52, water), ("spring", 92, 190, water),
                                       ("lava", 62, 88, lava)):
        made[name] = {
            **PLACED,
            "terrain2d.Shape": {"radius": radius, "fill": False, "layers": GROUND},
            "terrain2d.Liquid": {"volume": volume, "ground": GROUND, "layers": ["rig"], "layer": 15,
                                 **look}}
    for name in ("water", "spring"):
        made[name].update(light(made[name]["terrain2d.Shape"]["radius"] * 2.2, (90, 190, 220), 0.4))
    made["lava"].update(light(230, (255, 118, 44), 0.85, flicker=0.18, flicker_speed=1.6))
    made["lava"]["particles2d.Emitter"] = {
        "rate": 5, "lifetime": 2.2, "speed": 26, "spread": 50, "wander": 40, "size": 4,
        "end_size": 1, "red": 255, "green": 150, "blue": 60, "unlit": True, "layer": 16,
        "area_width": 90, "area_height": 30, "max": 14}
    return made


def boulder():
    """A stone in its pocket: it falls as soon as the ground goes from under it, and hurts as much
    as it goes fast."""
    return {
        **PLACED, "transform2d.Velocity": {},
        "terrain2d.Shape": {"radius": 40, "fill": False, "layers": GROUND},
        "sprite2d.Sprite": {"atlas": "boulder", "width": 62, "height": 62, "layer": 14},
        "collision2d.Collider": {"width": 24, "height": 44, "layer": ["rock"],
                                 "mask": ["ground", "wall"]},
        "collision2d.Body": {"bounce": 0.15}, "collision2d.Blocked": {},
        "gravity2d.Gravity": {"y": 620, "terminal_speed": 520},
        "area2d.Area": {"width": 60, "height": 74, "rate": 0, **HURTS},
        **bind("transform2d.Velocity.y", "area2d.Area.rate", 140, 260, 0, -balance.BOULDER_HARM),
        "particles2d.Emitter": {
            "rate": 0.8, "lifetime": 0.9, "speed": 10, "angle": 90, "spread": 40, "gravity_y": 160,
            "size": 3, "end_size": 2, "red": 190, "green": 172, "blue": 150, "additive": False,
            "layer": 13, "offset_y": 26, "area_width": 40, "max": 4}}


def gas():
    """A pocket that, dug open, hisses for a moment and blows up."""
    green = (196, 255, 92)
    look = {"atlas": "gas", "width": 84, "height": 84}
    return {
        "gas": {**PLACED, **embedded(1, opened="gas_fuse"),
                "sprite2d.Sprite": {**look, "layer": 11, "alpha": 235},
                **light(130, green, 0.5, flicker=0.4, flicker_speed=0.9)},
        "gas_fuse": {
            "transform2d.Position": {}, **heard("gas_hiss"), "tag.Tag": {"tag": "fuse"}, "transform2d.Scale": {},
            "spawner2d.Remains": {"prefab": "gas_blast", "after": 78},
            "sprite2d.Sprite": {**look, "layer": 16, "unlit": True},
            "tween2d.Tween": {"field": "transform2d.Scale.factor", "from": 1, "to": 1.5, "ticks": 78,
                              "easing": 1},
            **light(260, green, 1.0, flicker=0.8, flicker_speed=12),
            "particles2d.Emitter": {
                "rate": 70, "lifetime": 0.8, "speed": 120, "spread": 360, "drag": 0.7, "size": 12,
                "end_size": 26, **rgb(green), "alpha": 90, "unlit": True, "layer": 17}},
        "gas_blast": {
            "transform2d.Position": {}, **heard("blast"), "tag.Tag": {"tag": "blast"},
            "lifetime.Lifetime": {"ticks": 20},
            "terrain2d.Digger": {"radius": 84, "layers": GROUND},
            "area2d.Area": {"radius": 135, "rate": -balance.BLAST_HARM, **HURTS},
            **light(420, (255, 214, 120), 1.0),
            **burst(70, (255, 190, 80), 0.7, 330, 26, 23)}}


def creature():
    """It lives in the open dark: the lamp draws it, and it burns what it touches."""
    return {
        **PLACED, "transform2d.Velocity": {}, **embedded(2),
        "sprite2d.Sprite": {"atlas": "creature", "width": 52, "height": 60, "layer": 19,
                            "unlit": True},
        "sprite2d.SpriteAnimation": {"frame_count": 4, "ticks_per_frame": 13},
        "collision2d.Collider": {"width": 26, "height": 26, "layer": ["creature"],
                                 "mask": ["ground", "wall"]},
        "collision2d.Body": {"bounce": 0.6},
        "action_control.Controlled": {"speed": 0, "action_x": "nobody", "action_y": "nobody",
                                      "acceleration": 60},
        "area2d.Area": {"radius": 36, "rate": -balance.BITE_HARM, **HURTS},
        **light(120, SEA, 0.55, flicker=0.2, flicker_speed=0.8)}


def decor():
    glows = {1: ((255, 200, 120), 190, 0.75, -62), 3: ((210, 255, 120), 130, 0.45, -60),
             4: (SEA, 150, 0.55, -80)}
    made = {}
    for number, layer in enumerate(LAYERS):
        made[f"decor_{layer['name']}"] = {
            **PLACED, "transform2d.Rotation": {},
            "terrain2d.Settle": {"layers": GROUND, "reach": 400, "offset_y": 4, "cling": True},
            "sprite2d.Sprite": {"atlas": "decor", "frame": number, "width": 104, "height": 104,
                                "layer": 6, "pivot_y": 1.0, "unlit": number == 4}}
        if number in glows:
            colour, radius, strength, up = glows[number]
            made[f"decor_{layer['name']}"].update(
                light(radius, colour, strength, flicker=0.2, offset_y=up))
    return made


def relics():
    made = {}
    for number, name in enumerate(RELICS):
        seal = name.startswith("seal")
        colour = EMBER if seal else (255, 240, 200)
        made[f"relic_{name}"] = {
            **PLACED, "tag.Tag": {"tag": "relic"},
            "sprite2d.Sprite": {"atlas": "relic", "frame": number // 2 if seal else 5, "width": 48,
                                "height": 48, "layer": 18, "unlit": True},
            "pickup.Pickup": {"kind": name, "value": 1, "radius": 18},
            **({"reserve.Yield": {"kind": "seals", "amount": 1}} if seal else {}),
            **light(210, colour, 0.95, flicker=0.3, flicker_speed=0.5),
            "particles2d.Emitter": {
                "rate": 9, "lifetime": 1.8, "speed": 22, "spread": 360, "size": 5, "end_size": 1,
                **rgb(colour), "unlit": True, "layer": 19, "area_width": 50, "area_height": 50,
                "max": 20}}
    return made


def prefabs():
    return {**ores(), **liquids(), "boulder": boulder(), **gas(), "creature": creature(), **decor(),
            **relics()}


# --- the rock -------------------------------------------------------------------------------------------

HOLLOWS = [dict(caves=0.04, cave_size=15),
           dict(caves=0.05, cave_size=16, tunnels=0.45, tunnel_size=75),
           dict(caves=0.10, cave_size=20),
           dict(caves=0.15, cave_size=17),
           dict(caves=0.16, cave_size=26, tunnels=0.6, tunnel_size=90)]
PATTERNS = [dict(pebbles=0.6, pebble_size=13, strata=0.22, strata_size=70),
            dict(strata=0.5, strata_size=46, pebbles=0.18, pebble_size=22),
            dict(cracks=0.75, crack_size=74, veins=0.10, vein_size=64, vein_red=255, vein_green=110,
                 vein_blue=40),
            dict(pebbles=0.8, pebble_size=26, veins=0.10, vein_size=58, vein_red=150,
                 vein_green=230, vein_blue=90),
            dict(strata=0.35, strata_size=90, veins=0.16, vein_size=80, vein_red=60,
                 vein_green=230, vein_blue=214)]


def rock(number, layer, look, following):
    return {
        "transform2d.Position": at(0, number * LAYER_HEIGHT),
        "tag.Tag": {"tag": f"rock_{number + 1}"},
        "terrain2d.Terrain": {
            "columns": COLUMNS, "rows": LAYER_ROWS, "cell": CELL, "layer": GROUND,
            "surface": SURFACE_ROWS, "amplitude": 2, "wavelength": 50, "world": True,
            "stacked": True, "smooth": 1, "climb": 12, "toughness": layer["toughness"],
            "cave_depth": 10, "hard_rows": 4 if number == 4 else 0, **HOLLOWS[number]},
        "terrain2d.Look": {
            "layer": 8, "pixels": 4, **rgb(look["rock"]), **rgb(look["top"], "top_"),
            **rgb(following["rock"], "low_"), "blend": 0.45, "lip": 9, "grain": 0.16, "smooth": 1,
            **PATTERNS[number]}}


def wall_behind(number, look, following):
    """What is seen where the rock is dug: the same rock, further."""
    return {
        "transform2d.Position": at(0, number * LAYER_HEIGHT),
        "terrain2d.Terrain": {
            "columns": COLUMNS // 2, "rows": LAYER_ROWS // 2, "cell": CELL * 2, "layer": ["back"],
            "surface": SURFACE_ROWS / 2 + 0.5, "amplitude": 1, "wavelength": 25, "world": True,
            "stacked": True},
        "terrain2d.Look": {
            "layer": 2, "pixels": 4, **rgb(look["back"]), **rgb(look["back"], "top_"),
            **rgb(following["back"], "low_"), "blend": 0.45, "grain": 0.22, "lip": 2, "smooth": 1,
            "pebbles": 0.4, "pebble_size": 34, "strata": 0.3, "strata_size": 120}}


def seeded(scene, target, onto, salt):
    """The seed of a piece of the world, drawn from the number of the expedition."""
    scene.add(f"seed_{onto}", bind("rules.Number.value", target, 0, 1000, 17 + salt,
                                   17 + salt + 1000 * 37, from_="expeditions", onto=onto))


def shape(x, y, **more):
    return {"transform2d.Position": at(x, y), "terrain2d.Shape": {"layers": GROUND, **more}}


def the_world(scene):
    for number, (layer, look) in enumerate(zip(LAYERS, LAYER_LOOKS)):
        following = LAYER_LOOKS[min(number + 1, 4)]
        scene.add(f"wall_{layer['name']}", wall_behind(number, look, following))
        scene.add(f"rock_{layer['name']}", rock(number, layer, look, following))
        seeded(scene, "terrain2d.Terrain.seed", f"rock_{number + 1}", 0)
    # The two sides, the pad of the camp and the hall of the gate can never be dug.
    for name, x, out in (("left", 15, -40), ("right", WIDTH - 15, WIDTH + 40)):
        scene.add(f"side_{name}", shape(x, (BOTTOM_Y + SURFACE_Y) / 2, width=60,
                                        height=BOTTOM_Y - SURFACE_Y, hard=True))
        scene.add(f"barrier_{name}", {"transform2d.Position": at(out, 0), "collision2d.Collider": {
            "width": 80, "height": 1400, "layer": ["wall"], "solid": True}})
    scene.add("ceiling", {"transform2d.Position": at(MIDDLE, -300), "collision2d.Collider": {
        "width": WIDTH, "height": 60, "layer": ["wall"], "solid": True}})
    scene.add("pad_clear", shape(MIDDLE, SURFACE_Y - 60, width=760, height=120, fill=False))
    scene.add("pad_level", shape(MIDDLE, SURFACE_Y + 15, width=760, height=30))
    scene.add("pad", shape(PAD_X, SURFACE_Y + 15, width=300, height=30, hard=True))
    for number, layer in enumerate(LAYERS):
        strip = f"strip_{layer['name']}"
        # (Deep enough under the camp for no water to come out there.)
        top = number * LAYER_HEIGHT + (layer["cell"] * 0.5 if number else SURFACE_Y + 70)
        scene.add(strip, {
            "tag.Tag": {"tag": strip}, "transform2d.Position": at(MIDDLE, SURFACE_Y),
            "scatter2d.Scatter": {
                "target": "rig", "cell": layer["cell"], "reach": WIDTH + 400, "forget": FOREVER,
                "chance": layer["chance"], "clear": 170,
                "rows": int(((number + 1) * LAYER_HEIGHT - top) / layer["cell"]),
                "top": top}})
        seeded(scene, "scatter2d.Scatter.seed", strip, 100 + number)
        for name, weight in layer["finds"].items():
            prefab = f"ore_{name}" if name in ORES else name
            if name == "decor":
                prefab = f"decor_{layer['name']}"
            scene.add(f"find_{layer['name']}_{name}", {"scatter2d.Choice": {
                "scatter": strip, "prefab": prefab, "weight": weight, "room": 46}})
    scene.add("strip_creatures", {
        "tag.Tag": {"tag": "strip_creatures"}, "transform2d.Position": at(MIDDLE, SURFACE_Y),
        "scatter2d.Scatter": {
            "target": "rig", "cell": balance.CREATURES["cell"], "reach": WIDTH + 400,
            "forget": FOREVER, "chance": balance.CREATURES["chance"],
            "rows": round(LAYER_HEIGHT / balance.CREATURES["cell"]),
            "top": 4 * LAYER_HEIGHT + 10}})
    seeded(scene, "scatter2d.Scatter.seed", "strip_creatures", 90)
    scene.add("find_creature", {"scatter2d.Choice": {
        "scatter": "strip_creatures", "prefab": "creature", "weight": 1, "room": 40}})
    # A relic lies somewhere along its depth, until it is found.
    for number, name in enumerate(RELICS):
        strip = f"place_{name}"
        scene.add(strip, {
            "tag.Tag": {"tag": strip}, "transform2d.Position": at(MIDDLE, SURFACE_Y),
            "scatter2d.Scatter": {"target": "rig", "cell": 2600, "reach": 1290, "forget": FOREVER,
                                  "chance": 1, "rows": 1, "flat": True, "top": relic_y(number)}})
        scene.add(f"find_{name}", {"scatter2d.Choice": {
            "scatter": strip, "prefab": f"relic_{name}", "weight": 1, "room": 120}})
        scene.add(f"still_{name}", bind("reserve.Reserve.amount", "scatter2d.Scatter.chance", 0, 1,
                                        1, 0, from_=f"kept_{name}", onto=strip))
        seeded(scene, "scatter2d.Scatter.seed", strip, 300 + 11 * number)


def relic_y(number):
    """A seal in the upper half of its layer, a page in the lower one."""
    return (number // 2 + (0.78 if number % 2 else 0.42)) * LAYER_HEIGHT


# --- the rig ---------------------------------------------------------------------------------------------

def follow(**more):
    return {"transform2d.Position": {}, "follow2d.Follow": {"target": "rig", "stiffness": 1, **more}}


def the_rig(scene):
    scene.add("rig", {
        "tag.Tag": {"tag": "rig"}, "transform2d.Position": at(PAD_X, SURFACE_Y - 16),
        "transform2d.Velocity": {}, "transform2d.Smooth": {"share": 0.5, "most": 10},
        "camera2d.CameraTarget": {},
        "collision2d.Collider": {"width": 20, "height": 28, "layer": ["rig"],
                                 "mask": ["ground", "wall"]},
        "collision2d.Body": {}, "collision2d.Blocked": {},
        "gravity2d.Gravity": {"y": 640, "terminal_speed": 230},
        "action_control.Controlled": {"speed": 190, "vertical": False, "acceleration": 900,
                                      "braking": 1100},
        "pickup.Collector": {"radius": 24}, "terrain2d.Immersed": {},
        "reserve.Reserve": {"kind": "hull", "amount": FOREVER, "max": FOREVER,
                            "empty_action": "wrecked"},
        "reserve.Drain": {"kind": "hull", "field": "terrain2d.Immersed.harm", "per_unit": 1},
        "sprite2d.Sprite": {"atlas": "rig", "width": 56, "height": 49, "layer": 20, "pivot_y": 0.62},
        "sprite2d.Facing": {"threshold": 8},
        **light(150, (255, 214, 160), 0.75), **WORKING})
    stat(scene, "speed", "action_control.Controlled.speed", "rig")
    stat(scene, "climb", "gravity2d.Gravity.terminal_speed", "rig")
    stat(scene, "hull", "reserve.Reserve.max", "rig")

    # Climbing: gravity turns round while the key is held.
    scene.add("thrust", {"tag.Tag": {"tag": "thrust"},
                         "toggle.Toggle": {"action": "thrust", "hold": True}, **WORKING},
              bind("toggle.Toggle.on", "gravity2d.Gravity.y", 0, 1, 640, -620, onto="rig"))
    scene.add("lift_way", bind("rules.Number.value", "bind.Bind.out_high", 0, MAX_LEVEL,
                               -STATS["lift"][1], -STATS["lift"][2], from_="level_thruster",
                               onto="thrust"))
    scene.add("thrust_fuel", {"reserve.Drain": {"kind": "fuel", "per_second": balance.FUEL_THRUST},
                              "toggle.ActiveBy": {"toggle": "thrust"}})
    scene.add("flame", follow(offset_y=17), {"particles2d.Emitter": {
        "rate": 60, "lifetime": 0.42, "lifetime_spread": 0.15, "speed": 190, "speed_spread": 60,
        "angle": 90, "spread": 26, "size": 13, "end_size": 3, "red": 255, "green": 150, "blue": 60,
        "unlit": True, "layer": 19, "area_width": 26, "active": False}},
              bind("toggle.Toggle.on", "particles2d.Emitter.active", from_="thrust"))

    # The drill: held ahead where the arrows point, it wears the rock away while its key is held.
    drilling = {"toggle.ActiveBy": {"toggle": "drill_key"}}
    scene.add("drill_key", {"tag.Tag": {"tag": "drill_key"},
                            "toggle.Toggle": {"action": "drill", "hold": True}, **WORKING})
    # (Its hole must let the hull through whichever way it points: aslant is the tightest. See the
    # drills_* scenarios before changing the hull's width, or this radius and place.)
    scene.add("drill", {"tag.Tag": {"tag": "drill"}}, follow(ahead=20, offset_y=-2, **WAY), drilling, {
        "terrain2d.Digger": {"radius": 22, "layers": GROUND, "rate": 60},
        "reserve.Gain": {"kind": "heat", "field": "terrain2d.Digger.effort", "per_unit": 0.2},
        "reserve.Drain": {"kind": "fuel", "field": "terrain2d.Digger.effort",
                          "per_unit": balance.FUEL_DRILL * 60}})
    stat(scene, "drill_rate", "terrain2d.Digger.rate", "drill")
    stat(scene, "drill_heat", "reserve.Gain.per_unit", "drill")
    scene.add("drill_bit", {"tag.Tag": {"tag": "drill_bit"}, "transform2d.Rotation": {},
                            "transform2d.Smooth": {"share": 0.5, "most": 10}},
              follow(ahead=25, offset_y=-1, way_turn=900, **WAY),
              {"sprite2d.Sprite": {"atlas": "drill", "width": 34, "height": 34, "layer": 21}},
              copy("follow2d.Follow.angle", "transform2d.Rotation.angle"))
    # It turns while it works: an animation that plays only then gives it its cell.
    scene.add("drill_turns", {"transform2d.Position": {}, "sprite2d.Sprite": {
        "atlas": "drill", "width": 1, "height": 1, "layer": -90, "alpha": 0},
        "sprite2d.SpriteAnimation": {"frame_count": 4, "ticks_per_frame": 3}}, drilling,
        copy("sprite2d.Sprite.frame", "sprite2d.Sprite.frame", onto="drill_bit"))
    scene.add("dust", follow(ahead=30, **WAY), {"particles2d.Emitter": {
        "rate": 0, "lifetime": 0.75, "lifetime_spread": 0.35, "speed": 85, "speed_spread": 55,
        "spread": 360, "gravity_y": 260, "drag": 0.6, "size": 7, "end_size": 3, "red": 196,
        "green": 164, "blue": 134, "alpha": 230, "additive": False, "layer": 22, "area_width": 22,
        "area_height": 22}},
        bind("terrain2d.Digger.effort", "particles2d.Emitter.rate", 0, 3, 0, 60, from_="drill"))
    scene.add("sparks", follow(ahead=34, **WAY), drilling, {"particles2d.Emitter": {
        "rate": 0, "lifetime": 0.3, "speed": 210, "speed_spread": 90, "spread": 360,
        "gravity_y": 500, "size": 4, "end_size": 1, "red": 255, "green": 176, "blue": 70,
        "unlit": True, "layer": 23}},
        bind("reserve.Reserve.fill", "particles2d.Emitter.rate", 0.45, 1, 0, 90, from_="heat"))
    the_lamp(scene)


def the_lamp(scene):
    """A beam ahead and a glow around, which a key switches off; the creatures come to it."""
    shown = {"toggle.ShownBy": {"toggle": "lamp_key"}}
    scene.add("lamp_key", {"tag.Tag": {"tag": "lamp_key"},
                           "toggle.Toggle": {"action": "lamp", "on": True}, **WORKING})
    scene.add("beam", {"tag.Tag": {"tag": "beam"}, "transform2d.Rotation": {}}, shown,
              follow(ahead=6, offset_y=-8, way_turn=420, **WAY),
              {"sprite2d.Sprite": {"atlas": "cone", "width": 200, "height": 200, "pivot_x": 0,
                                   "light": True, "layer": 30, **rgb((255, 232, 190))}},
              copy("follow2d.Follow.angle", "transform2d.Rotation.angle"))
    stat(scene, "lamp", "sprite2d.Sprite.width", "beam", 1.5)
    stat(scene, "lamp", "sprite2d.Sprite.height", "beam", 1.25)
    scene.add("halo", {"tag.Tag": {"tag": "halo"}}, shown, follow(ahead=40, way_turn=420, **WAY),
              light(200, (255, 226, 180), 0.85))
    stat(scene, "lamp", "light2d.Light.radius", "halo")
    scene.add("lure", follow(), {
        "attractor2d.Attractor": {"start_radius": 420, "grow": 0, "max_radius": 420,
                                  "shrink": 100000, "pull": 240, "pulls": ["creature"]},
        "toggle.ActiveBy": {"toggle": "lamp_key"}})


def the_stocks(scene):
    def stock(name, amount, most, *more, **fields):
        scene.add(name, {"tag.Tag": {"tag": name}, "reserve.Reserve": {
            "kind": name, "amount": amount, "max": most, **fields}}, *more)

    stock("fuel", FOREVER, FOREVER, drain=balance.FUEL_IDLE, empty_action="stranded")
    stat(scene, "fuel", "reserve.Reserve.max", "fuel")
    stock("heat", 0, balance.HEAT_MAX, drain=9)
    stat(scene, "cooling", "reserve.Reserve.drain", "heat")
    scene.add("overheating", {"reserve.Drain": {"kind": "hull"}},
              bind("reserve.Reserve.fill", "reserve.Drain.per_second", 0.94, 0.99, 0,
                   balance.OVERHEAT_HARM, from_="heat"))
    stays = {"scene_switch.Persistent": {}}  # shown, and sold, by the scene that comes next
    stock("cargo", 0, 10, stays)
    stock("haul", 0, 100000000, stays)
    stat(scene, "hold", "reserve.Reserve.max", "cargo")
    deepest = (BOTTOM_Y - SURFACE_Y) / METRE
    scene.add("depth", {"tag.Tag": {"tag": "depth"}, "rules.Number": {},
                        "reserve.Gain": {"kind": "heat", "field": "rules.Number.value",
                                         "per_unit": balance.DEPTH_HEAT / deepest / 60}},
              bind("transform2d.Position.y", "rules.Number.value", SURFACE_Y - 16, BOTTOM_Y - 16, 0,
                   deepest, step=1, from_="rig"))
    for name in ("deepest", "run_depth"):
        scene.add(name, {"records.Record": {"key": name, "source": "depth",
                                            "field": "rules.Number.value"}})


# --- the rules -------------------------------------------------------------------------------------------

def the_rules(scene):
    scene.add("phase", {"phase.Phase": {"current": LEAVING}})
    scene.watch("has_gone_down", "depth", "rules.Number.value", "gone_down", 12)
    scene.add("now_mining", {"phase.Transition": {"action": "gone_down", "from": [LEAVING],
                                                  "from_any": False, "to": MINING}})
    # Back on the pad, the cargo is sold.
    scene.add("dock", {
        "tag.Tag": {"tag": "dock"}, "transform2d.Position": at(PAD_X, SURFACE_Y - 60),
        "area2d.Area": {"width": 300, "height": 130, "holds": ["rig"]},
        "phase.ActiveIn": {"phases": [MINING]}})
    scene.watch("docks", "dock", "area2d.Area.held", "docked", 0.35)
    for action, to, wait in (("docked", "sold", 45), ("wrecked", "lost_wrecked", 110),
                             ("stranded", "lost_stranded", 190), ("arrived", "ending", 70)):
        leave(scene, action, to, wait)
        scene.add(f"{action}_ends", {"phase.Transition": {
            "action": action, "from": [LEAVING, MINING], "from_any": False, "to": OVER}})
    scene.add("explosion", follow(), {"spawner2d.Shooter": {"prefab": "wreck", "action": "wrecked",
                                                            "speed": 0}})
    for name, tag, field in (("rig", "rig", "sprite2d.Sprite.alpha"),
                             ("bit", "drill_bit", "sprite2d.Sprite.alpha"),
                             ("drill", "drill", "terrain2d.Digger.radius")):
        scene.when(f"{name}_is_gone", "wrecked", tag, field, 0)
    # What is felt: a blow, an ore taken.
    scene.add("blow", {"rules.Change": {"source": "rig", "own": False, "by": 0.45, "falls": True,
                                        "field": "reserve.Reserve.amount", "action": "hit"}})
    scene.when("blow_shakes", "hit", "camera", "camera2d.CameraShake.strength", 7)
    scene.add("ore_taken", {"rules.Change": {"source": "cargo", "own": False, "by": 1,
                                             "field": "reserve.Reserve.gained", "action": "ore"}})
    scene.add("ore_shines", follow(), {"spawner2d.Shooter": {
        "prefab": "ore_burst", "action": "ore", "cooldown": 4, "speed": 0}})


def the_gate(scene, x=MIDDLE, y=GATE_Y):
    """At the very bottom, right under the camp: a hall, and what five seals open."""
    scene.add("hall", shape(x, y - 30, width=620, height=260, fill=False))
    scene.add("gate_light", {"transform2d.Position": at(x, y - 20)},
              light(520, SEA, 0.8, flicker=0.15, flicker_speed=0.4))
    scene.add("gate", {"tag.Tag": {"tag": "gate"}}, sprite("gate", x, y, 210, 210, 7))
    scene.add("gate_glow", sprite("glow", x, y, 460, 460, 9, additive=True, unlit=True,
                                  alpha=0, **rgb(SEA)),
              bind("reserve.Reserve.amount", "sprite2d.Sprite.alpha", 0, 5, 10, 230,
                   from_="kept_seals"))
    scene.add("gate_way", {"transform2d.Position": at(x, y), "tag.Tag": {"tag": "gate_way"},
                           "area2d.Area": {"on": False, "radius": 105, "holds": ["rig"]}},
              bind("reserve.Reserve.amount", "area2d.Area.on", 4, 5, from_="kept_seals"))
    scene.watch("enters", "gate_way", "area2d.Area.held", "arrived", 0.5)
    scene.add("gate_near", {"transform2d.Position": at(x, y),
                            "tag.Tag": {"tag": "gate_near"},
                            "area2d.Area": {"radius": 330, "holds": ["rig"]}})
    scene.add("gate_text", centred("hud.seals", 0.2, 27, SEA, alpha=0),
              {"tag.Tag": {"tag": "gate_text"}},
              copy("reserve.Reserve.amount", "text2d.Text.value", from_="kept_seals"))
    # The line shows near the gate, as long as it is shut.
    scene.add("gate_text_shows", {"tag.Tag": {"tag": "gate_text_shows"}},
              bind("area2d.Area.inside", "text2d.Text.alpha", 0, 1, 0, 255, from_="gate_near",
                   onto="gate_text"))
    scene.add("gate_text_goes", bind("reserve.Reserve.amount", "bind.Bind.out_high", 4, 5, 255, 0,
                                     from_="kept_seals", onto="gate_text_shows"))


def the_view(scene):
    evening = (150, 112, 118)
    scene.add("camera", {
        "tag.Tag": {"tag": "camera"}, "transform2d.Position": at(MIDDLE, SURFACE_Y),
        "camera2d.Camera": {"zoom": ZOOM}, "camera2d.CameraShake": {"decay": 26, "speed": 20},
        "camera2d.CameraFollow": {
            "stiffness": 0.11, "look_ahead": 40, "offset_y": 24, "bounded": True, "bound_left": 0,
            "bound_right": WIDTH, "bound_top": -240, "bound_bottom": BOTTOM_Y},
        "light2d.Ambient": rgb(evening),
        "postfx.Effects": {"bloom": 0.5, "vignette": 0.55, "vignette_size": 0.4, "grain": 0.035}})
    # The evening goes away over the first metres; then each layer has its own dark.
    places = [SURFACE_Y, SURFACE_Y + 220, *((n + 0.6) * LAYER_HEIGHT for n in range(1, 5))]
    darks = [evening, *(look["dark"] for look in LAYER_LOOKS)]
    for index, channel in enumerate(("red", "green", "blue")):
        scene.add(f"dark_{channel}", track(
            f"light2d.Ambient.{channel}", *((round(y), dark[index]) for y, dark in zip(places, darks)),
            onto="camera", clock="transform2d.Position.y"))
    # The dust that hangs in the light.
    scene.add("motes", follow(), {"particles2d.Emitter": {
        "rate": 12, "lifetime": 5, "lifetime_spread": 2, "speed": 6, "spread": 360, "wander": 10,
        "size": 3, "end_size": 3, "red": 255, "green": 236, "blue": 206, "alpha": 90,
        "additive": False, "layer": 24, "area_width": 900, "area_height": 520, "max": 70}})


# --- what is read on the screen ----------------------------------------------------------------------------

def gauge(scene, row, name, icon, colour, tag, warn=None):
    """A bar at the top left: an icon, and how full the stock is."""
    y = 34 + row * 30
    scene.add(f"{name}_icon", panel("icon", 24, 24, 901, (0, 0, 32, y), icon, INK))
    scene.add(f"{name}_back", panel("dot", 184, 14, 900, (0, 0, 54, y), colour=(20, 14, 20),
                                    alpha=190, pivot_x=0))
    scene.add(f"{name}_bar", panel("dot", 180, 10, 901, (0, 0, 56, y), colour=colour, pivot_x=0),
              {"tag.Tag": {"tag": f"bar_{name}"},
               "ui.Bar": {"value": 1, "max": 1, "length": 180, "thickness": 10}},
              copy("reserve.Reserve.fill", "ui.Bar.value", from_=tag))
    if warn:  # it turns red
        for index, channel in enumerate(("red", "green", "blue")):
            scene.add(f"{name}_{channel}", bind(
                "reserve.Reserve.fill", f"sprite2d.Sprite.{channel}", *warn, RED[index],
                colour[index], from_=tag, onto=f"bar_{name}"))


def warning(scene, row, name, key, tag, low, high, colour):
    """A line that appears when a stock goes from the share low to the share high."""
    scene.add(f"warn_{name}", text(key, (0.5, 1, 0, -54 - 34 * row), 25, colour, (0.5, 0.5), 0),
              {"tag.Tag": {"tag": f"warn_{name}"}, "phase.ShowIn": {"phases": [MINING]}},
              bind("reserve.Reserve.fill", "text2d.Text.alpha", low, high,
                   *((0, 255) if low < high else (0, 255)), from_=tag))


UNPAUSED = {"toggle.ShownBy": {"toggle": "pause", "inverse": True}}  # the pause writes over it


def the_board(scene):
    gauge(scene, 0, "fuel", 1, (255, 190, 90), "fuel", (0.2, 0.35))
    gauge(scene, 1, "hull", 3, (150, 206, 190), "rig", (0.25, 0.45))
    gauge(scene, 2, "heat", 6, (255, 120, 70), "heat")
    gauge(scene, 3, "hold", 2, VIOLET, "cargo")
    scene.add("depth_text", text("hud.depth", (1, 0, -78, 38), 40, pivot=(1, 0.5)),
              copy("rules.Number.value", "text2d.Text.value", from_="depth"))
    scene.add("haul_text", text("hud.credits", (1, 0, -78, 78), 27, EMBER, (1, 0.5)),
              copy("reserve.Reserve.amount", "text2d.Text.value", from_="haul"))
    warning(scene, 0, "fuel", "hud.fuel_low", "fuel", 0.31, 0.29, RED)
    warning(scene, 1, "heat", "hud.too_hot", "heat", 0.8, 0.85, EMBER)
    warning(scene, 2, "hold", "hud.hold_full", "cargo", 0.985, 1, VIOLET)
    scene.add("start_hint", text("hud.start", (0.5, 1, 0, -40), 23, pivot=(0.5, 0.5)),
              {"phase.ShowIn": {"phases": [LEAVING]}})
    for number, layer in enumerate(LAYERS):
        name, action = layer["name"], f"enter_{layer['name']}"
        top = max(number * LAYER_HEIGHT - SURFACE_Y, 60) / METRE
        scene.watch(f"enters_{name}", "depth", "rules.Number.value", action, top, once=True)
        scene.add(f"name_{name}", centred(f"layer.{name}", 0.3, 58, alpha=0), UNPAUSED,
                  comes_and_goes(1, 230, start=action))
        scene.add(f"hint_{name}", centred(f"hint.{name}", 0.385, 25, PALE, alpha=0), UNPAUSED,
                  comes_and_goes(50, 340, start=action))
    for name in RELICS:
        found = f"found_{name}"
        scene.add(f"finds_{name}", {"rules.Change": {
            "source": f"kept_{name}", "own": False, "field": "reserve.Reserve.gained", "by": 1,
            "action": found}})
        scene.add(f"{found}_text", centred(f"relic.{name}", 0.62, 44, EMBER, alpha=0), UNPAUSED,
                  comes_and_goes(1, 320, start=found))
        scene.add(f"{found}_any", {"rules.Press": {"start": found, "action": "relic_found",
                                                   "ticks": 2}})
    scene.add("found_read", centred("found.read", 0.68, 23, alpha=0), UNPAUSED,
              comes_and_goes(40, 320, start="relic_found"))
    # A needle turns towards a relic when one is near (the one that is nowhere keeps it hidden).
    scene.add("nowhere", {"transform2d.Position": at(-FOREVER, 0), "tag.Tag": {"tag": "relic"}})
    scene.add("needle", {"transform2d.Rotation": {}, "tag.Tag": {"tag": "needle"}},
              follow(toward="relic", nearest=True, ahead=58),
              {"sprite2d.Sprite": {"atlas": "arrow", "width": 20, "height": 20, "layer": 40,
                                   "unlit": True, "alpha": 0, **rgb(EMBER)}},
              copy("follow2d.Follow.angle", "transform2d.Rotation.angle"))
    scene.add("needle_shows", bind("follow2d.Follow.distance", "sprite2d.Sprite.alpha", 850, 500, 0,
                                   230, from_="needle", onto="needle"))


def the_surface(scene):
    # The far planes are placed from the middle of the first view.
    scene.add("sky", sprite("sky", 0, -260, 1400, 640, -50, unlit=True),
              {"sprite2d.Parallax": {"x": 0, "y": 0.8, "from_here": True}})
    for name, height, y, share, layer in (("hills_far", 240, -70, 0.2, -40),
                                          ("hills_near", 170, -45, 0.45, -30)):
        scene.add(name, sprite(name, 0, y, 900, height, layer, unlit=True),
                  {"sprite2d.Parallax": {"x": share, "y": 0.8, "repeat_x": True, "from_here": True}})
    scene.add("camp", sprite("camp", MIDDLE - 30, SURFACE_Y + 4, 520, 341, 4, pivot_y=1.0, unlit=True))
    for x, radius in ((MIDDLE + 130, 190), (PAD_X, 240)):
        scene.add("camp_light", {"transform2d.Position": at(x, SURFACE_Y - 60)},
                  light(radius, (255, 196, 120), 0.8, flicker=0.1, flicker_speed=3))


def expedition(name, world):
    """A scene where the rig digs: the whole mine, or a piece of it made for a scenario."""
    scene = Scene(name)
    saved(scene)
    levels(scene)
    world(scene)
    the_stocks(scene)
    the_rig(scene)
    the_rules(scene)
    the_view(scene)
    the_board(scene)
    of_the_mine(scene)
    pause(scene)
    veil(scene)
    return scene


def mine():
    def world(scene):
        the_surface(scene)
        the_world(scene)
        the_gate(scene)
    return expedition("mine", world)
