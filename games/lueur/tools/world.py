"""What the levels of lueur are made of: the words a level is written with (land, water, a crate, a
corolla, a gate...) and the entities each of them becomes.

Nothing here draws a picture (see art.py), so the scenes can be written without numpy or Pillow.
A level is a Level: the chapters (chapter_*.py) call its words from left to right, and scene()
turns it into the entities of a scene. All the sizes are in world units (pixels at zoom 1); y grows
downwards.
"""
import math
import random

VIEW_W, VIEW_H = 1280, 720  # the window, in world units at zoom 1
GROUND_Y = 560  # the usual height of the ground a level starts on

# ---------------------------------------------------------------------------------------------
# What the hero can do. The levels are checked against these numbers (reach.py).

WALK = 260  # units a second
SHINE_WALK = 130  # while the spirit shines
JUMP = 720
FALL = 1800  # gravity
GLIDE = 95  # the fastest he falls under the veil
HERO_W, HERO_H = 34, 92
CELL = 128  # the side of a cell of his pictures
HERO_FEET = 6  # empty pixels of the cell under his feet
HERO_PIVOT_Y = round((CELL - HERO_H / 2 - HERO_FEET) / CELL, 4)

CRATE_W, CRATE_H = 140, 90

LAYERS = {
    "sky": -100, "stars": -98, "sun": -95, "ridge": -90, "mist_far": -85, "far_trees": -80,
    "haze": -78, "mist_mid": -75, "mid_trees": -70, "rays": -65, "near_trees": -60,
    "mist_near": -55, "wall": -50, "back": -6, "ground": 0, "thing": 6, "hero": 10, "front": 14,
    "water": 16, "foreground": 50,
}

# The game's layer list, in this order: their bits are used by the masks of the binds.
BITS = ["hero", "ground", "crate", "stop", "hazard", "exit", "lit", "shade", "veil"]


def bit(*names):
    return sum(1 << BITS.index(name) for name in names)


FADE = 34  # ticks for the dark to come after a death, before things are put back

# What the spirit's light does: how fast it fills what it lights (a second), and how fast that
# fades once it is gone: slowly for what opens or holds (a corolla, a crystal), fast for a shade.
LIGHTS = 2.4
KEEPS = 0.22
RETURNS = 1.1
SHINE_REACH = 270  # how far from the spirit its light works
STAY_REACH = 230  # the same when it is set down


def r(value):
    """A number short enough to read: two decimals at most, whole when it can be."""
    if isinstance(value, float):
        value = round(value, 3)
        return int(value) if value == int(value) else value
    return value


def clean(components):
    return {name: {key: r(value) for key, value in fields.items()}
            for name, fields in components.items()}


def entity(name, x, y, components):
    made = {"transform2d.Position": {"x": x, "y": y}}
    made.update(components)
    return {"name": name, "components": clean(made)}


def sprite(atlas, width, height, layer, **extra):
    made = {"atlas": atlas, "width": width, "height": height, "layer": layer}
    made.update(extra)
    return made


def bind(source, target, low=0, high=1, out_low=0, out_high=1, **extra):
    made = {"source": source, "target": target, "low": low, "high": high, "out_low": out_low,
            "out_high": out_high}
    made.update(extra)
    return {"bind.Bind": made}


def track(field, keys, **extra):
    """tween2d.Track from (tick, value) pairs, six at most."""
    made = {"field": field, "keys": len(keys)}
    for index, (tick, value) in enumerate(keys):
        made[f"t{index}"] = round(tick)
        made[f"v{index}"] = value
    made.update(extra)
    return {"tween2d.Track": made}


def light(radius, color, intensity, **extra):
    made = {"radius": radius, "red": color[0], "green": color[1], "blue": color[2],
            "intensity": intensity}
    made.update(extra)
    return {"light2d.Light": made}


def part(components, x=0, y=0):
    """A part of a prefab, x and y from its middle; it follows it and goes with it."""
    made = {"transform2d.Position": {"x": x, "y": y},
            "transform2d.Attach": {"offset_x": x, "offset_y": y}}
    made.update(components)
    return {"components": clean(made)}


BLUE = (150, 205, 255)  # the light of the spirit
WARM = (255, 206, 140)  # the light of the lantern flowers


# ---------------------------------------------------------------------------------------------
# Prefabs: what comes back from level to level.

BLOOM_W = 190  # how wide an open corolla carries
BLOOM_PIC = (256, 224)  # a cell of its picture; the corolla's top is BLOOM_TOP under its top
BLOOM_TOP = 78
BLOOM_FRAMES = 8
WATER_DEEP = 46
SHADE_PIC = (192, 160)
SHADE_BOX = (64, 70)
FLOWER_PIC = (96, 192)
PAD_PIC = (192, 64)


def prefabs():
    """Every prefab of the game, by name: {"components": ..., "parts": ...}."""
    made = {}
    # A lantern flower: it lights up when he passes by, and keeps the place (Level.keeper).
    made["flower"] = {"components": clean({
        "sprite2d.Sprite": sprite("flower", *FLOWER_PIC, LAYERS["hero"] - 2, pivot_y=1.0),
        "sprite2d.FrameBind": {"field": "rules.Watch.fired"},
        "area2d.Area": {"width": 110, "height": 420, "holds": ["hero"]},
        "rules.Watch": {"field": "area2d.Area.inside", "min": 1, "once": True,
                        "action": "flower"},
        **light(300, WARM, 0.12, offset_y=-150, flicker=0.12, flicker_speed=2),
        **bind("rules.Watch.fired", "light2d.Light.intensity", out_low=0.12, out_high=0.95),
    }), "parts": [part({
        "particles2d.Emitter": {
            "rate": 0, "lifetime": 1.8, "lifetime_spread": 0.6, "speed": 22, "speed_spread": 12,
            "angle": -90, "spread": 120, "wander": 26, "area_width": 40, "area_height": 30,
            "size": 9, "end_size": 3, "red": 255, "green": 214, "blue": 150, "alpha": 220,
            "additive": True, "unlit": True, "layer": LAYERS["hero"] + 1, "max": 30},
        **bind("rules.Watch.fired", "particles2d.Emitter.rate", out_high=9, from_owner=True),
    }, 0, -150), part({
        "sprite2d.Sprite": sprite("glow", 190, 190, LAYERS["hero"] - 1, red=255, green=200,
                                  blue=120, alpha=0, additive=True, unlit=True),
        **bind("rules.Watch.fired", "sprite2d.Sprite.alpha", out_high=150, from_owner=True),
    }, 0, -150)]}
    # A corolla: closed and soft in the dark, open and firm under the spirit's light, and for a
    # few seconds after. Its Position is the middle of what carries him.
    made["bloom"] = {"components": clean({
        "rules.Number": {"value": 0},
        "collision2d.Collider": {"width": BLOOM_W, "height": 16, "layer": ["lit", "ground"],
                                 "mask": [], "solid": False},
        **bind("rules.Number.value", "collision2d.Collider.solid", low=0.55, high=0.55),
        "sprite2d.Sprite": sprite("bloom", *BLOOM_PIC, LAYERS["thing"],
                                  pivot_y=round((BLOOM_TOP + 8) / BLOOM_PIC[1], 4)),
        "checkpoint.Saved": {},
        "sound.OnChange": {"sound": "opens", "field": "rules.Number.value", "at": 0.5,
                           "crosses": True, "volume": 0.3, "pitch_spread": 0.12},
    }), "parts": [part({
        **bind("rules.Number.value", "sprite2d.Sprite.frame", high=0.7,
               out_high=BLOOM_FRAMES - 0.5, from_owner=True, onto_owner=True)}),
        part({**light(230, (150, 255, 226), 0.1),
              **bind("rules.Number.value", "light2d.Light.intensity", out_low=0.16, out_high=0.8,
                     from_owner=True)}, 0, -20)]}
    # A shade: it walks to and fro, and one touch is enough; under the light it comes apart.
    made["shade"] = {"components": clean({
        "transform2d.Velocity": {},
        "rules.Number": {"value": 0},
        "collision2d.Collider": {"width": SHADE_BOX[0], "height": SHADE_BOX[1],
                                 "layer": ["shade", "hazard"], "mask": []},
        **bind("rules.Number.value", "collision2d.Collider.layer", low=0.5, high=0.5,
               out_low=bit("shade", "hazard"), out_high=bit("shade")),
        "sprite2d.Sprite": sprite("shade", *SHADE_PIC, LAYERS["hero"] + 1,
                                  pivot_y=round((SHADE_PIC[1] - 10 - SHADE_BOX[1] / 2)
                                                / SHADE_PIC[1], 4)),
        "sprite2d.SpriteAnimation": {"frame_count": 8, "ticks_per_frame": 7},
        "sprite2d.Facing": {},
        "particles2d.Emitter": {
            "rate": 16, "lifetime": 1.4, "lifetime_spread": 0.5, "speed": 20, "speed_spread": 12,
            "angle": -90, "spread": 80, "wander": 30, "area_width": 70, "area_height": 50,
            "size": 26, "end_size": 6, "red": 5, "green": 6, "blue": 9, "alpha": 190,
            "additive": False, "unlit": True, "layer": LAYERS["hero"], "max": 36},
        "sound.OnChange": {"sound": "shade", "field": "rules.Number.value", "at": 0.5,
                           "crosses": True, "volume": 0.45, "pitch_spread": 0.1},
        "checkpoint.Saved": {},
    }), "parts": [part({
        **bind("rules.Number.value", "sprite2d.Sprite.alpha", high=0.7, out_low=255, out_high=14,
               from_owner=True, onto_owner=True)})]}
    # A crystal: it fills with light, and what it is tied to (a gate) follows it.
    made["crystal"] = {"components": clean({
        "rules.Number": {"value": 0},
        "collision2d.Collider": {"width": 40, "height": 80, "layer": ["lit"], "mask": []},
        "sprite2d.Sprite": sprite("crystal", 96, 206, LAYERS["hero"] - 3, pivot_y=0.31),
        "sound.OnChange": {"sound": "lights", "field": "rules.Number.value", "at": 0.5,
                           "crosses": True, "volume": 0.45, "pitch_spread": 0.05},
        "checkpoint.Saved": {},
    }), "parts": [part({
        "sprite2d.Sprite": sprite("crystal", 96, 206, LAYERS["hero"] - 2, pivot_y=0.31, frame=1,
                                  alpha=0, unlit=True),
        **bind("rules.Number.value", "sprite2d.Sprite.alpha", out_low=26, out_high=255,
               from_owner=True)}),
        part({**light(260, (140, 200, 255), 0.1),
              **bind("rules.Number.value", "light2d.Light.intensity", out_low=0.14, out_high=0.9,
                     from_owner=True)})]}
    # A crate.
    made["crate"] = {"components": clean({
        "sprite2d.Sprite": sprite("crate", CRATE_W, CRATE_H, LAYERS["hero"] - 1),
        "transform2d.Velocity": {},
        "collision2d.Collider": {"width": CRATE_W, "height": CRATE_H, "layer": ["crate"],
                                 "mask": ["ground", "crate", "stop"], "solid": True},
        "collision2d.Body": {},
        "collision2d.Blocked": {},
        "collision2d.Pushable": {"speed": 110},
        "gravity2d.Gravity": {"y": FALL, "terminal_speed": 1100},
        "checkpoint.Saved": {}})}
    # A light lost off the way: the secrets. Found, it flies up and goes.
    made["lost_light"] = {"components": clean({
        "sprite2d.Sprite": sprite("spirit", 46, 46, LAYERS["hero"] - 1, red=255, green=236,
                                  blue=170, unlit=True),
        "sprite2d.SpriteAnimation": {"frame_count": 8, "ticks_per_frame": 9},
        **light(170, (255, 226, 160), 0.7, flicker=0.3, flicker_speed=2),
        "area2d.Area": {"radius": 62, "holds": ["hero"]},
        "rules.Watch": {"field": "area2d.Area.inside", "min": 1, "once": True,
                        "action": "found"},
        **bind("rules.Watch.fired", "sprite2d.Sprite.alpha", out_low=255, out_high=0),
    }), "parts": [part({
        **bind("rules.Watch.fired", "light2d.Light.intensity", out_low=0.7, out_high=0,
               from_owner=True, onto_owner=True)}),
        part({"particles2d.Emitter": {
            "rate": 0, "burst": 30, "active": False, "lifetime": 1.5, "speed": 90,
            "speed_spread": 60, "gravity_y": -60, "drag": 0.6, "size": 10, "end_size": 2,
            "red": 255, "green": 230, "blue": 170, "unlit": True, "layer": LAYERS["front"],
            "max": 40},
            **bind("rules.Watch.fired", "particles2d.Emitter.active", from_owner=True)})]}
    # What is left of him when he is caught: motes that rise.
    made["motes"] = {"components": clean({
        "particles2d.Emitter": {
            "rate": 0, "burst": 46, "lifetime": 1.3, "lifetime_spread": 0.5, "speed": 70,
            "speed_spread": 60, "gravity_y": -70, "drag": 0.5, "wander": 40, "area_width": 30,
            "area_height": 80, "size": 12, "end_size": 2, "red": 160, "green": 210, "blue": 255,
            "unlit": True, "layer": LAYERS["front"], "max": 60},
        **light(260, BLUE, 0.7),
        "lifetime.Lifetime": {"ticks": 100}})}
    return made


# ---------------------------------------------------------------------------------------------
# A level

class Level:
    """A level being written. The words add entities; the land is kept apart (shapes), to know
    where the ground is."""

    def __init__(self, name, chapter, width, look, top=-500, bottom=VIEW_H, start=(300, GROUND_Y),
                 powers=(), next_scene=None, rise=1.0, seed=1):
        self.name = name
        self.chapter = chapter
        self.width = width
        self.look = look
        self.top = top  # the highest the view goes, and the lowest (the camera's bounds)
        self.bottom = bottom
        self.start = start
        self.powers = set(powers)
        self.next_scene = next_scene
        self.rise = rise  # how much the planes behind follow the camera up and down (1: fully)
        self.rng = random.Random(seed)
        self.shapes = []  # (kind, numbers, fill): the land, in order
        self.things = []
        self.counts = {}
        self.actions = 0
        self.route = []  # what a player does to cross it (routes.py)
        self.spots = []  # where to look at it (pictures of the level)
        self.surfaces = []  # (x0, x1, y, kind): what can be stood on, for reach.py
        self.gains = None
        self.walker = False
        self.walks = None  # when he walks by himself: the track of his speed
        self.spirit = None  # what the spirit does other than follow him
        self.opening = False
        self.restart = name
        self.planes = True
        self.secrets = 0

    # -- naming

    def named(self, kind):
        index = self.counts.get(kind, 0)
        self.counts[kind] = index + 1
        return f"{kind}_{index}"

    def action(self):
        """An action of its own, for something that happens once (go_1, go_2...)."""
        self.actions += 1
        return f"go_{self.actions}"

    def add(self, name, x, y, components):
        self.things.append(entity(name, x, y, components))
        return name

    def put(self, prefab, x, y, components=None, name=None):
        made = {"name": name or self.named(prefab), "prefab": prefab,
                "components": clean({"transform2d.Position": {"x": x, "y": y},
                                     **(components or {})})}
        self.things.append(made)
        return made["name"]

    # -- the land

    def land(self, x0, x1, y, bottom=None, stand=True):
        """Solid ground from x0 to x1, its top at y, down to the bottom of the level."""
        bottom = self.bottom + 160 if bottom is None else bottom
        self.shapes.append(("rect", (x0, y, x1, bottom, 0.0), True))
        if stand:
            self.surfaces.append((x0, x1, y, "land"))

    def ledge(self, x0, x1, y, thick=60):
        """A slab of rock in the air."""
        self.land(x0, x1, y, y + thick)

    def mound(self, x0, x1, y, rise, run):
        """A rise on ground at y: flat on top, its sides run units long."""
        self.shapes.append(("rect", (x0 + run / 2, y - rise, x1 - run / 2, y, run / rise), True))
        self.surfaces.append((x0 + run, x1 - run, y - rise, "land"))

    def dip(self, x0, x1, y, depth, run):
        """A hollow in ground at y, its sides run units long."""
        self.shapes.append(("rect", (x0 + run / 2, y - 4, x1 - run / 2, y + depth, -run / depth),
                            False))

    def hill(self, x, y, height, half):
        """A round hill (or, height below 0, a round hollow) on ground at y: half units each way."""
        depth = (half * half - height * height) / (2 * abs(height))
        radius = depth + abs(height)
        self.shapes.append(("disc", (x, y + depth if height > 0 else y - depth, radius),
                            height > 0))

    def carve(self, x0, y0, x1, y1):
        self.shapes.append(("rect", (x0, y0, x1, y1, 0.0), False))

    def rock(self, x0, y0, x1, y1):
        """Rock filled in, not to stand on (a ceiling, a wall)."""
        self.shapes.append(("rect", (x0, y0, x1, y1, 0.0), True))

    def shapes_over(self, x):
        """The shapes that reach the column at x."""
        near = []
        for shape in self.shapes:
            kind, numbers, _ = shape
            if kind == "rect":
                x0, y0, x1, y1, slope = numbers
                lean = abs(slope) * (y1 - y0) / 2
                reaches = x0 - lean <= x <= x1 + lean
            else:
                reaches = abs(x - numbers[0]) <= numbers[2]
            if reaches:
                near.append(shape)
        return near

    def solid_at(self, x, y, shapes=None):
        solid = False
        for kind, numbers, fill in self.shapes if shapes is None else shapes:
            if kind == "rect":
                x0, y0, x1, y1, slope = numbers
                out = (y - (y0 + y1) / 2) * slope
                inside = y0 <= y <= y1 and x0 - out <= x <= x1 + out
            else:
                cx, cy, radius = numbers
                inside = (x - cx) ** 2 + (y - cy) ** 2 <= radius * radius
            if inside:
                solid = fill
        return solid

    def ground_at(self, x, below=None):
        """The top of the ground at x, looking down from `below` (the top of the level when
        none)."""
        y = self.top if below is None else below
        shapes = self.shapes_over(x)
        while y < self.bottom + 160:
            if self.solid_at(x, y, shapes):
                return y
            y += 4
        return self.bottom + 160

    # -- dangers

    def thorns(self, x0, x1, y):
        """Brambles on ground at y."""
        width = x1 - x0
        count = max(1, round(width / 240))
        name = self.named("thorns")
        self.add(name, (x0 + x1) / 2, y - 16, {
            "collision2d.Collider": {"width": width - 10, "height": 34, "layer": ["hazard"],
                                     "mask": []}})
        for index in range(count):
            w = width / count
            self.add(f"{name}_{index}", x0 + w * (index + 0.5), y - 72 / 2 + 8, {
                "sprite2d.Sprite": sprite("thorns", w + 26, 72, LAYERS["ground"] - 1)})

    def pit(self, x0, x1, y, depth=170, thorns=True):
        """A pit in ground at y, with brambles at its bottom."""
        self.carve(x0, y - 60, x1, y + depth)
        self.add(self.named("pit_shade"), (x0 + x1) / 2, y + depth / 2, {
            "sprite2d.Sprite": sprite("shade_down", x1 - x0 + 24, depth + 20,
                                      LAYERS["ground"] - 2)})
        if thorns:
            self.thorns(x0, x1, y + depth)

    def abyss(self, x0, x1, y):
        """Nothing under him: falling past y is the end."""
        self.add(self.named("abyss"), (x0 + x1) / 2, y + 100, {
            "collision2d.Collider": {"width": x1 - x0, "height": 200, "layer": ["hazard"],
                                     "mask": []}})

    def pod(self, x, high, low, phase=0.0, speed=120):
        """A thorny pod that goes up and down on its thread between high and low."""
        self.add(self.named("pod"), x, high + (low - high) * phase, {
            "sprite2d.Sprite": sprite("pod", 56, 640, LAYERS["hero"] + 1,
                                      pivot_y=round((640 - 28) / 640, 4)),
            "transform2d.Velocity": {"y": speed},
            "patrol2d.Patrol": {"patrol_x": False, "patrol_y": True, "min_y": high,
                                "max_y": low},
            "collision2d.Collider": {"width": 34, "height": 40, "layer": ["hazard"], "mask": []},
            "checkpoint.Saved": {}})

    def shade(self, x0, x1, y, speed=70, at=None):
        """A shade that walks to and fro between x0 and x1 on ground at y."""
        self.put("shade", x0 if at is None else at, y - SHADE_BOX[1] / 2, {
            "transform2d.Velocity": {"x": speed},
            "patrol2d.Patrol": {"min_x": x0, "max_x": x1}})

    def press(self, x, high, low, width=150, height=220, period=230, phase=0):
        """A block of stone that falls, rests, and climbs back (its middle between high and
        low)."""
        self.add(self.named("press"), x, high, {
            "sprite2d.Sprite": sprite("block", width, height, LAYERS["thing"]),
            "collision2d.Collider": {"width": width - 16, "height": height - 8,
                                     "layer": ["hazard"], "mask": []},
            **track("transform2d.Position.y",
                    [(0, high), (period * 0.42, high), (period * 0.5, low), (period * 0.62, low),
                     (period, high)], loop=True, started=True, elapsed=round(phase * period)),
            # Heard when it lands, from near enough.
            "area2d.Area": {"radius": 900, "holds": ["hero"]},
            "sound.Repeat": {"sound": "stone", "field": "transform2d.Position.y",
                             "low": low - 6, "high": low + 6, "also": "area2d.Area.inside",
                             "also_low": 1, "every": 60, "volume": 0.5, "pitch_spread": 0.08},
            "checkpoint.Saved": {}})

    def water(self, x0, x1, y, depth, deadly=True, rising=None, name=None):
        """Dark water from x0 to x1, its surface at y. rising: keys (tick, y) and the action that
        starts it."""
        name = name or self.named("water")
        start, keys = rising if rising else (None, [])

        def moving(under):
            """What makes a part of it rise, `under` its surface."""
            if not rising:
                return {}
            return {**track("transform2d.Position.y", [(t, at + under) for t, at in keys],
                            start=start, smooth=False), "checkpoint.Saved": {}}
        # What drowns him starts WATER_DEEP under the surface: he goes in up to the waist.
        if deadly:
            self.add(name, (x0 + x1) / 2, y + WATER_DEEP + 75, {
                "collision2d.Collider": {"width": x1 - x0, "height": 150, "layer": ["hazard"],
                                         "mask": []}, **moving(WATER_DEEP + 75)})
        count = max(1, round((x1 - x0) / 512))
        wide = (x1 - x0) / count
        for index in range(count):
            self.add(f"{name}_{index}", x0 + wide * (index + 0.5), y - 12, {
                "sprite2d.Sprite": sprite("water", wide + 1, depth, LAYERS["water"],
                                          pivot_y=0.0, frame=index % 4),
                "sprite2d.SpriteAnimation": {"frame_count": 8, "ticks_per_frame": 12,
                                             "elapsed": 0},
                **moving(-12)})
        return name

    # -- what carries him

    def crate(self, x, y):
        return self.put("crate", x, y - CRATE_H / 2)

    def stop(self, x, y, width=20, height=200):
        """Something only crates bump into."""
        self.add(self.named("stop"), x, y - height / 2, {
            "collision2d.Collider": {"width": width, "height": height, "layer": ["stop"],
                                     "mask": [], "solid": True}})

    def box(self, kind, x, y, width, height, components=None, layer=None, atlas="slab",
            name=None):
        """A solid block whose top is at y, that carries what stands on it."""
        name = name or self.named(kind)
        self.add(name, x, y + height / 2, {
            "sprite2d.Sprite": sprite(atlas, width + 16, height + 16,
                                      LAYERS["thing"] if layer is None else layer),
            "collision2d.Collider": {"width": width, "height": height, "layer": ["ground"],
                                     "mask": [], "solid": True},
            "collision2d.Carries": {},
            "checkpoint.Saved": {},
            **(components or {})})
        return name

    def mover(self, x0, y0, x1, y1, width=170, height=34, period=360, rest=0.12, phase=0.0,
              atlas="slab"):
        """A platform that goes from (x0, y0) to (x1, y1) (its top) and back."""
        along_x = abs(x1 - x0) >= abs(y1 - y0)
        a, b = (x0, x1) if along_x else (y0 + height / 2, y1 + height / 2)
        self.surfaces.append((min(x0, x1) - width / 2, max(x0, x1) + width / 2,
                              max(y0, y1), "mover"))
        return self.box("mover", x0, y0, width, height, track(
            f"transform2d.Position.{'x' if along_x else 'y'}",
            [(0, a), (period * rest, a), (period * 0.5, b), (period * (0.5 + rest), b),
             (period, a)], loop=True, started=True, elapsed=round(phase * period)), atlas=atlas)

    def pad(self, x, y, sink=90, width=150):
        """A lily pad on water at y: it holds him a moment, then goes under."""
        middle = y + 2
        self.surfaces.append((x - width / 2, x + width / 2, y - 6, "pad"))
        self.add(self.named("pad"), x, middle, {
            "sprite2d.Sprite": sprite("pad", PAD_PIC[0], PAD_PIC[1], LAYERS["water"] + 1),
            "collision2d.Collider": {"width": width, "height": 16, "layer": ["ground"],
                                     "mask": [], "solid": True},
            "collision2d.Carries": {},
            "area2d.Area": {"width": width + 20, "height": 130, "holds": ["hero"]},
            "tween2d.Settle": {"field": "transform2d.Position.y", "rate": 0.035,
                               "toward": middle},
            **bind("area2d.Area.held", "tween2d.Settle.toward", low=0.15, high=1.1,
                   out_low=middle, out_high=middle + sink),
            "checkpoint.Saved": {}})

    def crumble(self, x, y, width=170, height=40, back=330, atlas="slab"):
        """A ledge that gives way soon after he lands on it, and comes back once."""
        go = self.action()
        middle = y + height / 2
        self.surfaces.append((x - width / 2, x + width / 2, y, "crumble"))
        name = self.box("crumble", x, y, width, height, {
            "area2d.Area": {"width": width + 10, "height": height + 120, "holds": ["hero"]},
            "rules.Watch": {"field": "area2d.Area.inside", "min": 1, "once": True, "action": go},
            "sound.Sound": {"sound": "crumbles", "action": go, "volume": 0.5,
                            "pitch_spread": 0.1},
            **track("transform2d.Position.y",
                    [(0, middle), (12, middle + 4), (30, middle + 2), (80, middle + 900),
                     (back, middle + 900), (back + 1, middle)], start=go)}, atlas=atlas)
        return name

    def bloom(self, x, y):
        """A corolla that carries him at y once the spirit's light has opened it."""
        self.surfaces.append((x - BLOOM_W / 2, x + BLOOM_W / 2, y, "bloom"))
        return self.put("bloom", x, y + 8)

    def spring(self, x, y, strength=1050):
        """A round mushroom that throws him up."""
        self.surfaces.append((x - 50, x + 50, y - 60, "spring"))
        self.add(self.named("spring"), x, y - 40, {
            "sprite2d.Sprite": sprite("spring", 128, 96, LAYERS["hero"] - 2),
            "collision2d.Collider": {"width": 96, "height": 44, "layer": ["stop"], "mask": []},
            "bounce2d.Bouncy": {"strength": strength},
            **light(130, (170, 235, 190), 0.35)})

    # -- what opens

    def crystal(self, x, y, tag):
        return self.put("crystal", x, y, {"tag.Tag": {"tag": tag}})

    def plate(self, x, y, tag, width=120):
        """A stone plate that a crate or the child weighs down; what is tied to tag follows."""
        self.add(self.named("plate"), x, y - 30, {
            "tag.Tag": {"tag": tag},
            "sprite2d.Sprite": sprite("plate", width + 24, 24, LAYERS["hero"] - 3,
                                      pivot_y=round(-16 / 24, 4)),
            "rules.Number": {"value": 0},
            "area2d.Area": {"width": width, "height": 60, "holds": ["hero", "crate"]},
            "tween2d.Settle": {"field": "rules.Number.value", "rate": 0.07},
            **bind("area2d.Area.inside", "tween2d.Settle.toward"),
            **light(120, (190, 170, 255), 0.35),
            "sound.OnChange": {"sound": "stone", "field": "rules.Number.value", "at": 0.3,
                               "crosses": True, "volume": 0.35},
            "checkpoint.Saved": {}})

    def gate(self, x, y, tag, width=46, height=230, opens=None, kind="gate"):
        """A slab that stands on ground at y and rises (by opens) as the number of tag fills."""
        opens = height - 20 if opens is None else opens
        middle = y - height / 2
        return self.box(kind, x, y - height, width, height, bind(
            "rules.Number.value", "transform2d.Position.y", low=0.1, high=0.5,
            out_low=middle, out_high=middle - opens, **{"from": tag}),
            layer=LAYERS["ground"] - 1, atlas="gate")

    def lift(self, x, y0, y1, tag, width=190, height=34):
        """A slab whose top goes from y0 to y1 as the number of tag fills."""
        self.surfaces.append((x - width / 2, x + width / 2, max(y0, y1), "lift"))
        return self.box("lift", x, y0, width, height, {
            "rules.Number": {"value": y0 + height / 2},
            "tween2d.Settle": {"field": "transform2d.Position.y", "rate": 0.03,
                               "toward": y0 + height / 2},
            **bind("rules.Number.value", "tween2d.Settle.toward", low=0.1, high=0.95,
                   out_low=y0 + height / 2, out_high=y1 + height / 2, **{"from": tag})})

    # -- wind

    def updraft(self, x, y0, y1, width=190, push=2150):
        """A column of rising wind from y1 (its foot) up to y0: it lifts the open veil."""
        height = y1 - y0
        self.surfaces.append((x - width / 2, x + width / 2, y0, "updraft"))
        self.add(self.named("updraft"), x, (y0 + y1) / 2, {
            "area2d.Area": {"width": width, "height": height, "layers": ["veil"],
                            "push_y": -push},
            "particles2d.Emitter": {
                "rate": height / 26, "lifetime": 1.5, "lifetime_spread": 0.5, "speed": 250,
                "speed_spread": 90, "angle": -90, "spread": 8, "wander": 30,
                "area_width": width * 0.9, "area_height": height, "size": 7, "end_size": 3,
                "red": 214, "green": 226, "blue": 240, "alpha": 130, "additive": False,
                "layer": LAYERS["hero"] + 2, "max": 130}})

    def gusts(self, x0, x1, y0, y1, push, calm=190, blow=100, phase=0.0):
        """Wind that blows across, on and off: it carries him push units a second (above 0: to the
        right), whatever he does."""
        name = self.named("gust")
        period = calm + blow + 40
        self.add(name, (x0 + x1) / 2, (y0 + y1) / 2, {
            "tag.Tag": {"tag": f"gust_{self.counts['gust']}"},
            "area2d.Area": {"width": x1 - x0, "height": y1 - y0, "layers": ["hero"],
                            "field": "transform2d.Position.x", "rate": 0, "min": -1000000,
                            "max": 1000000},
            **track("area2d.Area.rate",
                    [(0, 0), (calm, 0), (calm + 20, push), (calm + 20 + blow, push),
                     (period, 0)], loop=True, smooth=False, started=True,
                    elapsed=round(phase * period)),
            "checkpoint.Saved": {}})
        self.add(f"{name}_snow", (x0 + x1) / 2 - math.copysign(200, push), (y0 + y1) / 2, {
            "particles2d.Emitter": {
                "rate": 0, "lifetime": 1.2, "lifetime_spread": 0.3, "speed": 900,
                "speed_spread": 260, "angle": 4 if push > 0 else 176, "spread": 6,
                "area_width": x1 - x0, "area_height": y1 - y0, "size": 8, "end_size": 5,
                "red": 225, "green": 232, "blue": 244, "alpha": 170, "additive": False,
                "layer": LAYERS["hero"] + 2, "max": 220},
            **bind("area2d.Area.rate", "particles2d.Emitter.rate", high=abs(push),
                   out_high=(x1 - x0) / 9, absolute=True,
                   **{"from": f"gust_{self.counts['gust']}"})})
        self.things.append({"name": f"{name}_heard", "components": {
            "sound.Loop": {"sound": "wind", "volume": 0, "fade": 0.6},
            **bind("area2d.Area.rate", "sound.Loop.volume", high=abs(push), out_high=0.45,
                   absolute=True, **{"from": f"gust_{self.counts['gust']}"})}})

    # -- the way

    def flower(self, x, y):
        """A lantern flower: he starts again from here."""
        return self.put("flower", x, y + 6)

    def hint(self, kind, x, y):
        self.things.append({"name": self.named("hint"), "prefab": f"hint_{kind}",
                            "components": clean({"transform2d.Position": {"x": x, "y": y}})})

    def secret(self, x, y):
        self.secrets += 1
        name = f"secret_{self.secrets}"
        # What was found stays found: kept in the save, and one star more in the farewell.
        self.put("lost_light", x, y, {"tag.Tag": {"tag": name}}, name=name)
        home = "forest" if self.name == "prologue" else self.name
        self.things.append({"name": f"{name}_kept", "components": {"records.Record": {
            "key": f"light_{home}_{self.secrets}", "source": name, "field": "rules.Watch.fired",
            "restore": True}}})

    def shrine(self, x, y, power):
        """Where the spirit learns: an orb over an old stone. It flies to the spirit, the bars
        come in for a moment, and from then on the power works."""
        self.gains = (power, x, y)

    def night(self, start, keys, y, name="night", height=1500):
        """The Night: a wall of darkness, its edge at x, that comes on (keys: tick, x) when the
        action start is pressed."""
        width = 1600
        x = keys[0][1]
        self.things.append({"name": name, "prefab": "night", "components": clean({
            "transform2d.Position": {"x": x, "y": y},
            "collision2d.Collider": {"width": 60, "height": height},
            **track("transform2d.Position.x", keys, start=start, smooth=False),
            "checkpoint.Saved": {}})})
        return width

    def trigger(self, x, y, action, width=60, height=900):
        """Something that happens once when he passes x."""
        self.add(self.named("trigger"), x, y - height / 2 + 60, {
            "area2d.Area": {"width": width, "height": height, "holds": ["hero"]},
            "rules.Watch": {"field": "area2d.Area.inside", "min": 1, "once": True,
                            "action": action},
            "checkpoint.Saved": {}})

    def prop(self, atlas, x, y, width, height, layer=None, **extra):
        """Something to see only, standing on y."""
        sway = extra.pop("sway", None)
        made = {"sprite2d.Sprite": sprite(atlas, width, height,
                                          LAYERS["back"] if layer is None else layer,
                                          pivot_y=1.0, **extra)}
        if sway:
            made["wind2d.Sway"] = sway
        self.add(self.named("prop"), x, y, made)

    def lamp(self, x, y, radius, color, intensity=0.7, **extra):
        self.add(self.named("lamp"), x, y, light(radius, color, intensity, **extra))

    def scatter(self, x0, x1, every, kinds, layer=None, below=None, jitter=0.45):
        """Things to see along the ground: kinds are (atlas, frame, width, height), one about
        each `every` units."""
        x = x0
        while x < x1:
            x += every * self.rng.uniform(1 - jitter, 1 + jitter)
            if x >= x1:
                break
            atlas, frame, width, height = self.rng.choice(kinds)
            size = self.rng.uniform(0.75, 1.2)
            edges = [self.ground_at(x + side * width * 0.2, below) for side in (-1, 0, 1)]
            if max(edges) - min(edges) > 40 or max(edges) > self.bottom + 100:
                continue
            self.prop(atlas, x, max(edges) + 10, width * size, height * size, layer, frame=frame,
                      flip_x=self.rng.random() < 0.5,
                      **({"sway": {"reach": 16, "flutter": 4, "part": 14}}
                         if height > 60 and atlas.endswith("grass") else {}))


def terrain(level):
    """The land of a level: one grid, and the shapes that fill and carve it."""
    cell = 8
    left, top = -64, level.top - 200
    columns = math.ceil((level.width + 128) / cell)
    rows = math.ceil((level.bottom + 120 - top) / cell)
    look = {"layer": LAYERS["ground"], "pixels": 6, "red": 9, "green": 10, "blue": 13,
            "top_red": 120, "top_green": 138, "top_blue": 140, "lip": 9, "grain": 0.06,
            "smooth": 2}
    look.update(level.look.get("ground", {}))
    made = [entity("land", left, top, {
        "terrain2d.Terrain": {"columns": columns, "rows": rows, "cell": cell,
                              "layer": ["ground"], "surface": rows + 1, "climb": 14,
                              "stick": True, "smooth": 2},
        "terrain2d.Look": look})]
    for index, (kind, numbers, fill) in enumerate(level.shapes):
        if kind == "rect":
            x0, y0, x1, y1, slope = numbers
            shape = {"width": x1 - x0, "height": y1 - y0, "fill": fill}
            if slope:
                shape["slope"] = slope
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
        else:
            x, y, radius = numbers
            shape = {"radius": radius, "fill": fill}
        made.append(entity(f"land_{index}", x, y, {"terrain2d.Shape": shape}))
    return made
