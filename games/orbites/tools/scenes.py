"""From a hole of holes.py to the entities of its scene: the sky, the worlds, the comet, and what
shows the player how it goes. Places are world units around 0, 0, the middle of the sky."""

import math

from flight import (BOUNCE, COMET, FLIGHT, GOAL, GOAL_PULL, HEIGHT, HOLE_PULL, MARGIN, MIN_POWER,
                    PLANET_PULL, SPEED, WIDTH, Sky, orbit_place)

DEAD, FULL = 22, 250  # pixels pulled: nothing is thrown before, full power after
AIR = 1.5  # a world's picture is this many times as wide as the world (art.py)
ROCK_ART = 2.5 / 2  # the same for a rock
VOID_ART = 5.0  # and for a black hole, whose picture holds all its embers
TONES = {  # what each system's light is: the comet's path, its tail, the veil of its winds
    1: ((255, 214, 170), (255, 170, 110)),
    2: ((190, 220, 255), (120, 180, 255)),
    3: ((255, 190, 190), (255, 120, 90)),
    4: ((255, 226, 170), (255, 190, 100)),
    5: ((190, 255, 226), (90, 240, 190)),
}


def position(x, y):
    return {"transform2d.Position": {"x": x, "y": y}}


def sprite(atlas, width, layer, frame=0, height=None, **more):
    return {"sprite2d.Sprite": {"atlas": atlas, "frame": frame, "width": width,
                                "height": width if height is None else height, "layer": layer,
                                **more}}


def colour(rgb):
    return {"red": rgb[0], "green": rgb[1], "blue": rgb[2]}


def packed(rgb, alpha):
    return (rgb[0] << 24) | (rgb[1] << 16) | (rgb[2] << 8) | alpha


def entity(name, *parts, prefab=None):
    made = {"name": name}
    if prefab:
        made["prefab"] = prefab
    components = {}
    for part in parts:
        components.update(part)
    if components:
        made["components"] = components
    return made


def shape(radius, layer):
    return {"collision2d.Shape": {"on": True, "radius": radius, "layer": [layer]}}


def well(strength, body, fade, reach=0):
    return {"gravity2d.Well": {"strength": strength, "body": body, "fade": fade, "reach": reach}}


def orbit(cx, cy, radius, period, angle, flat=1.0, tilt=0.0):
    return {"gravity2d.Orbit": {"center_x": cx, "center_y": cy, "radius": radius, "period": period,
                                "angle": angle, "flat": flat, "tilt": tilt}}


def bind(source, start, target, onto, **more):
    """Makes a number follow another one; start and onto are tags (None: the entity itself)."""
    ends = {key: tag for key, tag in (("from", start), ("onto", onto)) if tag}
    return {"bind.Bind": {"source": source, "target": target, **ends,
                          **(more or {"copy": True})}}


def heavens(system):
    """The sky behind everything: a painted nebula and two planes of stars that twinkle."""
    return [
        entity("sky", position(0, 0), sprite(f"sky_{system}", 1860, -100, height=930),
               {"sprite2d.Parallax": {"x": 0, "y": 0, "zoom": 1}}),
        entity("stars_far", {"starfield2d.Starfield": {
            "seed": system * 10 + 1, "cell": 300, "count": 26, "parallax": 0, "size": 1.6,
            "size_spread": 1.0, "alpha": 170, "dim": 0.8, "twinkle": 0.25, "layer": -90}}),
        entity("stars_near", {"starfield2d.Starfield": {
            "seed": system * 10 + 2, "cell": 520, "count": 5, "parallax": 0, "size": 3.4,
            "size_spread": 1.2, "alpha": 235, "dim": 0.5, "twinkle": 0.45, "layer": -89}}),
    ]


def worlds(hole, system, look):
    """The planets, their moons, the black holes and the rocks."""
    made = []
    sky = Sky(hole)
    start = sky.places(0)
    kinds = [(look + i) % 3 + (system - 1) * 3 for i in range(3)]
    for i, (x, y, r) in enumerate(hole["planets"]):
        home = i == 0
        made.append(entity(
            "home" if home else f"planet_{i}", position(x, y), shape(r, "world"),
            well(PLANET_PULL * r, r, 2),
            sprite("homes" if home else "worlds", round(2 * r * AIR, 1), 0,
                   system - 1 if home else kinds[(i - 1) % 3])))
    at = len(hole["planets"])
    for i, (around, far, r, period, angle) in enumerate(hole.get("moons", []), 1):
        cx, cy = hole["planets"][around][:2]
        made.append(entity(f"way_{i}", position(cx, cy),
                           sprite("orbit", round(2 * far * 256 / 253, 1), -5, alpha=46,
                                  additive=True)))
        made.append(entity(f"moon_{i}", position(*(round(v, 3) for v in start[at])),
                           shape(r, "world"), well(PLANET_PULL * r, r, 2),
                           orbit(cx, cy, far, period, angle),
                           sprite("homes", round(2 * r * AIR, 1), 1, (system + i) % 5)))
        at += 1
    for i, (x, y, r) in enumerate(hole.get("voids", []), 1):
        made.append(entity(
            f"void_{i}", position(x, y), shape(r, "void"), well(HOLE_PULL * r, r, 2),
            sprite("void", round(2 * r * VOID_ART, 1), 2), {"transform2d.Rotation": {}},
            {"tween2d.Track": {"field": "transform2d.Rotation.angle", "smooth": False, "keys": 2,
                               "t0": 0, "v0": 0, "t1": 900, "v1": 360, "loop": True}},
            {"particles2d.Emitter": {
                "rate": 22, "lifetime": 1.5, "lifetime_spread": 0.4, "speed": 0, "speed_spread": 0,
                "area_width": r * 8, "area_height": r * 8, "pull": 130, "swirl": 190, "size": 5,
                "end_size": 1.5, "red": 255, "green": 150, "blue": 90, "alpha": 200, "layer": 3}}))
    at += len(hole.get("voids", []))
    for i, one in enumerate(hole.get("rocks", []), 1):
        x, y, r = one[:3]
        parts = [shape(r, "rock"), sprite("rocks", round(2 * r * ROCK_ART, 1), 1, (look + i) % 4),
                 {"transform2d.Rotation": {"angle": 0}}]
        if len(one) > 3:
            far, period, angle, tilt = one[3:]
            place = orbit_place((x, y, far, period, angle, 0.0, tilt), 0)
            made.append(entity(f"drift_{i}", position(x, y),
                               sprite("dot", 2 * far + 4, -5, height=2.5, alpha=60,
                                      additive=True),
                               {"transform2d.Rotation": {"angle": tilt}}))
            made.append(entity(f"rock_{i}", position(*(round(v, 3) for v in place)),
                               orbit(x, y, far, period, angle, 0.0, tilt), *parts))
        else:
            made.append(entity(f"rock_{i}", position(x, y), *parts))
    return made


def winds(hole, system):
    """The solar winds: a veil that says where they blow, and streaks that say which way."""
    made = []
    _, warm = TONES[system]
    for i, (x, y, w, h, px, py) in enumerate(hole.get("winds", []), 1):
        along = math.degrees(math.atan2(py, px))
        force = math.hypot(px, py)
        sideways = abs(px) > abs(py)
        made.append(entity(
            f"veil_{i}", position(x, y),
            sprite("breeze", h if sideways else w, -20, height=w if sideways else h, alpha=120,
                   additive=True, **colour(warm)),
            {"transform2d.Rotation": {"angle": 90 if sideways else 0}}))
        made.append(entity(
            f"wind_{i}", position(x, y),
            {"area2d.Area": {"width": w, "height": h, "layers": ["comet"], "push_x": px,
                             "push_y": py}},
            {"particles2d.Emitter": {
                "rate": round(w * h / 2000), "lifetime": 1.1, "lifetime_spread": 0.3,
                "speed": round(force * 0.55), "speed_spread": 40, "angle": round(along, 1),
                "spread": 6, "area_width": round(w * 0.9), "area_height": round(h * 0.9),
                "size": 5, "end_size": 2, **colour(warm), "alpha": 190, "layer": -19}}))
        # Three marks that light up one after the other, the way the wind blows.
        ux, uy = px / force, py / force
        apart = (w if sideways else h) / 3.6
        for mark in range(3):
            lit, off = 8 + mark * 14, (mark - 1) * apart
            made.append(entity(
                f"wind_{i}_mark_{mark + 1}", position(round(x + ux * off, 1), round(y + uy * off, 1)),
                sprite("chevron", 70, -18, alpha=40, additive=True, **colour(warm)),
                {"transform2d.Rotation": {"angle": round(along, 1)}},
                {"tween2d.Track": {"field": "sprite2d.Sprite.alpha", "keys": 5, "t0": 0, "v0": 40,
                                   "t1": lit, "v1": 40, "t2": lit + 12, "v2": 190,
                                   "t3": lit + 40, "v3": 40, "t4": 100, "v4": 40,
                                   "loop": True}}))
    return made


def goal(hole):
    """The ring that catches the comet."""
    sky = Sky(hole)
    x, y = sky.places(0)[sky.goal]
    strength, reach, fade = GOAL_PULL
    parts = [position(round(x, 3), round(y, 3)), {"tag.Tag": {"tag": "ring"}}, shape(GOAL, "ring"),
             well(strength, GOAL, fade, reach), sprite("ring", 136, 4, additive=True),
             {"transform2d.Rotation": {}},
             {"tween2d.Track": {"field": "transform2d.Rotation.angle", "smooth": False, "keys": 2,
                                "t0": 0, "v0": 0, "t1": 1080, "v1": 360, "loop": True}},
             {"particles2d.Emitter": {
                 "rate": 16, "lifetime": 1.3, "lifetime_spread": 0.3, "speed": 0, "speed_spread": 0,
                 "area_width": 170, "area_height": 170, "pull": 110, "swirl": 60, "size": 6,
                 "end_size": 2, "red": 255, "green": 214, "blue": 130, "alpha": 220, "layer": 4}}]
    made = []
    if len(hole["goal"]) > 2:
        cx, cy, far, period, angle = hole["goal"]
        parts.append(orbit(cx, cy, far, period, angle))
        made.append(entity("way_ring", position(cx, cy),
                           sprite("orbit", round(2 * far * 256 / 253, 1), -5, alpha=60,
                                  additive=True, red=255, green=214, blue=130)))
    made.append(entity("ring", *parts))
    return made


def pickups(hole):
    return [entity(f"star_{i}", position(x, y), prefab="star")
            for i, (x, y) in enumerate(hole["stars"], 1)]


def comet(hole, system):
    """The comet, the hand that pulls it, and what links them."""
    sky = Sky(hole)
    x, y = sky.rest(sky.tee(), 0)
    pale, warm = TONES[system]
    half_w, half_h = WIDTH / 2 + MARGIN, HEIGHT / 2 + MARGIN
    made = [
        entity(
            "comet", position(round(x, 3), round(y, 3)), {"tag.Tag": {"tag": "comet"}},
            {"transform2d.Velocity": {}},
            {"gravity2d.Gravity": {"x": 0, "y": 0, "wells": True, "all": True}},
            {"collision2d.Collider": {"width": 2 * COMET, "height": 2 * COMET, "layer": ["comet"],
                                      "mask": []}},
            {"launch2d.Thrown": {
                "action": "throw", "speed": SPEED, "min_power": MIN_POWER, "power": 0,
                "radius": COMET, "lands_on": ["world"], "bounces_on": ["rock"],
                "lost_on": ["void"], "caught_by": ["ring"], "bounce": BOUNCE, "left": -half_w,
                "right": half_w, "top": -half_h, "bottom": half_h,
                "flight_max": round(FLIGHT / 60, 3), "back_ticks": 34, "thrown_action": "thrown",
                "landed_action": "landed", "bounced_action": "bounced", "lost_action": "lost",
                "caught_action": "win"}},
            {"launch2d.Forecast": {"shown": False, "ticks": 46, "every": 4, "atlas": "dot",
                                   "size": 11, "end_size": 5, "color": packed(pale, 235),
                                   "end_alpha": 0.15, "layer": 8}},
            {"launch2d.Trace": {"every": 5, "atlas": "dot", "size": 4.5,
                                "color": packed(pale, 70), "layer": -4}},
            {"pickup.Collector": {"radius": COMET + 6}},
            sprite("comet", 66, 10),
            {"particles2d.Emitter": {
                "rate": 90, "lifetime": 0.85, "lifetime_spread": 0.35, "speed": 9,
                "speed_spread": 9, "size": 24, "end_size": 3, **colour(warm), "alpha": 120,
                "layer": 9, "max": 200}}),
        entity("hand", {"tag.Tag": {"tag": "hand"}},
               {"aim2d.Pull": {"pointer_x": "pointer_x", "pointer_y": "pointer_y",
                               "press": "menu_click", "cancel": "cancel", "released": "throw",
                               "dead": DEAD, "full": FULL}}),
        entity("halo", position(round(x, 3), round(y, 3)),
               {"follow2d.Follow": {"target": "comet", "stiffness": 1}},
               sprite("halo", 130, 7, alpha=0, additive=True, **colour(pale)),
               {"transform2d.Scale": {"factor": 0.5}}, {"tag.Tag": {"tag": "halo"}}),
    ]
    for name in ("dir_x", "dir_y", "power"):
        made.append(entity(f"link_{name}", bind(f"aim2d.Pull.{name}", "hand",
                                                f"launch2d.Thrown.{name}", "comet")))
    made += [
        entity("link_aim", bind("aim2d.Pull.on", "hand", "launch2d.Forecast.shown", "comet")),
        entity("link_halo", bind("aim2d.Pull.on", "hand", "sprite2d.Sprite.alpha", "halo",
                                 low=0, high=1, out_low=0, out_high=210)),
        entity("link_size", bind("aim2d.Pull.power", "hand", "transform2d.Scale.factor", "halo",
                                 low=0, high=1, out_low=0.5, out_high=1.0)),
        entity("link_away", bind("launch2d.Thrown.away", "comet", "sprite2d.Sprite.alpha", "comet",
                                 low=0, high=1, out_low=255, out_high=0)),
        entity("link_tail", bind("launch2d.Thrown.away", "comet", "particles2d.Emitter.rate",
                                 "comet", low=0, high=1, out_low=90, out_high=0)),
    ]
    for name, action, prefab in (("sparks_throw", "thrown", "burst_throw"),
                                 ("sparks_land", "landed", "burst_land"),
                                 ("sparks_bounce", "bounced", "burst_land"),
                                 ("sparks_lost", "lost", "burst_lost"),
                                 ("sparks_star", "star_won", "burst_star"),
                                 ("sparks_win", "win", "burst_win")):
        made.append(entity(name, position(round(x, 3), round(y, 3)),
                           {"follow2d.Follow": {"target": "comet", "stiffness": 1}},
                           {"spawner2d.Shooter": {"prefab": prefab, "action": action, "speed": 0,
                                                  "cooldown": 1}}))
    for count in (1, 2, 3):
        made.append(entity(f"watch_star_{count}", {"rules.Watch": {
            "own": False, "source": "comet", "field": "pickup.Collector.count", "min": count,
            "action": "star_won", "once": True}}))
    return made


def camera():
    return entity("camera", position(0, 0), {"camera2d.Camera": {}},
                  {"camera2d.CameraFit": {"width": WIDTH, "height": HEIGHT, "margin_top": 34,
                                          "margin_bottom": 6}},
                  {"postfx.Effects": {"bloom": 0.35, "vignette": 0.45, "vignette_size": 0.55}})


def scene(hole, system, look):
    return [camera(), *heavens(system), *winds(hole, system), *worlds(hole, system, look),
            *goal(hole), *pickups(hole), *comet(hole, system)]


def burst(count, speed, size, rgb, life):
    return {"transform2d.Position": {}, "lifetime.Lifetime": {"ticks": 8},
            "particles2d.Emitter": {
                "rate": 0, "burst": count, "lifetime": life, "lifetime_spread": life * 0.4,
                "speed": speed, "speed_spread": speed * 0.7, "drag": 0.8, "size": size,
                "end_size": 1, **colour(rgb), "layer": 11}}


PREFABS = {
    "star": {
        "transform2d.Position": {}, "pickup.Pickup": {"kind": "star", "value": 1, "radius": 20},
        **sprite("star", 58, 5), "transform2d.Scale": {},
        "tween2d.Track": {"field": "transform2d.Scale.factor", "keys": 3, "t0": 0, "v0": 0.92,
                          "t1": 45, "v1": 1.08, "t2": 90, "v2": 0.92, "loop": True},
    },
    "burst_throw": burst(14, 120, 9, (200, 230, 255), 0.4),
    "burst_land": burst(18, 90, 10, (255, 226, 190), 0.5),
    "burst_lost": burst(42, 230, 13, (255, 130, 90), 0.8),
    "burst_star": burst(26, 170, 11, (255, 220, 120), 0.7),
    "burst_win": burst(80, 320, 15, (255, 226, 150), 1.2),
}
