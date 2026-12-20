"""From a Level (world.py) to the entities of its scene: the planes behind, the land, the child, the
spirit and what it can do, the camera, what keeps the place and starts again from it, the exit."""
from world import (BITS, BLUE, CELL, FADE, FALL, GLIDE, HERO_H, HERO_PIVOT_Y, HERO_W, JUMP, KEEPS,
                   LAYERS, LIGHTS, RETURNS, SHINE_REACH, SHINE_WALK, STAY_REACH, VIEW_H, VIEW_W,
                   WALK, bind, bit, clean, entity, light, part, sprite, terrain, track)

PLANE_W, PLANE_H = 2048, 1000

# The planes behind each chapter, far to near: name of the layer, depth (the share of the camera's
# movement it follows). Their pictures are <chapter>_<layer> (the forest's have no prefix).
PLANES = [("ridge", 0.12), ("far_trees", 0.3), ("mid_trees", 0.55), ("near_trees", 0.78)]
CHAPTERS = {1: "", 2: "marsh_", 3: "ruins_", 4: "peak_"}

# What keeps its own colours when the scene is in the dark: the sky, and what is far enough to be
# painted with its own light.
UNLIT = {"sky", "stars", "sun", "haze", "ridge", "far_trees", "mist_far", "mist_mid", "rays"}

LETTERBOX = 0.13  # the share of the height under each black bar


def camera_start(level):
    """Where the camera starts: on the child, kept inside the level."""
    x = min(max(level.start[0] + 140, VIEW_W / 2), level.width - VIEW_W / 2)
    y = level.start[1] - 200
    y = min(max(y, level.top + VIEW_H / 2), level.bottom - VIEW_H / 2)
    return x, y


def at_screen(level, screen_x, screen_y, depth):
    """The world point of a plane of `depth` that shows there on the screen as the level starts."""
    x, y = camera_start(level)
    return (screen_x - VIEW_W / 2 + x * depth, screen_y - VIEW_H / 2 + y * depth * level.rise)


def behind(level, name, atlas, depth, screen_x, screen_y, width, height, repeat=False,
           rise=None, **numbers):
    """rise: the share of the camera's way up and down it follows (the level's when not given; 0: it
    keeps its place on the screen, so that its cut edges never show)."""
    made = sprite(atlas, width, height, LAYERS[name], **numbers)
    if name in UNLIT:
        made["unlit"] = True
    x, y = at_screen(level, screen_x, screen_y, depth)
    if rise is None:
        rise = depth * level.rise
    else:
        y = screen_y - VIEW_H / 2 + camera_start(level)[1] * rise
    planes = {"x": depth, "y": rise}
    if repeat:
        planes["repeat_x"] = True
    return {"sprite2d.Sprite": made, "sprite2d.Parallax": planes}, x, y


def backdrop(level):
    look = level.look
    prefix = CHAPTERS[level.chapter]
    entities = []

    def put(name, layer, atlas, depth, sx, sy, width, height, repeat=False, extra=None,
            **numbers):
        components, x, y = behind(level, layer, atlas, depth, sx, sy, width, height, repeat,
                                  **numbers)
        components.update(extra or {})
        entities.append(entity(name, x, y, components))

    def tint(color, alpha=None):
        made = dict(zip(("red", "green", "blue"), color))
        if alpha is not None:
            made["alpha"] = round(alpha)
        return made

    put("sky", "sky", look.get("sky", prefix + "sky"), 0, VIEW_W / 2, VIEW_H / 2, VIEW_W, VIEW_H)
    if look.get("stars"):
        put("stars", "stars", "stars", 0.02, VIEW_W / 2, VIEW_H / 2 - 60, 1280, 720, True,
            additive=True, alpha=round(255 * look["stars"]))
    sun = look.get("sun")
    if sun:
        sx, sy = sun.get("at", (420, 460))
        color, power = sun["color"], sun["power"]
        put("sun", "sun", "glow", 0.05, sx, sy, sun.get("size", 900), sun.get("size", 900) * 0.78,
            additive=True, **tint(color, 200 * power))
        if sun.get("disc"):
            put("disc", "sun", "disc", 0.05, sx, sy, sun["disc"], sun["disc"],
                **tint(color, 235))
        # The same light on the near planes, and in front of the far ones: it bleeds through.
        put("sunlight", "haze", "glow", 0.3, sx - 30, sy, 1500, 1100, light=True,
            **tint(color, 210 * power))
        put("haze", "haze", "glow", 0.3, sx, sy - 20, 1400, 900, additive=True,
            **tint(color, 90 * power))
        for index, (x, angle, alpha) in enumerate(sun.get("rays", [])):
            put(f"ray_{index}", "rays", "ray", 0.6, x, -60, 180, 900,
                extra={"transform2d.Rotation": {"angle": angle}}, pivot_y=0.0, additive=True,
                **tint(color, alpha * power))
    mists = look.get("mist", ((230, 214, 186, 120), (196, 206, 198, 110), (150, 164, 162, 80)))
    for (name, depth, sy, height), (red, green, blue, alpha) in zip(
            (("mist_far", 0.2, 440, 220), ("mist_mid", 0.42, 490, 240),
             ("mist_near", 0.9, 560, 200)), mists):
        put(name, name, name, depth, VIEW_W / 2, sy, PLANE_W, height, True,
            red=red, green=green, blue=blue, alpha=alpha)
    centre = VIEW_H + 40 - PLANE_H / 2
    for name, depth in PLANES:
        if name in look.get("without", ()):
            continue
        put(name, name, prefix + name, depth, VIEW_W / 2, centre, PLANE_W, PLANE_H, True,
            **tint(look.get("planes", {}).get(name, (255, 255, 255))))
    if look.get("foreground", True):
        put("foreground", "foreground", prefix + "foreground", 1.35, VIEW_W / 2, VIEW_H / 2,
            PLANE_W, VIEW_H, True, rise=0)
    return entities


def weather(level):
    """What floats in the air: emitters along the level (particles are not entities)."""
    entities = []
    for kind, numbers in level.look.get("air", {}).items():
        step = 1536
        count = max(1, round(level.width / step))
        wide = level.width / count
        for index in range(count):
            x = wide * (index + 0.5)
            if kind in ("leaves", "snow", "ash", "rain"):
                y, high = level.top - 40, 0
            else:
                y, high = (level.start[1] - 110, 240) if level.bottom - level.top < 1600 else (
                    (level.top + level.bottom) / 2, level.bottom - level.top)
            made = {"area_width": wide, "area_height": high, "layer": LAYERS["hero"] + 2}
            made.update(numbers)
            entities.append(entity(f"{kind}_{index}", x, y, {"particles2d.Emitter": made}))
    return entities


FIREFLIES = {"rate": 2.5, "lifetime": 6, "lifetime_spread": 2, "speed": 6, "speed_spread": 4,
             "wander": 22, "size": 15, "end_size": 11, "red": 214, "green": 255, "blue": 150,
             "alpha": 230, "additive": True, "unlit": True, "max": 40}
LEAVES = {"rate": 1.2, "lifetime": 11, "lifetime_spread": 3, "speed": 30, "speed_spread": 10,
          "angle": 100, "spread": 40, "gravity_y": 4, "drag": 0.05, "wander": 45, "size": 24,
          "end_size": 22, "additive": False, "atlas": "leaves", "max": 30}
SNOW = {"rate": 14, "lifetime": 12, "lifetime_spread": 3, "speed": 75, "speed_spread": 25,
        "angle": 100, "spread": 22, "wander": 26, "size": 8, "end_size": 7, "red": 226,
        "green": 234, "blue": 246, "alpha": 215, "additive": False, "max": 190}
DUST = {"rate": 5, "lifetime": 8, "lifetime_spread": 3, "speed": 6, "speed_spread": 4,
        "wander": 10, "size": 6, "end_size": 5, "red": 232, "green": 214, "blue": 180,
        "alpha": 120, "additive": True, "max": 60}
SPORES = {"rate": 6, "lifetime": 8, "lifetime_spread": 3, "speed": 14, "speed_spread": 8,
          "angle": -90, "spread": 60, "wander": 16, "size": 8, "end_size": 5, "red": 150,
          "green": 240, "blue": 200, "alpha": 150, "additive": True, "unlit": True, "max": 70}


# ---------------------------------------------------------------------------------------------
# The child


def hero(level):
    x, y = level.start
    powers = level.powers - ({level.gains[0]} if level.gains else set())
    components = {
        "sprite2d.Sprite": sprite("hero", CELL, CELL, LAYERS["hero"], pivot_y=HERO_PIVOT_Y),
        "sprite2d.Animator": {"set": "hero"},
        "sprite2d.Facing": {},
        "tag.Tag": {"tag": "hero"},
        "transform2d.Velocity": {},
        "collision2d.Collider": {
            "width": HERO_W, "height": HERO_H, "layer": ["hero"],
            "mask": ["ground", "crate", "hazard", "exit"]},
        "collision2d.Body": {},
        "collision2d.Blocked": {},
        "gravity2d.Gravity": {"y": FALL, "terminal_speed": 1100},
        "camera2d.CameraTarget": {},
        "wind2d.Parter": {"reach": 20},
        # A faint warm light of his own, so that he is never lost in the dark.
        "light2d.Light": {"radius": 190, "red": 255, "green": 212, "blue": 160,
                          "intensity": level.look.get("own_light", 0.45), "offset_y": -20},
        "checkpoint.Saved": {},
    }
    if level.walker:
        components.update(level.walks)
    else:
        components.update({
            "collision2d.Contacts": {},
            # One touch of a danger is enough: its layer among those he touches makes this 1.
            "rules.Number": {"value": 0},
            **bind("collision2d.Contacts.layers", "rules.Number.value", mask=bit("hazard")),
            "rules.Watch": {"field": "rules.Number.value", "min": 1, "action": "died"},
            "spawner2d.Shooter": {"prefab": "motes", "action": "died", "speed": 0},
            "scene_switch.GoToScene": {"scene": level.next_scene, "touch_layers": ["exit"],
                                       "delay": 40},
            "action_control.Controlled": {"speed": WALK, "vertical": False,
                                          "acceleration": 1800, "braking": 2600},
            "jump.Jumper": {"speed": JUMP, "coyote_time": 0.1, "buffer_time": 0.12, "cut": 0.45,
                            "air_jumps": 1 if "leap" in powers else 0,
                            "glide_speed": GLIDE if "veil" in powers else 0},
            "bounce2d.Bouncer": {},
            "phase.ActiveIn": {"phases": ["play"]},
        })
    entities = [entity("hero", x, y - HERO_H / 2, components)]
    for clip, priority, condition, first, count, ticks in [
            ("glides", 5, {"field": "jump.Jumper.gliding", "min": 0.5}, 22, 4, 9),
            ("rises", 4, {"field": "transform2d.Velocity.y", "max": -60}, 20, 1, 6),
            ("falls", 3, {"field": "collision2d.Blocked.below", "max": 0.5}, 21, 1, 6),
            ("walks", 2, {"field": "transform2d.Velocity.x", "min": 30, "max": 150,
                          "absolute": True}, 8, 12, 7),
            ("runs", 1, {"field": "transform2d.Velocity.x", "min": 30, "absolute": True}, 8, 12,
             4),
            ("stands", 0, {}, 0, 8, 9)]:
        entities.append({"name": f"hero_{clip}", "components": {"sprite2d.AnimationClip": {
            "set": "hero", "priority": priority, **condition, "first_frame": first,
            "frame_count": count, "ticks_per_frame": ticks}}})
    return entities


# ---------------------------------------------------------------------------------------------
# The spirit, and what it can do


def spirit(level):
    if level.look.get("alone"):
        return []
    x, y = level.start
    at = (x + 850, y - 440) if level.opening else (x - 50, y - 150)
    return [entity("spirit", *at, {
        "sprite2d.Sprite": sprite("spirit", 88, 88, LAYERS["hero"] + 1, unlit=True),
        "tag.Tag": {"tag": "spirit"},
        "sprite2d.SpriteAnimation": {"frame_count": 8, "ticks_per_frame": 8},
        "follow2d.Follow": {"target": "hero", "offset_x": -56, "offset_y": -86,
                            "stiffness": 0.06, "turn": True, "wave_x": 14, "wave_y": 10,
                            "wave_period": 5, **(level.spirit or {})},
        "light2d.Light": {"radius": 340, "red": 190, "green": 222, "blue": 255,
                          "intensity": 0.85, "flicker": 0.15, "flicker_speed": 1.5},
        # What it does while it shines: it fills the corollas, the crystals, and the shades.
        "area2d.Area": {"radius": 0, "layers": ["lit", "shade"], "field": "rules.Number.value",
                        "rate": LIGHTS},
        # A trail of sparks left behind as it floats.
        "particles2d.Emitter": {
            "rate": 16, "lifetime": 0.9, "lifetime_spread": 0.4, "speed": 14, "speed_spread": 8,
            "angle": -90, "spread": 360, "gravity_y": -10, "wander": 10, "area_width": 14,
            "area_height": 14, "size": 9, "end_size": 2, "red": 170, "green": 225,
            "blue": 255, "alpha": 230, "fade": True, "additive": True, "unlit": True,
            "layer": LAYERS["hero"] + 1, "max": 30},
        "checkpoint.Saved": {},
    })]


def follower(name, offset_x=0, offset_y=0, target="spirit", components=None):
    return {"name": name, "components": clean({
        "transform2d.Position": {"x": 0, "y": -2000},
        "follow2d.Follow": {"target": target, "offset_x": offset_x, "offset_y": offset_y,
                            "stiffness": 1},
        **(components or {})})}


def linked(name, components):
    return {"name": name, "components": clean(components)}


def powers(level):
    """What the spirit has learnt, each power its own few entities."""
    if level.look.get("alone") and not level.powers & {"leap", "veil"}:
        return []
    entities = []
    gained = level.gains[0] if level.gains else None
    if gained:
        entities.append(linked("gained", {"tag.Tag": {"tag": "gained"},
                                          "toggle.Toggle": {"action": "gain"},
                                          "checkpoint.Saved": {}}))

    def waits(power):
        """It works only once the spirit has learnt it, in the level where it does."""
        return {"toggle.ActiveBy": {"toggle": "gained"}} if power == gained else {}

    if "shine" in level.powers and not level.look.get("alone"):
        entities += [
            linked("shine", {
                "tag.Tag": {"tag": "shine"}, "toggle.Toggle": {"action": "shine", "hold": True},
                "rules.Number": {"value": 0},
                "tween2d.Settle": {"field": "rules.Number.value", "rate": 0.14},
                **bind("toggle.Toggle.on", "tween2d.Settle.toward"), **waits("shine"),
                "checkpoint.Saved": {}}),
            linked("shine_reach", bind("rules.Number.value", "area2d.Area.radius",
                                       out_high=SHINE_REACH, **{"from": "shine"},
                                       onto="spirit")),
            linked("shine_light", bind("rules.Number.value", "light2d.Light.radius",
                                       out_low=340, out_high=720, **{"from": "shine"},
                                       onto="spirit")),
            # He walks slowly while it shines: no shining the whole way.
            linked("shine_walk", bind("rules.Number.value", "action_control.Controlled.speed",
                                      out_low=WALK, out_high=SHINE_WALK, **{"from": "shine"},
                                      onto="hero")),
            # It comes forward to shine, over what is ahead of him.
            linked("shine_ahead", bind("rules.Number.value", "follow2d.Follow.offset_x",
                                       out_low=-56, out_high=44, **{"from": "shine"},
                                       onto="spirit")),
            follower("shine_halo", components={
                "sprite2d.Sprite": sprite("halo", SHINE_REACH * 2, SHINE_REACH * 2,
                                          LAYERS["hero"] - 4, red=BLUE[0], green=BLUE[1],
                                          blue=BLUE[2], alpha=0, additive=True, unlit=True),
                **bind("rules.Number.value", "sprite2d.Sprite.alpha", out_high=150,
                       **{"from": "shine"})}),
            # What was lit loses its light, slowly or fast.
            entity("fade_lit", level.width / 2, (level.top + level.bottom) / 2, {
                "area2d.Area": {"width": level.width + 2000,
                                "height": level.bottom - level.top + 3000, "layers": ["lit"],
                                "field": "rules.Number.value", "rate": -KEEPS}}),
            entity("fade_shade", level.width / 2, (level.top + level.bottom) / 2, {
                "area2d.Area": {"width": level.width + 2000,
                                "height": level.bottom - level.top + 3000, "layers": ["shade"],
                                "field": "rules.Number.value", "rate": -RETURNS}}),
        ]
    if "stay" in level.powers and not level.look.get("alone"):
        entities += [
            linked("stay", {
                "tag.Tag": {"tag": "stay"}, "toggle.Toggle": {"action": "stay"},
                "rules.Number": {"value": 0},
                "tween2d.Settle": {"field": "rules.Number.value", "rate": 0.14},
                **bind("toggle.Toggle.on", "tween2d.Settle.toward"), **waits("stay"),
                "checkpoint.Saved": {}}),
            linked("stay_still", bind("toggle.Toggle.on", "follow2d.Follow.stiffness",
                                      out_low=0.06, out_high=0, **{"from": "stay"},
                                      onto="spirit")),
            follower("stay_light", components={
                "area2d.Area": {"radius": 0, "layers": ["lit", "shade"],
                                "field": "rules.Number.value", "rate": LIGHTS},
                **light(640, (190, 222, 255), 0),
                **bind("rules.Number.value", "area2d.Area.radius", out_high=STAY_REACH,
                       **{"from": "stay"})}),
            follower("stay_halo", components={
                "sprite2d.Sprite": sprite("halo", STAY_REACH * 2, STAY_REACH * 2,
                                          LAYERS["hero"] - 4, red=BLUE[0], green=BLUE[1],
                                          blue=BLUE[2], alpha=0, additive=True, unlit=True),
                **bind("rules.Number.value", "sprite2d.Sprite.alpha", out_high=150,
                       **{"from": "stay"})}),
        ]
        entities.append(linked("stay_brightens", bind(
            "rules.Number.value", "light2d.Light.radius", out_low=340, out_high=720,
            **{"from": "stay"}, onto="spirit") if "shine" not in level.powers else bind(
            "rules.Number.value", "light2d.Light.intensity", out_low=0.85, out_high=1.0,
            **{"from": "stay"}, onto="spirit")))
    if "leap" in level.powers:
        # A ring of motes under his feet at each second jump.
        entities.append(follower("leap_motes", 0, 40, "hero", {
            "particles2d.Emitter": {
                "rate": 110, "active": False, "lifetime": 0.5, "lifetime_spread": 0.2,
                "speed": 60, "speed_spread": 40, "angle": 90, "spread": 150, "area_width": 40,
                "size": 11, "end_size": 2, "red": 170, "green": 225, "blue": 255, "unlit": True,
                "layer": LAYERS["hero"] + 1, "max": 60},
            **bind("jump.Jumper.air_jumps_used", "particles2d.Emitter.active",
                   **{"from": "hero"})}))
    if "veil" in level.powers:
        entities += [
            # The veil: light spread over him as he glides; only then does the wind lift him.
            follower("veil", 0, -78, "hero", {
                "sprite2d.Sprite": sprite("veil", 190, 110, LAYERS["hero"] + 1, alpha=0,
                                          unlit=True),
                "sprite2d.SpriteAnimation": {"frame_count": 4, "ticks_per_frame": 8},
                "tag.Tag": {"tag": "veil"},
                "rules.Number": {"value": 0},
                "tween2d.Settle": {"field": "rules.Number.value", "rate": 0.2},
                **bind("jump.Jumper.gliding", "tween2d.Settle.toward", **{"from": "hero"}),
                **light(240, BLUE, 0.4)}),
            linked("veil_lifts", bind("jump.Jumper.gliding", "collision2d.Collider.layer",
                                      low=0.5, high=0.5, out_low=bit("hero"),
                                      out_high=bit("hero", "veil"), **{"from": "hero"},
                                      onto="hero")),
        ]
        entities.append(linked("veil_fades", bind("rules.Number.value", "sprite2d.Sprite.alpha",
                                                  out_high=215, **{"from": "veil"},
                                                  onto="veil")))
    return entities


def shrine(level):
    if not level.gains:
        return []
    power, x, y = level.gains
    entities = [
        entity("altar", x, y + 8, {"sprite2d.Sprite": sprite(
            "altar", 192, 192, LAYERS["back"], pivot_y=1.0)}),
        entity("orb", x, y - 190, {
            "sprite2d.Sprite": sprite("spirit", 120, 120, LAYERS["hero"] + 1, unlit=True),
            "sprite2d.SpriteAnimation": {"frame_count": 8, "ticks_per_frame": 7},
            "tag.Tag": {"tag": "orb"},
            "follow2d.Follow": {"target": "spirit", "stiffness": 0},
            "light2d.Light": {"radius": 480, "red": 200, "green": 228, "blue": 255,
                              "intensity": 0.95, "flicker": 0.2, "flicker_speed": 1.2},
            **track("sprite2d.Sprite.alpha", [(0, 255), (60, 255), (120, 0)], start="gain"),
            **bind("sprite2d.Sprite.alpha", "light2d.Light.intensity", high=255, out_high=0.95),
            "particles2d.Emitter": {
                "rate": 20, "lifetime": 2.2, "lifetime_spread": 0.8, "speed": 26,
                "speed_spread": 16, "angle": -90, "spread": 360, "wander": 20, "area_width": 60,
                "area_height": 60, "size": 9, "end_size": 2, "red": 190, "green": 230,
                "blue": 255, "unlit": True, "layer": LAYERS["hero"] + 1, "max": 60},
            "checkpoint.Saved": {}}),
        linked("orb_flies", {"rules.OnAction": {
            "action": "gain", "source": "orb", "field": "follow2d.Follow.stiffness",
            "value": 0.045}}),
        linked("orb_ends", {"rules.OnAction": {
            "action": "gained", "source": "orb", "field": "particles2d.Emitter.active",
            "value": 0}}),
        entity("orb_touched", x, y - 200, {
            "area2d.Area": {"width": 70, "height": 460, "holds": ["hero"]},
            "rules.Watch": {"field": "area2d.Area.inside", "min": 1, "once": True,
                            "action": "gain"},
            "checkpoint.Saved": {}}),
        linked("gain_bars", {**track("postfx.Effects.letterbox", [
            (0, 0), (24, LETTERBOX), (150, LETTERBOX), (176, 0)], onto="camera", start="gain",
            end_action="gained", let_go=True), "checkpoint.Saved": {}}),
        linked("gain_glow", {**track("postfx.Effects.bloom", [
            (0, 0.35), (90, 0.4), (125, 1), (176, 0.35)], onto="camera", start="gain",
            let_go=True), "checkpoint.Saved": {}}),
        linked("to_gain", {"phase.Transition": {"action": "gain", "from": ["play"],
                                                "from_any": False, "to": "scene"}}),
        linked("from_gain", {"phase.Transition": {"action": "gained", "from": ["scene"],
                                                  "from_any": False, "to": "play"}}),
    ]
    teaches = {"leap": ("jump.Jumper.air_jumps", 1), "veil": ("jump.Jumper.glide_speed", GLIDE)}
    if power in teaches:
        field, value = teaches[power]
        entities.append(linked("learns", {"rules.OnAction": {
            "action": "gain", "source": "hero", "field": field, "value": value}}))
    return entities


# ---------------------------------------------------------------------------------------------
# The camera, the place kept, the dark between


def camera(level):
    look = level.look
    x, y = camera_start(level)
    tint = look.get("tint", (255, 255, 255))
    lift = look.get("lift", (3, 5, 12))
    effects = {"bloom": 0.35, "vignette": 0.65, "vignette_size": 0.4, "grain": 0.1,
               "tint_red": tint[0], "tint_green": tint[1], "tint_blue": tint[2],
               "lift_red": lift[0], "lift_green": lift[1], "lift_blue": lift[2]}
    components = {
        "transform2d.Position": {"x": x, "y": y},
        "tag.Tag": {"tag": "camera"},
        "camera2d.Camera": {"zoom": 1},
        "light2d.Ambient": dict(zip(("red", "green", "blue"), look["ambient"])),
        "postfx.Effects": effects,
        "camera2d.CameraFollow": {
            "stiffness": 0.08, "offset_y": VIEW_H / 2 - (VIEW_H - 160 - HERO_H / 2), "dead_x": 40,
            "dead_y": 90 if level.bottom - level.top < 1600 else 50, "look_ahead": 140,
            "bounded": True, "bound_left": 0, "bound_right": level.width,
            "bound_top": level.top, "bound_bottom": level.bottom},
        "camera2d.CameraShake": {"decay": 8},
        "wind2d.Wind": dict(zip(("strength", "gust"), look.get("wind", (0.15, 0.35)))),
        "checkpoint.Saved": {},
    }
    if level.opening:
        effects["letterbox"] = LETTERBOX
        components["tween2d.Tween"] = {
            "field": "postfx.Effects.letterbox", "from": LETTERBOX, "to": 0, "ticks": 70,
            "delay": 110, "easing": 3, "use_action": True, "action": "opening_done"}
    elif level.walker:
        components["tween2d.Tween"] = {
            "field": "postfx.Effects.letterbox", "from": 0, "to": LETTERBOX, "ticks": 90,
            "delay": 30, "easing": 3}
    return {"name": "camera", "components": clean(components)}


def dark(level):
    """The black picture over everything: the scene comes out of it, and goes back to it at a
    death, at the exit."""
    return [entity("dark", VIEW_W / 2, VIEW_H / 2, {
        "tag.Tag": {"tag": "dark"},
        "sprite2d.Sprite": sprite("black", 20000, 20000, 1000, screen=True, unlit=True),
        "rules.Number": {"value": 255},
        "tween2d.Settle": {"field": "rules.Number.value", "toward": 0,
                           "rate": level.look.get("comes", 0.06)},
        "bind.Bind": {"source": "rules.Number.value", "target": "sprite2d.Sprite.alpha",
                      "copy": True}})]


def keeper(level):
    """What keeps the place at each lantern flower, and puts everything back there after a
    death, once the picture is dark."""
    def darkens(name, action, field, value):
        return linked(name, {"rules.OnAction": {"action": action, "source": "dark",
                                                "field": field, "value": value}})
    return [
        linked("keeper", {"checkpoint.Checkpoint": {"save": "flower", "load": "reload"}}),
        linked("to_dying", {"phase.Transition": {"action": "died", "from": ["play"],
                                                 "from_any": False, "to": "dying"}}),
        linked("to_play", {"phase.Transition": {"action": "reload", "from": ["dying"],
                                                "from_any": False, "to": "play"}}),
        linked("comes_back", {"rules.Press": {"start": "died", "action": "reload",
                                              "delay": FADE, "ticks": 1}}),
        darkens("dark_fast", "died", "tween2d.Settle.rate", 0.14),
        darkens("dark_died", "died", "tween2d.Settle.toward", 255),
        darkens("dark_back", "reload", "tween2d.Settle.toward", 0),
        linked("leaves", {"rules.Watch": {"own": False, "source": "hero",
                                          "field": "scene_switch.GoToScene.leaving", "min": 1,
                                          "action": "leave"}}),
        darkens("dark_fast_leave", "leave", "tween2d.Settle.rate", 0.12),
        darkens("dark_leave", "leave", "tween2d.Settle.toward", 255),
    ]


def wall(name, x, y, height):
    return entity(name, x, y, {"collision2d.Collider": {
        "width": 200, "height": height, "layer": ["ground"], "mask": [], "solid": True}})


def scene(level):
    """The entities of a level's scene."""
    story = {"phase.Phase": {"current": "opening" if level.opening else "play"}}
    if level.opening:
        story["phase.Transition"] = {"action": "opening_done", "from": ["opening"],
                                     "from_any": False, "to": "play"}
    entities = [linked("story", {"tag.Tag": {"tag": "story"}, **story})]
    entities += backdrop(level) + terrain(level) + hero(level) + spirit(level) + powers(level)
    entities += level.things + shrine(level) + weather(level)
    middle, tall = (level.top + level.bottom) / 2, level.bottom - level.top + 2000
    entities += [wall("wall_left", -100, middle, tall),
                 wall("wall_right", level.width + 100, middle, tall)]
    entities.append(camera(level))
    entities += dark(level)
    if not level.walker:
        entities += keeper(level)
    return entities


def exit_at(level, x, y, glow=(255, 220, 170), height=320):
    """The way out: light at the end of the level."""
    level.add("exit", x, y - height / 2, {
        "sprite2d.Sprite": sprite("glow", 420, height + 200, LAYERS["hero"] - 2, red=glow[0],
                                  green=glow[1], blue=glow[2], alpha=150, additive=True,
                                  unlit=True),
        "collision2d.Collider": {"width": 60, "height": height, "layer": ["exit"], "mask": []}})


def more_prefabs():
    """The Night, and the keys drawn in light."""
    made = {}
    # A key drawn in light, shown while he is near.
    for kind, frame in HINTS.items():
        made[f"hint_{kind}"] = {"components": clean({
            "rules.Number": {"value": 0},
            "area2d.Area": {"radius": 330, "holds": ["hero"]},
            "tween2d.Settle": {"field": "rules.Number.value", "rate": 0.06},
            **bind("area2d.Area.inside", "tween2d.Settle.toward"),
        }), "parts": [part({
            "sprite2d.Sprite": sprite("keys", 192, 96, LAYERS["front"], frame=frame, alpha=0,
                                      unlit=True),
            **bind("rules.Number.value", "sprite2d.Sprite.alpha", out_high=205,
                   from_owner=True)})]}
    made["night"] = {"components": clean({
        "collision2d.Collider": {"width": 60, "height": 1500, "layer": ["hazard"], "mask": []},
        "tag.Tag": {"tag": "night"},
        # Heard from far behind him, louder as it comes.
        "area2d.Area": {"radius": 1500, "holds": ["hero"]},
        "rules.Number": {"value": 0},
        "tween2d.Settle": {"field": "rules.Number.value", "rate": 0.02},
        "sound.Loop": {"sound": "night", "volume": 0, "fade": 0.5},
        "sprite2d.Sprite": sprite("black", 2000, 2600, LAYERS["front"] + 3, pivot_x=1.0,
                                  unlit=True),
        "particles2d.Emitter": {
            "rate": 70, "lifetime": 1.6, "lifetime_spread": 0.6, "speed": 120,
            "speed_spread": 70, "angle": 0, "spread": 70, "wander": 60, "area_width": 40,
            "area_height": 1100, "size": 90, "end_size": 20, "red": 3, "green": 4, "blue": 6,
            "alpha": 235, "additive": False, "unlit": True, "layer": LAYERS["front"] + 2,
            "max": 180},
    }), "parts": [part({
        "sprite2d.Sprite": sprite("night_edge", 420, 840, LAYERS["front"] + 3, frame=index % 2,
                                  flip_x=False, unlit=True),
        "sprite2d.SpriteAnimation": {"frame_count": 4, "ticks_per_frame": 9,
                                     "elapsed": index * 14}}, 130, -840 + 780 * index)
        for index in range(3)] + [part({
            "sprite2d.Sprite": sprite("eyes", size, size / 2, LAYERS["front"] + 4, unlit=True),
            "sprite2d.SpriteAnimation": {"frame_count": 8, "ticks_per_frame": 10,
                                         "elapsed": index * 23},
            **light(120, (220, 230, 255), 0.25)}, x, y)
            for index, (x, y, size) in enumerate([
                (-70, -250, 88), (-190, -90, 60), (-20, -40, 46), (-150, 120, 74),
                (-60, 250, 52), (-260, -330, 40), (-250, 60, 36)])] + [
        part(bind("area2d.Area.inside", "tween2d.Settle.toward", from_owner=True,
                  onto_owner=True)),
        part(bind("rules.Number.value", "sound.Loop.volume", out_high=0.8, from_owner=True,
                  onto_owner=True))]}
    return made


# The keys drawn in light: the cells of the picture "keys".
HINTS = {"walk": 0, "jump": 1, "shine": 2, "leap": 3, "stay": 4, "veil": 5}


assert len(BITS) <= 32
